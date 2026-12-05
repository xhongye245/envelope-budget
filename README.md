# envelope-budget

[English](#english) | [中文](#中文)

---

<a id="english"></a>

## English

### What It Is

`envelope-budget` is a local-first monthly envelope-budget CLI. All data stays on your machine in a human-editable **YAML or JSON config** (`budget.yaml` / `budget.json`) and a local **SQLite or CSV ledger** (`budget.db` / `expenses.csv`).

Key features:

- **`init`**: Create a starter envelope config (`food`, `transport`, `utilities`, `other`) and local ledger.
- **`add`**: Record expenses with date, category, amount, and optional note — with instant remaining-balance feedback and over-budget alerts.
- **`list`**: Inspect recorded expenses filtered by month, category, or limit in `table`, `json`, or `csv` format.
- **`report`**: Calculate **spent vs. remaining**, **used %**, **daily average left in the month**, near-limit alerts, and explicit **over-budget warnings** (`table`, `markdown`, or `json`).
- **`delete`**: Remove an expense entry by ID.

### Install

Requires Python 3.11+.

```bash
# Install from local directory
pip install .

# Or install in editable mode with test dependencies
pip install -e ".[dev]"
```

### Quick Start

```bash
# 1. Initialize a starter config (budget.yaml) and SQLite ledger (budget.db)
envelope-budget init

# 2. Record expenses
envelope-budget add --amount 42.50 --category food --date 2026-12-05 --note "Groceries"
envelope-budget add --amount 28.00 --category transport --date 2026-12-06 --note "Transit pass"

# 3. List expenses for the month
envelope-budget list --month 2026-12

# 4. Run the monthly envelope report
envelope-budget report --month 2026-12 --as-of 2026-12-15

# Run against the bundled example files
envelope-budget --config examples/budget.yaml report --month 2026-12 --as-of 2026-12-15

# View all commands and options
envelope-budget --help
```

### Example Output

Running against [`examples/budget.yaml`](examples/budget.yaml) and [`examples/expenses.csv`](examples/expenses.csv):

```bash
envelope-budget --config examples/budget.yaml report --month 2026-12 --as-of 2026-12-15
```

produces [`examples/sample-report.txt`](examples/sample-report.txt):

```text
Envelope Budget Report — 2026-12 (as of 2026-12-15)
Currency: USD | Days in month: 31 | Days left (incl. as-of): 17

Category  | Budget (USD) | Spent (USD) | Remaining | Used % | Daily Avg Left | Status
----------+--------------+-------------+-----------+--------+----------------+------------
food      |       500.00 |      287.00 |    213.00 |  57.4% |          12.53 | OK
transport |       150.00 |       86.50 |     63.50 |  57.7% |           3.74 | OK
utilities |       120.00 |      110.00 |     10.00 |  91.7% |           0.59 | NEAR LIMIT
other     |       200.00 |      235.00 |    -35.00 | 117.5% |           0.00 | OVER BUDGET
----------+--------------+-------------+-----------+--------+----------------+------------
TOTAL     |       970.00 |      718.50 |    251.50 |  74.1% |          14.79 | OK

WARNINGS:
  ! Category 'other' is over budget by 35.00 USD (spent 235.00 / budget 200.00).
```

### Configuration

`envelope-budget` supports both YAML (`.yaml`/`.yml`) and JSON (`.json`) configs. By default it looks for `budget.yaml`, `budget.yml`, or `budget.json` in the current directory (or `ENVELOPE_BUDGET_CONFIG` env var).

Example [`examples/budget.yaml`](examples/budget.yaml):

```yaml
currency: USD
ledger: expenses.csv   # or budget.db for SQLite
warning_threshold_pct: 85
envelopes:
  food: 500.0
  transport: 150.0
  utilities: 120.0
  other: 200.0
```

| Field | Type | Description |
| :--- | :--- | :--- |
| `currency` | `string` | Currency label shown in reports (default `USD`) |
| `ledger` | `string` | Path to local ledger; `.csv` uses CSV backend, `.db`/`.sqlite` uses SQLite |
| `warning_threshold_pct` | `number` | Percentage threshold to mark a category `NEAR LIMIT` (default `85`) |
| `envelopes` | `object` | Mapping of category name to monthly budget limit |

### Development & Testing

All tests use temporary directories and fixture files:

```bash
pip install -e ".[dev]"
pytest -v
```

---

<a id="中文"></a>

## 中文

### 项目简介

`envelope-budget` 是一个本地优先（local-first）的月度信封预算命令行工具。所有预算配置与消费流水完全保存在本地：支持 **YAML 或 JSON** 配置文件，以及 **SQLite 或 CSV** 本地账本。

核心命令与功能：

- **`init`**：初始化通用示例配置（`food`、`transport`、`utilities`、`other`）与本地账本。
- **`add`**：记账（日期、分类、金额、备注），实时提示当月剩余额度并在超支时发出警告。
- **`list`**：按月份、分类或数量上限查询消费明细，支持 `table`、`json`、`csv` 输出格式。
- **`report`**：生成月度预算报表，包含 **已花 vs 剩余额度**、**使用百分比**、**当月剩余日均可用额度**、接近上限提醒及 **超支警告**（支持 `table`、`markdown`、`json`）。
- **`delete`**：按记录 ID 删除账目。

### 安装

需要 Python 3.11 及以上版本：

```bash
# 本地安装
pip install .

# 开发模式安装（含测试依赖 pytest）
pip install -e ".[dev]"
```

### 快速开始

```bash
# 1. 初始化默认配置 (budget.yaml) 与 SQLite 账本 (budget.db)
envelope-budget init

# 2. 记录消费
envelope-budget add --amount 42.50 --category food --date 2026-12-05 --note "Groceries"
envelope-budget add --amount 28.00 --category transport --date 2026-12-06 --note "Transit pass"

# 3. 查看当月消费流水
envelope-budget list --month 2026-12

# 4. 生成月度预算报表
envelope-budget report --month 2026-12 --as-of 2026-12-15

# 使用仓库自带示例运行报表
envelope-budget --config examples/budget.yaml report --month 2026-12 --as-of 2026-12-15

# 查看帮助信息
envelope-budget --help
```

### 示例输出

使用 [`examples/budget.yaml`](examples/budget.yaml) 与 [`examples/expenses.csv`](examples/expenses.csv) 生成的报表见 [`examples/sample-report.txt`](examples/sample-report.txt)，展示了各分类的预算、已花、剩余、使用率、本月剩余日均可用额以及超支警告信息。

### 配置说明

支持 YAML（`.yaml`/`.yml`）和 JSON（`.json`）两种格式。未传 `--config` 时，会自动查找当前目录下的 `budget.yaml`、`budget.yml`、`budget.json`（或环境变量 `ENVELOPE_BUDGET_CONFIG`）。

| 字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `currency` | `string` | 货币单位标识（默认 `USD`） |
| `ledger` | `string` | 本地账本路径；以 `.csv` 结尾自动使用 CSV 账本，否则使用 SQLite |
| `warning_threshold_pct` | `number` | 触发 `NEAR LIMIT` 提醒的使用率阈值（默认 `85`） |
| `envelopes` | `object` | 各消费分类的月度预算上限映射 |

### 开发与测试

全部单元测试均使用本地临时目录与 fixture 数据：

```bash
pip install -e ".[dev]"
pytest -v
```
