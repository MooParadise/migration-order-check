import pytest

from migration_order_check.parser import Reference, parse


def make(tmp_path, body):
    file = tmp_path / "test.php"
    file.write_text(
        """<?php class Sample {
    public function up() { Schema::create("items", function ($t) {
    """
        + body
        + """
    }); }
    public function down() { Schema::drop('items'); }
    }""",
        encoding="utf-8",
    )
    return file


def test_chain_and_line_numbers(tmp_path):
    file = make(
        tmp_path,
        """$t->foreignId('user_id')
        ->nullable()->constrained("users")->cascadeOnDelete();
        $t->foreign('item_id')->references('id')->on('items');""",
    )
    record = parse(file)
    assert record.table == "items"
    assert record.refs == (Reference("users", 4), Reference("items", 5))


def test_comments_and_strings(tmp_path):
    file = make(
        tmp_path,
        """// $t->constrained('ghost');
    $t->comment("->constrained('fake')");
    /* Schema::create('bad'); */""",
    )
    assert not parse(file).refs


@pytest.mark.parametrize(
    "expr",
    ["$t->constrained();", "$t->constrained($name);", "$t->constrained('a'.'b');", "$t->("],
)
def test_unresolved_input(tmp_path, expr):
    with pytest.raises(ValueError):
        parse(make(tmp_path, expr))
