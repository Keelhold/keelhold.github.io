"""Checks every published page before it ships. Run from the site root: python .github/site_check.py

Fails when a page:
  - links to a local file that does not exist, or to a page on its own domain that it does not publish
    (the domain comes from CNAME, or from a <name>.github.io repo name);
  - has no Content-Security-Policy meta tag;
  - carries a long dash, an en dash outside a number or date range ("2–4" and "Jan–Mar" pass), or an arrow that phones draw as an emoji (add U+FE0E after it);
  - loads a script or stylesheet whose integrity hash no longer matches the file;
  - has an inline script whose hash is missing from the page's CSP;
  - no longer matches page-fingerprint.json, when the site publishes one.
"""
import base64, hashlib, html as htmllib, json, os, re, sys, urllib.parse

ROOT = os.path.realpath(os.getcwd())
ARROWS = "\u2197\u2198\u2196\u2199\u2194\u2195\u25b6\u2713\u2714\u26a0"   # drawn as emoji tiles on phones
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"


def stray_en_dash(line):
    """True when an en dash is not inside a number or date range, the only place the house style allows it."""
    line = re.sub(r"&ndash;|&#8211;|&#x2013;", "\u2013", line, flags=re.I)
    side = r"(?:\d|" + MONTH + r")"
    return any(not (re.search(side + r"$", line[:m.start()]) and re.match(side, line[m.end():]))
               for m in re.finditer("\u2013", line))


DATA_SCRIPTS = ("application/ld+json", "application/json", "importmap", "text/plain")
problems = []


def own_host():
    if os.path.exists("CNAME"):
        return open("CNAME").read().strip()
    name = (os.environ.get("GITHUB_REPOSITORY", "") or os.path.basename(ROOT)).split("/")[-1].lower()
    name = name.split("_", 1)[-1]   # local audit clones are named Owner_repo
    return name if name.endswith(".github.io") else ""


HOST = own_host()


def b64(data, alg):
    return base64.b64encode(hashlib.new(alg, data).digest()).decode()


def pages():
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x not in ("node_modules", "vendor")]
        for f in files:
            if f.endswith(".html"):
                yield os.path.join(d, f)


def resolve(p, page):
    """The file a site path points to, or None when it is missing or outside the site."""
    target = os.path.join(ROOT, p.lstrip("/")) if p.startswith("/") else os.path.join(os.path.dirname(page), p)
    target = os.path.realpath(target)
    if not (target == ROOT or target.startswith(ROOT + os.sep)):
        return None
    for t in (os.path.join(target, "index.html"), target, target + ".html"):   # Pages serves /help as help.html
        if os.path.isfile(t):
            return t
    return None


def directive(csp, *names):
    """The first named CSP directive that is set; browsers fall back script-src-elem, script-src, default-src."""
    for name in names:
        m = re.search(r"(?:^|;)\s*" + name + r"(\s[^;]*|)(?:;|$)", csp)
        if m:
            return m.group(1)
    return None


def check(path):
    rel = os.path.relpath(path, ROOT).replace("\\", "/")
    bad = lambda msg: problems.append(f"{rel}: {msg}")
    try:
        text = open(path, "rb").read().decode("utf-8")
    except UnicodeDecodeError as e:
        return bad(f"is not valid UTF-8 ({e})")
    live = re.sub(r"<!--.*?-->", "", text, flags=re.S)   # a commented-out tag does nothing
    csp_m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', live)
    if not csp_m:
        bad("no Content-Security-Policy meta tag")
    csp = htmllib.unescape(csp_m.group(1)) if csp_m else ""
    for n, line in enumerate(text.splitlines(), 1):
        if "\u2014" in line or re.search(r"&mdash;|&#8212;|&#x2014;", line, flags=re.I):
            bad(f"long dash on line {n}")
        for ch in ARROWS:
            if re.search(re.escape(ch) + "(?!\ufe0e)", line):
                bad(f"emoji-prone symbol U+{ord(ch):04X} on line {n}")
        if stray_en_dash(line):
            bad(f"en dash outside a number or date range on line {n}")
    code_free = re.sub(r"<pre\b.*?</pre>", "", live, flags=re.S)   # samples in <pre> are for the reader to copy
    urls = [u for _, u in re.findall(r'(?<![\w-])(?:href|src)=(["\'])([^"\'#][^"\']*)\1', code_free)]
    urls += [part.split()[0] for _, s in re.findall(r'(?<![\w-])srcset=(["\'])([^"\']+)\1', code_free)
             for part in s.split(",") if part.strip()]
    for url in urls:
        url = htmllib.unescape(url)
        if re.match(r"^(?:[a-z][a-z0-9+.-]*:|//)", url, flags=re.I):
            continue
        p = urllib.parse.unquote(urllib.parse.urlparse(url).path)
        if p and not resolve(p, path):
            bad(f"links to missing file {url}")
    if HOST:   # links to our own domain, also inside code samples, must name a file this site publishes
        for p in re.findall(r"https?://(?:www\.)?" + re.escape(HOST) + r"(/[^\"'\s<>?#]*)", live, flags=re.I):
            if not resolve(urllib.parse.unquote(p), os.path.join(ROOT, "index.html")):
                bad(f"links to https://{HOST}{p}, which this site does not publish")
    for tag in re.findall(r"<(?:script|link)\b[^>]*\bintegrity=[\"'][^\"']+[\"'][^>]*>", live):
        url = re.search(r'(?<![\w-])(?:src|href)=["\']([^"\']+)', tag)
        f = url and resolve(urllib.parse.unquote(urllib.parse.urlparse(htmllib.unescape(url.group(1))).path), path)
        if not f:
            continue   # a missing file is already reported above
        data = open(f, "rb").read()
        want = re.search(r'integrity=["\']([^"\']+)', tag).group(1).split()
        try:   # valid SRI may list several hashes; one match is enough
            ok = any(w == f"{w.split('-', 1)[0]}-{b64(data, w.split('-', 1)[0])}" for w in want)
        except ValueError:
            ok = False
        if not ok:
            bad(f"integrity hash for {url.group(1)} does not match the file")
    src = directive(csp, "script-src-elem", "script-src", "default-src")
    for attrs, body in re.findall(r"<script\b([^>]*)>(.*?)</script>", live, flags=re.S):
        if re.search(r"(?<![\w-])src=", attrs) or not body.strip():
            continue
        kind = re.search(r'type=["\']?([^"\'\s>]+)', attrs)
        if kind and kind.group(1).lower() in DATA_SCRIPTS:
            continue
        h = "'sha256-" + b64(body.replace("\r\n", "\n").encode(), "sha256") + "'"   # browsers hash after CRLF becomes LF
        if src is not None and "'unsafe-inline'" not in src and h not in src:
            bad(f"inline script {h} is not allowed by the CSP, so it will not run")


def fingerprint():
    f = os.path.join(ROOT, "page-fingerprint.json")
    if not os.path.exists(f):
        return
    for page, want in json.load(open(f, encoding="utf-8"))["pages"].items():
        p = os.path.join(ROOT, page.lstrip("/"), "index.html") if page.endswith("/") else os.path.join(ROOT, page.lstrip("/"))
        if not os.path.isfile(p):
            problems.append(f"page-fingerprint.json: {page} is listed but the page is gone")
        elif hashlib.sha256(open(p, "rb").read()).hexdigest() != want:
            problems.append(f"page-fingerprint.json: {page} no longer matches the page; rebuild the record")


for p in pages():
    check(p)
fingerprint()
print("\n".join(problems) or f"site check: every page passed (own domain: {HOST or 'none'})")
sys.exit(1 if problems else 0)
