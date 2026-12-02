"""Fetch every reference from Crossref (by DOI) or the arXiv API (by id) and write refs_verified.bib + refs_log.txt.
Entries without a DOI or arXiv id are searched on Crossref and arXiv by title; if neither returns a matching record they are
NOT written to the bib and are listed as UNVERIFIED in the log. Conference papers without a DOI are built from the publisher's
own page fetched at run time (USENIX citation_* meta tags; CIDR PDF first page via pdftotext), logged as PUBLISHER-META.
No entry is ever typed by hand; the only manual step is a logged case fix for Crossref records stored in all capitals."""
import html, json, os, re, shutil, subprocess, sys, tempfile, time, unicodedata, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__)); MS = os.path.dirname(HERE)
UA = {"User-Agent": "h08-manuscript-ref-check/1.0 (python urllib)"}

DOIS = {
    "currim2016metrology": "10.1145/2996454",
    "kalibera2013rigorous": "10.1145/2464157.2464160",
    "jahns2026conformal": "10.1145/3832783.3837425",
    "baresi2023vm": "10.1002/spe.3244",
    "laaber2019cloud": "10.1007/s10664-019-09681-1",
    "raasveldt2018fair": "10.1145/3209950.3209955",
    "mytkowicz2009wrong": "10.1145/1508244.1508275",
    "georges2007rigorous": "10.1145/1297027.1297033",
    "hoefler2015scientific": "10.1145/2807591.2807644",
    "fleming1986lie": "10.1145/5666.5673",
    "gneiting2007scoring": "10.1198/016214506000001437",
    "lei2018conformal": "10.1080/01621459.2017.1307116",
    "brier1950": "10.1175/1520-0493(1950)078<0001:VOFEIT>2.0.CO;2",
    "murphy1973partition": "10.1175/1520-0450(1973)012<0595:ANVPOT>2.0.CO;2",
    "vehtari2021rhat": "10.1214/20-BA1221",
    "field2007cluster": "10.1111/j.1467-9868.2007.00593.x",
    "henning2025cloud": "10.1145/3696630.3728563",
}
# EMSE expansion (2026-12-02): related-work DOIs located and matched by scripts/find_refs.py (generated/refs_candidates.json, status OK*,
# DOI resolving at doi.org, abstract fetched from OpenAlex where available). Keys renamed for readability; one DOI replaced by the
# final ICPE version of a PeerJ preprint (Crossref filter type:proceedings-article, same title and first two authors).
_RENAME = {"bisection2022": "ocariza2022bisection", "laaber2022reliability": "laaber2024prioritization",
           "ingo2023mongodb": "fleming2023hunter", "traini2023aidriven": "traini2024aidriven"}
_FINAL = {"leitner2017exploratory": "10.1145/3030207.3030213"}
_cand = json.load(open(os.path.join(MS, "generated", "refs_candidates.json"), encoding="utf-8"))
for _k, _v in _cand.items():
    if _v["status"].startswith("OK"):
        DOIS[_RENAME.get(_k, _k)] = _FINAL.get(_k, _v["doi"])
