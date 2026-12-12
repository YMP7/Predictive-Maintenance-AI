"""Regenerate paper.md from overleaf_fixed/main.tex, so the Word and LaTeX versions cannot drift.

Handles only the LaTeX this paper uses; it stops on any command it does not know.
Then: python build_ieee.py
"""
import re
from pathlib import Path

here = Path(__file__).parent
tex = (here / "overleaf_fixed" / "main.tex").read_text(encoding="utf-8")


def between(start, end, s=tex):
    return s.split(start, 1)[1].split(end, 1)[0]


preamble, body = tex.split(r"\end{IEEEkeywords}", 1)
body, bib = body.split(r"\begin{thebibliography}", 1)
bib = bib.split(r"\end{thebibliography}")[0]
entries = re.findall(r"\\bibitem\{(\w+)\}\s*(.*?)(?=\\bibitem|\Z)", bib, re.S)
cite_no = {key: i for i, (key, _) in enumerate(entries, 1)}

ROMAN = "I II III IV V VI VII VIII IX X".split()
labels = {}
for env, fmt in (("equation", str), ("figure", str), ("table", lambda n: ROMAN[n - 1])):
    for n, block in enumerate(re.findall(rf"\\begin\{{{env}\}}(.*?)\\end\{{{env}\}}", body, re.S), 1):
        for label in re.findall(r"\\label\{([^}]*)\}", block):
            labels[label] = fmt(n)


