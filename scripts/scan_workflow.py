#!/usr/bin/env python3
"""List every model a ComfyUI workflow loads and check each one's licence.

Standard library only. Reads the workflow JSON files you name and the licence
table that ships with game-craft-2d. Writes nothing unless you pass --out, and
sends nothing anywhere.

    python3 scripts/scan_workflow.py WORKFLOW.json [MORE.json ...]
        [--use commercial|personal] [--json] [--out REPORT.md [--replace]]

Both ComfyUI formats are read: the editor's saved workflow (with "nodes")
and the API format (node ids mapped to "class_type" and "inputs").

Exit codes: 0 every model green, 1 something amber or unknown, 2 something
red, 3 a file could not be read or --out was refused. --out never replaces
a workflow file it recognises, not even with --replace.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import licences  # noqa: E402
import safe_write  # noqa: E402

MODEL_EXT = re.compile(r"\.(safetensors|ckpt|pt|pth|bin|gguf|onnx|sft)$", re.I)

# Input names that hold a model file, and what that file is.
INPUT_ROLES = {
    "ckpt_name": "checkpoint",
    "unet_name": "diffusion model",
    "model_name": "model",
    "lora_name": "LoRA",
    "vae_name": "VAE",
    "clip_name": "text encoder",
    "clip_name1": "text encoder",
    "clip_name2": "text encoder",
    "clip_name3": "text encoder",
    "control_net_name": "ControlNet",
    "upscale_model": "upscaler",
    "style_model_name": "style model",
    "clip_vision": "vision encoder",
    "audio_model": "audio model",
}

# Node types and the role of the model files in their widgets.
NODE_ROLES = [
    ("lora", "LoRA"),
    ("upscale", "upscaler"),
    ("vae", "VAE"),
    ("clip", "text encoder"),
    ("controlnet", "ControlNet"),
    ("unet", "diffusion model"),
    ("checkpoint", "checkpoint"),
    ("rembg", "background remover"),
    ("birefnet", "background remover"),
    ("rmbg", "background remover"),
]
# Background removers often name the model without a file extension.
NAMED_MODEL_NODES = ("rembg", "birefnet", "rmbg", "backgroundremov")


def role_for_node(node_type):
    low = node_type.lower()
    for key, role in NODE_ROLES:
        if key in low:
            return role
    return "model"


def is_model_value(value, node_type):
    if not isinstance(value, str) or not value.strip():
        return False
    if MODEL_EXT.search(value.strip()):
        return True
    low = node_type.lower()
    return any(k in low for k in NAMED_MODEL_NODES) and licences.match(DOC, value)[0] is not None


def from_api(data):
    found = []
    for node_id, node in data.items():
        if not isinstance(node, dict) or "class_type" not in node:
            continue
        ntype = str(node.get("class_type"))
        for key, value in (node.get("inputs") or {}).items():
            if isinstance(value, list):
                continue  # a link to another node
            if key in INPUT_ROLES and isinstance(value, str) and value:
                role = role_for_node(ntype)
                found.append((str(node_id), ntype, INPUT_ROLES[key] if role == "model" else role, value))
            elif is_model_value(value, ntype):
                found.append((str(node_id), ntype, role_for_node(ntype), value))
    return found


def from_editor(data):
    found = []
    nodes = list(data.get("nodes") or [])
    for sub in (data.get("definitions") or {}).get("subgraphs") or []:
        nodes.extend(sub.get("nodes") or [])
    for node in nodes:
        if not isinstance(node, dict):
            continue
        ntype = str(node.get("type", ""))
        widgets = node.get("widgets_values")
        values = list(widgets.values()) if isinstance(widgets, dict) else list(widgets or [])
        for value in values:
            if is_model_value(value, ntype):
                found.append((str(node.get("id", "?")), ntype, role_for_node(ntype), value))
    return found


def extract(data):
    if isinstance(data, dict) and isinstance(data.get("nodes"), list):
        return from_editor(data)
    if isinstance(data, dict) and isinstance(data.get("prompt"), dict):
        return from_api(data["prompt"])
    if isinstance(data, dict):
        return from_api(data)
    raise ValueError("not a ComfyUI workflow")


def is_workflow(path):
    """True if path is an existing ComfyUI workflow file, in either format."""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    api = data["prompt"] if isinstance(data.get("prompt"), dict) else data
    return isinstance(data.get("nodes"), list) or any(isinstance(n, dict) and "class_type" in n for n in api.values())


def scan(paths, use="commercial"):
    rows = []
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        seen = set()
        for node_id, ntype, role, value in extract(data):
            key = (role, value)
            if key in seen:
                continue
            seen.add(key)
            entry, _ = licences.match(DOC, value)
            status = licences.verdict(entry, use)
            note = entry["terms"] if entry else "Not in the licence table. Read its model card before you use it."
            if role == "LoRA":
                if status == "green":
                    status = "amber"
                note = ("A LoRA has its own licence and inherits the limits of its base model. " + note).strip()
            rows.append({
                "workflow": path, "node": node_id, "node_type": ntype, "role": role, "file": value,
                "status": status, "model": entry["name"] if entry else None,
                "weights_licence": entry["weights_licence"] if entry else None,
                "source": entry["source"] if entry else None,
                "checked": entry["checked"] if entry else None, "note": note,
            })
    return rows


def worst(rows):
    code = 0
    for r in rows:
        code = max(code, licences.EXIT[r["status"]])
    return code


def to_markdown(rows, use):
    order = {"red": 0, "amber": 1, "green": 2}
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in ("red", "amber", "green")}
    lines = ["# Workflow licence scan", "",
             "Use checked: %s. %d red, %d amber, %d green. This lists what each licence says; it is not legal advice." % (
                 use, counts["red"], counts["amber"], counts["green"]), ""]
    if not rows:
        lines += ["No model files were found in the workflow.", ""]
        return "\n".join(lines)
    lines += ["| Status | Role | File | Model | Weights licence | Note | Workflow |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in sorted(rows, key=lambda r: (order[r["status"]], r["role"], r["file"])):
        cells = [r["status"], r["role"], r["file"], r["model"] or "unknown", r["weights_licence"] or "unknown",
                 r["note"], os.path.basename(r["workflow"])]
        lines.append("| " + " | ".join(str(c).replace("|", "/") for c in cells) + " |")
    lines.append("")
    return "\n".join(lines)


def main(argv):
    use, out, as_json, replace_ok, paths = "commercial", None, False, False, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--use" and i + 1 < len(argv):
            use = argv[i + 1]
            i += 2
            continue
        if a == "--out" and i + 1 < len(argv):
            out = argv[i + 1]
            i += 2
            continue
        if a == "--json":
            as_json = True
        elif a == "--replace":
            replace_ok = True
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            paths.append(a)
        i += 1
    if use not in ("commercial", "personal"):
        print("error: --use must be commercial or personal", file=sys.stderr)
        return 3
    if not paths:
        print("error: name at least one workflow file", file=sys.stderr)
        return 3
    try:
        rows = scan(paths, use)
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    text = json.dumps(rows, indent=2, ensure_ascii=False) + "\n" if as_json else to_markdown(rows, use)
    if out:
        out = os.path.normpath(out)
        try:
            if is_workflow(out):
                raise safe_write.RefusedWrite("%s is a ComfyUI workflow; choose another output file" % out)
            safe_write.write_text(out, text, inputs=paths, replace_ok=replace_ok)
        except safe_write.RefusedWrite as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 3
        print("Wrote %s" % out)
    else:
        sys.stdout.write(text)
    return worst(rows)


DOC = licences.load()

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
