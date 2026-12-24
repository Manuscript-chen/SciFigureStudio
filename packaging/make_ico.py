"""Generate a crisp multi-resolution Windows .ico file from app/web/icon-512.png."""
from __future__ import annotations

import pathlib
import sys

from PIL import Image


def build_ico(src_png: pathlib.Path, out_ico: pathlib.Path) -> pathlib.Path:
    if not src_png.exists():
        raise FileNotFoundError(f"Source PNG icon missing: {src_png}")
    out_ico.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_png) as img:
        rgba = img.convert("RGBA")
        sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        rgba.save(out_ico, format="ICO", sizes=sizes)
    return out_ico


def main() -> int:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (repo_root / "app" / "web" / "icon-512.png")
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else (repo_root / "packaging" / "SciFigureStudio.ico")
    built = build_ico(src, out)
    print(f"Generated ICO: {built} ({built.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
