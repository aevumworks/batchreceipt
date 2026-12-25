"""Offline, synthetic ImageMagick basename-collision and delivery replay."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                          check=False)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    magick = shutil.which("magick")
    if magick is None:
        print("ImageMagick 7 (magick) is required.", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="batchreceipt-images-") as tmp:
        work = Path(tmp)
        for name in ("red", "blue", "ordinary", "unique"):
            (work / name).mkdir()
        for color in ("red", "blue"):
            result = run([magick, "-size", "32x32", f"xc:{color}",
                          f"{color}/cover.jpg"], work)
            require(result.returncode == 0, result.stderr)
            shutil.copyfile(work / color / "cover.jpg",
                            work / "unique" / f"{color}.jpg")
        ordinary = run([magick, "mogrify", "-path", "ordinary", "-format",
                        "png", "red/cover.jpg", "blue/cover.jpg"], work)
        files = sorted(p.name for p in (work / "ordinary").iterdir())
        require(ordinary.returncode == 0 and files == ["cover.png"],
                f"Unexpected ordinary conversion: {ordinary.returncode}, {files}")
        ordinary_pixel = run([magick, "ordinary/cover.png", "-format",
                              "%[pixel:p{16,16}]", "info:"], work)
        require(ordinary_pixel.returncode == 0, ordinary_pixel.stderr)

        # Compile paths using the same public command as the portable release.
        compiler = [sys.executable, str(ROOT / "batchreceipt.py"),
                    "--compile-contract"]
        colliding = work / "collision.csv"
        colliding.write_text("input_id,path,kind\nred,cover.png,nonempty\n"
                             "blue,cover.png,nonempty\n", encoding="utf-8")
        blocked = run(compiler + ["collision.csv", "--out", "collision.json"], work)
        require(blocked.returncode == 2 and not (work / "collision.json").exists()
                and "output collision" in blocked.stderr,
                "Collision did not fail before contract creation")

        corrected = work / "corrected.csv"
        corrected.write_text("input_id,path,kind\nred,red.png,nonempty\n"
                             "blue,blue.png,nonempty\n", encoding="utf-8")
        compiled = run(compiler + ["corrected.csv", "--out", "corrected.json"], work)
        require(compiled.returncode == 0, compiled.stderr)
        result = run([sys.executable, str(ROOT / "batchreceipt.py"), "--contract",
                      "corrected.json", "--stage", "accepted", "--",
                      magick, "mogrify", "-path", "{out}", "-format", "png",
                      "unique/red.jpg", "unique/blue.jpg"], work)
        receipt = json.loads(result.stdout)
        require(result.returncode == receipt["producer_exit"] == 0
                and receipt["ok"] and not receipt["retry_candidates"],
                "Distinct outputs not accepted")
        pixels = {}
        for color in ("red", "blue"):
            source = run([magick, f"unique/{color}.jpg", "-format",
                          "%[pixel:p{16,16}]", "info:"], work)
            delivered = run([magick, f"accepted/{color}.png", "-format",
                             "%[pixel:p{16,16}]", "info:"], work)
            require(source.returncode == delivered.returncode == 0
                    and source.stdout == delivered.stdout,
                    f"Independent center-pixel mismatch for {color}")
            pixels[color] = delivered.stdout
        require(pixels["red"] != pixels["blue"], "Fixture colors not distinct")
        (work / "unique" / "broken.jpg").write_bytes(b"not a JPEG")
        (work / "mixed.csv").write_text(
            "input_id,path,kind\nred,red.png,nonempty\nbroken,broken.png,nonempty\n",
            encoding="utf-8")
        mixed_compiled = run(compiler + ["mixed.csv", "--out", "mixed.json"], work)
        require(mixed_compiled.returncode == 0, mixed_compiled.stderr)
        mixed = run([sys.executable, str(ROOT / "batchreceipt.py"), "--contract",
                     "mixed.json", "--stage", "mixed", "--", magick, "mogrify",
                     "-path", "{out}", "-format", "png",
                     "unique/red.jpg", "unique/broken.jpg"], work)
        mixed_receipt = json.loads(mixed.stdout)
        require(mixed.returncode == 1 and mixed_receipt["producer_exit"] != 0
                and not mixed_receipt["ok"]
                and mixed_receipt["retry_candidates"] == ["broken"]
                and (work / "mixed" / "red.png").is_file(),
                "Mixed batch did not identify exactly the failed input")
        version = run([magick, "-version"], work).stdout.splitlines()[0]
        print(json.dumps({
            "imagemagick": version,
            "ordinary_exit": ordinary.returncode,
            "ordinary_outputs": files,
            "ordinary_center_pixel": ordinary_pixel.stdout,
            "collision_exit": blocked.returncode,
            "collision_contract_created": False,
            "corrected_exit": result.returncode,
            "corrected_pixels": pixels,
            "retry_candidates": receipt["retry_candidates"],
            "mixed_exit": mixed.returncode,
            "mixed_producer_exit": mixed_receipt["producer_exit"],
            "mixed_retry_candidates": mixed_receipt["retry_candidates"],
        }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
