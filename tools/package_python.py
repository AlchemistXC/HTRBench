"""Bundle the Windows 3.13 offline wheels, program and synthetic examples only."""

import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))


def main():
    from htrbench.example import generate

    destination = ROOT / "output" / "offline"
    wheels = sorted((destination / "wheels").glob("*.whl"))
    requirements = (ROOT / "python/requirements-win313.txt").read_text().splitlines()

    def norm(name):
        return name.casefold().replace("-", "_")

    required = {
        norm(k): v for k, v in (line.split("==") for line in requirements if line)
    }
    present = {norm(f.name.split("-")[0]): f.name.split("-")[1] for f in wheels}
    if required != present or len(wheels) != len(required):
        raise SystemExit("Expected exactly the pinned win313 wheel set")
    paths = [
        ROOT / name
        for name in (
            "Start_HTRBench.cmd",
            "python/pyproject.toml",
            "python/requirements-win313.txt",
            "docs/Python_guide_ja.md",
            "docs/Python_guide_zh.md",
            "docs/TP_16_candidate.csv",
            "docs/Python_validation.md",
            "docs/screenshots/python_tp.png",
            "tools/export_python.m",
            "htr_photo_generated.png",
        )
    ]
    for pattern in (
        "htrbench/*.py",
        "htrbench/*.csv",
        "tests/test_*.py",
        "tests/reference/*.csv",
    ):
        paths.extend(sorted((ROOT / "python").glob(pattern)))
    output = destination / "HTRBench_Python_Win64.zip"
    with TemporaryDirectory() as d:
        folder = Path(d)
        generate(folder)
        with ZipFile(output, "w", ZIP_DEFLATED) as z:
            for f in paths:
                z.write(f, f.relative_to(ROOT))
            for f in wheels:
                z.write(f, f.relative_to(ROOT), compress_type=ZIP_STORED)
            for f in sorted(folder.rglob("*")):
                if f.is_file():
                    z.write(f, Path("TP_demo") / f.relative_to(folder))
    with ZipFile(output) as z:
        if z.testzip() is not None:
            raise RuntimeError("Failed CRC")
    with output.open("rb") as f:
        digest = sha256()
        for chunk in iter(lambda: f.read(2**20), b""):
            digest.update(chunk)
    output.with_suffix(".sha256").write_text(f"{digest.hexdigest()}  {output.name}\n")
    print(output, digest.hexdigest())


if __name__ == "__main__":
    main()