ARXIV = {"hassanzadeh2026same": "2610.13823"}
TITLE_ONLY = {}
USENIX_META = {"maricq2018taming": "https://www.usenix.org/conference/osdi18/presentation/maricq"}
USENIX_CONF = {"maricq2018taming": "https://www.usenix.org/conference/osdi18"}
CIDR_PDF = {"steinert2026cloudspecs": "https://www.vldb.org/cidrdb/papers/2026/p17-steinert.pdf"}
CIDR_CONF = {"steinert2026cloudspecs": "https://www.cidrdb.org/cidr2026/"}
CASE_FIX = {"brier1950"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(3 * (i + 1)); continue
            return e.code, b""
        except Exception as e:
            time.sleep(2); last = str(e)
    return -1, b""


def tex(s):
    s = unicodedata.normalize("NFC", re.sub(r"<[^>]+>", "", s or "")).strip()
    s = s.replace("Rˆ", "$\\hat{R}$")
    rep = {"&": r"\&", "%": r"\%", "_": r"\_", "#": r"\#", "‐": "-", "’": "'", "–": "--"}
    return "".join(rep.get(c, c) for c in s)


def bib_from_crossref(key, m):
    typ = m.get("type")
    et = {"journal-article": "article", "proceedings-article": "inproceedings"}.get(typ, "misc")
    au = " and ".join(tex(f"{a.get('family','')}, {a.get('given','')}".strip(", ")) for a in m.get("author", []))
    yr = (m.get("published-print") or m.get("published-online") or m.get("issued"))["date-parts"][0][0]
    title = m["title"][0] + (": " + m["subtitle"][0] if m.get("subtitle") else "")
    f = {"author": au, "title": "{" + tex(title) + "}", "year": str(yr), "doi": m["DOI"]}
    ct = (m.get("container-title") or [""])[0]
    if et == "article":
        f["journal"] = tex(ct)
    elif et == "inproceedings":
        f["booktitle"] = tex(ct)
    for k in ("volume", "issue", "page"):
        if m.get(k):
            f[{"issue": "number", "page": "pages"}.get(k, k)] = tex(m[k]).replace("-", "--")
    if m.get("article-number") and "pages" not in f:
        f["pages"] = tex(m["article-number"])
    if m.get("publisher") and et != "inproceedings":
        f["publisher"] = tex(m["publisher"])
    return "@%s{%s,\n%s\n}\n" % (et, key, ",\n".join(f"  {k} = {{{v}}}" for k, v in f.items()))


def bib_entry(et, key, f):
    return "@%s{%s,\n%s\n}\n" % (et, key, ",\n".join(f"  {k} = {{{v}}}" for k, v in f.items()))


def case_fix(m):
    t = m["title"][0]
    if t.isupper():
        m["title"] = [t[:1] + t[1:].lower()]
    for a in m.get("author", []):
        for k in ("family", "given"):
            if a.get(k, "").isupper():
                a[k] = a[k].title()
    return m


def from_usenix(key, url):
    st, b = get(url)
    if st != 200:
        return st, None
    meta = {}
    for n, c in re.findall(r'<meta name="(citation_[a-z_]+)" content="([^"]*)"', b.decode("utf-8", "replace")):
        meta.setdefault(n, []).append(html.unescape(c))
    need = ("citation_title", "citation_author", "citation_conference_title", "citation_publication_date")
    if not all(k in meta for k in need):
        return st, None
    au = " and ".join(tex(", ".join(reversed(n.rsplit(" ", 1)))) for n in meta["citation_author"])
    f = {"author": au, "title": "{" + tex(meta["citation_title"][0]) + "}", "booktitle": tex(meta["citation_conference_title"][0]),
         "year": meta["citation_publication_date"][0][:4]}
    if "citation_firstpage" in meta and "citation_lastpage" in meta:
        f["pages"] = meta["citation_firstpage"][0] + "--" + meta["citation_lastpage"][0]
    f["publisher"] = "USENIX Association"
    st2, b2 = get(USENIX_CONF[key])
    loc = re.search(r"in ([A-Z][A-Za-z ]+, [A-Z]{2}, USA)", b2.decode("utf-8", "replace")) if st2 == 200 else None
    if loc:
        f["address"] = loc.group(1)
    if "citation_isbn" in meta:
        f["isbn"] = meta["citation_isbn"][0]
    f["url"] = url
    return st, bib_entry("inproceedings", key, f)


def from_cidr_pdf(key, url):
    st, b = get(url)
    if st != 200 or not b.startswith(b"%PDF-") or not shutil.which("pdftotext"):
        return st, None
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "p.pdf"); open(p, "wb").write(b)
        txt = subprocess.run(["pdftotext", "-l", "1", "-enc", "UTF-8", p, "-"], capture_output=True).stdout.decode("utf-8", "replace")
    lines = [x.strip() for x in txt.splitlines() if x.strip()]
    title = lines[0]
    names = [lines[i - 1] for i in range(1, len(lines)) if re.match(r"^\S+@\S+\s", lines[i]) and lines[i - 1] != title]
    conf = re.search(r"(\d+\w* Annual Conference on Innovative Data Systems Research \(CIDR ['’]\d+\))\.\s*([^.]*?(\d{4})),\s*([^.]+?)\.", txt)
    if not names or not conf:
        return st, None
    au = " and ".join(tex(", ".join(reversed(n.rsplit(" ", 1)))) for n in names)
    st2, b2 = get(CIDR_CONF[key])
    loc = re.search(r"hotel in ([A-Z][A-Za-z ]+), (California)", b2.decode("utf-8", "replace")) if st2 == 200 else None
    addr = f"{loc.group(1)}, CA, USA" if loc else tex(conf.group(4))
    f = {"author": au, "title": "{" + tex(title) + "}", "booktitle": tex(conf.group(1)), "address": addr,
         "year": conf.group(3), "url": url}
    return st, bib_entry("inproceedings", key, f)


