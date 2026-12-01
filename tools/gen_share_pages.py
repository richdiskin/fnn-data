#!/usr/bin/env python3
"""Write fnn-data share pages s/<slug>/index.html (the og/X card page) on the 5578ea0 template. No grok.me, no
location.replace, no meta refresh. Every desk run that adds or rewrites a story runs this (S3, RE Dec 1, 2026).

Two kinds of page:
  story  slug is in stories.json and not in tools/held_as_published.txt (it has a stories.* page).
         canonical, og:url and the "Read the story on FNN" link go to https://stories.fnnfakenewsnetwork.com/story/<slug>/.
  stub   slug has no stories.* page: an s/ folder with no stories.json record (old share cards) or a held-as-published
         story. Self-contained FNN page: the card's own headline and description, an old-link notice and one link to
         stories.* (the story's section hub when stories.json names it, otherwise the FNN home). noindex. canonical and
         og:url stay the www /story/<slug> URL that was shared (Squarespace 302s it to this page).

Text fields (title, description, og:image, size, alt, lang):
  - a page that already exists keeps its own fields byte for byte, so share cards stay as they are;
  - --refresh-text SLUG rewrites them from stories.json (after a copy edit);
  - a new story is written from stories.json: title = headline (+ " " + headline_now), description = share.line,
    image = og/<slug>.jpg (1200x630), alt = image.alt.
The 5 full static Faith, Family and Freedom pages (no location.replace, built word for word by fnn-stories) are never
touched: a page with <p class="kick"> is skipped.

Usage (repo root):
  python3 tools/gen_share_pages.py --all              rewrite every existing s/ page (idempotent)
  python3 tools/gen_share_pages.py SLUG [SLUG ...]    just these; a new desk story gets its page this way
  python3 tools/gen_share_pages.py --refresh-text SLUG ...
  add --check to write nothing and exit 1 if any page would change."""
import html, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://stories.fnnfakenewsnetwork.com"
WWW = "https://www.fnnfakenewsnetwork.com"
DATA = "https://richdiskin.github.io/fnn-data"
HUBS = {"mogazine": ("/mogazine/", "The MOGazine", "MOGazine"),
        "faith": ("/faith-family-freedom/", "Faith, Family and Freedom", "Faith, Family and Freedom"),
        "freedom": ("/faith-family-freedom/", "Faith, Family and Freedom", "Faith, Family and Freedom"),
        "hoax": ("/hoax-files/", "Hoax Files", "Hoax Files")}
FORBID = re.compile(r"grok\.me|location\.replace|http-equiv", re.I)
E = lambda s: html.escape(s, quote=True)
T = lambda s: html.escape(s, quote=False)

def held():
    p = ROOT / "tools" / "held_as_published.txt"
    return {l.strip() for l in p.read_text().splitlines() if l.strip() and not l.startswith("#")}

def stories():
    return {x["slug"]: x for x in json.loads((ROOT / "stories.json").read_text(encoding="utf-8"))["stories"]}

def meta(page, key):
    m = re.search(r'<meta (?:name|property)="' + re.escape(key) + r'" content="([^"]*)"', page)
    return html.unescape(m.group(1)) if m else None

def fields_from_page(page):
    m = re.search(r"<title>(.*?)</title>", page, re.S)
    lang = re.search(r"<html ([^>]*)>", page).group(1)
    f = {"title": html.unescape(m.group(1)), "desc": meta(page, "description"), "img": meta(page, "og:image"),
         "w": meta(page, "og:image:width"), "h": meta(page, "og:image:height"), "alt": meta(page, "og:image:alt"),
         "lang": lang}
    miss = [k for k, v in f.items() if not v]
    if miss: raise SystemExit(f"page is missing {miss}")
    return f

def fields_from_story(x, old=None):
    desc = x["share"]["line"]
    if old is not None and old.get("desc") == x.get("deck"): desc = x["deck"]   # keep the page's deck/line choice
    return {"title": x["headline"] + (" " + x["headline_now"] if x.get("headline_now") else ""), "desc": desc,
            "img": f"{DATA}/og/{x['slug']}.jpg", "w": "1200", "h": "630",
            "alt": (x.get("image") or {}).get("alt") or f"FNN share card: {x['headline']}",
            "lang": (old or {}).get("lang", 'lang="en"')}

