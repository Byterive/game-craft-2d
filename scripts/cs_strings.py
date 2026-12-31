"""Find UI text set from C# code. Standard library only; reads text it is given.

It splits C# into code and string literals (regular, verbatim, interpolated
and raw), drops comments, and keeps the literals that code puts on screen:
assigned to a .text property, passed first to SetText, handed to IMGUI
GUI/GUILayout calls, or given to UI Toolkit constructors such as new
Label("..."). Literals inside log calls, exceptions and other method calls
(keys, paths, tags) are left out.

It is a pattern matcher, not a C# compiler, so it can miss text that is
built in other ways; the skill says so.
"""
import re

UI_TOOLKIT = ("Label", "Button", "Toggle", "Foldout", "TextField", "GroupBox")
IMGUI = ("Label", "Button", "Toggle", "TextField", "TextArea", "Box", "Window", "RepeatButton", "SelectionGrid", "Toolbar")
SKIP_CALLS = re.compile(r"\b(?:Debug\s*\.\s*\w+|print|Console\s*\.\s*Write\w*|throw\s+new\s+[\w.]+|Assert\s*\.\s*\w+|nameof)\s*\(")
FORMAT_CALLS = re.compile(r"\b(?:string|String)\s*\.\s*(?:Format|Concat|Join)\s*\($")
ASSIGN = re.compile(r"(?:\.|\{\s*|,\s*)text\s*(\+?=)(?!=)\s*")
SETTEXT = re.compile(r"\bSetText\s*\(")
IMGUI_RE = re.compile(r"\bGUI(?:Layout)?\s*\.\s*(?:%s)\s*\(" % "|".join(IMGUI))
TOOLKIT_RE = re.compile(r"\bnew\s+(?:%s)\s*\(" % "|".join(UI_TOOLKIT))
CLASS_RE = re.compile(r"\b(?:class|struct|record)\s+(\w+)")
MARK = re.compile(r"\u00a7(\d+)\u00a7")
ESC = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "'": "'", "a": "\a", "b": "\b", "f": "\f", "v": "\v"}


def _decode_regular(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            if n in ESC:
                out.append(ESC[n])
                i += 2
                continue
            if n in "uxU":
                width = {"u": 4, "U": 8}.get(n)
                j = i + 2
                if n == "x":
                    while j < len(s) and j < i + 6 and s[j] in "0123456789abcdefABCDEF":
                        j += 1
                else:
                    j = i + 2 + width
                try:
                    out.append(chr(int(s[i + 2:j], 16)))
                    i = j
                    continue
                except ValueError:
                    pass
        out.append(c)
        i += 1
    return "".join(out)


def tokenize(src):
    """Return (skeleton, literals). The skeleton is the code with comments
    blanked and each literal replaced by a numbered mark."""
    out, lits = [], []
    i, line, n = 0, 1, len(src)
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            out.append(c)
            i += 1
            continue
        if src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            line += src.count("\n", i, j)
            out.append("\n" * src.count("\n", i, j) or " ")
            i = j
            continue
        if c == "'":
            j = i + 1
            while j < n and src[j] != "'" and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            out.append("'c'")
            i = j + 1
            continue
        m = re.match(r'(\$+@?|@\$+|@)?("{3,}|")', src[i:i + 12])
        if m and (m.group(1) or c == '"'):
            prefix, quotes = m.group(1) or "", m.group(2)
            start_line = line
            j = i + len(m.group(0))
            interpolated, verbatim, raw = "$" in prefix, "@" in prefix, len(quotes) >= 3
            depth = 0
            buf = []
            while j < n:
                ch = src[j]
                if ch == "\n":
                    line += 1
                if raw:
                    if src.startswith(quotes, j) and depth == 0:
                        j += len(quotes)
                        break
                elif depth == 0 and ch == '"':
                    if verbatim and src.startswith('""', j):
                        buf.append('"')
                        j += 2
                        continue
                    j += 1
                    break
                if not verbatim and not raw and ch == "\\" and depth == 0:
                    buf.append(src[j:j + 2])
                    j += 2
                    continue
                if interpolated:
                    if ch == "{" and depth == 0 and src.startswith("{{", j):
                        buf.append("{")
                        j += 2
                        continue
                    if ch == "}" and depth == 0 and src.startswith("}}", j):
                        buf.append("}")
                        j += 2
                        continue
                    if ch == "{":
                        depth += 1
                    elif ch == "}" and depth:
                        depth -= 1
                    elif ch == '"' and depth:
                        k = j + 1
                        while k < n and src[k] != '"':
                            k += 2 if src[k] == "\\" else 1
                        buf.append(src[j:k + 1])
                        j = k + 1
                        continue
                buf.append(ch)
                j += 1
            raw_text = "".join(buf)
            if raw:
                text = raw_text.strip("\n")
            elif verbatim:
                text = raw_text
            else:
                text = _decode_regular(raw_text)
            lits.append({"text": text, "line": start_line, "interpolated": interpolated})
            out.append("\u00a7%d\u00a7" % (len(lits) - 1))
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out), lits


