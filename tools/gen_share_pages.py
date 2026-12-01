#!/usr/bin/env python3
"""Write fnn-data share pages s/<slug>/index.html (the og/X card page). No grok.me, no
location.replace, no meta refresh. Every desk run that adds or rewrites a story runs this (S3, RE Dec 1, 2026).

Two kinds of page:
  story  slug is in stories.json and not in tools/held_as_published.txt (it has a stories.* page).
         canonical, og:url and the "Read the story on FNN" link go to https://stories.fnnfakenewsnetwork.com/story/<slug>/.
  stub   slug has no stories.* page: an s/ folder with no stories.json record (old share cards) or a held-as-published
         story. Self-contained FNN page: the card's own headline and description, an old-link notice and one button to
         stories.* (the story's section hub when stories.json names it, otherwise the FNN home). noindex. canonical and
         og:url stay the www /story/<slug> URL that was shared (Squarespace 302s it to this page).

Text fields (title, description, og:image, size, alt, lang):
  - a page that already exists keeps its own fields byte for byte, so share cards stay as they are;
  - --refresh-text SLUG rewrites them from stories.json (after a copy edit);
  - a new story is written from stories.json: title = headline (+ " " + headline_now), description = share.line,
    image = og/<slug>.jpg (1200x630), alt = image.alt.
The 5 full static Faith, Family and Freedom pages (no location.replace, built word for word by fnn-stories) are never
touched: a page with <p class="kick"> is skipped.
--all also restyles 404.html from the same chrome (card and og fields kept).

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
# html lang on the 3 non-English stubs (R1). reuters-facilities was stored as lang="en".
LANG = {"file-heather-fa": 'lang="fa" dir="rtl"', "file-midterms-fa": 'lang="fa" dir="rtl"',
        "reuters-facilities": 'lang="fr"'}
FA_NOTICE = "شما یک پیوند قدیمی FNN را دنبال کردید. این خبر دیگر در FNN نیست. همهٔ خبرهای FNN اینجاست:"
FR_NOTICE = "Vous avez suivi un ancien lien FNN. Cet article n\u2019est plus sur FNN. Tous les articles de FNN sont ici\u202f:"
FORBID = re.compile(r"grok\.me|location\.replace|http-equiv", re.I)
E = lambda s: html.escape(s, quote=True)
T = lambda s: html.escape(s, quote=False)

# N2: never break a headline or dek at a hyphen that touches a digit (AR-15, 62-33, 66-Year-Old, …).
# Wrap the whole token; do not substitute characters. Card fields stay unwrapped.
_NB = re.compile(r"[^\s]+?(?:(?<=\d)-|-(?=\d))[^\s]*")

def nowrap_digit_hyphens(s):
    esc = T(s)
    return _NB.sub(lambda m: f'<span class="nb">{m.group(0)}</span>', esc)


CSS = """\
:root{--paper:#fff;--ink:#12141a;--muted:#3f4553;--accent:#1d5a7a;--line:rgba(18,20,26,.16);\
--disp:Anton,"Barlow Condensed","Arial Narrow",sans-serif;--cond:"Barlow Condensed","Arial Narrow",sans-serif;\
--ui:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;--serif:"Libre Baskerville",Georgia,serif;\
--play:"Playfair Display",Georgia,serif}
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--ui);font-size:18px;line-height:1.5;-webkit-font-smoothing:antialiased}
img{max-width:100%;height:auto;display:block}
a{color:inherit}
.wrap{max-width:720px;margin:0 auto;padding:0 20px}
.mast{text-align:center;padding:20px 0 16px;border-bottom:2px solid var(--ink)}
.mast a{text-decoration:none}
.logo{font-family:var(--disp);font-weight:400;font-size:clamp(32px,10vw,56px);line-height:.92;text-transform:uppercase;color:var(--ink)}
.logo .fk{color:var(--accent)}
.logo .g,.logo .nw{white-space:nowrap}
main{padding:28px 0 48px}
.card{margin:0 0 22px;border:1px solid var(--line)}
.card img{width:100%;aspect-ratio:1200/630;object-fit:cover;background:#e6eaf0}
h1{font-family:var(--disp);font-weight:400;text-transform:uppercase;font-size:clamp(28px,6.2vw,44px);line-height:1.05;margin:0 0 14px;letter-spacing:.01em;text-wrap:balance;overflow-wrap:anywhere}
.dek{font-size:17px;line-height:1.45;color:var(--muted);margin:0 0 22px;overflow-wrap:anywhere}
.nb{white-space:nowrap}
.notice{font-family:var(--serif);font-size:16px;line-height:1.55;color:var(--muted);margin:0 0 14px;max-width:620px}
main .go{margin:18px 0 0}
main a.btn,main .go a,main p a{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:10px 18px;font-family:var(--cond);font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:15px;text-decoration:none;border:2px solid var(--accent);background:var(--accent);color:var(--paper)}
.foot{border-top:1px solid var(--line);padding:16px 0 24px;text-align:center}
.foot .tag{font-family:var(--serif);font-style:italic;font-size:15px;color:var(--ink)}
html[lang="fa"] h1,html[lang="fa"] .dek,html[lang="fa"] .notice[lang="fa"]{font-family:"Noto Naskh Arabic",serif;text-transform:none}
html[lang="fa"] h1{font-weight:700;font-size:clamp(24px,5.8vw,38px);line-height:1.35}
html[lang="fr"] h1{font-family:var(--play);text-transform:none;font-weight:700;font-size:clamp(26px,5.4vw,40px);line-height:1.16}
"""

CHROME_HEAD = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Anton&amp;family=Barlow+Condensed:wght@600;700;800&amp;family=Inter:wght@400;500;600&amp;family=Libre+Baskerville:ital,wght@0,400;0,700;1,400&amp;family=Playfair+Display:ital,wght@0,500;0,600;0,700;1,500&amp;family=Noto+Naskh+Arabic:wght@400;700&amp;display=swap">\n'
    f"<style>\n{CSS}</style>\n"
)
MAST = (
    f'<header class="mast" lang="en" dir="ltr"><div class="wrap">'
    f'<a href="{SITE}/" aria-label="FNN Fake News Network stories home">'
    '<div class="logo"><span class="g">FNN <span class="fk">FAKE NEWS</span></span> <span class="nw">NETWORK</span></div>'
    "</a></div></header>\n"
)
FOOT = ('<footer class="foot" lang="en" dir="ltr"><div class="wrap">'
        '<div class="tag">News so real, it must be fake.</div></div></footer>\n')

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

def figure(f):
    return (f'<figure class="card"><img src="{E(f["img"])}" alt="{E(f["alt"])}" '
            f'width="{E(f["w"])}" height="{E(f["h"])}"></figure>\n')

def button(href, label, bilingual=False):
    a = f'<a href="{E(href)}">{T(label)}</a>'
    if bilingual:
        return f'<p class="go" lang="en" dir="ltr"><bdi>{a}</bdi></p>\n'
    return f"<p>{a}</p>\n"

def stub_notice(section, lang, href):
    """R1 bilingual (page language, then English). R3 wording. Button text is the FNN button."""
    if section == "mogazine":
        en = "You followed an old link to The MOGazine. This story is no longer on FNN. Every story in The MOGazine is here:"
        label = "The MOGazine \u2192"
    else:
        path, name, short = HUBS.get(section, ("/", "FNN Fake News Network", "FNN"))
        en = f"You followed an old {short} link. This story is no longer on FNN. Every {short} story is here:"
        label = "Every FNN story \u2192" if section not in HUBS else f"{name} \u2192"
    bilingual = 'lang="fa"' in lang or 'lang="fr"' in lang
    parts = []
    if 'lang="fa"' in lang:
        parts.append(f'<p class="notice" lang="fa" dir="rtl">{T(FA_NOTICE)}</p>\n')
    elif 'lang="fr"' in lang:
        parts.append(f'<p class="notice" lang="fr">{T(FR_NOTICE)}</p>\n')
    if bilingual:
        parts.append(f'<p class="notice" lang="en" dir="ltr">{T(en)}</p>\n')
    else:
        parts.append(f'<p class="notice">{T(en)}</p>\n')
    parts.append(button(href, label, bilingual=bilingual))
    return "".join(parts)

def page_shell(lang, meta_head, main_inner):
    return (f"<!doctype html>\n<html {lang}><head>\n<meta charset=\"utf-8\">\n"
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            + meta_head + CHROME_HEAD + "</head><body>\n" + MAST +
            f'<main class="wrap" id="main">\n{main_inner}</main>\n' + FOOT + "</body></html>\n")

def meta_head(f, url, robots=""):
    return (f'<title>{T(f["title"])}</title>\n<meta name="description" content="{E(f["desc"])}">\n' + robots +
            f'<link rel="canonical" href="{E(url)}">\n<meta property="og:type" content="article">\n'
            '<meta property="og:site_name" content="FNN Fake News Network">\n'
            f'<meta property="og:title" content="{E(f["title"])}">\n<meta property="og:description" content="{E(f["desc"])}">\n'
            f'<meta property="og:url" content="{E(url)}">\n<meta property="og:image" content="{E(f["img"])}">\n'
            f'<meta property="og:image:secure_url" content="{E(f["img"])}">\n<meta property="og:image:type" content="image/jpeg">\n'
            f'<meta property="og:image:width" content="{E(f["w"])}">\n<meta property="og:image:height" content="{E(f["h"])}">\n'
            f'<meta property="og:image:alt" content="{E(f["alt"])}">\n<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:title" content="{E(f["title"])}">\n<meta name="twitter:description" content="{E(f["desc"])}">\n'
            f'<meta name="twitter:image" content="{E(f["img"])}">\n<meta name="twitter:image:alt" content="{E(f["alt"])}">\n')

def render(slug, f, kind, section=None):
    f = dict(f)
    if slug in LANG:
        f["lang"] = LANG[slug]
    if kind == "story":
        url = f"{SITE}/story/{slug}/"; robots = ""
        tail = button(url, "Read the story on FNN")
    else:
        url = f"{WWW}/story/{slug}"; robots = '<meta name="robots" content="noindex">\n'
        path, name, short = HUBS.get(section, ("/", "FNN Fake News Network", "FNN"))
        tail = stub_notice(section, f["lang"], SITE + path)
    main = figure(f) + f'<h1>{nowrap_digit_hyphens(f["title"])}</h1>\n<p class="dek">{nowrap_digit_hyphens(f["desc"])}</p>\n' + tail
    page = page_shell(f["lang"], meta_head(f, url, robots), main)
    if FORBID.search(page): raise SystemExit(f"{slug}: forbidden grok.me/redirect in output")
    return page

def render_404(old):
    """Same chrome as the share pages; every card/og field in the existing 404.html is kept byte for byte."""
    f = fields_from_page(old)
    m = re.search(r'<title>.*?<meta name="twitter:image:alt" content="[^"]*">\n', old, re.S)
    if not m:
        raise SystemExit("404.html: missing title/twitter:image:alt block")
    main = (figure(f) + "<h1>This page isn\u2019t here</h1>\n"
            '<p class="notice">You followed an old FNN link. Every FNN story is here:</p>\n'
            + button(SITE + "/", "Every FNN story \u2192"))
    page = page_shell(f["lang"], m.group(0), main)
    if FORBID.search(page):
        raise SystemExit("404.html: forbidden grok.me/redirect in output")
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

def plan_404():
    p = ROOT / "404.html"
    old = p.read_text(encoding="utf-8") if p.exists() else None
    if old is None: raise SystemExit("404.html missing")
    return p, old, render_404(old)

def main(argv):
    check = "--check" in argv
    refresh = set()
    args = [a for a in argv if a != "--check"]
    if "--refresh-text" in args:
        i = args.index("--refresh-text"); refresh = set(args[i + 1:]); args = args[:i] + args[i + 1:]
    do_all = "--all" in args
    if do_all:
        slugs = sorted(d for d in os.listdir(ROOT / "s") if (ROOT / "s" / d).is_dir())
    else:
        slugs = [a for a in args if not a.startswith("--")]
    if not slugs and not do_all: raise SystemExit(__doc__)
    res = plan(slugs, refresh) if slugs else {}
    changed = [s for s, (p, old, new, k) in res.items() if old != new]
    extras = []
    if do_all:
        p404, old404, new404 = plan_404()
        if old404 != new404:
            extras.append("404.html")
            if not check:
                p404.write_text(new404, encoding="utf-8")
    kinds = {}
    for s, (_, _, _, k) in res.items(): kinds[k] = kinds.get(k, 0) + 1
    if not check:
        for s in changed:
            p, _, new, _ = res[s]; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(new, encoding="utf-8")
    nchg = len(changed) + len(extras)
    print(f"{len(res)} share pages ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}"
          f"{'; 404.html' if do_all else ''}); "
          f"{nchg} {'would change' if check else 'written'}")
    for s in changed: print(("WOULD CHANGE " if check else "WROTE ") + s)
    for s in extras: print(("WOULD CHANGE " if check else "WROTE ") + s)
    return 1 if (check and nchg) else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
