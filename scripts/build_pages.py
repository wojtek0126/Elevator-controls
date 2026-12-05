"""Prepare the static site with content-versioned asset URLs."""

import hashlib
import shutil
import sys
from pathlib import Path


def build(source: Path, destination: Path) -> None:
    shutil.copytree(source, destination)
    index = destination / "index.html"
    html = index.read_text(encoding="utf-8")
    for asset in ("favicon.svg", "style.css", "controller.js", "app.js"):
        digest = hashlib.sha256((destination / asset).read_bytes()).hexdigest()[:16]
        original = f'"{asset}"'
        if html.count(original) != 1:
            raise ValueError(f"Expected exactly one reference to {asset}")
        html = html.replace(original, f'"{asset}?v={digest}"')
    index.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1] / "web", Path(sys.argv[1]))
