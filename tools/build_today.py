#!/usr/bin/env python3
"""Keep today/index.html (https://richdiskin.github.io/fnn-data/today/) pointing at the live Today's Paper.

Run from the repo root:  python3 tools/build_today.py [--check]

Since Dec 26, 2026, today/index.html is a fixed forwarding page to
https://stories.fnnfakenewsnetwork.com/todays-paper/, which the stories site rebuilds from
stories.json on every publish. The old version of this script wrote a dated snapshot of the
day's stories into today/index.html; that snapshot went stale on Nov 30, 2026, because nothing
ran the script afterwards. This version never writes story text or a date, so the page cannot
go stale again. It restores the forwarding page if anything changed it, and does nothing when
the page is already correct.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = ROOT / "today" / "index.html"
TARGET = "https://stories.fnnfakenewsnetwork.com/todays-paper/"
BANNED = re.compile(r"\b(average|averaging|averaged|satire|desk|fictional|AI-generated|Elo)\b", re.I)

FORWARD = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Today\u2019s Paper | FNN Fake News Network</title>
<meta name="description" content="Today\u2019s Paper from FNN Fake News Network. This page opens today\u2019s edition.">
<link rel="canonical" href="https://stories.fnnfakenewsnetwork.com/todays-paper/">
<meta http-equiv="refresh" content="0; url=https://stories.fnnfakenewsnetwork.com/todays-paper/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="FNN Fake News Network">
<meta property="og:title" content="Today\u2019s Paper | FNN Fake News Network">
<meta property="og:description" content="Today\u2019s Paper from FNN Fake News Network.">
<meta property="og:url" content="https://stories.fnnfakenewsnetwork.com/todays-paper/">
<meta property="og:image" content="https://richdiskin.github.io/fnn-data/og/default.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Today\u2019s Paper | FNN Fake News Network">
<meta name="twitter:image" content="https://richdiskin.github.io/fnn-data/og/default.jpg">
<script>location.replace("https://stories.fnnfakenewsnetwork.com/todays-paper/" + location.search + location.hash);</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Anton&amp;family=Barlow+Condensed:wght@600;700;800&amp;family=Inter:wght@400;500;600&amp;family=Libre+Baskerville:ital,wght@0,400;0,700;1,400&amp;display=swap">
<style>
:root{--paper:#fff;--ink:#12141a;--muted:#3f4553;--accent:#1d5a7a;--disp:Anton,"Barlow Condensed","Arial Narrow",sans-serif;--cond:"Barlow Condensed","Arial Narrow",sans-serif;--ui:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;--serif:"Libre Baskerville",Georgia,serif}
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--ui);font-size:18px;line-height:1.5;-webkit-font-smoothing:antialiased}
a{color:inherit}
.wrap{max-width:720px;margin:0 auto;padding:0 20px}
.mast{text-align:center;padding:20px 0 16px;border-bottom:2px solid var(--ink)}
.mast a{text-decoration:none}
.logo{font-family:var(--disp);font-weight:400;font-size:clamp(32px,10vw,56px);line-height:.92;text-transform:uppercase;color:var(--ink)}
.logo .fk{color:var(--accent)}
.logo .g,.logo .nw{white-space:nowrap}
main{padding:28px 0 48px}
h1{font-family:var(--disp);font-weight:400;text-transform:uppercase;font-size:clamp(28px,6.2vw,44px);line-height:1.05;margin:0 0 14px;letter-spacing:.01em}
.notice{font-family:var(--serif);font-size:16px;line-height:1.55;color:var(--muted);margin:0 0 14px;max-width:620px}
main p a.btn{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:10px 18px;font-family:var(--cond);font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:15px;text-decoration:none;border:2px solid var(--accent);background:var(--accent);color:var(--paper)}
.foot{border-top:1px solid var(--line,rgba(18,20,26,.16));padding:16px 0 24px;text-align:center}
.foot .tag{font-family:var(--serif);font-style:italic;font-size:15px;color:var(--ink)}
</style>
</head><body>
<header class="mast"><div class="wrap"><a href="https://stories.fnnfakenewsnetwork.com/" aria-label="FNN Fake News Network stories home"><div class="logo"><span class="g">FNN <span class="fk">FAKE NEWS</span></span> <span class="nw">NETWORK</span></div></a></div></header>
<main class="wrap" id="main">
<h1>Today\u2019s Paper</h1>
<p class="notice">Opening today\u2019s edition of FNN. If the page does not open on its own, use the link below.</p>
<p><a class="btn" href="https://stories.fnnfakenewsnetwork.com/todays-paper/">Open Today\u2019s Paper \u2192</a></p>
</main>
<footer class="foot"><div class="wrap"><div class="tag">News so real, it must be fake.</div></div></footer>
</body></html>
"""


def die(m):
    print("STOP: " + m, file=sys.stderr)
    sys.exit(1)


def check(page):
    if 'http-equiv="refresh" content="0; url=' + TARGET + '"' not in page:
        die("forwarding page lost its meta refresh to " + TARGET)
    if '<link rel="canonical" href="' + TARGET + '">' not in page:
        die("forwarding page lost its canonical link to " + TARGET)
    if 'href="' + TARGET + '">Open Today' not in page:
        die("forwarding page lost its fallback link to " + TARGET)
    if re.search(r"grok\.me", page, re.I):
        die("grok.me link")
    if re.search(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}", page):
        die("forwarding page carries a date, so it could look stale")
    txt = re.sub(r"<[^>]+>", " ", page.split("</style>", 1)[1])
    if BANNED.search(txt):
        die("banned word in page: " + BANNED.search(txt).group(0))


def main():
    check(FORWARD)
    old = PAGE.read_text(encoding="utf-8") if PAGE.exists() else ""
    if "--check" in sys.argv:
        if old == FORWARD:
            print("today/index.html is the forwarding page to " + TARGET)
            return
        die("today/index.html differs from the forwarding page; run python3 tools/build_today.py to restore it")
    if old == FORWARD:
        print("today/index.html already forwards to " + TARGET)
        return
    PAGE.write_text(FORWARD, encoding="utf-8")
    print("today/index.html restored: forwards to " + TARGET)


if __name__ == "__main__":
    main()
