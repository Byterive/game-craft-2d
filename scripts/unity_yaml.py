"""Read text from Unity scene and prefab files saved as text. Standard library only.

Unity saves scenes and prefabs as YAML documents when Asset Serialization is
set to Force Text (the default). This reads only what the localisation kit
needs: game object names and parents, and the text fields of TextMeshPro,
legacy UI Text, Dropdown options and prefab overrides. It is not a full YAML
reader, and it never writes.
"""
import re

DOC_RE = re.compile(r"^--- !u!(\d+) &(-?\d+)( stripped)?")
REF_RE = re.compile(r"\{fileID: (-?\d+)(?:, guid: ([0-9a-f]{32}))?")
FIELD_RE = re.compile(r"^(?P<indent> *)(?P<dash>- +)?(?P<key>[A-Za-z_][\w.\[\]]*):(?: (?P<rest>.*))?$")
ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", '"': '"', "\\": "\\", "/": "/", " ": " ", "a": "\a",
           "b": "\b", "e": "\x1b", "f": "\f", "v": "\v", "N": "\x85", "_": "\xa0", "L": "\u2028", "P": "\u2029"}

# m_Script guids of the components whose text the kit reads. Unity's built-in
# script guids stay the same across projects; check them in a live test.
TEXT_SCRIPTS = {
    "f4688fdb7df04437aeb418b961361dc5": "TextMeshPro UI",
    "9541d86e2fd84c1d9990edf0852d74ab": "TextMeshPro",
    "5f7201a12d95ffc409449d95f23cf332": "UI Text",
    "0d0b652f32a2cc243917e4028fa0aeb1": "Dropdown",
    "7b743370ac3e4ec2a1668f5455a8ef8a": "TextMeshPro Dropdown",
}


class Doc:
    def __init__(self, class_id, file_id, stripped, line):
        self.class_id = class_id
        self.file_id = file_id
        self.stripped = stripped
        self.line = line            # 1-based line of the --- header
        self.type_name = ""
        self.lines = []             # (line number, text)


def is_text_yaml(data):
    return data.startswith(b"%YAML") or data.startswith(b"\xef\xbb\xbf%YAML")


def split(text):
    docs = []
    cur = None
    for n, line in enumerate(text.splitlines(), 1):
        m = DOC_RE.match(line)
        if m:
            cur = Doc(int(m.group(1)), m.group(2), bool(m.group(3)), n)
            docs.append(cur)
            continue
        if cur is None:
            continue
        if not cur.type_name and line and not line.startswith(" ") and line.endswith(":"):
            cur.type_name = line[:-1]
            continue
        cur.lines.append((n, line))
    return docs


def _unescape(s):
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c != "\\" or i + 1 >= len(s):
            out.append(c)
            i += 1
            continue
        nxt = s[i + 1]
        if nxt in ESCAPES:
            out.append(ESCAPES[nxt])
            i += 2
        elif nxt in "xuU":
            width = {"x": 2, "u": 4, "U": 8}[nxt]
            hexpart = s[i + 2:i + 2 + width]
            try:
                out.append(chr(int(hexpart, 16)))
                i += 2 + width
            except ValueError:
                out.append(c)
                i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _fold(parts):
    """Join quoted or plain scalar lines the way YAML folds them."""
    out = ""
    pending_breaks = 0
    for i, p in enumerate(parts):
        p = p if i == 0 else p.strip()
        if i > 0 and p == "":
            pending_breaks += 1
            continue
        if i > 0:
            if pending_breaks:
                out += "\n" * pending_breaks
            else:
                out += " "
            pending_breaks = 0
        out += p
    return out


def scalar(lines, i, rest, indent):
    """Parse the value that starts on lines[i] after "key: "; return (text, next index)."""
    rest = rest if rest is not None else ""
    if rest.startswith('"'):
        body, j = rest[1:], i
        parts = []
        while True:
            k, escaped = 0, False
            while k < len(body):
                if escaped:
                    escaped = False
                elif body[k] == "\\":
                    escaped = True
                elif body[k] == '"':
                    parts.append(body[:k])
                    joined = _fold_quoted(parts)
                    return _unescape(joined), j + 1
                k += 1
            parts.append(body)
            j += 1
            if j >= len(lines):
                return _unescape(_fold_quoted(parts)), j
            body = lines[j][1]
    if rest.startswith("'"):
        body, j = rest[1:], i
        parts = []
        while True:
            k = 0
            while k < len(body):
                if body[k] == "'":
                    if k + 1 < len(body) and body[k + 1] == "'":
                        k += 2
                        continue
                    parts.append(body[:k])
                    return _fold(parts).replace("''", "'"), j + 1
                k += 1
            parts.append(body)
            j += 1
            if j >= len(lines):
                return _fold(parts).replace("''", "'"), j
            body = lines[j][1]
    parts = [rest.rstrip()]
    j = i + 1
    while j < len(lines):
        line = lines[j][1]
        if line.strip() == "":
            parts.append("")
            j += 1
            continue
        lead = len(line) - len(line.lstrip(" "))
        if lead <= indent or line.lstrip().startswith("- "):
            break
        parts.append(line)
        j += 1
    while parts and parts[-1] == "":
        parts.pop()
    return _fold(parts), j


