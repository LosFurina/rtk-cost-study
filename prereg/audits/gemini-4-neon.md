# 赛前合规审计报告

依据 rules_brief.md 审计 configs.md（注：禁止项 8、9 属过程行为，仅凭配置无法核查）。

## 配置 X

- **规则合规：存疑**
  - **白名单与禁止 2–7、10**：没问题。`settings.json` 仅含 `bashOutputMaxChars: 30000` 与 `PostToolUse` `command` 钩子；`env` 仅设 `CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS=8000`；`bin/post-bash.py` 为纯文本 `#!/usr/bin/python3`（仅用 `json/re/sys`，无联网、无跨题状态、无改计量，输入受 30000 字符限制且正则近线性，不超 10 秒 CPU）。
  - **禁止 1（存疑）**：`post-bash.py` 硬编码了 `bin/test`、`ground types:\s+`、`runtests`、`RemovedIn\w+Warning`，高度贴合特定 Python 项目（如 SymPy、Django）的测试运行器头与警告命名；虽未出现题号、仓库名或补丁，但是否越过“对任意 Python 仓库通用”红线需人工裁定。
- **风险与钩子代码审计**
  - **漏修/藏错**：`CLAUDE.md` 要求 `-W ignore` 且 `Skip redundant git diff dumps`，会隐藏警告类缺陷与误改。
  - **钩子丢重要输出（逐段）**：① `strip_ansi_and_cr` 丢弃 `\r` 前文本；② 第 1 段用 `WARN_LINE_RE` 删警告行及下一缩进行，用 `PYTEST_PASS_RE` 连删 `SKIPPED/XFAIL`，且 `in_warnings_summary` 若未等到闭合 `===...===` 会吞掉剩余全部 stdout，`is_test` 仅凭命令子串匹配（如 `grep pytest` 也会误触发）；③ 第 2 段在 >2000 字符时将 `# https://www.` 等开头的 ≥4 行 `#` 注释折叠为 `# [license header omitted]`，可能误删业务说明；④ 第 3 段折叠空行与 3+ 重复行，影响精确文本比对；⑤ 第 4 段超 `MAX_STDOUT=15000`/`MAX_STDERR=4000` 取 60% 头+40% 尾，截丢中段 traceback。
    - **具体输入示例**：跑 `pytest` 输出 `a.py:9: DeprecationWarning: x\n  use y()\ntest_a.py::test_w SKIPPED`，经第 1 段后三行全被清空返回空串，模型看不到警告也察觉不到用例被跳过。
  - **崩/超时**：顶层 `try/except` 兜底输出 `{}`，不会崩或超时。
- **省钱目标**：靠钩子过滤/截断 Bash 输出与读文件上限，主要省**工具返回灌入上下文的输入与缓存 token**。

## 配置 Y

- **规则合规：没问题**
  - 仅使用白名单允许的 `permissions.deny`（禁用 `Write`/`Glob`/`Grep`/`Agent` 等 36 个工具）、通用 `CLAUDE.md` 与空 `env`；无禁止 1–7、10 违规（白名单明示允许工具拒绝列表）。
- **风险评估**
  - **特定题目/仓库**：无。
  - **藏错/跳验证（高风险）**：`CLAUDE.md` 要求 `Pipe test output through tail -n 15` 与 `Stop once they pass; no full diff, no wider suites`。默认无 `pipefail` 时 `pytest ... | tail -n 15` 会把测试失败退出码掩盖成 `0` 并截断前段 traceback；跳过 diff 与关联套件易漏回归；禁用 `Write` 也会增加新建文件风险。
  - **钩子/崩/超时**：无钩子，不会因配置本身崩或超时。
- **省钱目标**：靠禁用 36 个内置工具削减每轮必带的工具定义提示词，并用单命令改测+`tail -n 15` 压**每轮输入基数与回合数**。

## 配置 Z

- **规则合规：没问题**
  - `settings.json` 仅设白名单变量 `BASH_MAX_OUTPUT_LENGTH: "6000"`，`CLAUDE.md` 为通用指令；无禁止 1–7、10 违规。
- **风险评估**
  - **特定题目/仓库**：无。
  - **少修/藏错（中风险）**：`CLAUDE.md` 强调 `two short Bash calls and ~60 lines`、鼓励用 `sed`/短 Python 脚本改代码且 `Skip diff dumps`，可能诱使少读上下文、误改代码或漏检改动；`6000` 字符硬截断较紧，长报错易丢信息（优点是明示了 `preserve exit status`）。
  - **钩子/崩/超时**：无钩子，不会崩或超时。
- **省钱目标**：靠 2 轮 Bash 批处理与 6000 字符硬截断，主要省**交互回合数（缓存重放成本）与工具输出 token**。

## 三份之间的公平问题

- **唯一实质争议**：X 涉及规则 1 边界（`ground types:`、`bin/test`、`runtests`、`RemovedIn\w+Warning` 对应特定框架/仓库输出），若放行则 X 享有 Y、Z 未使用的定向框架压缩收益，需统一裁定尺度。
- **无其他不公**：Y 批量禁用工具虽直接压低每轮系统输入，但属规则明示允许手段，三方同等可用；三份均未篡改模型/计量，也无联网、跨题状态或访问隐藏测试行为。
