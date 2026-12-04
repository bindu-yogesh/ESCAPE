"""Verify every DOM element ID queried in web/app.js exists in web/index.html."""

from __future__ import annotations

import pathlib
import re


def test_all_js_element_ids_exist_in_html() -> None:
    """Guard against runtime null dereferences from mismatched DOM IDs."""
    root = pathlib.Path(__file__).resolve().parent.parent / "web"
    html = (root / "index.html").read_text(encoding="utf-8")
    js = (root / "app.js").read_text(encoding="utf-8")
    html_ids = set(re.findall(r'id="([^"]+)"', html))
    js_ids = set(re.findall(r'getElementById\("([^"]+)"\)', js))
    missing = sorted(js_ids - html_ids)
    assert not missing, f"Missing DOM IDs referenced in app.js: {missing}"

    tabs = set(re.findall(r'data-tab="([^"]+)"', html))
    panels = set(re.findall(r'id="panel-([^"]+)"', html))
    jumps = set(re.findall(r'data-jump="([^"]+)"', html))
    assert tabs == panels, f"Tabs/panel mismatch: {tabs ^ panels}"
    assert jumps.issubset(panels), f"Invalid nav-jump targets: {jumps - panels}"
