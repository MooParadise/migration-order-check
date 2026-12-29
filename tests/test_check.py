from pathlib import Path

import pytest

from migration_order_check.check import check

EXAMPLES = Path(__file__).parents[1] / "examples"


def add(folder, index, table, parent=None):
    ref = f"$t->foreignId('key')->constrained('{parent}');" if parent else ""
    (folder / f"{index}.php").write_text(
        """<?php class A {
      function up() { Schema::create('"""
        + table
        + """', function ($t) {
      """
        + ref
        + """
      }); }
    }""",
        encoding="utf-8",
    )


def test_catalog_replay():
    before = check(EXAMPLES / "before")
    after = check(EXAMPLES / "after")
    assert [i.code for i in before.issues] == ["ORDER"]
    assert before.issues[0].line == 13
    assert before.status == 1 and after.status == 0
    assert (
        before.order
        == after.order
        == ["categories", "products", "product_attributes", "product_attribute_values"]
    )
    assert sum(len(m.refs) for m in before.tables) == 4


def test_cycle(tmp_path):
    add(tmp_path, 1, "a", "b")
    add(tmp_path, 2, "b", "a")
    r = check(tmp_path)
    assert any(i.code == "CYCLE" for i in r.issues)
    assert not r.order


def test_missing_then_known(tmp_path):
    add(tmp_path, 1, "orders", "users")
    r = check(tmp_path)
    assert r.issues[0].code == "MISSING" and not r.order
    assert check(tmp_path, ["users"]).status == 0


def test_duplicate(tmp_path):
    add(tmp_path, 1, "a")
    add(tmp_path, 2, "a")
    assert check(tmp_path).status == 2


def test_self_reference(tmp_path):
    add(tmp_path, 1, "nodes", "nodes")
    assert check(tmp_path).order == ["nodes"]


def test_empty_and_invalid(tmp_path):
    assert check(tmp_path).status == 2
    (tmp_path / "bad.php").write_text("<?php // nothing")
    assert check(tmp_path).issues[0].code == "REVIEW"
    with pytest.raises(ValueError):
        check(tmp_path / "missing")


def test_keep_order_for_unrelated_tables(tmp_path):
    add(tmp_path, 1, "a")
    add(tmp_path, 2, "b", "a")
    add(tmp_path, 3, "c")
    assert check(tmp_path).order == ["a", "b", "c"]
