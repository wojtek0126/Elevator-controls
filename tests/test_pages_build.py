import hashlib
import shutil
from pathlib import Path

from scripts.build_pages import build


def test_pages_assets_are_versioned_and_change_with_content(tmp_path):
    source = tmp_path / "web"
    shutil.copytree(Path(__file__).resolve().parents[1] / "web", source)
    first = tmp_path / "first"
    build(source, first)

    html = (first / "index.html").read_text(encoding="utf-8")
    for asset in ("favicon.svg", "style.css", "controller.js", "app.js"):
        content = (source / asset).read_bytes()
        digest = hashlib.sha256(content).hexdigest()[:16]
        assert f'"{asset}?v={digest}"' in html
        assert (first / asset).read_bytes() == content

    app = source / "app.js"
    app.write_bytes(app.read_bytes() + b"\n")
    second = tmp_path / "second"
    build(source, second)
    updated = (second / "index.html").read_text(encoding="utf-8")
    assert f'"app.js?v={hashlib.sha256(app.read_bytes()).hexdigest()[:16]}"' in updated
    assert updated != html
