"""Recognize explicit table references without executing any PHP."""

import re
from dataclasses import dataclass
from pathlib import Path

import tree_sitter_php
from tree_sitter import Language, Node, Parser

PHP = Language(tree_sitter_php.language_php())


@dataclass(frozen=True)
class Reference:
    target: str
    line: int


@dataclass(frozen=True)
class Migration:
    file: str
    table: str
    refs: tuple[Reference, ...]


def nodes(root: Node, kind: str):
    stack = [root]
    while stack:
        node = stack.pop()
        if node.type == kind:
            yield node
        stack.extend(reversed(node.named_children))


def field(node, key):
    part = node.child_by_field_name(key)
    return part.text.decode() if part else ""


def literal(call):
    args = list(nodes(call.child_by_field_name("arguments"), "argument"))
    if args:
        match = re.fullmatch(
            r"""(['"])([a-zA-Z_][a-zA-Z_0-9]*)\1""", args[0].text.decode().strip()
        )
        if match:
            return match[2]
    return None


def parse(path: Path) -> Migration:
    data = path.read_text(encoding="utf-8-sig").encode()
    tree = Parser(PHP).parse(data)
    if tree.root_node.has_error:
        raise ValueError("PHP 语法错误")
    methods = [
        m for m in nodes(tree.root_node, "method_declaration") if field(m, "name") == "up"
    ]
    if len(methods) != 1:
        raise ValueError("需要一个 up() 方法")
    calls = [
        n
        for n in nodes(methods[0], "scoped_call_expression")
        if field(n, "scope").split("\\")[-1] == "Schema"
    ]
    if len(calls) != 1 or field(calls[0], "name") != "create":
        raise ValueError("仅支持 up() 内一次 Schema::create")
    create = calls[0]
    table = literal(create)
    callbacks = list(nodes(create, "anonymous_function"))
    if not table or len(callbacks) != 1:
        raise ValueError("需要明确的表名和建表闭包")
    refs = []
    for call in nodes(callbacks[0], "member_call_expression"):
        name = field(call, "name")
        if name not in {"constrained", "on"}:
            continue
        prev = call.child_by_field_name("object")
        chain = []
        while prev and prev.type == "member_call_expression":
            chain.append(field(prev, "name"))
            prev = prev.child_by_field_name("object")
        if name == "on" and "references" not in chain:
            continue
        target = literal(call)
        line = call.child_by_field_name("name").start_point.row + 1
        if not target:
            raise ValueError(f"第 {line} 行外键目标不明确，请人工核对")
        refs.append(Reference(target, line))
    return Migration(path.name, table, tuple(refs))
