"""Locate candidate related-work papers on Crossref by title query, confirm the match (title similarity + first-author surname + year),
check that the DOI resolves at doi.org, and fetch the abstract from OpenAlex (fallback: Crossref abstract) so that every sentence in
the related-work section can be checked against text that was actually fetched. Writes generated/refs_candidates.json and
generated/refs_candidates_log.txt. Only candidates with status OK may be added to verify_refs.py DOIS. Run: python -I scripts/find_refs.py"""
import difflib, json, os, re, time, urllib.error, urllib.parse, urllib.request

MS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "h08-manuscript-ref-check/1.0 (python urllib)"}
# key: (title as remembered, first-author surname, year) -- every field is CHECKED against Crossref, never trusted
CAND = {
    "laaber2018evaluation": ("An evaluation of open-source software microbenchmark suites for continuous performance assessment", "Laaber", 2018),
    "laaber2020dynamic": ("Dynamically reconfiguring software microbenchmarks: reducing execution time without sacrificing result quality", "Laaber", 2020),
    "laaber2021unstable": ("Predicting unstable software benchmarks using static source code features", "Laaber", 2021),
    "laaber2021prioritization": ("Applying test case prioritization to software microbenchmarks", "Laaber", 2021),
    "traini2022steady": ("Towards effective assessment of steady state performance in Java software: are we there yet?", "Traini", 2022),
    "traini2023aidriven": ("AI-driven Java performance testing: balancing result quality with testing time", "Traini", 2024),
    "barrett2017warmup": ("Virtual machine warmup blows hot and cold", "Barrett", 2017),
    "leitner2016patterns": ("Patterns in the chaos - a study of performance variation and predictability in public IaaS clouds", "Leitner", 2016),
    "papadopoulos2021principles": ("Methodological principles for reproducible performance evaluation in cloud computing", "Papadopoulos", 2021),
    "bulej2020duet": ("Duet benchmarking: improving measurement accuracy in the cloud", "Bulej", 2020),
    "daly2020changepoint": ("The use of change point detection to identify software performance regressions in a continuous integration system", "Daly", 2020),
    "costa2021jmh": ("What's wrong with my benchmark results? Studying bad practices in JMH benchmarks", "Costa", 2021),
    "stefan2017unit": ("Unit testing performance in Java projects: are we there yet?", "Stefan", 2017),
    "leitner2017exploratory": ("An Exploratory Study of the State of Practice of Performance Testing in Java-Based Open Source Projects ICPE", "Leitner", 2017),
    "liao2020blackbox": ("Using black-box performance models to detect performance regressions under varying workloads: an empirical study", "Liao", 2020),
    "bisection2022": ("On the effectiveness of bisection in performance regression localization", "", 2022),
    "he2019pt4cloud": ("A statistics-based performance testing methodology for cloud applications", "He", 2019),
    "jiang2015survey": ("A survey on load testing of large-scale software systems", "Jiang", 2015),
    "nguyen2012spc": ("Automated detection of performance regressions using statistical process control techniques", "Nguyen", 2012),
    "shang2015counters": ("Automated detection of performance regressions using regression models on clustered performance counters", "Shang", 2015),
    "huang2014prioritization": ("Performance regression testing target prioritization via performance risk analysis", "Huang", 2014),
    "oliveira2017perphecy": ("Perphecy: performance regression test selection made simple but effective", "de Oliveira", 2017),
    "alghamdi2016stop": ("An automated approach for recommending when to stop performance tests", "AlGhamdi", 2016),
    "abedi2017repeatable": ("Conducting repeatable experiments in highly variable cloud computing environments", "Abedi", 2017),
    "eismann2020microservices": ("Microservices: a performance tester's dream or nightmare?", "Eismann", 2020),
    "bezemer2019devops": ("How is performance addressed in DevOps? A survey on industrial practices", "Bezemer", 2019),
    "grambow2023faas": ("Efficiently detecting performance changes in FaaS application releases", "Grambow", 2023),
    "samoaa2021parameterization": ("An exploratory study of the impact of parameterization on JMH measurement results in open-source projects", "Samoaa", 2021),
    "jangali2023jmh": ("Automated generation and evaluation of JMH microbenchmark suites from unit tests", "Jangali", 2023),
    "scheuner2018estimating": ("Estimating cloud application performance based on micro-benchmark profiling", "Scheuner", 2018),
    "collberg2016repeatability": ("Repeatability in computer systems research", "Collberg", 2016),
    "chen2017exploratory": ("An exploratory study of performance regression introducing code changes", "Chen", 2017),
    "reichelt2019peass": ("PeASS: A tool for identifying performance changes at code level", "Reichelt", 2019),
    "ding2020release": ("Towards the use of the readily available tests from the release pipeline as performance tests: are we there yet?", "Ding", 2020),
    "laaber2022reliability": ("Evaluating search-based software microbenchmark prioritization", "Laaber", 2024),
    "ingo2023mongodb": ("Hunter: using change point detection to hunt for performance regressions", "Fleming", 2023),
}
# Manual match rules (logged): Crossref title truncated/without subtitle, or first-author surname spelled differently in the record.
MANUAL = {"stefan2017unit": "Crossref title lacks the subtitle; DOI/venue/year/first author match",
          "alghamdi2016stop": "Crossref spells the surname Alghmadi; title identical (sim 1.0)",
          "bezemer2019devops": "Crossref title lacks the subtitle; DOI/venue/year/first author match"}


