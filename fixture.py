"""Offline synthetic producer used only for the demo and tests."""
import json
import sys
from pathlib import Path

out = Path(sys.argv[1])
mode = sys.argv[2]
if mode == "none":
    sys.exit(0)
if mode == "empty":
    (out / "a.json").touch()
    sys.exit(0)
if mode == "directory":
    (out / "a.json").mkdir()
    sys.exit(0)
for ident in ("a", "b"):
    if ident == "b" and mode == "partial":
        continue
    path = out / (ident + ".json")
    if ident == "b" and mode == "invalid":
        path.write_text("{", encoding="utf-8")
    elif ident == "b" and mode == "duplicate-key":
        path.write_text('{"id":"a","id":"b"}', encoding="utf-8")
    else:
        value = {"id": ("b" if ident == "a" else "a") if mode == "swap" else ident}
        path.write_text(json.dumps(value), encoding="utf-8")
sys.exit(7 if mode == "failed" else 0)
