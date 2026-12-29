"""Command-line interface with explicit exit codes."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .check import check
from .report import render


def main(argv=None):
    parser = argparse.ArgumentParser(description="只读检查 Laravel 建表迁移中的外键顺序")
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--existing", action="append", default=[], help="已存在的外部表，可重复"
    )
    parser.add_argument("--html", type=Path, help="输出独立 HTML 报告")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)
    try:
        result = check(args.directory, args.existing)
        if args.html:
            if args.html.suffix.lower() != ".html" or args.html.is_symlink():
                raise ValueError("报告需要使用非符号链接的 .html 路径")
            args.html.parent.mkdir(parents=True, exist_ok=True)
            args.html.write_text(render(result), encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({**asdict(result), "status": result.status}, ensure_ascii=False))
    else:
        print(f"Files: {result.files} | Issues: {len(result.issues)}")
        for issue in result.issues:
            loc = issue.file + (f":{issue.line}" if issue.line else "")
            print(f"[{issue.code}] {loc} {issue.message}")
        if result.order:
            print("Order: " + " -> ".join(result.order))
    return result.status
