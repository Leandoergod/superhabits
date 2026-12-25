# -*- coding: utf-8 -*-
"""Test battery of quote_check.py.

Run:  python test_quote_check.py       (from any folder)

NO NETWORK. Exactly one seam is replaced - the function `quote_check.fetch`; everything else (HTML
stripping, normalization, difflib, the aggregate scale) runs as shipped on the local pages of
`fixtures/`. A battery that goes to the internet would, without a network, get ERR everywhere and
check NOTHING. `fetch` itself is tested in section 12 with a replaced `urlopen`.

Sections 0-9 cover the behaviour of the script, sections 10-14 the extra pages, the content sniffing,
the download seam, the help table and the process exit code. The mutants that every section has to
catch are listed in quote_check.mutations.json.

The pages are checked for integrity by checks of their own (0.x): if somebody edits a page, the
battery says so directly instead of staying green by construction.

The texts that the battery feeds to the script are Russian on purpose: Russian yo/ye, typographic
quotation marks and cp1251 pages are what the script has to handle. They all live between the two
marker lines below; nothing else in this file is Russian.
"""
import io
import os
import sys
import time
import shutil
import tempfile
import contextlib
import subprocess
import importlib.util

sys.stdout.reconfigure(encoding="utf-8")

# The module is taken from the folder of the battery, so that a mutated copy tests itself.
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "quote_check.py")
FIX = os.path.join(HERE, "fixtures")

os.environ.pop("QUOTE_CLOSEST_MAX_KB", None)      # the checks below rely on the default


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


qc = load("quote_check_under_test")

# --- test data: begin ---
Q_VERBATIM = "Книгу возвращают в течение десяти дней со дня её получения."
Q_TYPO = "Срок — «десять дней», приём книг по вечерам не ведётся."
Q_OTHER_WORD = "Срок — «восемь дней», приём книг по вечерам не ведётся."
DISTORTED_WORD = "двадцати"
SCRIPT_TEXT = "var junk"
STYLE_TEXT = "color: red"
NOSCRIPT_TEXT = "Включите сценарии"
HUGE_PARAGRAPH = "Страница с длинным описанием парка, ничего похожего на нужную фразу."
LONG_CHAR = "я"
SHORT_TEXT = "короткий текст"
Q_CP1251 = "Осенью сад засыпает: листья лежат на дорожках, а скамейки пусты."
Q_CP1251_ABSENT = "Зимой пруд замерзает, и на лёд выходят дети с коньками."
Q_YO_CAPITAL = "Ёлка стоит во дворе."
Q_YO_SMALL = "Клён растёт у ворот."
Q_YO_REVERSED = "Ежик пьет воду из блюдца."
Q_YO_CASE = "елка стоит во дворе."
Q_ENTITIES = "«Тихий час» — с полудня, кабинет № два – закрыт; \"вход\" & выход открыты."
# --- test data: end ---

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print("%s %s%s" % ("[OK]  " if cond else "[FAIL]", name,
                       "" if cond else "  <- " + detail))


def fx(name):
    with open(os.path.join(FIX, name), "rb") as fh:
        return fh.read()


# ------------------------------------------------------------------ the replaced download layer
HTML = "text/html; charset=utf-8"
ROUTES = {
    "https://ex.test/verbatim":   (200, HTML, "page-verbatim.html"),
    "https://ex.test/distorted":  (200, HTML, "page-distorted.html"),
    "https://ex.test/typography": (200, HTML, "page-typography.html"),
    "https://ex.test/pdf":        (200, "application/pdf", "not-html.pdf"),
    # The same PDF served as text/html: servers do hand files out with a default type. The header
    # cannot be trusted, the magic bytes %PDF- have to recognise it.
    "https://ex.test/pdf-as-html": (200, HTML, "not-html.pdf"),
    # The 404 page CONTAINS the quote word for word. A correct implementation still has to say
    # ERR/3: "the page was not fetched" is neither "found" nor "not found".
    "https://ex.test/404":        (404, HTML, "page-verbatim.html"),
    "https://ex.test/redirect":   (302, HTML, "page-verbatim.html"),
    "https://ex.test/created":    (201, HTML, "page-verbatim.html"),
    "https://ex.test/cp1251":     (200, "text/html", "page-cp1251.html"),
    "https://ex.test/yo":         (200, HTML, "page-yo.html"),
    "https://ex.test/entities":   (200, HTML, "page-entities.html"),
    "https://ex.test/plain":      (200, "text/plain", "page-verbatim.html"),
    "https://ex.test/image":      (200, "image/png", "page-verbatim.html"),
    "https://ex.test/no-type":    (200, "", "page-verbatim.html"),
}


