#!/usr/bin/env python3
"""学位论文文风自检。

用法：
    python3 style_check.py 章节.tex [更多文件 ...] [--max-len 120]

支持 .tex、.md、.txt。输出是提示性的，参考范围来自 references/style-profile.md。
只依赖 Python 标准库。
"""
import argparse
import re
import statistics
import sys

DROP_ENVS = (
    "figure", "figure*", "table", "table*", "equation", "equation*", "align", "align*",
    "algorithm", "algorithm*", "algorithmic", "lstlisting", "verbatim", "tabular",
    "tikzpicture", "minted", "gather", "gather*", "eqnarray", "displaymath",
)
HEADING_CMDS = ("chapter", "section", "subsection", "subsubsection", "paragraph")

# 每万字的参考上限：超过且出现不少于 2 次时提示
FILLER = ["具体来说", "具体而言", "综上所述", "值得注意的是", "值得一提的是", "总的来说",
          "总而言之", "总体来说", "众所周知", "不难发现", "毋庸置疑", "换言之", "不言而喻"]
INTENSIFIER = ["非常", "十分", "极大", "极其", "大大", "极为"]
COLLOQUIAL = ["我们知道", "故而", "势必", "捉襟见肘", "大有可为", "空中阁楼", "打满", "其实",
              "说白了", "搞", "吧。", "啦", "笔者"]
EMPTY = ["进行了深入研究", "进行了深入分析", "进行了深入探讨", "存在一定的", "综合考虑多种因素",
         "各种场景下", "明显看出"]
ADJECTIVES = ["高效", "灵活", "智能", "充分", "显著"]
MULTIPLE = re.compile(r"(提升|提高|增加|增长|加快|快)了?\s*(约|近|最高|至少)?\s*\d+(\.\d+)?\s*(倍|×|x)")
HYPE = ["革命性", "颠覆", "完美", "赋能", "前所未有", "划时代", "里程碑式", "无与伦比"]
VERIFY = ["首次", "首个"]
# 高频连接词的语料范围（每万字），仅作参考展示
CONNECTIVES = {"通过": (14.9, 36.1), "因此": (1.9, 19.2), "从而": (5.6, 9.9), "由于": (1.1, 11.9),
               "然而": (1.9, 11.0), "例如": (1.4, 14.7)}
VAGUE = re.compile(r"(显著|大幅|明显|极大|很好|较好|优异|卓越|出色)[^，。；]{0,12}"
                   r"(提升|提高|降低|减少|改善|优于|效果|性能|优势)|"
                   r"(提升|提高|降低|减少|改善)[^，。；]{0,6}(显著|明显)")
CJK = re.compile(r"[\u4e00-\u9fff]")


def strip_tex(lines):
    """返回 [(行号, 文本)]；被丢弃的环境不产生条目，空行保留为空串。"""
    out, skip = [], None
    for no, raw in enumerate(lines, 1):
        line = re.sub(r"(?<!\\)%.*$", "", raw.rstrip("\n"))
        if skip:
            if re.search(r"\\end\{%s\}" % re.escape(skip), line):
                skip = None
            continue
        m = re.search(r"\\begin\{([^}]+)\}", line)
        if m and m.group(1) in DROP_ENVS:
            if not re.search(r"\\end\{%s\}" % re.escape(m.group(1)), line):
                skip = m.group(1)
            continue
        if re.match(r"\s*\\(%s)\*?\{" % "|".join(HEADING_CMDS), line):
            out.append((no, ""))  # 标题不计入正文，并断开段落
            continue
        line = re.sub(r"\\\[.*?\\\]|\$\$.*?\$\$", "", line)
        line = re.sub(r"\$[^$]*\$", "M", line)
        line = re.sub(r"\\(cite[a-z]*|ref|eqref|autoref|label|footnote|url|input|include|"
                      r"includegraphics|caption|bicaption|vspace|hspace)\*?(\[[^\]]*\])*\{[^{}]*\}"
                      r"(\{[^{}]*\})?", "", line)
        for _ in range(3):
            line = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?\{([^{}]*)\}", r"\2", line)
        line = re.sub(r"\\(begin|end)\{[^}]*\}", "", line)
        line = re.sub(r"\\[a-zA-Z]+\*?", "", line).replace("~", "").replace("{", "").replace("}", "")
        out.append((no, line.strip()))
    return out


