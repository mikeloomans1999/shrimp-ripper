"""Tests for modules required by the packaged desktop application."""

from pathlib import Path


def test_pyinstaller_includes_pillow_tk_bridge():
    spec_contents = Path("main.spec").read_text(encoding="utf-8")

    assert '"PIL.ImageTk"' in spec_contents
    assert '"PIL._tkinter_finder"' in spec_contents
