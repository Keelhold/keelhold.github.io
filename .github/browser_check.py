"""Loads every page in a real browser engine, on phones, a tablet and a desktop, with the page's own CSP enforced.

Run from the site root:  python .github/browser_check.py chromium|firefox|webkit [--shots DIR --name SITE]

Fails when, on any page and any device:
  - the page logs an error, throws, or the CSP refuses something it loads;
  - a request fails or answers 4xx/5xx, or a same-site link on the page answers 4xx/5xx;
  - the page scrolls sideways;
  - axe-core (pinned by checksum) finds an accessibility violation, touch-target size included.
With --shots it also saves the top screen and the full page at 390 and 1280 px as SITE-ENGINE-WIDTH-hero/full.png.
"""
import base64, functools, hashlib, http.server, io, os, re, sys, tarfile, threading, urllib.request
from playwright.sync_api import sync_playwright

AXE_URL = "https://registry.npmjs.org/axe-core/-/axe-core-4.14.1.tgz"
AXE_SHA512 = "FHfa+lmNjQZfJz1q8wKqIDwC6DExcHt/pkjNQb09a3NPjCKg2rhu5qb2S4r76ASyFNNtuFooJpZe37OgudVGtQ=="
ROOT = os.getcwd()
# Firefox has no phone emulation in Playwright, so it gets a phone-sized window; Chromium plays a Pixel, WebKit an iPhone.
DEVICES = {
    "chromium": [("pixel-390", "Pixel 7"), ("iphone-390", "iPhone 13"), ("tablet-820", None), ("desktop-1280", None)],
    "webkit": [("iphone-390", "iPhone 13"), ("pixel-390", "Pixel 7"), ("tablet-820", None), ("desktop-1280", None)],
    "firefox": [("phone-390", None), ("tablet-820", None), ("desktop-1280", None)],
}
SIZE = {"390": (390, 844), "820": (820, 1180), "1280": (1280, 900)}
WATCH = """addEventListener('securitypolicyviolation', e => (window.__csp = window.__csp || []).push(e.violatedDirective + ' ' + e.blockedURI));"""
# a reader-paced scroll: at 50 ms a step WebKit skipped scroll reveals and left half the page at opacity 0
SETTLE = "async()=>{for(let y=0;y<document.body.scrollHeight;y+=300){scrollTo(0,y);await new Promise(r=>setTimeout(r,110))}scrollTo(0,0);await new Promise(r=>setTimeout(r,1500))}"
LINKS = "()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>new URL(a.href,location.href)).filter(u=>u.origin===location.origin).map(u=>u.pathname))]"


def axe_source():
    raw = urllib.request.urlopen(AXE_URL, timeout=60).read()
    if base64.b64encode(hashlib.sha512(raw).digest()).decode() != AXE_SHA512:
        sys.exit("axe-core does not match its pinned checksum; refusing to run it")
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        return tar.extractfile("package/axe.min.js").read().decode("utf-8")


def pages():
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("node_modules", "vendor"))
        for f in sorted(files):
            if f.endswith(".html"):
                rel = os.path.relpath(os.path.join(d, f), ROOT).replace("\\", "/")
                yield "/" + (rel[:-10] if rel.endswith("index.html") else rel)


REFRESH = re.compile(r'<meta http-equiv="refresh" content="\d+; url=([^"]+)"', re.I)


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    srv.request_queue_size = 64
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}"


def context(p, browser, engine, label, device):
    w, h = SIZE[label.split("-")[1]]
    opts = dict(p.devices[device]) if device else {}
    opts.pop("default_browser_type", None)
    if engine == "firefox":
        opts.pop("is_mobile", None)
    opts["viewport"] = {"width": w, "height": h}
    return browser.new_context(**opts)


def main():
    engine = sys.argv[1]
    shots = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
    name = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else "site"
    axe, base, problems = axe_source(), serve(), []
    with sync_playwright() as p:
        browser = getattr(p, engine).launch()
        for label, device in DEVICES[engine]:
            ctx = context(p, browser, engine, label, device)
            ctx.add_init_script(WATCH)
            for path in pages():
                pg = ctx.new_page(); errs = []
                pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text[:160]))
                pg.on("pageerror", lambda e: errs.append("script error: " + str(e)[:160]))
                pg.on("requestfailed", lambda r: not r.url.startswith(("blob:", "data:")) and errs.append(f"request failed: {r.url}"))
                pg.on("response", lambda r: r.status > 399 and errs.append(f"{r.status}: {r.url}"))
                moved = REFRESH.search(open(os.path.join(ROOT, path.lstrip("/") + ("index.html" if path.endswith("/") else "")), encoding="utf8").read())
                if moved:   # a redirect page: it must land on its target; the target is another site's test, so it is stubbed
                    pg.route(re.compile(r"^https?://(?!127\.0\.0\.1)"), lambda r: r.fulfill(status=200, content_type="text/html", body="<!doctype html><title>target</title>"))
                    pg.goto(base + path, wait_until="load")
                    try:
                        pg.wait_for_url(moved.group(1), timeout=5000)
                    except Exception:
                        errs.append(f"redirect did not reach {moved.group(1)} (at {pg.url})")
                    problems += [f"{engine} {label} {path}: {e}" for e in errs]
                    pg.close(); continue
                pg.goto(base + path, wait_until="load")
                pg.evaluate(SETTLE)
                errs += ["CSP refused: " + c for c in pg.evaluate("window.__csp || []")]
                if pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1"):
                    errs.append(f"scrolls sideways: {pg.evaluate('document.documentElement.scrollWidth')} px in a {pg.viewport_size['width']} px screen")
                if label.startswith("desktop"):
                    for link in pg.evaluate(LINKS):   # asked outside the page, so the page's own connect-src cannot hide a dead link
                        status = ctx.request.head(base + link).status
                        if status > 399:
                            errs.append(f"dead link {status} {link}")
                pg.evaluate("document.getAnimations().forEach(a => { try { a.finish() } catch (e) {} })")   # axe reads end states, not a fade caught halfway
                pg.evaluate(axe)   # through the driver, so the page's CSP does not apply to it
                for v in pg.evaluate("()=>axe.run(document,{rules:{'target-size':{enabled:true}}})")["violations"]:
                    errs.append(f"axe {v['id']} x{len(v['nodes'])}: {v['nodes'][0]['target']}")
                problems += [f"{engine} {label} {path}: {e}" for e in errs]
                if shots and path == "/" and label in (DEVICES[engine][0][0], "desktop-1280"):   # each engine's own phone, and desktop
                    os.makedirs(shots, exist_ok=True)
                    stem = os.path.join(shots, f"{name}-{engine}-{label.split('-')[1]}")
                    pg.screenshot(path=stem + "-hero.png")
                    # a viewport as tall as the page: WebKit's full_page capture under phone emulation repeats tiles and drops the rest
                    size = pg.viewport_size
                    pg.set_viewport_size({"width": size["width"], "height": pg.evaluate("document.documentElement.scrollHeight")})
                    pg.wait_for_timeout(1200)
                    pg.screenshot(path=stem + "-full.png")
                    pg.set_viewport_size(size)
                pg.close()
            ctx.close()
        browser.close()
    n = sum(1 for _ in pages()) * len(DEVICES[engine])
    print("\n".join(problems) or f"browser check, {engine}: {n} page loads, no problems")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
