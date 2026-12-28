#!/usr/bin/env python3
"""Check a plugin folder against the Claude plugin directory rules.

Standard library only. Usage:

    python3 tests/directory_check.py [PLUGIN_DIR] [--json]

Each finding is one of:
  block    - the directory refuses the plugin, or claude.ai won't install it
  hold     - an Anthropic reviewer must read the version before it goes live
  warning  - allowed, but worth fixing

Exit codes: 0 no block or hold, 1 at least one hold, 2 at least one block,
3 the folder could not be read.

The rules come from the plugin pre-submission checklist and the plugins
reference (read 2026-12-28). They are a local copy of the portal's checks,
not a replacement for the portal's Validate step.
"""
import json
import os
import re
import subprocess
import sys

KIB = 1024
MAX_PLAIN_FILE = 256 * KIB
MAX_ANY_FILE = 5 * KIB * KIB
MAX_FILES = 512
MIN_README_WORDS = 40

SYSTEM_FILES = {".ds_store", "thumbs.db", "desktop.ini"}
SYSTEM_DIRS = {"__macosx"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
FONT_EXT = {".ttf", ".otf", ".woff", ".woff2"}
WINDOWS_DEVICES = {"con", "prn", "aux", "nul"} | {"com%d" % i for i in range(1, 10)} | {"lpt%d" % i for i in range(1, 10)}
RESERVED_NAMES = {"claude", "anthropic", "anthropics", "claude-code", "claude-mods",
                  "official", "plugin", "mcp", "test"}
RESERVED_PREFIXES = ("claude-", "anthropic-", "anthropics-", "cc-plugin-")
NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
FORBIDDEN_ATTRS = ("export-ignore", "export-subst", "filter=")
LAUNCHER_RE = re.compile(r"\b(npx|bunx|uvx|pnpm dlx|yarn dlx|pipx run)\s+(?P<pkg>[^\s`'\"]+)")
COMPONENT_KEYS = ("skills", "commands", "agents", "hooks", "mcpServers", "lspServers",
                  "outputStyles", "workflows")


class Report:
    def __init__(self):
        self.findings = []

    def add(self, level, rule, detail):
        self.findings.append({"level": level, "rule": rule, "detail": detail})

    def has(self, level):
        return any(f["level"] == level for f in self.findings)

    def exit_code(self):
        if self.has("block"):
            return 2
        if self.has("hold"):
            return 1
        return 0


def git_files(root):
    """Files git would commit (tracked plus untracked, not ignored), or None."""
    if not os.path.isdir(os.path.join(root, ".git")):
        return None
    try:
        res = subprocess.run(["git", "-C", root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    names = [n for n in res.stdout.decode("utf-8", "replace").split("\0") if n]
    return sorted(n for n in set(names) if os.path.lexists(os.path.join(root, n)))


def list_files(root):
    """Every file under root, relative POSIX paths, skipping .git.

    Inside a git checkout, ignored files (such as __pycache__) are left out,
    because the directory reads the committed tree.
    """
    tracked = git_files(root)
    if tracked is not None:
        return tracked
    out = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        for d in list(dirnames):
            full = os.path.join(dirpath, d)
            if os.path.islink(full):
                out.append(os.path.relpath(full, root).replace(os.sep, "/"))
                dirnames.remove(d)
        for name in sorted(filenames):
            rel = os.path.relpath(os.path.join(dirpath, name), root)
            out.append(rel.replace(os.sep, "/"))
    return out


def is_text(path):
    with open(path, "rb") as fh:
        chunk = fh.read(8192)
    if b"\0" in chunk:
        return False
    try:
        chunk.decode("utf-8")
    except UnicodeDecodeError as exc:
        # A multi-byte character cut at the chunk edge is still text.
        return exc.start >= len(chunk) - 3
    return True


def strip_code(md):
    md = re.sub(r"```.*?```", " ", md, flags=re.S)
    return re.sub(r"`[^`]*`", " ", md)


def front_matter(text):
    """Return a dict of simple `key: value` front matter, or None if absent.

    Raises ValueError for front matter that is opened but not closed.
    Lists and nested values are kept as the raw string after the colon.
    """
    if not text.startswith("---"):
        return None
    lines = text.splitlines()
    try:
        end = lines[1:].index("---") + 1
    except ValueError:
        raise ValueError("front matter is not closed with ---")
    data = {}
    key = None
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t-":
            if key is not None:
                data[key] = (data[key] + "\n" + line).strip()
            continue
        if ":" not in line:
            raise ValueError("front matter line has no colon: %r" % line)
        key, _, value = line.partition(":")
        key = key.strip()
        data[key] = value.strip()
    return data


def check_layout(root, files, rep):
    if os.path.isdir(os.path.join(root, "bin")):
        rep.add("block", "top-level bin/",
                "claude.ai and Cowork don't install a plugin with a top-level bin/ folder; move it to scripts/")
    if not os.path.isfile(os.path.join(root, ".claude-plugin", "plugin.json")):
        rep.add("block", "manifest", "no .claude-plugin/plugin.json in the plugin folder")
    seen = {}
    for rel in files:
        full = os.path.join(root, rel)
        parts = rel.split("/")
        low = [p.lower() for p in parts]
        if low[-1] in SYSTEM_FILES or any(p in SYSTEM_DIRS for p in low):
            rep.add("block", "system file", rel)
        for p in parts:
            stem = p.split(".")[0].lower()
            if ":" in p or p.endswith(".") or p.endswith(" ") or stem in WINDOWS_DEVICES:
                rep.add("block", "file name", "%s is not valid on Windows or macOS" % rel)
                break
        key = rel.lower()
        if key in seen and seen[key] != rel:
            rep.add("block", "file name", "%s and %s differ only by capitalization" % (seen[key], rel))
        seen[key] = rel
        if os.path.islink(full):
            rep.add("block", "symbolic link", "%s is a link; commit a regular file" % rel)
            continue
        size = os.path.getsize(full)
        ext = os.path.splitext(rel)[1].lower()
        if size >= MAX_ANY_FILE:
            rep.add("block", "file size", "%s is %d bytes; every file must be under 5 MiB" % (rel, size))
        if ext in IMAGE_EXT or ext in FONT_EXT:
            continue
        if not is_text(full):
            rep.add("hold", "binary file", "%s is not text, an image or a font" % rel)
        elif size >= MAX_PLAIN_FILE:
            rep.add("hold", "file size", "%s is %d bytes; text files should stay under 256 KiB" % (rel, size))
    if len(files) > MAX_FILES:
        rep.add("hold", "file count", "%d files; keep it to %d or fewer" % (len(files), MAX_FILES))
    for rel in files:
        if rel.split("/")[-1] == ".gitattributes":
            with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
                for n, line in enumerate(fh, 1):
                    code = line.split("#", 1)[0]
                    for attr in FORBIDDEN_ATTRS:
                        if attr in code:
                            rep.add("block", ".gitattributes",
                                    "%s line %d uses %s, which stops validation" % (rel, n, attr.rstrip("=")))


def check_manifest(root, rep):
    path = os.path.join(root, ".claude-plugin", "plugin.json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            manifest = json.load(fh)
    except (OSError, ValueError) as exc:
        rep.add("block", "manifest", "plugin.json can't be read: %s" % exc)
        return None
    name = manifest.get("name", "")
    if not isinstance(name, str) or not name:
        rep.add("block", "manifest", "plugin.json has no name")
    else:
        if any(ord(c) > 127 for c in name):
            rep.add("block", "name", "name has non-ASCII characters")
        elif not NAME_RE.match(name):
            rep.add("warning", "name", "use lowercase letters, digits and hyphens, up to 64 characters")
        low = name.lower()
        if low in RESERVED_NAMES or low.startswith(RESERVED_PREFIXES):
            rep.add("block", "name", "%s is reserved" % name)
    for field in ("description", "version", "author"):
        if not manifest.get(field):
            rep.add("warning", "manifest", "set %s in plugin.json" % field)
    for field in ("displayName",):
        value = manifest.get(field, "")
        if isinstance(value, str) and any(ord(c) > 127 for c in value):
            rep.add("warning", "manifest", "%s has non-ASCII characters; check for look-alike letters" % field)
    author = manifest.get("author") or {}
    if isinstance(author, dict) and any(ord(c) > 127 for c in str(author.get("name", ""))):
        rep.add("warning", "manifest", "author.name has non-ASCII characters; check for look-alike letters")
    icon = manifest.get("icon")
    if icon:
        if not str(icon).startswith("./"):
            rep.add("block", "manifest", "icon path must start with ./")
        elif not os.path.isfile(os.path.join(root, icon[2:])):
            rep.add("block", "manifest", "icon %s does not exist" % icon)
    for field in ("homepage", "documentationUrl", "supportUrl", "privacyPolicyUrl", "termsOfServiceUrl"):
        value = manifest.get(field)
        if value and not str(value).startswith("https://"):
            rep.add("warning", "manifest", "%s should be an https:// address" % field)
    for key in COMPONENT_KEYS:
        value = manifest.get(key)
        values = value if isinstance(value, list) else [value]
        for v in values:
            if isinstance(v, str) and not (v.startswith("./") or v == "." or v.startswith("https://")):
                rep.add("block", "manifest", "%s path %s must start with ./" % (key, v))
            if isinstance(v, str) and ".." in v:
                rep.add("block", "manifest", "%s path %s leaves the plugin folder" % (key, v))
    if not (manifest.get("license") or os.path.isfile(os.path.join(root, "LICENSE"))):
        rep.add("block", "licence", "add a LICENSE file or set license in plugin.json")
    return manifest


def check_runtime(root, manifest, rep):
    """Things that need a Verified organization or a reviewer."""
    manifest = manifest or {}
    hooks_file = os.path.join(root, "hooks", "hooks.json")
    hook_sets = []
    if os.path.isfile(hooks_file):
        try:
            with open(hooks_file, encoding="utf-8") as fh:
                hook_sets.append(json.load(fh).get("hooks", {}))
        except (OSError, ValueError, AttributeError) as exc:
            rep.add("block", "hooks", "hooks/hooks.json can't be read: %s" % exc)
    inline = manifest.get("hooks")
    if isinstance(inline, dict):
        hook_sets.append(inline)
    for hooks in hook_sets:
        for event, matchers in (hooks or {}).items():
            for m in matchers or []:
                for h in (m or {}).get("hooks", []):
                    if (h or {}).get("type", "command") == "command":
                        rep.add("block", "command hook",
                                "%s has a command hook; the directory accepts these only from Verified organizations" % event)
    if os.path.isfile(os.path.join(root, ".mcp.json")) or manifest.get("mcpServers"):
        servers = {}
        if manifest.get("mcpServers") and isinstance(manifest["mcpServers"], dict):
            servers.update(manifest["mcpServers"])
        mcp_file = os.path.join(root, ".mcp.json")
        if os.path.isfile(mcp_file):
            try:
                with open(mcp_file, encoding="utf-8") as fh:
                    servers.update(json.load(fh).get("mcpServers", {}))
            except (OSError, ValueError, AttributeError) as exc:
                rep.add("block", "mcp", ".mcp.json can't be parsed: %s" % exc)
        for sname, cfg in servers.items():
            if isinstance(cfg, dict) and "command" in cfg:
                rep.add("block", "local MCP server",
                        "%s runs locally; the directory accepts these only from Verified organizations" % sname)
            elif isinstance(cfg, dict) and cfg.get("url") and not str(cfg["url"]).startswith(("https://", "wss://", "${user_config.")):
                rep.add("block", "mcp", "%s url must be https:// or wss://" % sname)
    for name in (".npmrc", "bunfig.toml", "uv.toml"):
        if os.path.isfile(os.path.join(root, name)):
            rep.add("hold", "package source", "%s sets a package source" % name)
    if os.path.isfile(os.path.join(root, "package.json")):
        for lock in ("package-lock.json", "npm-shrinkwrap.json", "bun.lock", "bun.lockb"):
            if os.path.isfile(os.path.join(root, lock)):
                rep.add("hold", "lockfile install", "package.json with %s installs packages for every user" % lock)


def check_text(root, files, rep):
    images = {rel for rel in files if os.path.splitext(rel)[1].lower() in IMAGE_EXT | FONT_EXT}
    for rel in files:
        full = os.path.join(root, rel)
        if os.path.islink(full) or not is_text(full):
            continue
        with open(full, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        for m in LAUNCHER_RE.finditer(text):
            pkg = m.group("pkg")
            pinned = re.search(r"@\d[\w.\-]*$", pkg) or "==" in pkg
            if not pinned:
                rep.add("block", "unpinned launcher", "%s: %s %s is not pinned to an exact version" % (rel, m.group(1), pkg))
        code_bits = re.findall(r"```.*?```", text, flags=re.S) + re.findall(r"`[^`\n]*`", text)
        joined = "\n".join(code_bits)
        for img in images:
            if img in joined or (img.startswith("assets/") and img.split("/")[-1] in joined and rel.endswith(".md")):
                if rel == ".claude-plugin/plugin.json":
                    continue
                rep.add("hold", "image path in code", "%s writes the bundled file %s in backticks or a code block" % (rel, img))


def check_docs(root, files, rep):
    readme = None
    for cand in ("README.md", "README", "readme.md"):
        if os.path.isfile(os.path.join(root, cand)):
            readme = cand
            break
    if readme is None:
        rep.add("block", "README", "README missing")
    else:
        with open(os.path.join(root, readme), encoding="utf-8") as fh:
            words = len(re.findall(r"[A-Za-z0-9][\w'\-]*", strip_code(fh.read())))
        if words < MIN_README_WORDS:
            rep.add("block", "README", "README has %d words outside code; it needs %d" % (words, MIN_README_WORDS))
        with open(os.path.join(root, readme), encoding="utf-8") as fh:
            readme_text = fh.read()
        for rel in files:
            if rel.startswith("scripts/") and rel.endswith((".py", ".sh", ".js")):
                if rel.split("/")[-1] not in readme_text:
                    rep.add("warning", "README", "README does not name %s; say what each script runs, reads and writes" % rel)
    for rel in files:
        if not (rel.endswith("SKILL.md") or (rel.startswith(("commands/", "agents/")) and rel.endswith(".md"))):
            continue
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            text = fh.read()
        try:
            fm = front_matter(text)
        except ValueError as exc:
            rep.add("block", "front matter", "%s: %s" % (rel, exc))
            continue
        if fm is None:
            rep.add("warning", "front matter", "%s has no front matter" % rel)
            continue
        desc = fm.get("description", "")
        if not desc:
            rep.add("warning", "front matter", "%s has no description" % rel)
        elif desc.startswith(("-", "[")):
            rep.add("block", "front matter", "%s description must be text, not a list" % rel)
        if rel.endswith("SKILL.md"):
            folder = rel.split("/")[-2]
            name = fm.get("name", "").strip("\"'")
            if name and name != folder:
                rep.add("warning", "front matter", "%s name %s does not match its folder %s" % (rel, name, folder))


def run(root):
    rep = Report()
    if not os.path.isdir(root):
        raise OSError("not a folder: %s" % root)
    files = list_files(root)
    check_layout(root, files, rep)
    manifest = check_manifest(root, rep)
    check_runtime(root, manifest, rep)
    check_text(root, files, rep)
    check_docs(root, files, rep)
    return rep, len(files)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    as_json = "--json" in argv
    root = args[0] if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    root = os.path.abspath(root)
    try:
        rep, count = run(root)
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    if as_json:
        print(json.dumps({"files": count, "findings": rep.findings}, indent=2))
    else:
        print("Checked %d files in %s" % (count, root))
        if not rep.findings:
            print("No findings.")
        for f in rep.findings:
            print("%-7s %-20s %s" % (f["level"], f["rule"], f["detail"]))
    return rep.exit_code()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
