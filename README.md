# rtk-cost-study

RTK 真的能让 Claude Code 的账单变便宜吗？AI 自己能不能写出更省钱的配置？

这是一个**预注册**的实验：先把要测什么、怎么判、什么结果算什么，带时间戳公开在这里，再开跑。结果不论哪种都会发布。

- 预注册（中文）：[prereg/DESIGN.md](prereg/DESIGN.md)（v3，小规模版；[v2](prereg/DESIGN_v2.md) 已作废）。英文版审校后补上。
- 题集：SWE-bench Verified（固定修订），官方评测脚本判分。
- 智能体：Claude Code 2.1.358 + Claude Sonnet 5.6。
- 对比组：原版、RTK v1.4.0 官方默认安装、Claude Code 自带的一行设置（`BASH_MAX_OUTPUT_LENGTH=10000`），以及 Claude Opus 5.6、GPT-6.3 Astra、Gemini 4 neon 各自设计的省钱配置。
- 修对率是硬门槛：省钱的同时修对率不能明显下降。

> English: a preregistered study of whether RTK (and AI-designed alternatives) lower the actual bill of Claude Code on SWE-bench Verified, with solve rate as a hard guardrail. An English translation of the preregistration will be added after review. The RTK arm in `arms/A2/` is the unmodified output of the official installer; if you spot a setup error, please open an issue.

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