def strip_md(lines):
    out, fence = [], False
    for no, raw in enumerate(lines, 1):
        line = raw.rstrip("\n")
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if fence or line.lstrip().startswith("|") or re.match(r"\s*#{1,6}\s", line):
            out.append((no, ""))
            continue
        line = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)
        line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line)
        line = re.sub(r"^\s*([-*+]|\d+\.)\s+", "", line)
        line = re.sub(r"^\s*>\s?", "", line)
        line = line.replace("**", "").replace("`", "")
        out.append((no, line.strip()))
    return out


def paragraphs(entries):
    """把连续的非空行拼成段落，返回 [(起始行号, 文本, [(偏移, 行号)])]。"""
    paras, buf, marks, start = [], "", [], None
    for no, text in entries:
        if not text:
            if buf:
                paras.append((start, buf, marks))
            buf, marks, start = "", [], None
            continue
        if start is None:
            start = no
        if buf and not (CJK.match(buf[-1]) or CJK.match(text[0]) or buf[-1] in "，。；：、）”"):
            buf += " "
        marks.append((len(buf), no))
        buf += text
    if buf:
        paras.append((start, buf, marks))
    return paras


def line_of(marks, offset):
    no = marks[0][1]
    for off, n in marks:
        if off <= offset:
            no = n
        else:
            break
    return no


def sentences(para):
    start, text, marks = para
    pos = 0
    for m in re.finditer(r"[^。！？]*[。！？]+[”’）]?|[^。！？]+$", text):
        s = m.group(0).strip()
        if len(s) > 5:
            yield line_of(marks, m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))), s
        pos = m.end()


