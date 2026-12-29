"""Render standalone HTML. Escape all filenames and source-derived text."""

from html import escape
from pathlib import Path
from string import Template

from .check import Result


def render(result: Result) -> str:
    issues = []
    for issue in result.issues:
        source = escape(issue.file)
        if issue.line:
            source += f" · 第 {issue.line} 行"
        issues.append(
            f"<article><b>{issue.code}</b><strong>{escape(issue.message)}</strong><code>{source}</code></article>"
        )

    rows = []
    for i, table in enumerate(result.tables, 1):
        target = result.order.index(table.table) + 1 if result.order else None
        hint = "—" if not target else f"{target:02}"
        alert = any(x.file == table.file for x in result.issues)
        refs = "".join(
            f"<span>{escape(r.target)} <small>L{r.line}</small></span>" for r in table.refs
        )
        cls = ' class="bad"' if alert else ""
        rows.append(
            f"<details{cls}><summary><i>{i:02}</i><b>{escape(table.table)}</b><em>{hint}</em></summary><code>{escape(table.file)}</code><div>{refs or '无显式外键'}</div></details>"
        )
    order = "".join(f"<li>{escape(key)}</li>" for key in result.order)
    advice = "顺序满足已识别的外键依赖。"
    if result.status == 2:
        advice = "输入存在无法可靠解析的内容，修正后请重新检查。"
    elif not order:
        advice = "先核对缺失的表或循环依赖，再决定建表顺序。"
    elif result.issues:
        advice = "仅对尚未执行的迁移调整时间戳，再重新检查。已部署的数据库应另写纠正迁移。"
    status = ["检查通过", "发现依赖问题", "需要人工核对"][result.status]
    template = Template(Path(__file__).with_name("report.html").read_text(encoding="utf-8"))
    return template.substitute(
        state="warn" if result.issues else "ok",
        status=status,
        files=result.files,
        refs=sum(len(m.refs) for m in result.tables),
        count=len(result.issues),
        issues="".join(issues),
        rows="".join(rows),
        order=order,
        advice=advice,
        heading="建议建表顺序" if order else "暂不生成顺序",
    )
