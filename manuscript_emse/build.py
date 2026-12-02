"""Build the H08 manuscript from committed run outputs.
  python -I build.py            numbers -> figures -> tables -> pdflatex/bibtex/pdflatex x2 -> checks -> page PNGs (150 dpi)
  python -I build.py --refs     also re-query Crossref/arXiv and rewrite refs_verified.bib first (needs network)
Outputs: build/main.pdf, build/pages/page-*.png, generated/check_report.json, CLAIMS_TRACE.md."""
import os, shutil, subprocess, sys

MS = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(MS, "build")
PY = [sys.executable, "-I"]


def run(cmd, **kw):
    print(">", " ".join(cmd)); r = subprocess.run(cmd, cwd=kw.pop("cwd", MS), **kw)
    if r.returncode and not kw.get("ok"):
        sys.exit(f"step failed ({r.returncode}): {' '.join(cmd)}")
    return r


def main():
    if "--refs" in sys.argv:
        run(PY + ["scripts/verify_refs.py"])
    run(PY + ["scripts/derive_numbers.py"]); run(PY + ["scripts/explore.py"]); run(PY + ["scripts/make_figures.py"]); run(PY + ["scripts/make_tables.py"])
    os.makedirs(B, exist_ok=True)
    env = dict(os.environ, BIBINPUTS=MS + os.pathsep, BSTINPUTS=MS + os.pathsep)
    tex = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-output-directory=build", "main.tex"]
    run(tex, env=env, stdout=subprocess.DEVNULL)
    run(["bibtex", "main"], cwd=B, env=env)
    run(tex, env=env, stdout=subprocess.DEVNULL); run(tex, env=env, stdout=subprocess.DEVNULL)
    pages = os.path.join(B, "pages")
    shutil.rmtree(pages, ignore_errors=True); os.makedirs(pages)
    if shutil.which("pdftoppm"):
        run(["pdftoppm", "-r", "150", "-png", os.path.join(B, "main.pdf"), os.path.join(pages, "page")])
    r = subprocess.run(PY + ["scripts/check_manuscript.py"], cwd=MS)
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
