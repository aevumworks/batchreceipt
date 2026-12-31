"""Native Pandoc EPUB writer experiment with fictional notes and ordinary links."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from examples.epub_anchor_nesting import inspect_epub


def replay(pandoc):
    version = subprocess.check_output([pandoc, "--version"], text=True).splitlines()[0]
    cases=[]
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "book.epub"
        for url in ("https://example.com", "#anchor"):
            for count in (1, 2, 3):
                for form in ("inline", "reference"):
                    for nested in (False, True):
                        text = "# Fictional chapter {#anchor}\n\n"
                        notes=[]
                        for i in range(count):
                            note = f"^[Note {i}.]" if form == "inline" else f"[^n{i}]"
                            text += (f"[Example {i}{note}]({url})" if nested
                                     else f"[Example {i}]({url}){note}") + "\n\n"
                            if form == "reference":
                                notes.append(f"[^n{i}]: Note {i}.\n")
                        text += "\n".join(notes)
                        subprocess.run([pandoc, "-f", "markdown", "-t", "epub3",
                                        "--metadata", "title=Fictional book", "-o", str(out)],
                                       input=text.encode(), check=True, capture_output=True)
                        result = inspect_epub(out)
                        cases.append({"url_kind": "external" if url.startswith("https") else "fragment",
                                      "notes": count, "form": form, "nested_source": nested, **result})
    return {"version": version, "cases": cases}


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pandoc",default="pandoc")
    print(json.dumps(replay(p.parse_args().pandoc),sort_keys=True,indent=2))
