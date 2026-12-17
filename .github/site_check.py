"""Checks every published page before it ships. Run from the site root: python .github/site_check.py

Fails when a page:
  - links to a local file that does not exist, or to a page on its own domain (CNAME) that it does not publish;
  - has no Content-Security-Policy meta tag;
  - carries a long dash, or an arrow that phones draw as an emoji (add U+FE0E after it);
  - loads a script or stylesheet whose integrity hash no longer matches the file;
  - has an inline script whose hash is missing from the page's CSP;
  - no longer matches page-fingerprint.json, when the site publishes one.
"""
import base64, hashlib, json, os, re, sys, urllib.parse

ROOT = os.getcwd()
ARROWS = "\u2197\u2198\u2196\u2199\u2194\u2195\u25b6\u2713\u2714\u26a0"   # drawn as emoji tiles on phones
problems = []
HOST = open("CNAME").read().strip() if os.path.exists("CNAME") else ""


def b64(data, alg):
    return base64.b64encode(hashlib.new(alg, data).digest()).decode()


def pages():
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x not in ("node_modules", "vendor")]
        for f in files:
            if f.endswith(".html"):
                yield os.path.join(d, f)


def check(path):
    rel = os.path.relpath(path, ROOT).replace("\\", "/")
    raw = open(path, "rb").read()
    html = raw.decode("utf-8")
    bad = lambda msg: problems.append(f"{rel}: {msg}")
    if not re.search(r'<meta http-equiv="Content-Security-Policy" content="[^"]+"', html):
        bad("no Content-Security-Policy meta tag")
    visible = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S)
    for n, line in enumerate(visible.splitlines(), 1):
        if "\u2014" in line:
            bad(f"long dash near line {n}")
        for ch in ARROWS:
            if ch in line and ch + "\ufe0e" not in line:
                bad(f"emoji-prone symbol U+{ord(ch):04X} near line {n}")
    code_free = re.sub(r"<pre\b.*?</pre>", "", html, flags=re.S)   # samples in <pre> are for the reader to copy
    for url in re.findall(r'(?:href|src)="([^"#][^"]*)"', code_free):
        if re.match(r"^(?:[a-z]+:|//)", url):
            continue
        p = urllib.parse.unquote(urllib.parse.urlparse(url).path)
        if not p:
            continue
        target = os.path.join(ROOT, p.lstrip("/")) if p.startswith("/") else os.path.join(os.path.dirname(path), p)
        if os.path.isdir(target):
            target = os.path.join(target, "index.html")
        if not os.path.exists(target):
            bad(f"links to missing file {url}")
    if HOST:   # links to our own domain, also inside code samples, must name a file this site publishes
        for p in re.findall(r"https?://" + re.escape(HOST) + r"(/[^\"'\s<>?#]*)", html):
            target = os.path.join(ROOT, urllib.parse.unquote(p).lstrip("/"))
            if os.path.isdir(target):
                target = os.path.join(target, "index.html")
            if not os.path.exists(target):
                bad(f"links to https://{HOST}{p}, which this site does not publish")
    for tag in re.findall(r"<(?:script|link)\b[^>]*\bintegrity=\"[^\"]+\"[^>]*>", html):
        url = re.search(r'(?:src|href)="([^"]+)"', tag).group(1)
        want = re.search(r'integrity="([^"]+)"', tag).group(1)
        alg = want.split("-", 1)[0]
        p = urllib.parse.urlparse(url).path
        f = os.path.join(ROOT, p.lstrip("/")) if p.startswith("/") else os.path.join(os.path.dirname(path), p)
        if os.path.exists(f) and f"{alg}-{b64(open(f, 'rb').read(), alg)}" != want:
            bad(f"integrity hash for {url} does not match the file")
    csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', html)
    for body in re.findall(r"<script>(.*?)</script>", html, flags=re.S):
        h = "'sha256-" + b64(body.replace("\r\n", "\n").encode(), "sha256") + "'"   # browsers hash after CRLF becomes LF
        src = re.search(r"(?:^|;)\s*script-src([^;]*)", csp.group(1)) if csp else None
        if src and "'unsafe-inline'" not in src.group(1) and h not in src.group(1):
            bad(f"inline script {h} is not allowed by the CSP, so it will not run")


def fingerprint():
    f = os.path.join(ROOT, "page-fingerprint.json")
    if not os.path.exists(f):
        return
    for page, want in json.load(open(f, encoding="utf-8"))["pages"].items():
        p = os.path.join(ROOT, page.lstrip("/"), "index.html") if page.endswith("/") else os.path.join(ROOT, page.lstrip("/"))
        if hashlib.sha256(open(p, "rb").read()).hexdigest() != want:
            problems.append(f"page-fingerprint.json: {page} no longer matches the page; rebuild the record")


for p in pages():
    check(p)
fingerprint()
print("\n".join(problems) or "site check: every page passed")
sys.exit(1 if problems else 0)
