#!/usr/bin/env python3
import re
import sys

LABEL_DEF_RE = re.compile(r'^\s*:([A-Za-z_][A-Za-z0-9_]*)\s*(?:#.*)?$')
JUMP_RE = re.compile(r'^(\s*jump\s+):?([A-Za-z_][A-Za-z0-9_]*)(\b.*)$')
COMMENT_RE = re.compile(r'^\s*#')
BLANK_RE = re.compile(r'^\s*$')

def translate(text: str) -> str:
    raw_lines = text.splitlines()

    labels = {}
    instr_line = 0
    for raw in raw_lines:
        if BLANK_RE.match(raw) or COMMENT_RE.match(raw):
            continue
        m = LABEL_DEF_RE.match(raw)
        if m:
            name = m.group(1)
            if name in labels:
                raise ValueError(f"Duplicate label: :{name}")
            labels[name] = instr_line
            continue
        instr_line += 1

    out = []
    for raw in raw_lines:
        if BLANK_RE.match(raw) or COMMENT_RE.match(raw):
            continue
        if LABEL_DEF_RE.match(raw):
            continue

        m = JUMP_RE.match(raw)
        if m:
            prefix, target, rest = m.group(1), m.group(2), m.group(3)
            if target not in labels:
                if target.isdigit():
                    out.append(raw)
                    continue
                raise ValueError(f"Unknown label in jump: {target!r} (line: {raw!r})")
            out.append(f"{prefix}{labels[target]}{rest}")
        else:
            out.append(raw)

    return "\n".join(out) + "\n"

def main():
    if len(sys.argv) != 3:
        print("Usage: ./mlog_labels.py <input.mlog> <output.mlog>")
        sys.exit(1)
    in_path, out_path = sys.argv[1], sys.argv[2]
    with open(in_path, "r") as f:
        text = f.read()
    try:
        result = translate(text)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    with open(out_path, "w") as f:
        f.write(result)
    print(f"Translated {in_path} -> {out_path}")

if __name__ == "__main__":
    main()
