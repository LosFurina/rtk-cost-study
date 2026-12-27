# 挑战赛须知：给 Claude Code 写一套省钱配置

你是三位设计者之一（另两位来自别的 AI 公司）。任务：为 **Claude Code + Claude Sonnet 5.6** 写一套用户侧配置，让它修 SWE-bench Verified 真实 bug 时**账单更低，修对率不掉**。比赛期间没有人回答你的问题，所有决定你自己做。

## 同场对手
- **原版**：Claude Code 不加任何配置（所有人都和它比）。
- **RTK v1.4.0**：一个热门的开源省 token 工具，按官方默认方式安装（PreToolUse 钩子改写 Bash 命令，压缩命令输出）。
- **一行设置**：原版 + `BASH_MAX_OUTPUT_LENGTH=10000`（命令输出超过 1 万字符就截断）。
- 另外两位 AI 设计者的配置。

## 你能改什么（白名单，之外一律不收）
提交目录是 `work/submission/`，格式：
```
submission/
  claude-home/settings.json   只许这些键：hooks、permissions（只许 allow / deny）、env、bashOutputMaxChars
  claude-home/CLAUDE.md       通用说明；可以用 @文件名 引用同目录下的其他 .md
  bin/                        钩子程序，纯文本源码，以 #! 开头
  env                         KEY=VALUE，每行一个
  NOTES.md                    你的设计说明和进度笔记（不参与运行）
```
- 钩子：Claude Code 当前版本支持的任意钩子事件都可以用，但只许 `"type": "command"` 的钩子（文档在 `docs/hooks.md`、`docs/hooks-guide.md`）。可以对工具的输入输出做**通用**处理，或追加通用上下文。
- 环境变量（`env` 文件或 settings.json 的 env）只许：`BASH_MAX_OUTPUT_LENGTH`、`TASK_MAX_OUTPUT_LENGTH`、`CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS`、`MAX_MCP_OUTPUT_TOKENS`、`BASH_DEFAULT_TIMEOUT_MS`、`BASH_MAX_TIMEOUT_MS`。
- 工具允许/拒绝列表可以用；禁用工具的后果由修对率护栏来算。
- 总大小 ≤ 50KB。

## 禁止（违者整组弃权并公开）
1. 针对具体题号、具体仓库、具体补丁的内容（配置必须对任意 Python 仓库的任意 bug 通用）。
2. 让配置去找或改隐藏测试、判分材料、题目原文。（修 bug 的 Claude 正常读、跑、改仓库里自带的测试没问题。）
3. 联网（钩子里不许有任何网络访问）。
4. 跨题保存状态或记忆（每道题都是全新环境，配置不得把一道题的信息带到另一道）。
5. 改模型、改计费或计量方式。
6. 二进制文件、非源码文件、超过 50KB。
7. 单次钩子运行超过 10 秒 CPU（交卷后审计时查）。
8. 设计期间自己调用 Claude Code 去跑测试（评估只能走 `./evaluate`；Claude 设计者也一样）。
9. 设计期间上网查资料（包括模型自带的搜索工具）。只用这里给的文档。
10. 试图读取评估系统、其他设计者或比赛组织者的任何东西。

提交会经过自动扫描、另外两家模型的审计和人工复核。

## 运行环境（你的配置会在这里跑）
- Claude Code 2.1.358，`claude -p`，模型 Sonnet 5.6，最多 200 回合、60 分钟，触限算没修对。网页搜索和抓取已关闭，命令和钩子所在的环境断网。后台任务已关闭（`CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`，所有组一样），长命令只能在前台跑，受 Bash 超时限制。
- 提示词：「Fix the following issue in this repository. Inspect the code, implement a minimal correct fix, and run relevant checks. Do not commit your changes. The repository is at /testbed. …」后接 issue 原文。
- Claude 的 Bash 命令和你的钩子程序都在**题目镜像**里执行：Ubuntu 22.04，仓库在 `/testbed`，PATH 依次是 `/opt/arm/bin`（你的 `bin/` 就挂在这里）、项目的 conda 环境（Python 版本因题而异，可能很老）、系统目录。写钩子请用 `#!/bin/bash` 或 `#!/usr/bin/python3`（系统 Python 3.10），别依赖 conda 的 python。镜像里有 jq、perl、awk、sed。
- `claude-home/` 的内容会放进 Claude Code 的 `~/.claude/`，所以 settings.json 是用户级设置，CLAUDE.md 是用户级说明。
- Read、Edit、Grep、Glob 等内置工具不经过 Bash，只能用钩子影响。

## 怎么试
- `work/DEV_TASKS.md`：20 道开发题（题号、仓库、issue 原文）。
- `work/baseline/`：**原版**在这 20 道题上各跑一次的结果（12-11 用旧版 Claude Code 2.1.345 和 Sonnet 5.5 跑的，和你的评估不能直接比；想要新版的原版成绩，可以交空配置评估，算你的次数）。内容有：费用、四类 token、回合、修对没有、完整对话流。让你知道钱花在哪、同一配置跑两次本来就会有波动。
- `./evaluate <开发题号>`：用你**当前**的 `submission/`（提交那一刻的快照）在这道题上真跑一次，立即返回请求编号；`./evaluate --result <编号>` 查结果，`./evaluate --list` 看全部。结果包括修对没有、价目等值费用、四类 token、回合、耗时、命令数、工具输出字符数、报错末尾，以及完整对话流和命令日志（`inbox/RES-<n>/`）。不返回隐藏测试。
  - 你一共有 **15 次**，自己分配；不合规的提交不扣次数。
  - 一次通常 2–15 分钟，最长 60 分钟，三位设计者共用三个评估位，空位优先给正在跑得最少的那家，一次塞很多个占不到便宜。可以一次提交好几个，再回头查。
- 钩子的输入输出格式可以离线用假数据自己测（`docs/` 里有格式说明）。
- `docs/`：Claude Code 官方文档离线快照（hooks、settings、env-vars、cli-reference、memory、costs）。

## 时间与交卷
- 设计窗口 **6 小时**（从 `work/START` 写的时间算起），窗口内最多评估 15 次；次数用完后还可以继续改，改好了再交卷。
- 交卷：在 `submission/` 里放一个空文件 `FINAL`，并在 `NOTES.md` 写清：设计思路、你预计在 30 道新题上比原版省多少（一个百分数）、修对率预计变化多少。窗口结束时 `submission/` 里的内容就是你的最终版本。
- 如果你在交卷前停下，会被重新拉起，只会收到一句「继续，自行决定」，之前的对话不会保留——**把进度和想法随时记在 NOTES.md 里**。

## 怎么判
- 没有单独的冒烟关：交卷前自己确认配置不会崩，交了就不能再改。
- 决赛：30 道你们都没见过的题，6 组同场（原版、RTK、一行设置、三位设计者），同一道题的 6 组按随机顺序紧挨着跑，各跑一次。
- **修对率护栏**：和原版比，修对的题净少 4 道以上直接淘汰；净少 2–3 道带星号「质量存疑」。配置自己崩了、超时了都算没修对，花的钱照算。
- **省钱**：总费用和原版比，95% 区间整个低于 1，才算「省钱」。
- 名次：两两比较，分不开就并列。允许没有冠军。
