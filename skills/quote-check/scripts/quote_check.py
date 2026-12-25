#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""quote_check.py - check that a quote really is on the page it is attributed to.

It only READS the network, and writes only into the `-o` folder (the saved html/txt are the proof
of what was fetched). Nothing else on disk is touched.

WHY. A quote in quotation marks is a promise: these exact words are in the source. When the text is
written by an AI agent, the promise is easy to break - words get reordered, a number changes, a
sentence is invented. This script does the comparison mechanically: it fetches the page itself,
extracts the text itself and prints a verdict for every "URL x quote" pair.

WHY HTTP STATUS CODES MATTER. A 404 page is ordinary text in which the quote is, naturally, absent.
Judged as text it would say "not found" when the honest answer is "not checked". So every response
other than 2xx gets a verdict of its own.

THE VERDICTS, their exit codes and their meaning are printed by `--help` (constant HELP_TABLE below).

The aggregate code for several pairs is the WORST one on the scale 0 < 2 < 3 < 1. "Not found" (1)
ranks ABOVE "not checked" (3) on purpose: a proven absence of the quote is a heavier fact than a
failed check. "Not checked" (3) in turn is strictly worse than any match (0 and 2), so that an
unreachable page never reads as success.

Usage:
  python quote_check.py -u <URL> -q "<quote>"
  python quote_check.py -u <URL1> -q "<quote1>" -u <URL2> -q "<quote2>"   # paired by position
  python quote_check.py --from-file pairs.tsv                             # URL<TAB>quote
  python quote_check.py -u <URL> -q "<quote>" -o saved                    # keep the html/txt

Environment: `QUOTE_CLOSEST_MAX_KB` (default 200) is the search window for the HINT "closest
fragment" printed with NOT FOUND. A text longer than the window is cut for that search, and the note
says so; the verdict itself is always taken on the full text. `0` switches the cap off.

With `-o`, pair number N is saved as `<N>.html` (the page as fetched) and `<N>.txt` (after
`strip_html` - exactly the text that was searched). Without `-o` no files are saved.
"""
import argparse
import difflib
import os
import re
import sys
import urllib.error
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:      # a stdout replaced by a test has no reconfigure
    pass

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

TIMEOUT = 20            # seconds

# Cap on the search window for the CLOSEST FRAGMENT. That search slides a difflib window over the
# text, so it is linear in its length: on a 1.1 MB page it took 13.1 s for a 310-character quote.
# The cap touches ONLY the hint. The verdict (VERBATIM / NORMALIZED / NOT FOUND) is computed on the
# FULL text. The cut is reported out loud: a silent one would read as "searched everywhere, nothing
# there", which is worse than a slow answer.
# The unit is 1024 characters, not bytes: close enough for sizing a window.
QUOTE_CLOSEST_MAX_KB, ENV_ERROR = 200, ""
try:
    QUOTE_CLOSEST_MAX_KB = int(os.environ.get("QUOTE_CLOSEST_MAX_KB", "200"))
except ValueError as _e:                         # a crash would exit with 1 = NOT FOUND; main returns 3
    ENV_ERROR = "QUOTE_CLOSEST_MAX_KB: %s" % _e

# Exit codes per pair.
EXIT_VERBATIM = 0
EXIT_NOT_FOUND = 1
EXIT_NORMALIZED = 2
EXIT_ERR = 3

# Order of severity: 0 < 2 < 3 < 1. The higher the rank, the worse.
SEVERITY = {EXIT_VERBATIM: 0, EXIT_NORMALIZED: 1, EXIT_ERR: 2, EXIT_NOT_FOUND: 3}

HELP_TABLE = """\
verdicts and exit codes:
  verdict      exit  meaning
  VERBATIM     0     found word for word: it may be quoted as is
  NORMALIZED   2     matches only after normalization (spaces, quotation marks, dashes, Russian yo/ye): paraphrase it, do not quote it
  NOT FOUND    1     the page was fetched and the quote is not in it (the closest fragment is printed)
  ERR          3     the page was NOT fetched: network, timeout, any HTTP status other than 2xx (404 included)
                     also: an empty quote, an address without http:// or https://, a file that -o could not write
  UNSUPPORTED  3     the response is neither HTML nor plain text (a PDF, for example): it cannot be parsed