def _close(code, start, opener="(", closer=")"):
    """Index just past the bracket that closes the one before start."""
    depth = 1
    i = start
    while i < len(code) and depth:
        if code[i] in "([{":
            depth += 1
        elif code[i] in ")]}":
            depth -= 1
        i += 1
    return i


def _rhs_end(code, start):
    depth, i = 0, start
    while i < len(code):
        ch = code[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif ch in ";," and depth == 0:
            return i
        i += 1
    return i


def _top_level_marks(code, start, end):
    """Marks at bracket depth 0 between start and end, plus marks that are the
    first argument of string.Format and the like."""
    found, depth, i = [], 0, start
    stack = []
    while i < end:
        ch = code[i]
        if ch == "(":
            stack.append(i)
            depth += 1
        elif ch == ")" and depth:
            stack.pop()
            depth -= 1
        elif ch == "\u00a7":
            m = MARK.match(code, i)
            if m:
                if depth == 0:
                    found.append((int(m.group(1)), None))
                elif depth == 1 and FORMAT_CALLS.search(code[max(start, stack[-1] - 40):stack[-1] + 1]) and \
                        code[stack[-1] + 1:i].strip() == "":
                    found.append((int(m.group(1)), "string.Format"))
                i = m.end()
                continue
        i += 1
    return found


def _first_arg_mark(code, open_paren):
    m = re.compile(r"\s*\u00a7(\d+)\u00a7").match(code, open_paren)
    return int(m.group(1)) if m else None


def find_ui_text(src):
    """Yield dicts: text, line, class, context, notes."""
    code, lits = tokenize(src)
    skip = []
    for m in SKIP_CALLS.finditer(code):
        skip.append((m.end(), _close(code, m.end())))
    classes = [(m.start(), m.group(1)) for m in CLASS_RE.finditer(code)]

    def class_at(pos):
        name = ""
        for p, cname in classes:
            if p <= pos:
                name = cname
        return name

    def skipped(pos):
        return any(a <= pos < b for a, b in skip)

    hits = []
    for m in ASSIGN.finditer(code):
        end = _rhs_end(code, m.end())
        rhs = code[m.end():end]
        joined = "+" in re.sub(r"\u00a7\d+\u00a7", "", rhs) and bool(MARK.search(rhs))
        for idx, how in _top_level_marks(code, m.end(), end):
            notes = []
            if how:
                notes.append("built with %s; use a Smart String with arguments instead" % how)
            if joined and re.search(r"[\w)\]]\s*\+|\+\s*[\w(]", re.sub(r"\u00a7\d+\u00a7", "S", rhs)):
                notes.append("joined with + to other values; translators need the whole sentence, so use a Smart String")
            hits.append((idx, "text property", m.start(), notes))
    for m in SETTEXT.finditer(code):
        idx = _first_arg_mark(code, m.end())
        if idx is not None:
            hits.append((idx, "SetText", m.start(), []))
    for m in TOOLKIT_RE.finditer(code):
        idx = _first_arg_mark(code, m.end())
        if idx is not None:
            hits.append((idx, "UI Toolkit", m.start(), []))
    for m in IMGUI_RE.finditer(code):
        end = _close(code, m.end())
        for idx, _ in _top_level_marks(code, m.end(), end - 1):
            hits.append((idx, "IMGUI", m.start(), ["IMGUI is often debug UI; skip it if players never see it"]))
    seen = set()
    for idx, context, pos, notes in sorted(hits, key=lambda h: (lits[h[0]]["line"], h[0])):
        if idx in seen:
            continue
        seen.add(idx)
        mark_pos = code.find("\u00a7%d\u00a7" % idx)
        if skipped(mark_pos):
            continue
        lit = lits[idx]
        notes = list(notes)
        if lit["interpolated"]:
            notes.append("an interpolated string; turn the {} parts into Smart String arguments")
        yield {"text": lit["text"], "line": lit["line"], "class": class_at(pos), "context": context, "notes": notes}