def cite(m):
    nums, out, i = sorted(cite_no[k] for k in m.group(1).split(",")), [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        if j - i >= 2:
            out.append(f"[{nums[i]}]–[{nums[j]}]")
        else:
            out += [f"[{n}]" for n in nums[i : j + 1]]
        i = j + 1
    return ", ".join(out)


def braced(s, command, wrap):
    """Replace \\command{...} with wrap(...), allowing nested braces."""
    head = "\\" + command + "{"
    while head in s:
        start = s.index(head)
        depth, i = 1, start + len(head)
        while depth:
            depth += {"{": 1, "}": -1}.get(s[i], 0)
            i += 1
        s = s[:start] + wrap(s[start + len(head) : i - 1]) + s[i:]
    return s


def text(s):
    """LaTeX running text to pandoc markdown; inline math is kept as $...$."""
    maths = []

    def keep(m):
        maths.append(m.group(1).replace(r"\textstyle", ""))
        return f"\0{len(maths) - 1}\0"

    s = re.sub(r"\\\((.*?)\\\)", keep, s, flags=re.S)
    s = re.sub(r"\\cite\{([^}]*)\}", cite, s)
    s = re.sub(r"\\eqref\{([^}]*)\}", lambda m: f"({labels[m.group(1)]})", s)
    s = re.sub(r"\\ref\{([^}]*)\}", lambda m: labels[m.group(1)], s)
    s = re.sub(r"\\label\{[^}]*\}", "", s)
    for old, new in (
        (r"\ensuremath{\pm}", "±"), (r"\ensuremath{-}", "−"), (r"\ensuremath{\leq}", "≤"),
        (r"\ensuremath{\times}", "×"), (r"\textless{}", "<"), (r"\textmu{}", "µ"),
        (r"\%", "%"), (r"\$", "\\$"), (r"\ ", " "), ("{[}", "\\["), ("{]}", "\\]"),
        ('\\"O', "Ö"), ('\\"o', "ö"), ("``", '"'), ("''", '"'), ("---", "—"), ("--", "–"), ("~", " "),
    ):
        s = s.replace(old, new)
    s = braced(s, "textbf", lambda x: f"**{x}**")
    s = braced(s, "emph", lambda x: f"*{x}*")
    s = braced(s, "textsuperscript", lambda x: f"^{x}^")
    s = braced(s, "url", lambda x: f"<{x}>")
    leftover = re.findall(r"\\[a-zA-Z]+", s)
    if leftover:
        raise SystemExit(f"unhandled LaTeX {leftover} in: {s[:200]}")
    return re.sub("\0(\\d+)\0", lambda m: f"${maths[int(m.group(1))].strip()}$", s)


def one_line(s):
    return text(" ".join(line.strip() for line in s.strip().splitlines()))


equations = 0


def equation(m):
    global equations
    equations += 1
    math = re.sub(r"\\label\{[^}]*\}", "", m.group(1)).replace(r"\textstyle", "")
    math = " ".join(math.split())
    return f"$${math} \\qquad ({equations})$$"


def braced_arg(block, command):
    found = []
    braced(block, command, lambda x: found.append(x) or "")
    return found[0]


def label_of(block):
    return labels[re.search(r"\\label\{([^}]*)\}", block).group(1)]


def figure(m):
    block = m.group(1)
    width, name = re.search(r"includegraphics\[width=([\d.]+in)[^\]]*\]\{([^}]*)\}", block).groups()
    return f"![**Fig. {label_of(block)}.** {one_line(braced_arg(block, 'caption'))}]({name}){{width={width}}}"


def table(m):
    block = m.group(1)
    rows = []
    for raw in re.split(r"\\\\", between(r"\toprule", r"\bottomrule", block)):
        raw = " ".join(raw.replace(r"\midrule", " ").split())
        if not raw:
            continue
        span = re.match(r"\\multicolumn\{(\d+)\}\{(?:@\{\})?l\}\{(.*)\}$", raw)
        if span:
            rows.append([one_line(span.group(2))] + [""] * (int(span.group(1)) - 1))
        else:
            rows.append([one_line(c).replace("|", "\\|") for c in re.split(r"(?<!\\)&", raw)])
    lines = ["| " + " | ".join(r) + " |" for r in rows]
    lines.insert(1, "|" + ":--|" * len(rows[0]))
    caption = one_line(braced_arg(block, "caption"))
    return f": TABLE {label_of(block)}. {caption}\n\n" + "\n".join(lines)


def enumerate_(m):
    items = [one_line(i) for i in m.group(1).replace(r"\tightlist", "").split(r"\item")[1:]]
    return "\n".join(f"{n}. {i}" for n, i in enumerate(items, 1))


# Block environments are converted first and parked, so the paragraph pass leaves them alone.
parked = []


def park(fn):
    def run(m):
        parked.append(fn(m))
        return f"\n\n\1{len(parked) - 1}\1\n\n"

    return run


body = body.split(r"\maketitle")[-1]
for pattern, fn in (
    (r"\\begin\{equation\}(.*?)\\end\{equation\}", equation),
    (r"\\begin\{figure\}\[!t\](.*?)\\end\{figure\}", figure),
    (r"\\begin\{table\}\[!t\](.*?)\\end\{table\}", table),
    (r"\\begin\{enumerate\}(.*?)\\end\{enumerate\}", enumerate_),
    (r"\\section\*\{([^}]*)\}", lambda m: f"# {m.group(1)} {{.unnumbered}}"),
    (r"\\section\{([^}]*)\}", lambda m: f"# {m.group(1)}"),
    (r"\\subsection\{([^}]*)\}", lambda m: f"## {m.group(1)}"),
):
    body = re.sub(pattern, park(fn), body, flags=re.S)

blocks = []
for chunk in re.split(r"\n\s*\n", body):
    chunk = chunk.strip()
    if chunk:
        is_parked = re.fullmatch("\1(\\d+)\1", chunk)
        blocks.append(parked[int(is_parked.group(1))] if is_parked else one_line(chunk))

title = between(r"\title{", "}")
authors = []
for name, affiliation in re.findall(r"\\IEEEauthorblockN\{(.*?)\}\s*\\IEEEauthorblockA\{(.*?)\}", preamble, re.S):
    lines = [one_line(name)] + [one_line(x) for x in affiliation.split(r"\\")]
    authors.append('::: {custom-style="Author"}\n' + "  \n".join(lines) + "\n:::")
abstract = one_line(between(r"\begin{abstract}", r"\end{abstract}", preamble))
keywords = one_line(preamble.split(r"\begin{IEEEkeywords}")[1])
references = [f"[{cite_no[key]}] {one_line(entry)}" for key, entry in entries]

md = "\n\n".join([
    f'---\ntitle: "{title}"\n---',
    *authors,
    f'::: {{custom-style="Abstract"}}\n***Abstract*—{abstract}**\n\n***Index Terms*—{keywords}.**\n:::',
    *blocks,
    "# References {.unnumbered}",
    *references,
]) + "\n"
(here / "paper.md").write_text(md, encoding="utf-8")
print(f"wrote paper.md: {len(references)} references, {equations} equations, "
      f"{md.count(': TABLE ')} tables, {md.count('![')} figures")