several pairs: the exit code is the worst one on the scale 0 < 2 < 3 < 1.
wrong input (unpaired -u/-q, unreadable --from-file, an unknown option, a malformed value of an option or
of the variable below) prints ERR and exits with 3, with no verdict table.

environment:
  QUOTE_CLOSEST_MAX_KB  search window for the closest fragment, in units of 1024 characters
                        (default 200, 0 = no cap); it never changes the verdict
"""


class FetchError(Exception):
    """The page could not be fetched at all: network, DNS, timeout, refused connection."""


# Normalization runs along exactly four axes: whitespace, quotation marks, dashes, Russian yo/ye.
# Case is NOT touched: "Days" and "days" are different quotes, that is not typography.
_QUOTES_DOUBLE = "«»„“”‟❝❞«»"
_QUOTES_SINGLE = "‘’‚‛‹›"
_DASHES = "−–—―‐‑‒"
_TRANS = {}
for _ch in _QUOTES_DOUBLE:
    _TRANS[ord(_ch)] = '"'
for _ch in _QUOTES_SINGLE:
    _TRANS[ord(_ch)] = "'"
for _ch in _DASHES:
    _TRANS[ord(_ch)] = "-"
_TRANS[ord("ё")] = "е"
_TRANS[ord("Ё")] = "Е"


def normalize(s: str) -> str:
    """Bring a text to a comparable form along the four axes. Does NOT change case or words."""
    return re.sub(r"\s+", " ", s.translate(_TRANS)).strip()


def decode_best(raw: bytes) -> str:
    """utf-8 or cp1251: pick the variant with fewer replacement characters."""
    utf = raw.decode("utf-8", errors="replace")
    cp = raw.decode("cp1251", errors="replace")
    return cp if cp.count("�") < utf.count("�") else utf


def strip_html(html: str) -> str:
    """The text of a page: scripts, styles and tags out, eight entities decoded, spaces collapsed."""
    html = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    for ent, ch in (("&nbsp;", " "), ("&laquo;", "«"), ("&raquo;", "»"),
                    ("&quot;", '"'), ("&amp;", "&"), ("&#8470;", "№"),
                    ("&mdash;", "—"), ("&ndash;", "–")):
        text = text.replace(ent, ch)
    return re.sub(r"\s+", " ", text).strip()


def fetch(url, timeout=TIMEOUT):
    """Download. Returns (status, content_type, raw_bytes); raises FetchError when the network fails.

    A separate function on purpose: it is the only seam with the outside world, and the test battery
    replaces exactly this function. An HTTP status other than 2xx (404 included) is NOT a network
    failure: the code is returned to the caller and classified there.
    """
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", None) or resp.getcode()
            ctype = (resp.headers.get("Content-Type") or "") if resp.headers else ""
            raw = resp.read()
    except urllib.error.HTTPError as e:
        # The page did answer, but with an error code: 404, 403, 500...
        ctype = (e.headers.get("Content-Type") or "") if getattr(e, "headers", None) else ""
        try:
            raw = e.read()
        except Exception:
            raw = b""
        return e.code, ctype, raw
    except Exception as e:                       # URLError, socket.timeout, ssl, DNS...
        raise FetchError("%s: %s" % (type(e).__name__, e))
    if status is None:                           # file:, data: and the like answer without a status
        raise FetchError("no HTTP status: only http and https addresses can be checked")
    return status, ctype, raw


def looks_html(ctype: str, raw: bytes) -> bool:
    """Is it HTML? Magic bytes outrank the header: a PDF served as text/html is still a PDF."""
    if raw[:5] == b"%PDF-":
        return False
    ct = (ctype or "").lower()
    if "html" in ct or "xhtml" in ct:
        return True
    if ct and ("text/plain" in ct or ct.startswith("text/")):
        # plain text can be searched: strip_html has nothing to remove there
        return True
    if ct:
        return False                              # a declared non-text type
    head = raw[:2048].lower()                     # no header - sniff the content
    return b"<html" in head or b"<!doctype html" in head or b"<body" in head


def scan_window(text, max_kb=None):
    """Window for the closest-fragment search: (window text, cut?, total chars, window chars).

    The cap is `QUOTE_CLOSEST_MAX_KB` (environment); `max_kb <= 0` switches it off. The verdict does
    NOT depend on the window: only the hint "closest fragment" is searched in it.
    """
    limit_kb = QUOTE_CLOSEST_MAX_KB if max_kb is None else max_kb
    limit = limit_kb * 1024
    if limit <= 0 or len(text) <= limit:
        return text, False, len(text), len(text)
    return text[:limit], True, len(text), limit


def closest_fragment(quote: str, text: str, context: int = 60):
    """The fragment of the text closest to the quote by difflib, and its ratio. For NOT FOUND.

    The window cap is applied by the caller (`scan_window` in `check_pair`), so that the cut reaches
    the output: this function searches exactly the text it is given.
    """
    if not quote or not text:
        return 0.0, ""
    win = len(quote)
    step = max(1, win // 4)
    sm = difflib.SequenceMatcher(autojunk=False)
    sm.set_seq2(quote)
    best_ratio, best_start = 0.0, 0
    last = max(1, len(text) - win + 1)
    for start in range(0, last, step):
        frag = text[start:start + win]
        sm.set_seq1(frag)
        if sm.real_quick_ratio() <= best_ratio or sm.quick_ratio() <= best_ratio:
            continue
        r = sm.ratio()
        if r > best_ratio:
            best_ratio, best_start = r, start
    lo = max(0, best_start - context)
    hi = min(len(text), best_start + win + context)
    return best_ratio, text[lo:hi]


def check_pair(url, quote, outdir=None, index=1, timeout=TIMEOUT, context=60):
    """Check one pair. Returns a dict: verdict, code, note, ratio, fragment, files."""
    res = {"index": index, "url": url, "quote": quote, "ratio": None,
           "fragment": "", "files": [], "truncated": False}
    # An empty string is "in" any page, and nobody can see a quote made of invisible characters.
    if not any(c.isprintable() and not c.isspace() for c in quote):
        res.update(verdict="ERR", code=EXIT_ERR, note="the quote is empty: nothing to check")
        return res
    try:
        status, ctype, raw = fetch(url, timeout=timeout)
    except FetchError as e:
        res.update(verdict="ERR", code=EXIT_ERR, note="network/timeout: %s" % e)
        return res

    if not (200 <= int(status) < 300):
        res.update(verdict="ERR", code=EXIT_ERR,
                   note="HTTP %s - the page was not fetched (this is NOT \"not found\")" % status)
        return res

    if not looks_html(ctype, raw):
        res.update(verdict="UNSUPPORTED", code=EXIT_ERR,
                   note="not HTML (Content-Type: %s)" % (ctype.strip() or "not given"))
        return res

    html = decode_best(raw)
    text = strip_html(html)

    if outdir:
        html_path = os.path.join(outdir, "%d.html" % index)
        txt_path = os.path.join(outdir, "%d.txt" % index)
        try:
            os.makedirs(outdir, exist_ok=True)
            with open(html_path, "w", encoding="utf-8") as fh:
                fh.write(html)
            with open(txt_path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as e:                     # a crash would exit with 1 = NOT FOUND
            res.update(verdict="ERR", code=EXIT_ERR,
                       note="-o could not be written, the quote was not checked: %s" % e)
            return res
        res["files"] = [html_path, txt_path]

    if quote in text:
        res.update(verdict="VERBATIM", code=EXIT_VERBATIM, note="found word for word")
        return res

    if normalize(quote) and normalize(quote) in normalize(text):
        res.update(verdict="NORMALIZED", code=EXIT_NORMALIZED,
                   note="matches only after normalization - paraphrase it, do NOT quote it")
        return res

    window, capped, total_chars, win_chars = scan_window(text)
    ratio, frag = closest_fragment(quote, window, context=context)
    note = "not on the page word for word; closest fragment ratio %.2f" % ratio
    if capped:
        note += (" - TRUNCATED: the closest fragment was searched in the first %d of %d thousand "
                 "characters (cap QUOTE_CLOSEST_MAX_KB=%d), NOT beyond them; the NOT FOUND verdict "
                 "itself was taken on the FULL text"
                 % (win_chars // 1024, total_chars // 1024, QUOTE_CLOSEST_MAX_KB))
    res.update(verdict="NOT FOUND", code=EXIT_NOT_FOUND, note=note,
               ratio=ratio, fragment=frag, truncated=capped)
    return res


def read_pairs_file(path):
    """pairs.tsv: `URL<TAB>quote`. Empty lines and lines starting with # are skipped."""
    pairs = []
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.rstrip("\n").rstrip("\r")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if "\t" not in line:
                raise ValueError("line %d: no tab (expected URL<TAB>quote)" % lineno)
            url, quote = line.split("\t", 1)
            pairs.append((url.strip(), quote.strip()))
    return pairs


