"""EMSE package after build.py: cover letter PDF, flat LaTeX source zip (no subfolders), test-compile of the zip in a clean
temp dir, SHA256 of the deliverables.  python -I make_package.py
Outputs: build/cover_letter.pdf, build/h08_emse_latex_source.zip, build/package_sha256.txt"""
import glob, hashlib, os, re, shutil, subprocess, sys, tempfile, zipfile

MS = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(MS, "build")


def run(cmd, cwd, env=None):
    r = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if r.returncode:
        sys.exit(f"failed: {' '.join(cmd)} in {cwd}")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-output-directory=build", "cover_letter.tex"], MS)

src = open(os.path.join(MS, "main.tex"), encoding="utf-8").read()
flat = src.replace("\\input{generated/numbers.tex}", "\\input{numbers.tex}").replace("\\input{generated/explore.tex}", "\\input{explore.tex}")
flat = re.sub(r"\\input\{tables/(tab_\w+)\.tex\}", r"\\input{\1.tex}", flat)
flat = re.sub(r"\{figures/(fig_\w+\.pdf)\}", r"{\1}", flat)
code = re.sub(r"(?<!\\)%.*", "", flat)
assert "generated/" not in code and "tables/" not in code and "figures/" not in code
files = {"main.tex": flat.encode("utf-8")}
for p in ["generated/numbers.tex", "generated/explore.tex", "refs_verified.bib", "sn-jnl.cls", "sn-basic.bst", "build/main.bbl"] + \
        sorted(glob.glob(os.path.join(MS, "tables", "tab_*.tex"))) + sorted(glob.glob(os.path.join(MS, "figures", "fig_*.pdf"))):
    q = p if os.path.isabs(p) else os.path.join(MS, p)
    files[os.path.basename(q)] = open(q, "rb").read()
zp = os.path.join(B, "h08_emse_latex_source.zip")
with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
    for n in sorted(files):
        zi = zipfile.ZipInfo(n, date_time=(2026, 12, 2, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, files[n])
with zipfile.ZipFile(zp) as z:
    names = z.namelist()
assert all("/" not in n for n in names), names

tmp = tempfile.mkdtemp(prefix="h08zip_")
try:
    with zipfile.ZipFile(zp) as z:
        z.extractall(tmp)
    env = dict(os.environ, BIBINPUTS=tmp + os.pathsep, BSTINPUTS=tmp + os.pathsep)
    tex = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"]
    run(tex, tmp, env); run(["bibtex", "main"], tmp, env); run(tex, tmp, env); run(tex, tmp, env)
    log = open(os.path.join(tmp, "main.log"), encoding="latin-1").read()
    errs = len(re.findall(r"^! ", log, re.M)); undef = len(re.findall(r"undefined", log, re.I))
    info = subprocess.run(["pdfinfo", os.path.join(tmp, "main.pdf")], capture_output=True, text=True).stdout
    zpages = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    binfo = subprocess.run(["pdfinfo", os.path.join(B, "main.pdf")], capture_output=True, text=True).stdout
    bpages = int(re.search(r"Pages:\s+(\d+)", binfo).group(1))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
lines = [f"zip_files {len(names)}: {' '.join(names)}", f"zip_compile errors={errs} undefined={undef} pages={zpages} (build pages={bpages})"]
for p in ["main.pdf", "cover_letter.pdf", "h08_emse_latex_source.zip"]:
    lines.append(f"{sha(os.path.join(B, p))}  build/{p}")
open(os.path.join(B, "package_sha256.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))
sys.exit(1 if errs or undef or zpages != bpages else 0)