# A big page (about 1.1 MB) for the cap checks 9.x is generated, not stored in fixtures/.
# The quote sits at the very END, outside the window.
def huge_page(with_quote):
    body = "".join("<p>%d: %s</p>" % (i, HUGE_PARAGRAPH) for i in range(12000))
    if with_quote:
        body += "<p>%s</p>" % Q_VERBATIM
    return ("<html><body>%s</body></html>" % body).encode("utf-8")


def fake_fetch(url, timeout=None):
    if url == "https://ex.test/offline":
        raise qc.FetchError("URLError: [Errno 11001] getaddrinfo failed")
    if url == "https://ex.test/huge":
        return 200, HTML, huge_page(with_quote=True)
    if url == "https://ex.test/huge-nomatch":
        return 200, HTML, huge_page(with_quote=False)
    if url not in ROUTES:
        raise AssertionError("the battery asked for an unknown URL: %s" % url)
    status, ctype, fname = ROUTES[url]
    return status, ctype, fx(fname)


real_fetch = qc.fetch
qc.fetch = fake_fetch


def attempt(fn, *args, **kwargs):
    """Call fn; an exception becomes a value, so that it fails a check and not the whole battery."""
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        return "raised %s: %s" % (type(e).__name__, e)


def run(argv, module=None):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = (module or qc).main(argv)
        except SystemExit as e:
            code = e.code
        except Exception as e:
            code = "raised %s: %s" % (type(e).__name__, e)
    return code, buf.getvalue()


