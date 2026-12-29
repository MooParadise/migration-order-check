from migration_order_check.check import check
from migration_order_check.report import render


def test_report_locates_missing_parent(tmp_path):
    source = """<?php class Sample {
        function up() {
            Schema::create('items', function ($t) {
                $t->on('event');
                $t->foreignId('group_id')->constrained('groups');
            });
        }
    }"""
    (tmp_path / "items.php").write_text(source)
    result = check(tmp_path)
    assert [issue.code for issue in result.issues] == ["MISSING"]
    page = render(result)
    assert "items.php · 第 5 行" in page
    assert "暂不生成顺序" in page and "先核对缺失的表" in page


def test_report_does_not_recommend_partial_order(tmp_path):
    (tmp_path / "bad.php").write_text("<?php class Sample { function up() {} }")
    result = check(tmp_path)
    assert result.status == 2
    page = render(result)
    assert "需要人工核对" in page and "暂不生成顺序" in page


def test_dynamic_creation_target(tmp_path):
    (tmp_path / "dynamic.php").write_text(
        "<?php class Sample { function up(){ Schema::create($name, function ($t) {}); } }"
    )
    result = check(tmp_path)
    assert result.status == 2
    assert "明确的表名" in result.issues[0].message


def test_order_advice_distinguishes_deployed_databases():
    from pathlib import Path

    demo = Path(__file__).resolve().parents[1] / "examples" / "before"
    page = render(check(demo))
    assert "已部署的数据库应另写纠正迁移" in page
    assert "第 13 行" in page
