# ICT-system-chinese-paper-skill

一个 Claude Code skill，用来按中科院计算所系统方向学位论文的论证方式和文风，撰写、改写和检查中文毕业论文（硕士、博士学位论文）。

## 安装

skill 的名字是 `thesis-writing`，克隆到 Claude Code 的 skills 目录下的同名文件夹：

```bash
git clone https://github.com/Kurumi5210/ICT-system-chinese-paper-skill.git ~/.claude/skills/thesis-writing
```

只想在某一个论文项目里使用，就克隆到该项目的 `.claude/skills/thesis-writing`。

## 使用

在 Claude Code 里直接提出论文写作的请求即可触发，例如“帮我写第三章的研究动机”“把这篇英文论文改写成毕业论文的一章”“检查这一章的文风”。也可以输入 `/thesis-writing` 手动调用。

写完一章后可以单独运行自检脚本，支持 .tex、.md、.txt，只依赖 Python 标准库：

```bash
python3 ~/.claude/skills/thesis-writing/scripts/style_check.py chapter3.tex
```

脚本报告句长分布、过长的句子、人称、套话和程度副词的频率、缺少数字的评价句、有歧义的倍数表述等，并与语料的统计范围对照。输出只是提示。

## 内容

| 文件 | 内容 |
|---|---|
| `SKILL.md` | 核心原则、全文结构、各部分的写法、语言风格、反例、自检清单 |
| `references/argumentation.md` | 论证方法：怎样引出设计、怎样安排证据、怎样写结果分析 |
| `references/structure.md` | 各章的小节模板，以及六篇论文的实际章节安排 |
| `references/phrasebank.md` | 分部分的段落模板和原句 |
| `references/style-profile.md` | 语料统计：句长、人称、词频 |
| `scripts/style_check.py` | 文风自检脚本 |

## 来源与适用范围

规则提炼自六篇中国科学院计算技术研究所系统方向的学位论文（两篇博士、四篇硕士），以及对这六篇做对读得到的写作笔记。

本仓库不包含论文原文。`references/phrasebank.md` 中标明出处的短句引自这些论文，仅用于说明写法，著作权归原作者所有。

这六篇都是计算机系统方向（分布式训练、推理系统、数据中心调度）的论文。其他方向可以参考论证方法和语言风格部分，章节结构和实验写法需要按本方向的惯例调整。学校模板和导师的要求优先于本 skill。
