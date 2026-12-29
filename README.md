# rtk-cost-study

RTK 真的能让 Claude Code 的账单变便宜吗？AI 自己能不能写出更省钱的配置？

这是一个**预注册**的实验：先把要测什么、怎么判、什么结果算什么，带时间戳公开在这里，再开跑。结果不论哪种都会发布。

- 预注册（中文）：[prereg/DESIGN.md](prereg/DESIGN.md)（v3，小规模版；[v2](prereg/DESIGN_v2.md) 已作废）。英文版审校后补上。
- 题集：SWE-bench Verified（固定修订），官方评测脚本判分。
- 智能体：Claude Code 2.1.358 + Claude Sonnet 5.6。
- 对比组：原版、RTK v1.4.0 官方默认安装、Claude Code 自带的一行设置（`BASH_MAX_OUTPUT_LENGTH=10000`），以及 Claude Opus 5.6、GPT-6.3 Astra、Gemini 4 neon 各自设计的省钱配置。
- 修对率是硬门槛：省钱的同时修对率不能明显下降。

> English: a preregistered study of whether RTK (and AI-designed alternatives) lower the actual bill of Claude Code on SWE-bench Verified, with solve rate as a hard guardrail. An English translation of the preregistration will be added after review. The RTK arm in `arms/A2/` is the unmodified output of the official installer; if you spot a setup error, please open an issue.

## 结果
逐题的费用和是否修好：[results/final30.csv](results/final30.csv)（决赛 180 次）、[results/extra70.csv](results/extra70.csv)（补赛 630 次）。费用按 API 标价折算；方括号是按题配对自助法的 95% 区间，低于 0 才算真的省。

| 配置 | 决赛 30 题：费用 / 修好 | 比原版 | 补赛 70 道新题：费用 / 修好 | 比原版 |
|---|---|---|---|---|
| 原版 | $4.11 / 28 | | $10.00 / 62 | |
| RTK 1.4.0 | $4.14 / 28 | +0.8% [−5.9, +8.5] | $9.83 / 64 | −1.7% [−6.9, +3.8] |
| 只调输出上限 | $4.13 / 27 | +0.5% [−6.7, +7.6] | 没跑 | |
| Claude Opus 5.6 写的 | $1.86 / 28 | **−54.8%** [−59.9, −49.1] | $4.24 / 63 | **−57.6%** [−61.4, −53.6] |
| Gemini 4 neon 写的 | $2.85 / 28 | **−30.7%** [−37.3, −22.5] | $6.12 / 62 | **−38.8%** [−43.2, −34.4] |
| GPT-6.3 Astra 写的 | $2.98 / 28 | **−27.4%** [−35.7, −19.4] | $6.89 / 66 | **−31.1%** [−35.3, −26.7] |
| 冠军配置只关工具 | | | $7.06 / 62 | −29.4% |
| 冠军配置只留 CLAUDE.md | | | $6.72 / 64 | −32.8% |
| 原版，换 Haiku 5.5 | | | $0.61 / 56 | −93.9%，少修 6 题，质量存疑 |
| 冠军配置，换 Haiku 5.5 | | | $0.32 / 54 | −96.8%，少修 8 题，淘汰 |

要注意的地方：
- **省下来的钱有代价**：三家的 CLAUDE.md 都要求不写新测试。决赛 30 题里，原版有 28 题会顺手写或改测试，Claude 的配置 1 题，Gemini 3 题，GPT 0 题。官方判分不看这个。
- **决赛有个漏洞**：“只调输出上限”那组的首轮请求和原版完全一样，两组会互相用到对方存好的缓存，账单各少付了约 $0.30。补回去以后名次不变。补赛去掉了那一组。
- **费用来源**：补赛有 4 次没拿到 Claude Code 自己报的费用，按用量和标价重算（表里 `cost_source` 为 `floor_rebuilt`）。
- 每题每组只跑一次，只测了 Claude Code 和 Sonnet 5.6、Haiku 5.5，不代表别的 Agent 和模型。

## 仓库内容
| 路径 | 作用 |
|---|---|
| `prereg/DESIGN.md` | 预注册 |
| `run.sh`、`meta.py` | 跑一次：Claude Code 在宿主沙箱里运行，命令进入题目镜像文件系统执行 |
| `arms/` | 各组配置（A0 原版、A2 RTK、Z 一行设置、A1 空钩子、C Claude、G GPT、M Gemini） |
| `prereg/audits/`、`prereg/submissions.sha256` | 赛前审计、裁定和各组配置的哈希 |
| `analyze_final.py` | 决赛统计（看到成绩之前写定） |
| `prereg/EXTRA.md`、`plans/extra70.json` | 补赛规则和题单：70 道新题、9 组。写于决赛出分之后、补赛开跑之前；跑完以后才放到这里，所以不算预先公开 |
| `extra.py`、`analyze_extra.py` | 补赛排程和统计；配置在 `arms/CT`、`arms/CM`、`arms/H0`、`arms/HC` |
| `prep.sh` | 拉题目镜像并解成目录 |
| `grade.py` | 官方评测脚本判分 |
| `selfcheck.py` | 环境自检：标准答案必须判对、空补丁必须判错，并量原始测试输出 |
| `fetch_dataset.py`、`get_rtk.sh` | 取数据集、取 RTK 官方发布包（核对 sha256） |

## 利益声明
作者是 CSCI 566 一篇课程论文（研究省 token 工具）的作者之一；这个实验也会做成视频。本项目与 Anthropic、OpenAI、Google、RTK 均无关联。