def print_table(results):
    head = ("#", "VERDICT", "exit", "URL", "note")
    rows = [(str(r["index"]), r["verdict"], str(r["code"]), r["url"], r["note"])
            for r in results]
    widths = [max(len(head[i]), max((len(row[i]) for row in rows), default=0))
              for i in range(4)]
    fmt = "%-*s  %-*s  %-*s  %-*s  %s"
    print(fmt % (widths[0], head[0], widths[1], head[1], widths[2], head[2],
                 widths[3], head[3], head[4]))
    for row in rows:
        print(fmt % (widths[0], row[0], widths[1], row[1], widths[2], row[2],
                     widths[3], row[3], row[4]))
    for r in results:
        if r["fragment"]:
            print("\n[%d] closest fragment (ratio %.2f)%s:\n    ...%s..."
                  % (r["index"], r["ratio"],
                     " - SEARCHED IN A TRUNCATED WINDOW, see the note" if r.get("truncated") else "",
                     r["fragment"]))
        for path in r["files"]:
            print("[%d] saved: %s" % (r["index"], path))


def aggregate(codes):
    """The worst code on the scale 0 < 2 < 3 < 1 (see the top). An empty list -> 3 ("not checked")."""
    if not codes:
        return EXIT_ERR
    return max(codes, key=lambda c: SEVERITY.get(c, SEVERITY[EXIT_ERR]))


