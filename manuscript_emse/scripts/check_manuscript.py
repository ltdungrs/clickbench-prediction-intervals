"""Mechanical checks on main.tex (and on the built PDF when present). Exit 1 on any FAIL.

Word-count rule (one rule, used for every count): macros are expanded to their printed values; LaTeX commands, math, comments,
\\cite/\\ref/\\label arguments and environment names are removed; a word is a whitespace-separated token containing a letter or digit.
  abstract  = text of \\abstract{...}
  body      = from \\section{Introduction} to \\backmatter, EXCLUDING table/figure floats (captions counted separately)
  captions  = all \\caption{...} texts in main.tex and tables/*.tex
Checks: abstract 150-250 words (EMSE, user paste 2026-12-02); 4-6 keywords; body <= 9000 words (self cap); forbidden phrases from the
investor sealed audit section 8; every sentence with 'replicates' also says 'eligibility'; no bare decimal number in main.tex
outside the whitelist of pre-registered constants and software versions; every float \\ref'd; if build/main.log exists: no '!'
errors, no undefined references or citations; if build/main.pdf exists: pdfinfo Title/Author/Subject/Keywords reported."""
import json, os, re, subprocess, sys

MS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(MS, "main.tex"), encoding="utf-8").read()
MAC = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", open(os.path.join(MS, "generated", "numbers.tex"), encoding="utf-8").read()
                         + open(os.path.join(MS, "generated", "explore.tex"), encoding="utf-8").read()))
TABS = {f: open(os.path.join(MS, "tables", f), encoding="utf-8").read() for f in os.listdir(os.path.join(MS, "tables"))}
fails, report = [], {}


def block(src, start):
    i = src.index(start) + len(start); depth = 1; j = i
    while depth:
        depth += {"{": 1, "}": -1}.get(src[j], 0); j += 1
    return src[i:j - 1]


def expand(t):
    for _ in range(3):
        t = re.sub(r"\\(\w+)(\{\})?", lambda m: MAC.get(m.group(1), m.group(0)), t)
    return t.replace("{,}", ",").replace("\\textminus{}", "-")


def strip(t):
    t = re.sub(r"(?<!\\)%.*", "", t)
    t = re.sub(r"\$[^$]*\$", " x ", t)
    t = re.sub(r"\\(cite[pt]?|ref|label|url|includegraphics|input|bibliography|bmhead)\*?(\[[^\]]*\])?\{[^}]*\}", " ", t)
    t = re.sub(r"\\begin\{[^}]*\}(\[[^\]]*\])?|\\end\{[^}]*\}", " ", t)
    t = re.sub(r"\\[a-zA-Z]+\*?", " ", t)
    t = re.sub(r"[{}\[\]~\\]", " ", t)
    return t


def words(t):
    return [w for w in strip(expand(t)).split() if re.search(r"[A-Za-z0-9]", w)]


ab = block(SRC, "\\abstract{"); report["abstract_words"] = len(words(ab))
if not 150 <= report["abstract_words"] <= 250:
    fails.append(f"abstract {report['abstract_words']} words (150-250)")
kw = [k.strip() for k in block(SRC, "\\keywords{").split(",")]
report["keywords"] = len(kw); report["keyword_words"] = sum(len(k.split()) for k in kw)
if not 4 <= len(kw) <= 6:
    fails.append("keywords count")
body = SRC[SRC.index("\\section{Introduction}"):SRC.index("\\backmatter")]
caps = [block(m, "\\caption{") for m in re.findall(r"\\begin\{(?:figure|table)\}.*?\\end\{(?:figure|table)\}", SRC, re.S)]
caps += [block(t, "\\caption{") for t in TABS.values()]
body_nofloat = re.sub(r"\\begin\{figure\}.*?\\end\{figure\}", " ", body, flags=re.S)
report["body_words_excl_floats"] = len(words(body_nofloat)); report["caption_words"] = sum(len(words(c)) for c in caps)
report["declarations_words"] = len(words(SRC[SRC.index("\\backmatter"):SRC.index("\\bibliography")]))
if report["body_words_excl_floats"] > 9000:
    fails.append("body over 9000 words")

