# Migration Order Check

在第一次运行 Laravel 迁移之前，检查建表顺序能否满足显式外键依赖。工具只读取 PHP 源码，不执行迁移、不连接数据库，也不修改迁移文件。

## 为什么要检查顺序

在给商城增加商品规格时，商品已有自己的表，但“规格值”还依赖“规格定义”。如果先创建规格值表，指向规格定义的外键就找不到目标。即使两个文件都在目录里，也可能出现这个问题。

[修复前](examples/before)和[修复后](examples/after)各有四张表。两组示例只改动了规格定义文件的时间戳，从 `110705` 提前到 `110700`，使其排在规格值文件 `110703` 之前。

![四个迁移文件的检查报告，第三行和第四行需要交换顺序](docs/before.png)

## 两分钟复现

安装 [uv](https://docs.astral.sh/uv/)，在项目根目录打开 PowerShell。项目使用 Python 3.12 或更高版本，无需安装 Laravel 或 MySQL。

```powershell
uv sync --locked
uv run migration-order examples/before --html out/before.html
$LASTEXITCODE
Start-Process .\out\before.html
```

第一次返回 1，表示发现了示例中故意保留的顺序问题。点击报告左侧的表名即可查看文件名和依赖行号。

```text
Files: 4 | Issues: 1
[ORDER] 2026_12_04_110703_create_product_attribute_values_table.php:13 product_attributes 应先于 product_attribute_values 创建
Order: categories -> products -> product_attributes -> product_attribute_values
```

再检查调整过时间戳的示例，退出码应为 0。

```powershell
uv run migration-order examples/after --html out/after.html
$LASTEXITCODE
```

```text
Files: 4 | Issues: 0
Order: categories -> products -> product_attributes -> product_attribute_values
```

## 检查自己的迁移

将目录换成待检查的一组建表文件。若只检查新增文件，使用可重复的 `--existing` 声明已经存在的父表。仅在确认表已存在时使用此参数。

```powershell
uv run migration-order .\database\migrations --json
uv run migration-order .\new-migrations --existing products --existing categories
```

| 退出码 | 含义 | 如何处理 |
| --- | --- | --- |
| 0 | 已识别的外键顺序正确 | 继续在测试数据库中验证迁移 |
| 1 | ORDER 顺序错误、MISSING 目标缺失或 CYCLE 循环引用 | 检查所列文件和依赖，缺表或循环时不提供完整排序 |
| 2 | 空目录、读取失败、重复建表或需要人工核对 | 先解决输入问题，再次运行 |

仅对尚未执行的迁移考虑调整时间戳。已部署的数据库应先核对真实结构与迁移记录，另写纠正迁移。

## 实现和边界

- `parser.py` 通过 [Tree-sitter](https://github.com/tree-sitter/py-tree-sitter) 和 [PHP 语法包](https://github.com/tree-sitter/tree-sitter-php) 读取语法树，保留源文件和行号。只扫描当前目录的 UTF-8 编码 `*.php` 文件。
- 每个文件应在 `up()` 中包含一次 `Schema::create` 和一个匿名函数。支持显式写出表名的 `constrained('products')` 与 `references('id')->on('products')`。遇到隐式 `constrained()` 或动态建表名称时要求人工核对。
- `check.py` 按文件名确定当前顺序，使用标准库 graphlib 检测循环。在依赖已满足的表中优先选择原文件靠前的表。自引用不会形成跨文件依赖。
- `cli.py` 与 `report.py` 共用检查结果，分别提供终端、JSON 和离线 HTML 输出。
- 只分析上述语法。原生 SQL、自定义宏、分支和运行时行为可能造成遗漏或误报。工具不验证列类型、索引或实际数据库状态。

## 开发与交付

```powershell
uv run pre-commit install
uv run pre-commit run --all-files
uv run pytest -q --cov=migration_order_check --cov-branch --cov-report=term-missing
uv build
```

[GitHub Actions](.github/workflows/ci.yml) 在 push 和 pull request 时执行锁定依赖安装、Ruff 检查、测试和构建。工作流还会隔离安装 wheel，运行修复后的示例，成功后上传 wheel 和源码包。

在 Windows 上可用独立环境验证安装包。

```powershell
uv venv --python 3.12 .venv-wheel
uv pip install --python .\.venv-wheel\Scripts\python.exe .\dist\migration_order_check-0.1.0-py3-none-any.whl
.\.venv-wheel\Scripts\migration-order.exe examples/after --html out/wheel.html
```

本项目采用 [MIT 许可证](LICENSE)。