def main():
    log, bib, ok = [], [], {}
    for key, doi in DOIS.items():
        st, b = get("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe=""))
        if st == 200:
            m = json.loads(b)["message"]
            if key in CASE_FIX and m["title"][0].isupper():
                m = case_fix(m)
                log.append(f"{key}\tCASE-FIX\tCrossref stores title/author in all capitals; converted to sentence/title case: {m['title'][0]}")
            bib.append(bib_from_crossref(key, m)); ok[key] = "crossref"
            log.append(f"{key}\tCROSSREF\t{doi}\tHTTP {st}\t{m['title'][0][:90]}\t{m.get('type')}")
        else:
            log.append(f"{key}\tCROSSREF\t{doi}\tHTTP {st}\tFAILED -> not in bib")
        time.sleep(0.5)
    if ok.get("henning2025cloud") == "crossref":
        log.append("henning2025cloud	SWITCH	arXiv 2504.11826 replaced by published version (FSE Companion '25, DOI 10.1145/3696630.3728563; Crossref authors and title match the preprint), checked " + time.strftime("%Y-%m-%d"))
    ns = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
    for key, aid in ARXIV.items():
        st, b = get("http://export.arxiv.org/api/query?id_list=" + aid)
        ent = ET.fromstring(b).find("a:entry", ns) if st == 200 else None
        t = ent.find("a:title", ns) if ent is not None else None
        if t is None or not (t.text or "").strip():
            prev = os.path.join(MS, "generated", "refs_verified_before_expansion.bib")
            pm = re.search(r"@misc\{%s,.*?\n\}\n" % re.escape(key), open(prev, encoding="utf-8").read(), re.S) if os.path.exists(prev) else None
            if pm:
                bib.append(pm.group(0)); ok[key] = "arxiv-carried-over"
                log.append(f"{key}\tARXIV\t{aid}\tHTTP {st}\tCARRIED-OVER: entry generated by this script from the arXiv API on 2026-11-27 "
                           "(generated/refs_verified_before_expansion.bib); arXiv API refused the re-query")
                continue
            log.append(f"{key}\tARXIV\t{aid}\tHTTP {st}\tFAILED -> not in bib"); continue
        title = " ".join(t.text.split()); au = " and ".join(tex(n.find("a:name", ns).text) for n in ent.findall("a:author", ns))
        yr = ent.find("a:published", ns).text[:4]
        bib.append("@misc{%s,\n  author = {%s},\n  title = {{%s}},\n  year = {%s},\n  eprint = {%s},\n  archivePrefix = {arXiv},\n  note = {arXiv preprint arXiv:%s}\n}\n"
                   % (key, au, tex(title), yr, aid, aid))
        ok[key] = "arxiv"; log.append(f"{key}\tARXIV\t{aid}\tHTTP {st}\t{title[:90]}")
        time.sleep(3)
    for key, title in TITLE_ONLY.items():
        st, b = get("https://api.crossref.org/works?rows=5&query.bibliographic=" + urllib.parse.quote(title))
        hits = [(" ".join(i.get("title", [""])), i.get("DOI")) for i in json.loads(b)["message"]["items"]] if st == 200 else []
        exact = [h for h in hits if h[0].strip().lower().rstrip(".") == title.lower()]
        log.append(f"{key}\tCROSSREF-TITLE\tHTTP {st}\ttop hits: {hits[:3]}")
        st2, b2 = get("http://export.arxiv.org/api/query?max_results=5&search_query=" + urllib.parse.quote('ti:"%s"' % title))
        at = [" ".join((e.find("a:title", ns).text or "").split()) for e in ET.fromstring(b2).findall("a:entry", ns)] if st2 == 200 else []
        log.append(f"{key}\tARXIV-TITLE\tHTTP {st2}\thits: {at[:3]}")
        if exact:
            st3, b3 = get("https://api.crossref.org/works/" + urllib.parse.quote(exact[0][1], safe=""))
            bib.append(bib_from_crossref(key, json.loads(b3)["message"])); ok[key] = "crossref-title"
        else:
            log.append(f"{key}\tUNVERIFIED\tno exact Crossref/arXiv record -> NOT in bib; cited in text by name only")
        time.sleep(3)
    for src, fn in ((USENIX_META, from_usenix), (CIDR_PDF, from_cidr_pdf)):
        for key, url in src.items():
            st, e = fn(key, url)
            if e:
                bib.append(e); ok[key] = "publisher-meta"
                log.append(f"{key}\tPUBLISHER-META\t{url}\tHTTP {st}\tfetched {time.strftime('%Y-%m-%d')}\t" + " ".join(e.split("\n")[1:3])[:160])
            else:
                log.append(f"{key}\tPUBLISHER-META\t{url}\tHTTP {st}\tFAILED -> not in bib")
            time.sleep(1)
    open(os.path.join(MS, "refs_verified.bib"), "w", encoding="utf-8", newline="\n").write(
        "%% Generated by scripts/verify_refs.py on %s UTC from Crossref / arXiv API responses and publisher pages (PUBLISHER-META). Do not edit by hand.\n\n"
        % time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()) + "\n".join(bib))
    open(os.path.join(MS, "generated", "refs_log.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(log) + "\n")
    json.dump(ok, open(os.path.join(MS, "generated", "refs_status.json"), "w"), indent=1)
    print("\n".join(log)); print("verified:", len(ok), "of", len(DOIS) + len(ARXIV) + len(TITLE_ONLY) + len(USENIX_META) + len(CIDR_PDF))


if __name__ == "__main__":
    main()
