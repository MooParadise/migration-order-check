"""Check a fresh schema in filename order. Never apply migrations."""

from collections import Counter
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from .parser import Migration, parse


@dataclass(frozen=True)
class Issue:
    code: str
    file: str
    line: int
    message: str


@dataclass
class Result:
    files: int
    tables: list[Migration]
    issues: list[Issue]
    order: list[str]

    @property
    def status(self):
        if any(i.code in {"REVIEW", "DUPLICATE", "EMPTY"} for i in self.issues):
            return 2
        return int(bool(self.issues))


def check(folder: Path, existing=()) -> Result:
    if not folder.is_dir():
        raise ValueError("目录不存在或无法读取")
    files = sorted(folder.glob("*.php"))
    report = Result(len(files), [], [], [])
    if not files:
        report.issues.append(Issue("EMPTY", "", 0, "目录中没有 PHP 迁移文件"))
        return report
    for file in files:
        try:
            report.tables.append(parse(file))
        except (ValueError, OSError) as exc:
            report.issues.append(Issue("REVIEW", file.name, 0, str(exc)))
    counts = Counter(m.table for m in report.tables)
    for m in report.tables:
        if counts[m.table] > 1 or m.table in existing:
            report.issues.append(Issue("DUPLICATE", m.file, 0, f"{m.table} 重复建表"))
    if report.status == 2:
        return report

    positions = {m.table: i for i, m in enumerate(report.tables)}
    graph = TopologicalSorter()
    for m in report.tables:
        graph.add(m.table)
    for i, m in enumerate(report.tables):
        for ref in m.refs:
            target = ref.target
            if target == m.table or target in existing:
                continue
            if target not in positions:
                report.issues.append(
                    Issue(
                        "MISSING",
                        m.file,
                        ref.line,
                        f"{m.table} 引用的 {target} 未在此目录创建",
                    )
                )
                continue
            graph.add(m.table, target)
            if positions[target] > i:
                report.issues.append(
                    Issue("ORDER", m.file, ref.line, f"{target} 应先于 {m.table} 创建")
                )
    try:
        graph.prepare()
    except CycleError as err:
        report.issues.append(Issue("CYCLE", "", 0, "循环依赖：" + " → ".join(err.args[1])))
        return report
    if any(i.code == "MISSING" for i in report.issues):
        return report
    ready = []
    while graph.is_active():
        ready.extend(graph.get_ready())
        first = min(ready, key=positions.get)
        ready.remove(first)
        report.order.append(first)
        graph.done(first)
    return report
