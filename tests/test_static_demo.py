"""Static recruiter demo output stays self-contained and host-friendly."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_vercel_config_serves_static_demo_only():
    config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    assert config["framework"] is None
    assert config["outputDirectory"] == "demo_dist"
    assert "functions" not in config


def test_demo_dist_contains_interactive_studio_files():
    demo = ROOT / "demo_dist"
    assert (demo / "index.html").is_file()
    assert (demo / "static" / "studio.css").is_file()
    assert (demo / "static" / "studio.js").is_file()
    assert (demo / "static" / "demo-adapter.js").is_file()
    html = (demo / "index.html").read_text(encoding="utf-8")
    assert "demo-adapter.js" in html
    assert "https://github.com/ctbtwyk9wt-jpg/cartoon-studio" in html
    adapter = (demo / "static" / "demo-adapter.js").read_text(encoding="utf-8")
    assert "Midnight Bakery" in adapter
    assert "/api/projects" in adapter