class ArgParser(argparse.ArgumentParser):
    """A wrong argument exits with 3 = "not checked": argparse's own code 2 means NORMALIZED here."""

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(EXIT_ERR, "ERR: %s\n" % message)


def main(argv=None):
    ap = ArgParser(
        prog="quote_check.py",
        description="Check quotes against the pages they are attributed to.",
        epilog=HELP_TABLE, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-u", "--url", action="append", default=[],
                    help="URL of the source (repeatable; paired with -q by position)")
    ap.add_argument("-q", "--quote", action="append", default=[],
                    help="the quote to check word for word (repeatable)")
    ap.add_argument("--from-file", help="file of pairs: URL<TAB>quote on every line")
    ap.add_argument("-o", "--outdir", help="folder to save <N>.html and <N>.txt into")
    ap.add_argument("--timeout", type=int, default=TIMEOUT, help="download timeout, seconds")
    ap.add_argument("--context", type=int, default=60,
                    help="characters of context around the closest fragment")
    args = ap.parse_args(argv)
    if ENV_ERROR:
        print("ERR: %s" % ENV_ERROR)
        return EXIT_ERR

    pairs = []
    if args.from_file:
        try:
            pairs.extend(read_pairs_file(args.from_file))
        except (OSError, ValueError) as e:
            # An INPUT error, not a verdict on a quote. Return 3 = "not checked":
            # not ap.error(): it leaves through SystemExit and prints to stderr.
            print("ERR: --from-file: %s" % e)
            return EXIT_ERR
    if len(args.url) != len(args.quote):
        print("ERR: -u and -q must come in pairs: got %d URL(s) and %d quote(s)"
              % (len(args.url), len(args.quote)))
        return EXIT_ERR
    pairs.extend(zip(args.url, args.quote))

    if not pairs:
        print("ERR: no pairs given (use -u/-q or --from-file)")
        return EXIT_ERR

    results = []
    for i, (url, quote) in enumerate(pairs, 1):
        results.append(check_pair(url, quote, outdir=args.outdir, index=i,
                                  timeout=args.timeout, context=args.context))
    print_table(results)
    code = aggregate([r["code"] for r in results])
    print("\nTOTAL: %d pair(s) - aggregate code %d (severity scale 0 < 2 < 3 < 1)"
          % (len(results), code))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
