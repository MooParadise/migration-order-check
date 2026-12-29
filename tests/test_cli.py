import json
from pathlib import Path

from migration_order_check.cli import main

SAMPLE = Path(__file__).parents[1] / "examples"


def test_json(capsys):
    assert main([str(SAMPLE / "before"), "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["issues"][0]["code"] == "ORDER"
    assert data["order"][-1] == "product_attribute_values"


def test_html(tmp_path, capsys):
    path = tmp_path / "out" / "test.html"
    assert main([str(SAMPLE / "after"), "--html", str(path)]) == 0
    assert "检查通过" in path.read_text(encoding="utf-8")
    assert "Issues: 0" in capsys.readouterr().out


def test_protect_source(tmp_path):
    path = tmp_path / "test.php"
    assert main([str(SAMPLE / "before"), "--html", str(path)]) == 2
    assert not path.exists()


def test_report_escapes_source(tmp_path):
    (tmp_path / "a&b.php").write_text("<?php")
    path = tmp_path / "test.html"
    assert main([str(tmp_path), "--html", str(path)]) == 2
    assert "a&amp;b.php" in path.read_text(encoding="utf-8")