def check(path, max_len):
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    entries = strip_tex(lines) if path.endswith(".tex") else strip_md(lines)
    paras = [p for p in paragraphs(entries)
             if len(CJK.findall(p[1])) > 0.3 * len(p[1]) and len(p[1]) > 15]
    body = "".join(p[1] for p in paras)
    n = len(body)
    print("=" * 60)
    print("文件：%s" % path)
    if n < 200:
        print("  中文正文不足 200 字，跳过。")
        return
    sents = [s for p in paras for s in sentences(p)]
    lens = [len(re.sub(r"\s", "", s)) for _, s in sents]
    med = statistics.median(lens)
    p90 = sorted(lens)[int(len(lens) * 0.9) - 1] if len(lens) >= 10 else max(lens)
    commas = sum(s.count("，") for _, s in sents) / len(sents)
    pmed = statistics.median(len(p[1]) for p in paras)
    rate = lambda c: c / n * 10000

    def flag(ok):
        return "  " if ok else "!!"

    print("正文 %d 字，%d 段，%d 句" % (n, len(paras), len(sents)))
    print("\n[句子与段落]（参考：句长中位数 44-49，九成不超过 90，每句逗号 1.5-1.65，段落中位数 140-210）")
    print("%s 句长中位数 %d" % (flag(35 <= med <= 60), med))
    print("%s 句长第 90 百分位 %d" % (flag(p90 <= 100), p90))
    print("%s 每句逗号 %.2f" % (flag(commas <= 2.0), commas))
    print("%s 段落长度中位数 %d" % (flag(100 <= pmed <= 300), pmed))
    long_s = [(no, s) for (no, s), l in zip(sents, lens) if l > max_len]
    if long_s:
        print("!! 超过 %d 字的句子 %d 处，建议拆分：" % (max_len, len(long_s)))
        for no, s in long_s[:15]:
            print("     第 %d 行（%d 字）：%s……" % (no, len(s), s[:30]))
        if len(long_s) > 15:
            print("     …… 其余 %d 处略" % (len(long_s) - 15))
    single = [(p[0], p[1]) for p in paras if len(list(sentences(p))) == 1 and len(p[1]) > 40]
    if single and len(single) > 0.25 * len(paras):
        print("!! 一句成段的段落 %d 个（共 %d 段）。若源文件是一句一行，可忽略。" % (len(single), len(paras)))

    print("\n[人称]")
    bw, wm = body.count("本文"), body.count("我们")
    print("   本文 %d 次，我们 %d 次" % (bw, wm))
    if bw and wm and min(bw, wm) / max(bw, wm) > 0.15:
        print("!! “本文”与“我们”混用较多，全文应选定一种；摘要、贡献和总结章只用“本文”。")
    if "笔者" in body:
        print("!! 出现“笔者”，语料中无此用法。")

    def report(title, words, limit, min_count):
        hits = [(w, body.count(w)) for w in words]
        hits = [(w, c) for w, c in hits if c >= min_count and rate(c) > limit]
        if hits:
            if limit > 0:
                detail = "，".join("%s×%d（每万字 %.1f）" % (w, c, rate(c)) for w, c in hits)
            else:
                detail = "，".join("%s×%d" % (w, c) for w, c in hits)
            print("!! %s：%s" % (title, detail))
        return bool(hits)

    print("\n[用词]")
    any_hit = False
    any_hit |= report("套话起句偏多（语料每万字最多 1.1 次）", FILLER, 1.2, 2)
    any_hit |= report("程度副词偏多（语料每万字不到 2 次），改用数字", INTENSIFIER, 2.0, 2)
    any_hit |= report("口语、文言或成语", COLLOQUIAL, 0, 1)
    any_hit |= report("只有姿态没有内容的说法，改成具体的问题、动作或范围", EMPTY, 0, 1)
    any_hit |= report("宣传腔", HYPE, 0, 1)
    any_hit |= report("需核实的“首创”表述", VERIFY, 0, 1)
    if not any_hit:
        print("   未发现问题用词。")

    vague = [(no, s) for no, s in sents if VAGUE.search(s) and not re.search(r"\d", s)]
    if vague:
        print("\n[评价缺少数字] %d 句有“显著、大幅”等评价但句内没有数字，请补上对比对象和幅度，或确认上下文已给出：" % len(vague))
        for no, s in vague[:12]:
            print("     第 %d 行：%s" % (no, s[:60] + ("……" if len(s) > 60 else "")))
        if len(vague) > 12:
            print("     …… 其余 %d 处略" % (len(vague) - 12))

    mult = [(no, s) for no, s in sents if MULTIPLE.search(s)]
    if mult:
        print("\n[倍数表述] %d 句用了“提升了 X 倍”一类的说法，确认读者不会把“达到 X 倍”和“多出 X 倍”弄混：" % len(mult))
        for no, s in mult[:10]:
            print("     第 %d 行：……%s……" % (no, MULTIPLE.search(s).group(0)))
        if len(mult) > 10:
            print("     …… 其余 %d 处略" % (len(mult) - 10))

    adj = [(w, body.count(w)) for w in ADJECTIVES if body.count(w)]
    if adj:
        print("\n[形容词测试] %s。逐处试着删掉，意思不变就不用加回来。" % "，".join("%s×%d" % x for x in adj))

    print("\n[标点]")
    excl, dash = body.count("！"), body.count("——")
    half = len(re.findall(r"[\u4e00-\u9fff][,;:?!](?=[\u4e00-\u9fff\s]|$)", body))
    ques = [(no, s) for no, s in sents if "？" in s]
    print("%s 感叹号 %d，破折号 %d，汉字后的半角标点 %d" % (flag(excl == 0 and dash == 0 and half == 0), excl, dash, half))
    if ques:
        print("   问号 %d 处，每万字 %.1f（语料 0-2；设问要正式，并由紧接着的数据或设计回答）：" % (len(ques), rate(len(ques))))
        for no, s in ques[:8]:
            print("     第 %d 行：%s" % (no, s[-40:]))

    print("\n[连接词频率]（每万字；括号内为语料范围，仅供参考）")
    print("   " + "  ".join("%s %.1f（%.1f-%.1f）" % (w, rate(body.count(w)), lo, hi)
                           for w, (lo, hi) in CONNECTIVES.items()))

    if path.endswith(".tex"):
        raw = "".join(lines)
        labels = re.findall(r"\\label\{((?:fig|tab|tbl|table|figure)[^}]*)\}", raw)
        refs = set(x.strip() for grp in re.findall(r"\\(?:auto|c|C)?ref\{([^}]*)\}", raw) for x in grp.split(","))
        unref = [l for l in labels if l not in refs]
        if unref:
            print("\n[图表引用] 以下图表标签在本文件内没有被引用（若在其他文件中引用可忽略）：")
            print("     " + "，".join(unref[:20]))
        chap = re.search(r"\\chapter\*?\{([^}]*)\}", raw)
        if chap and not re.search(r"引言|绪论|总结|结束语|展望|致谢|摘要", chap.group(1)):
            if not re.search(r"本章(小结|总结)", raw):
                print("\n[结构] 本章没有“本章小结”。")


def main():
    ap = argparse.ArgumentParser(description="学位论文文风自检")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--max-len", type=int, default=120, help="长句阈值，默认 120 字")
    args = ap.parse_args()
    for path in args.files:
        try:
            check(path, args.max_len)
        except OSError as e:
            print("无法读取 %s：%s" % (path, e), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