def render(slug, f, kind, section=None):
    if kind == "story":
        url = f"{SITE}/story/{slug}/"; robots = ""
        tail = f'<p><a href="{E(url)}">Read the story on FNN</a></p>\n'
    else:
        url = f"{WWW}/story/{slug}"; robots = '<meta name="robots" content="noindex">\n'
        path, name, short = HUBS.get(section, ("/", "FNN Fake News Network", "FNN"))
        tail = (f"<p>You followed an old {T(short)} link. This story isn\u2019t on FNN stories. "
                f"Every {T(short)} story is here:</p>\n"
                f'<p><a href="{E(SITE + path)}">{T(name)} \u2192</a></p>\n')
    page = (f'<!doctype html>\n<html {f["lang"]}><head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{T(f["title"])}</title>\n<meta name="description" content="{E(f["desc"])}">\n' + robots +
            f'<link rel="canonical" href="{E(url)}">\n<meta property="og:type" content="article">\n'
            '<meta property="og:site_name" content="FNN Fake News Network">\n'
            f'<meta property="og:title" content="{E(f["title"])}">\n<meta property="og:description" content="{E(f["desc"])}">\n'
            f'<meta property="og:url" content="{E(url)}">\n<meta property="og:image" content="{E(f["img"])}">\n'
            f'<meta property="og:image:secure_url" content="{E(f["img"])}">\n<meta property="og:image:type" content="image/jpeg">\n'
            f'<meta property="og:image:width" content="{E(f["w"])}">\n<meta property="og:image:height" content="{E(f["h"])}">\n'
            f'<meta property="og:image:alt" content="{E(f["alt"])}">\n<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:title" content="{E(f["title"])}">\n<meta name="twitter:description" content="{E(f["desc"])}">\n'
            f'<meta name="twitter:image" content="{E(f["img"])}">\n<meta name="twitter:image:alt" content="{E(f["alt"])}">\n'
            '</head><body style="font-family:Georgia,serif;max-width:640px;margin:40px auto;padding:0 16px">\n'
            '<p><strong>FNN Fake News Network</strong></p>\n'
            f'<h1 style="font-size:24px">{T(f["title"])}</h1>\n<p>{T(f["desc"])}</p>\n' + tail + '</body></html>\n')
    if FORBID.search(page): raise SystemExit(f"{slug}: forbidden grok.me/redirect in output")
    return page

def plan(slugs, refresh=()):
    st, hd, out = stories(), held(), {}
    for s in slugs:
        p = ROOT / "s" / s / "index.html"
        old = p.read_text(encoding="utf-8") if p.exists() else None
        if old is not None and '<p class="kick">' in old and "location.replace" not in old:
            continue   # full static Faith, Family and Freedom page: built word for word by fnn-stories, never touched
        x = st.get(s)
        kind = "story" if x is not None and s not in hd else "stub"
        if old is None and x is None: raise SystemExit(f"{s}: no s/ page and no stories.json record")
        of = fields_from_page(old) if old is not None else None
        f = fields_from_story(x, of) if (x is not None and (old is None or s in refresh)) else of
        out[s] = (p, old, render(s, f, kind, (x or {}).get("section")), kind)
    return out

def main(argv):
    check = "--check" in argv
    refresh = set()
    args = [a for a in argv if a != "--check"]
    if "--refresh-text" in args:
        i = args.index("--refresh-text"); refresh = set(args[i + 1:]); args = args[:i] + args[i + 1:]
    if "--all" in args:
        slugs = sorted(d for d in os.listdir(ROOT / "s") if (ROOT / "s" / d).is_dir())
    else:
        slugs = [a for a in args if not a.startswith("--")]
    if not slugs: raise SystemExit(__doc__)
    res = plan(slugs, refresh)
    changed = [s for s, (p, old, new, k) in res.items() if old != new]
    kinds = {}
    for s, (_, _, _, k) in res.items(): kinds[k] = kinds.get(k, 0) + 1
    if not check:
        for s in changed:
            p, _, new, _ = res[s]; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(new, encoding="utf-8")
    print(f"{len(res)} share pages ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}); "
          f"{len(changed)} {'would change' if check else 'written'}")
    for s in changed: print(("WOULD CHANGE " if check else "WROTE ") + s)
    return 1 if (check and changed) else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