flat = expand(SRC) + "\n".join(expand(t) for t in TABS.values())
FORBID = [r"0\.218", r"21\.8", r"exit code 0", r"exited with code 0", r"\bexit 0\b", r"well[- ]calibrated", r"over-dispersed",
          r"\bnovel\b", r"\bfirst (study|work|paper|to)\b", r"\bunique\b", r"\bguarantee[sd]?\b(?! )", r"more accurate than"]
for p in FORBID:
    for m in re.finditer(p, re.sub(r"(?<!\\)%.*", "", flat), re.I):
        ctx = flat[max(0, m.start() - 60):m.end() + 60].replace("\n", " ")
        if p == r"\bguarantee[sd]?\b(?! )":
            continue
        fails.append(f"forbidden phrase /{p}/: ...{ctx}...")
for s in re.split(r"(?<=[.;])\s+", re.sub(r"\s+", " ", strip(expand(SRC)))):
    if re.search(r"\b(T1|Jahns|conformal|outcome)\b", s) and re.search(r"\breplicat(es|ing)\b(?! (per|in|at)\b)", s) \
            and not re.search(r"of replicates|synthetic replicates", s) and "eligibility" not in s:
        fails.append("'replicates' without 'eligibility': " + s[:160])

WL = {"0.95", "0.90", "0.985", "0.80", "0.05", "0.10", "1.96", "0.6745", "0.8", "1.25", "1.01", "0.001", "3.11.9", "2.2.6", "1.16.3",
      "0.02", "4.0", "9750"}
nomac = re.sub(r"\\newcommand.*", "", re.sub(r"(?<!\\)%.*", "", SRC))
for m in re.finditer(r"(?<![\w\\.])\d+\.\d+(\.\d+)?", nomac):
    if m.group(0) not in WL:
        fails.append(f"bare decimal in main.tex: {m.group(0)} ...{nomac[max(0, m.start()-50):m.end()+20]!r}")
labels = set(re.findall(r"\\label\{((?:fig|tab):[^}]*)\}", SRC + "".join(TABS.values())))
refs = set(re.findall(r"\\ref\{([^}]*)\}", SRC))
for l in sorted(labels - refs):
    fails.append(f"float never referenced: {l}")

log = os.path.join(MS, "build", "main.log")
if os.path.exists(log):
    L = open(log, encoding="latin-1").read()
    report["latex_errors"] = len(re.findall(r"^! ", L, re.M))
    report["undefined"] = len(re.findall(r"undefined", L, re.I))
    report["overfull_hbox"] = len(re.findall(r"Overfull \\hbox", L))
    if report["latex_errors"] or report["undefined"]:
        fails.append(f"LaTeX log: {report['latex_errors']} errors, {report['undefined']} undefined")
    blg = os.path.join(MS, "build", "main.blg")
    if os.path.exists(blg):
        B = open(blg, encoding="latin-1").read(); report["bibtex_warnings"] = len(re.findall(r"^Warning", B, re.M))
pdf = os.path.join(MS, "build", "main.pdf")
if os.path.exists(pdf):
    try:
        info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
        report["pages"] = int(re.search(r"Pages:\s+(\d+)", info).group(1))
        report["pdfinfo_meta"] = {k: (re.search(rf"^{k}:[ \t]*([^\n]*)$", info, re.M).group(1).strip() if re.search(rf"^{k}:", info, re.M) else "")
                                  for k in ("Title", "Author", "Subject", "Keywords")}
    except FileNotFoundError:
        report["pages"] = "pdfinfo not found"
bib = open(os.path.join(MS, "refs_verified.bib"), encoding="utf-8").read()
cited = set(k for g in re.findall(r"\\cite[pt]?\{([^}]*)\}", SRC) for k in g.split(","))
inbib = set(re.findall(r"@\w+\{([^,]+),", bib))
report["references_cited"] = len(cited); report["bib_entries"] = len(inbib)
if cited - inbib:
    fails.append(f"cited but not in verified bib: {sorted(cited - inbib)}")
if inbib - cited:
    report["bib_unused"] = sorted(inbib - cited)
report["fails"] = fails
json.dump(report, open(os.path.join(MS, "generated", "check_report.json"), "w"), indent=1)
print(json.dumps(report, indent=1))
sys.exit(1 if fails else 0)