tmp = tempfile.mkdtemp(prefix="quote-check-test-")
try:
    # ---------------------------------------------------- 0. INTEGRITY OF THE PAGES
    verb_text = qc.strip_html(qc.decode_best(fx("page-verbatim.html")))
    dist_text = qc.strip_html(qc.decode_best(fx("page-distorted.html")))
    typo_text = qc.strip_html(qc.decode_best(fx("page-typography.html")))
    check("0.1 the verbatim page really contains the quote word for word", Q_VERBATIM in verb_text,
          "the quote is not in the page - all of 1.x would be meaningless")
    check("0.2 the distorted page does NOT contain the quote", Q_VERBATIM not in dist_text)
    check("0.3 the typography page does NOT contain the quote word for word",
          Q_TYPO not in typo_text, "otherwise 3.1 would check VERBATIM, not NORMALIZED")
    check("0.4 the typography page matches AFTER normalization",
          qc.normalize(Q_TYPO) in qc.normalize(typo_text),
          "normalize(quote)=%r" % qc.normalize(Q_TYPO))
    check("0.5 <script> is cut out (its text did not reach the search)",
          SCRIPT_TEXT not in verb_text)
    check("0.6 the PDF file starts with the magic bytes %PDF-", fx("not-html.pdf")[:5] == b"%PDF-")

    # ------------------------------------------------------------ 1. HAPPY PATH
    rc_v, out_v = run(["-u", "https://ex.test/verbatim", "-q", Q_VERBATIM])
    check("1.1 a word-for-word quote -> VERBATIM, exit 0",
          rc_v == 0 and "VERBATIM" in out_v, "rc=%s out=%r" % (rc_v, out_v))
    check("1.2 the last line names the aggregate code", "aggregate code 0" in out_v,
          "out=%r" % out_v)

    # -------------------------------------------------------- 2. NOT FOUND (1)
    rc_d, out_d = run(["-u", "https://ex.test/distorted", "-q", Q_VERBATIM])
    check("2.1 a distorted quote -> NOT FOUND, exit 1",
          rc_d == 1 and "NOT FOUND" in out_d, "rc=%s out=%r" % (rc_d, out_d))
    check("2.2 DISCRIMINATOR: the verbatim and the distorted page give DIFFERENT codes",
          (rc_v, "VERBATIM" in out_v) != (rc_d, "VERBATIM" in out_d),
          "both gave the same - the check tells nothing apart")
    check("2.3 NOT FOUND prints the closest fragment",
          "closest fragment" in out_d and DISTORTED_WORD in out_d, "out=%r" % out_d)

    # ------------------------------------------------------ 3. NORMALIZED (2)
    rc_t, out_t = run(["-u", "https://ex.test/typography", "-q", Q_TYPO])
    check("3.1 only typography differs -> NORMALIZED, exit 2",
          rc_t == 2 and "NORMALIZED" in out_t, "rc=%s out=%r" % (rc_t, out_t))
    check("3.2 NORMALIZED did not degrade into VERBATIM", "VERBATIM" not in out_t,
          "out=%r" % out_t)
    rc_w, out_w = run(["-u", "https://ex.test/typography", "-q", Q_OTHER_WORD])
    check("3.3 normalization does NOT swallow everything: another word -> NOT FOUND, exit 1",
          rc_w == 1 and "NOT FOUND" in out_w,
          "rc=%s out=%r (2 would mean that normalize erases meaning)" % (rc_w, out_w))

    # --------------------------------------------- 4. "NOT CHECKED" (ERR = 3)
    rc_404, out_404 = run(["-u", "https://ex.test/404", "-q", Q_VERBATIM])
    check("4.1 HTTP 404 -> ERR, exit 3 (not 0 and not 1)",
          rc_404 == 3 and "ERR" in out_404 and "404" in out_404,
          "rc=%s out=%r" % (rc_404, out_404))
    check("4.2 DISCRIMINATOR 404: the same bytes gave 0 with status 200 and give 3 with 404",
          rc_v == 0 and rc_404 == 3,
          "the status check is gone - a 404 reads as a successful check")
    rc_off, out_off = run(["-u", "https://ex.test/offline", "-q", Q_VERBATIM])
    check("4.3 a network failure -> ERR, exit 3", rc_off == 3 and "network/timeout" in out_off,
          "rc=%s out=%r" % (rc_off, out_off))
    rc_pdf, out_pdf = run(["-u", "https://ex.test/pdf", "-q", Q_VERBATIM])
    check("4.4 a PDF -> UNSUPPORTED, exit 3 (although the quote IS in its bytes)",
          rc_pdf == 3 and "UNSUPPORTED" in out_pdf, "rc=%s out=%r" % (rc_pdf, out_pdf))
    rc_ph, out_ph = run(["-u", "https://ex.test/pdf-as-html", "-q", Q_VERBATIM])
    check("4.5 a PDF served as text/html -> UNSUPPORTED, exit 3 (magic bytes outrank the header)",
          rc_ph == 3 and "UNSUPPORTED" in out_ph,
          "rc=%s out=%r (the header was taken at its word)" % (rc_ph, out_ph))

    # ------------------------------------------- 5. AGGREGATE SCALE  0 < 2 < 3 < 1
    check("5.1 unit: aggregate([0,2]) = 2", qc.aggregate([0, 2]) == 2)
    check("5.2 unit: aggregate([2,1]) = 1 (NOT 2)", qc.aggregate([2, 1]) == 1,
          "got %s - the scale slid to the natural order" % qc.aggregate([2, 1]))
    check("5.3 unit: aggregate([3,1]) = 1 (not found is heavier than not checked)",
          qc.aggregate([3, 1]) == 1, "got %s" % qc.aggregate([3, 1]))
    check("5.4 unit: aggregate([0,3]) = 3", qc.aggregate([0, 3]) == 3)
    check("5.5 unit: aggregate([0,0]) = 0", qc.aggregate([0, 0]) == 0)
    check("5.6 unit: aggregate([]) = 3 (nothing to check = not checked)",
          attempt(qc.aggregate, []) == 3, "got %s" % attempt(qc.aggregate, []))

    rc_m1, out_m1 = run(["-u", "https://ex.test/typography", "-q", Q_TYPO,
                         "-u", "https://ex.test/distorted", "-q", Q_VERBATIM])
    check("5.7 e2e: NORMALIZED(2) + NOT FOUND(1) -> aggregate 1",
          rc_m1 == 1 and "NORMALIZED" in out_m1 and "NOT FOUND" in out_m1,
          "rc=%s out=%r" % (rc_m1, out_m1))
    rc_m2, out_m2 = run(["-u", "https://ex.test/404", "-q", Q_VERBATIM,
                         "-u", "https://ex.test/distorted", "-q", Q_VERBATIM])
    check("5.8 e2e: ERR(3) + NOT FOUND(1) -> aggregate 1", rc_m2 == 1,
          "rc=%s out=%r" % (rc_m2, out_m2))
    rc_m3, out_m3 = run(["-u", "https://ex.test/verbatim", "-q", Q_VERBATIM,
                         "-u", "https://ex.test/404", "-q", Q_VERBATIM])
    check("5.9 e2e: VERBATIM(0) + ERR(3) -> aggregate 3", rc_m3 == 3,
          "rc=%s out=%r" % (rc_m3, out_m3))
    rc_m4, _ = run(["-u", "https://ex.test/verbatim", "-q", Q_VERBATIM,
                    "-u", "https://ex.test/typography", "-q", Q_TYPO])
    check("5.10 e2e: VERBATIM(0) + NORMALIZED(2) -> aggregate 2", rc_m4 == 2, "rc=%s" % rc_m4)

    check("5.11 unit: aggregate([2,3]) = 3 (not checked is heavier than any match)",
          qc.aggregate([2, 3]) == 3, "got %s" % qc.aggregate([2, 3]))
    check("5.12 unit: a code outside the scale is not a success", qc.aggregate([0, 99]) == 99,
          "got %s" % qc.aggregate([0, 99]))

    # ------------------------------------------------------- 6. SAVING WITH -o
    outdir = os.path.join(tmp, "saved")
    rc_s, out_s = run(["-u", "https://ex.test/verbatim", "-q", Q_VERBATIM, "-o", outdir])
    html_p, txt_p = os.path.join(outdir, "1.html"), os.path.join(outdir, "1.txt")
    check("6.1 -o saves <N>.html and <N>.txt",
          rc_s == 0 and os.path.isfile(html_p) and os.path.isfile(txt_p),
          "rc=%s html=%s txt=%s" % (rc_s, os.path.isfile(html_p), os.path.isfile(txt_p)))
    saved = open(txt_p, encoding="utf-8").read() if os.path.isfile(txt_p) else "<p>no file"
    check("6.2 the saved .txt is EXACTLY the searched text (no tags, with the quote)",
          Q_VERBATIM in saved and "<p>" not in saved, "saved=%r" % saved[:120])
    check("6.3 without -o no files are saved (no \"saved\" in the output)",
          "saved:" not in out_v, "out=%r" % out_v)
    saved_html = open(html_p, encoding="utf-8").read() if os.path.isfile(html_p) else ""
    check("6.4 the saved .html is the page as fetched, tags and script included",
          "<p>" in saved_html and SCRIPT_TEXT in saved_html, "saved=%r" % saved_html[:120])
    check("6.5 the output names both saved files",
          out_s.count("saved:") == 2 and "1.html" in out_s and "1.txt" in out_s, "out=%r" % out_s)

    # -------------------------------------------------------- 7. --from-file
    tsv = os.path.join(tmp, "pairs.tsv")
    with open(tsv, "w", encoding="utf-8") as fh:
        fh.write("# a comment is skipped\n")
        fh.write("https://ex.test/verbatim\t%s\n" % Q_VERBATIM)
        fh.write("\n")
        fh.write("https://ex.test/distorted\t%s\n" % Q_VERBATIM)
    rc_f, out_f = run(["--from-file", tsv])
    check("7.1 --from-file: 2 pairs, aggregate 1 (VERBATIM + NOT FOUND)",
          rc_f == 1 and "2 pair" in out_f, "rc=%s out=%r" % (rc_f, out_f))

    bad = os.path.join(tmp, "bad.tsv")
    with open(bad, "w", encoding="utf-8") as fh:
        fh.write("https://ex.test/verbatim without a tab\n")
    rc_bf, out_bf = run(["--from-file", bad])
    check("7.2 a broken tsv -> exit 3 (\"not checked\"), not 2",
          rc_bf == 3 and "ERR" in out_bf,
          "rc=%s out=%r (exit 2 would collide with NORMALIZED)" % (rc_bf, out_bf))

    rc_nf, out_nf = run(["--from-file", os.path.join(tmp, "no-such-file.tsv")])
    check("7.3 the file of pairs is missing -> exit 3", rc_nf == 3,
          "rc=%s out=%r" % (rc_nf, out_nf))

    # A good pair next to the broken line: without it a skipped line leaves no pairs, and that is exit 3 too.
    half = os.path.join(tmp, "half.tsv")
    with open(half, "w", encoding="utf-8") as fh:
        fh.write("https://ex.test/verbatim\t%s\n" % Q_VERBATIM)
        fh.write("https://ex.test/verbatim without a tab\n")
    rc_hf, out_hf = run(["--from-file", half])
    check("7.4 a broken line next to a good pair is named, not skipped -> exit 3",
          rc_hf == 3 and "line 2: no tab" in out_hf, "rc=%s out=%r" % (rc_hf, out_hf))

    # ------------------------------------------------------------- 8. INPUT
    rc_u, out_u = run(["-u", "https://ex.test/verbatim"])
    check("8.1 -u without -q -> exit 3, not a crash", rc_u == 3 and "pairs" in out_u,
          "rc=%s out=%r" % (rc_u, out_u))
    # One -q for two -u: pairing by position alone would drop the second URL and report a clean 0.
    rc_m, out_m = run(["-u", "https://ex.test/verbatim", "-u", "https://ex.test/distorted", "-q", Q_VERBATIM])
    check("8.2 two -u and one -q -> exit 3, the extra URL is not dropped",
          rc_m == 3 and "got 2 URL(s) and 1 quote(s)" in out_m, "rc=%s out=%r" % (rc_m, out_m))
    rc_e, out_e = run([])
    check("8.3 no arguments -> exit 3", rc_e == 3 and "no pairs" in out_e,
          "rc=%s out=%r" % (rc_e, out_e))

    # ------------------------------- 9. THE CAP OF THE "CLOSEST FRAGMENT" WINDOW
    # The cap cuts the WINDOW OF THE HINT, not the verdict, and has to say so out loud.
    long_text = LONG_CHAR * 300_000
    win, capped, total, wlen = qc.scan_window(long_text, max_kb=100)
    check("9.1 scan_window cuts a long text to the cap and reports the cut",
          capped and wlen == 100 * 1024 and len(win) == 100 * 1024 and total == 300_000,
          "capped=%s wlen=%s total=%s" % (capped, wlen, total))
    win2, capped2, _, _ = qc.scan_window(SHORT_TEXT, max_kb=100)
    check("9.2 discriminator: a short text is not cut",
          not capped2 and win2 == SHORT_TEXT, "capped=%s" % capped2)
    win3, capped3, _, _ = qc.scan_window(long_text, max_kb=0)
    check("9.3 cap 0 = switched off (no cut)", not capped3 and len(win3) == 300_000,
          "capped=%s len=%s" % (capped3, len(win3)))

    # CPU time, not wall-clock time: a busy machine must not turn this check red.
    t0 = time.process_time()
    rc_h, out_h = run(["-u", "https://ex.test/huge-nomatch", "-q", Q_VERBATIM])
    dt_capped = time.process_time() - t0
    check("9.4 a big page without the quote -> NOT FOUND(1), and the output SAYS it was truncated",
          rc_h == 1 and "TRUNCATED" in out_h and "QUOTE_CLOSEST_MAX_KB" in out_h,
          "rc=%s out=%r - a silent cut reads as \"searched everywhere\"" % (rc_h, out_h[:400]))
    check("9.5 discriminator: no word TRUNCATED on a small page",
          "TRUNCATED" not in out_w, "a small page was declared truncated")
    rc_hq = run(["-u", "https://ex.test/huge", "-q", Q_VERBATIM])[0]
    check("9.6 the cap does NOT change the verdict: a quote OUTSIDE the window is still VERBATIM",
          rc_hq == 0, "rc=%s - the cap leaked into the search for the quote itself" % rc_hq)
    check("9.7 a capped run over a 1.1 MB page takes less than 5 s", dt_capped < 5.0,
          "%.2f s" % dt_capped)

    os.environ["QUOTE_CLOSEST_MAX_KB"] = "1"
    qc_env = load("quote_check_env")
    del os.environ["QUOTE_CLOSEST_MAX_KB"]
    check("9.8 the cap is read from the environment, the default is 200",
          qc_env.QUOTE_CLOSEST_MAX_KB == 1 and qc.QUOTE_CLOSEST_MAX_KB == 200,
          "env=%s default=%s" % (qc_env.QUOTE_CLOSEST_MAX_KB, qc.QUOTE_CLOSEST_MAX_KB))

    check("9.9 the cap counts characters, not bytes",
          qc.scan_window(LONG_CHAR * 60 * 1024, max_kb=100)[1] is False,
          "a text of 60 * 1024 two-byte characters was cut by a cap of 100")

    # ---------------------------------------- 10. EXTRA PAGES: cp1251, yo/ye, entities
    rc_cp, out_cp = run(["-u", "https://ex.test/cp1251", "-q", Q_CP1251])
    check("10.1 a cp1251 page -> VERBATIM, exit 0", rc_cp == 0 and "VERBATIM" in out_cp,
          "rc=%s out=%r" % (rc_cp, out_cp))
    rc_ca, _ = run(["-u", "https://ex.test/cp1251", "-q", Q_CP1251_ABSENT])
    check("10.2 discriminator: a quote that is not on the cp1251 page -> exit 1", rc_ca == 1,
          "rc=%s" % rc_ca)
    rc_yc, _ = run(["-u", "https://ex.test/yo", "-q", Q_YO_CAPITAL])
    check("10.3 capital yo against ye -> NORMALIZED, exit 2", rc_yc == 2, "rc=%s" % rc_yc)
    rc_ys, _ = run(["-u", "https://ex.test/yo", "-q", Q_YO_SMALL])
    check("10.4 small yo against ye -> NORMALIZED, exit 2", rc_ys == 2, "rc=%s" % rc_ys)
    rc_yr, _ = run(["-u", "https://ex.test/yo", "-q", Q_YO_REVERSED])
    check("10.5 ye in the quote against yo on the page -> NORMALIZED, exit 2", rc_yr == 2,
          "rc=%s" % rc_yr)
    rc_yk, _ = run(["-u", "https://ex.test/yo", "-q", Q_YO_CASE])
    check("10.6 another case is another quote -> NOT FOUND, exit 1", rc_yk == 1, "rc=%s" % rc_yk)
    rc_en, out_en = run(["-u", "https://ex.test/entities", "-q", Q_ENTITIES])
    check("10.7 the eight HTML entities are decoded -> VERBATIM, exit 0", rc_en == 0,
          "rc=%s out=%r" % (rc_en, out_en))
    check("10.8 <style> and <noscript> are cut out",
          STYLE_TEXT not in verb_text and NOSCRIPT_TEXT not in verb_text, "text=%r" % verb_text)
    check("10.9 every double quotation mark becomes the straight one",
          qc.normalize("«»„“”‟❝❞") == '"' * 8, "got %r" % qc.normalize("«»„“”‟❝❞"))
    check("10.10 every single quotation mark becomes the apostrophe",
          qc.normalize("‘’‚‛‹›") == "'" * 6, "got %r" % qc.normalize("‘’‚‛‹›"))
    check("10.11 every dash becomes the hyphen",
          qc.normalize("−–—―‐‑‒") == "-" * 7, "got %r" % qc.normalize("−–—―‐‑‒"))

    check("10.12 line breaks and runs of spaces in the page collapse into one space",
          qc.strip_html("<p>one\n   two</p>") == "one two",
          "got %r" % qc.strip_html("<p>one\n   two</p>"))

    # ---------------------------------------------- 11. STATUS AND CONTENT SNIFFING
    rc_r, _ = run(["-u", "https://ex.test/redirect", "-q", Q_VERBATIM])
    check("11.1 HTTP 302 that was not followed -> exit 3", rc_r == 3, "rc=%s" % rc_r)
    rc_c, _ = run(["-u", "https://ex.test/created", "-q", Q_VERBATIM])
    check("11.2 any 2xx status is a fetched page", rc_c == 0, "rc=%s" % rc_c)
    rc_p, _ = run(["-u", "https://ex.test/plain", "-q", Q_VERBATIM])
    check("11.3 text/plain can be searched", rc_p == 0, "rc=%s" % rc_p)
    rc_i, out_i = run(["-u", "https://ex.test/image", "-q", Q_VERBATIM])
    check("11.4 a declared non-text type -> UNSUPPORTED, exit 3",
          rc_i == 3 and "UNSUPPORTED" in out_i and "image/png" in out_i,
          "rc=%s out=%r" % (rc_i, out_i))
    rc_nt, _ = run(["-u", "https://ex.test/no-type", "-q", Q_VERBATIM])
    check("11.5 no Content-Type: HTML is recognised by its content", rc_nt == 0, "rc=%s" % rc_nt)
    check("11.6 no Content-Type and no HTML inside -> not HTML",
          qc.looks_html("", b"\x89PNG\r\n") is False)
    check("11.7 an empty quote or an empty page has no closest fragment",
          attempt(qc.closest_fragment, "", "text") == (0.0, "")
          and attempt(qc.closest_fragment, "quote", "") == (0.0, ""))
    frag = attempt(qc.closest_fragment, "bbbb", "a" * 50 + "bbbb" + "c" * 50, context=10)
    check("11.8 the closest fragment is the best match with the context on both sides",
          isinstance(frag, tuple) and frag[0] == 1.0 and frag[1] == "a" * 10 + "bbbb" + "c" * 10,
          "got %r" % (frag,))

    # ---------------------------------------------- 12. THE DOWNLOAD SEAM ITSELF
    class FakeResponse(io.BytesIO):
        status = 200
        headers = {"Content-Type": "text/html"}

    seen = {}

    def opener(result):
        def fake_urlopen(req, timeout=None):
            seen["agent"], seen["timeout"] = req.get_header("User-agent"), timeout
            if isinstance(result, Exception):
                raise result
            return result
        return fake_urlopen

    real_urlopen = qc.urllib.request.urlopen
    try:
        qc.urllib.request.urlopen = opener(FakeResponse(b"<html>body</html>"))
        got = attempt(real_fetch, "https://ex.test/x", timeout=7)
        check("12.1 fetch returns the status, the type and the bytes",
              got == (200, "text/html", b"<html>body</html>"), "got %r" % (got,))
        check("12.2 fetch passes the timeout and a browser User-Agent",
              seen.get("timeout") == 7 and str(seen.get("agent")).startswith("Mozilla/5.0"),
              "seen=%r" % seen)
        qc.urllib.request.urlopen = opener(qc.urllib.error.HTTPError(
            "https://ex.test/x", 404, "Not Found", {"Content-Type": "text/html"},
            io.BytesIO(b"gone")))
        got = attempt(real_fetch, "https://ex.test/x")
        check("12.3 an HTTP error is returned with its code, not raised",
              got == (404, "text/html", b"gone"), "got %r" % (got,))
        qc.urllib.request.urlopen = opener(TimeoutError("timed out"))
        got = attempt(real_fetch, "https://ex.test/x")
        check("12.4 a timeout becomes FetchError with the reason",
              got == "raised FetchError: TimeoutError: timed out", "got %r" % (got,))
        got = attempt(real_fetch, "ex.test/x")
        check("12.5 an address without a scheme becomes FetchError, not a crash",
              str(got).startswith("raised FetchError: ValueError"), "got %r" % (got,))

        class NoStatus(FakeResponse):
            status = None

            def getcode(self):
                return None

        qc.urllib.request.urlopen = opener(NoStatus(b"x"))
        got = attempt(real_fetch, "file:///x")
        check("12.6 an answer without an HTTP status becomes FetchError",
              got == "raised FetchError: no HTTP status: only http and https addresses can be checked",
              "got %r" % (got,))
        blank = [qc.check_pair("https://ex.test/verbatim", q)["verdict"] for q in ("", "  ")]
        check("12.7 an empty quote is not checked -> ERR", blank == ["ERR", "ERR"], "got %r" % (blank,))
    finally:
        qc.urllib.request.urlopen = real_urlopen

    # ---------------------------------------------- 13. THE HELP TABLE
    rc_help, out_help = run(["--help"])
    missing = [v for v, c in (("VERBATIM", 0), ("NORMALIZED", 2), ("NOT FOUND", 1), ("ERR", 3),
                              ("UNSUPPORTED", 3))
               if not any(ln.startswith("  %-11s  %d  " % (v, c)) for ln in out_help.split("\n"))]
    check("13.1 --help prints the five verdicts with their codes", rc_help == 0 and not missing,
          "rc=%s missing=%s" % (rc_help, missing))

    # ---------------------------------------------- 14. BAD INPUT NEVER BORROWS THE CODE OF A VERDICT
    # argparse exits with 2 on its own, and 2 means NORMALIZED here; a crash exits with 1 = NOT FOUND.
    pair = ["-u", "https://ex.test/verbatim", "-q", Q_VERBATIM]
    codes = [run(pair + extra)[0] for extra in (["--timeout", "abc"], ["--no-such-option"])]
    codes.append(run(["-u", "https://ex.test/verbatim", "-q", "-word"])[0])
    check("14.1 a wrong argument -> exit 3, not 2", codes == [3, 3, 3], "got %r" % (codes,))
    os.environ["QUOTE_CLOSEST_MAX_KB"] = "abc"
    try:
        bad_env = attempt(load, "quote_check_bad_env")
    finally:
        del os.environ["QUOTE_CLOSEST_MAX_KB"]
    if not isinstance(bad_env, str):
        bad_env.fetch = fake_fetch               # a mutant without the check must not reach the network
    rc_env, out_env = (bad_env, "") if isinstance(bad_env, str) else run(pair, bad_env)
    check("14.2 QUOTE_CLOSEST_MAX_KB that is not a number -> ERR, exit 3",
          rc_env == 3 and "QUOTE_CLOSEST_MAX_KB" in out_env, "rc=%s out=%r" % (rc_env, out_env))
    rc_o, out_o = run(pair + ["-o", tsv])        # a file is in the place of the folder
    check("14.3 -o that cannot be written -> ERR, exit 3", rc_o == 3 and "ERR" in out_o,
          "rc=%s out=%r" % (rc_o, out_o))
    unseen = [qc.check_pair("https://ex.test/verbatim", q)["verdict"] for q in ("\u200b", "\ufeff ")]
    check("14.4 a quote of invisible characters is not checked -> ERR", unseen == ["ERR", "ERR"],
          "got %r" % (unseen,))

    # ---------------------------------------------- 15. THE PROCESS
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run([sys.executable, SCRIPT], capture_output=True, env=env, timeout=60)
    check("15.1 the process exit code is the code of main()", proc.returncode == 3,
          "returncode=%s" % proc.returncode)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\nTOTAL: %d/%d" % (len(PASS), len(PASS) + len(FAIL)))
if not (PASS or FAIL):
    # zero inspected checks mean "could not check", not "clean"
    print("COULD NOT CHECK: 0 checks inspected - the battery ran nothing")
    sys.exit(2)
if FAIL:
    print("FAILED: %s" % ", ".join(FAIL))
sys.exit(1 if FAIL else 0)