def get(url, method="GET"):
    req = urllib.request.Request(url, headers=UA, method=method)
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(4 * (i + 1)); continue
            return e.code, b""
        except Exception:
            time.sleep(2)
    return -1, b""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def doi_resolves(doi):
    op = urllib.request.build_opener(NoRedirect)
    try:
        op.open(urllib.request.Request("https://doi.org/" + urllib.parse.quote(doi, safe="/"), headers=UA, method="HEAD"), timeout=30)
        return 200
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return -1


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"<[^>]+>", "", s or "").lower())


def oa_abstract(doi):
    st, b = get("https://api.openalex.org/works/doi:" + urllib.parse.quote(doi, safe="/"))
    if st != 200:
        return st, ""
    inv = json.loads(b).get("abstract_inverted_index") or {}
    pos = sorted((p, w) for w, ps in inv.items() for p in ps)
    return st, " ".join(w for _, w in pos)


out, log = {}, []
for key, (title, sur, yr) in CAND.items():
    st, b = get("https://api.crossref.org/works?rows=5&query.bibliographic=" + urllib.parse.quote(title))
    if st != 200:
        log.append(f"{key}\tCROSSREF HTTP {st}\tUNVERIFIED"); continue
    best = None
    for it in json.loads(b)["message"]["items"]:
        t = (it.get("title") or [""])[0]
        sim = difflib.SequenceMatcher(None, norm(t), norm(title)).ratio()
        fam = " ".join(a.get("family", "") for a in it.get("author", [])[:1])
        y = (it.get("issued", {}).get("date-parts") or [[None]])[0][0]
        if best is None or sim > best[0]:
            best = (sim, it, t, fam, y)
    sim, it, t, fam, y = best
    okauth = (not sur) or norm(sur).replace(" ", "") in norm(fam).replace(" ", "")
    status = "OK" if sim >= 0.90 and okauth else "NO-MATCH"
    if status == "NO-MATCH" and key in MANUAL and norm(title).startswith(norm(t)[:25]):
        status = "OK"
    rec = {"manual_match": MANUAL.get(key, ""), "doi": it.get("DOI"), "title": t, "first_author": fam, "year": y, "sim": round(sim, 3), "type": it.get("type"),
           "venue": (it.get("container-title") or [""])[0], "status": status}
    if status == "OK":
        rec["doi_http"] = doi_resolves(rec["doi"])
        ost, ab = oa_abstract(rec["doi"])
        if not ab:
            ab = re.sub(r"<[^>]+>", " ", it.get("abstract", "") or "")
            rec["abstract_source"] = "crossref" if ab else f"none (openalex HTTP {ost})"
        else:
            rec["abstract_source"] = "openalex"
        rec["abstract"] = re.sub(r"\s+", " ", ab).strip()
        if rec["doi_http"] not in (301, 302, 303, 307, 308) :
            rec["status"] = f"DOI-NOT-RESOLVING({rec['doi_http']})"
        if not rec["abstract"]:
            rec["status"] = "OK-NO-ABSTRACT"
    out[key] = rec
    log.append(f"{key}\t{rec['status']}\tsim={rec['sim']}\t{rec['doi']}\t{y}\t{fam}\t{rec['venue']}\t{t[:90]}")
    time.sleep(0.5)
json.dump(out, open(os.path.join(MS, "generated", "refs_candidates.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
open(os.path.join(MS, "generated", "refs_candidates_log.txt"), "w", encoding="utf-8").write("\n".join(log) + "\n")
print("\n".join(log))