def _fold_quoted(parts):
    """Fold double-quoted lines; a line ending in an odd backslash joins without a space."""
    out = ""
    breaks = 0
    for i, p in enumerate(parts):
        text = p if i == 0 else p.strip()
        if i > 0 and text == "":
            breaks += 1
            continue
        if i > 0:
            if breaks:
                out += "\n" * breaks
            elif _odd_backslash(out):
                out = out[:-1]
            else:
                out = out.rstrip(" ") + " "
            breaks = 0
        out += text
    return out


def _odd_backslash(s):
    n = len(s) - len(s.rstrip("\\"))
    return n % 2 == 1


def fields(doc):
    """Yield (line number, indent, key, value text or None, has_dash, index) for each key in a document."""
    lines = doc.lines
    i = 0
    while i < len(lines):
        n, line = lines[i]
        m = FIELD_RE.match(line)
        if not m:
            i += 1
            continue
        indent = len(m.group("indent")) + (len(m.group("dash")) if m.group("dash") else 0)
        rest = m.group("rest")
        yield n, indent, m.group("key"), rest, bool(m.group("dash")), i
        i += 1


def value(doc, key):
    for n, indent, k, rest, dash, i in fields(doc):
        if k == key and indent == 2:
            text, _ = scalar(doc.lines, i, rest, indent)
            return text
    return None


def ref(text):
    m = REF_RE.search(text or "")
    return (m.group(1), m.group(2)) if m else (None, None)


class Scene:
    """The parts of a scene or prefab file the kit needs."""

    def __init__(self, text):
        self.docs = split(text)
        self.by_id = {d.file_id: d for d in self.docs}
        self.names = {}
        self.parent_of = {}      # game object id -> parent game object id
        transforms = {}
        for d in self.docs:
            if d.class_id == 1:
                self.names[d.file_id] = value(d, "m_Name") or ""
            if d.class_id in (4, 224):
                go, _ = ref(value(d, "m_GameObject"))
                father, _ = ref(value(d, "m_Father"))
                transforms[d.file_id] = (go, father)
        for tid, (go, father) in transforms.items():
            if father and father != "0" and father in transforms:
                self.parent_of[go] = transforms[father][0]

    def path(self, go_id, limit=32):
        parts = []
        seen = set()
        while go_id and go_id in self.names and go_id not in seen and len(parts) < limit:
            seen.add(go_id)
            parts.append(self.names[go_id] or "(unnamed)")
            go_id = self.parent_of.get(go_id)
        return "/".join(reversed(parts))

    def texts(self):
        """Yield dicts: line, file_id, object, component, field, text."""
        for d in self.docs:
            if d.class_id == 114:
                script = ref(value(d, "m_Script"))[1]
                component = TEXT_SCRIPTS.get(script)
                go = ref(value(d, "m_GameObject"))[0]
                obj = self.path(go) if go else ""
                in_options = False
                option = 0
                for n, indent, key, rest, dash, i in fields(d):
                    if indent == 2:
                        in_options = key == "m_Options"
                    if key in ("m_text", "m_Text") and (indent == 2 or in_options):
                        text, _ = scalar(d.lines, i, rest, indent)
                        nested = indent > 2
                        field = "m_Options[%d].%s" % (option, key) if nested else key
                        option += 1 if nested else 0
                        yield {"line": n, "file_id": d.file_id, "object": obj,
                               "component": ("%s option" % (component or "Dropdown")) if nested else (component or "unknown component"),
                               "field": field, "text": text, "known": component is not None or nested}
            elif d.class_id == 1001:
                target, path = None, None
                for n, indent, key, rest, dash, i in fields(d):
                    if key == "target":
                        target = ref(rest)[0]
                        path = None
                    elif key == "propertyPath":
                        path = (rest or "").strip()
                    elif key == "value" and path and (path in ("m_text", "m_Text") or path.endswith(".m_Text")):
                        text, _ = scalar(d.lines, i, rest, indent)
                        yield {"line": n, "file_id": "%s:%s" % (d.file_id, target), "object": "prefab override",
                               "component": "prefab override", "field": path, "text": text, "known": True}
