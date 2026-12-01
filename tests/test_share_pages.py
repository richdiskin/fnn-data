#!/usr/bin/env python3
"""S3 (Review Everything, Dec 1, 2026): share pages s/<slug>/ never point at grok.me and never redirect.
Positive and negative cases run the real validate.py and tools/gen_share_pages.py on temporary copies of this repo;
nothing in the repo is changed. Run: python3 -m unittest -v tests/test_share_pages.py   (from the repo root)"""
import json, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://stories.fnnfakenewsnetwork.com"
FEED = json.loads((ROOT / "stories.json").read_text())
HELD = set((ROOT / "tools" / "held_as_published.txt").read_text().split())
STORY = "supreme-court-ar15-bans-trump-doj-sides-with-gun-owners"   # a Dec 1 desk page (7a7c28d)
STUB = "wu"                                                          # an old share card, no stories.json record

def copy_repo():
    d = Path(tempfile.mkdtemp(prefix="fnn-share-"))
    for f in ("validate.py", "stories.schema.json", "hubs.json", "stories.json", "404.html"):
        shutil.copy(ROOT / f, d / f)
    shutil.copytree(ROOT / "s", d / "s"); shutil.copytree(ROOT / "tools", d / "tools")
    return d

def validate(d):
    r = subprocess.run([sys.executable, "validate.py"], cwd=d, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

def gen(d, *a):
    r = subprocess.run([sys.executable, "tools/gen_share_pages.py", *a], cwd=d, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

class Repo(unittest.TestCase):
    def test_no_grok_me_anywhere_in_s(self):
        hits = [str(p) for p in (ROOT / "s").rglob("*") if p.is_file() and re.search(rb"grok\.me", p.read_bytes(), re.I)]
        self.assertEqual(hits, [])
    def test_no_redirect_in_any_share_page(self):
        hits = [p.parent.name for p in (ROOT / "s").glob("*/index.html")
                if re.search(r"location\.|http-equiv", p.read_text(), re.I)]
        self.assertEqual(hits, [])
    def test_generator_is_idempotent_on_the_repo(self):
        code, out = gen(ROOT, "--all", "--check"); self.assertEqual(code, 0, out); self.assertIn("0 would change", out)
    def test_built_story_pages_link_to_stories(self):
        slugs = {x["slug"] for x in FEED["stories"]} - HELD
        n = 0
        for p in (ROOT / "s").glob("*/index.html"):
            s = p.parent.name
            if s not in slugs: continue
            t = p.read_text(); u = f"{SITE}/story/{s}/"; n += 1
            self.assertIn(f'<link rel="canonical" href="{u}">', t, s)
            self.assertIn(f'<meta property="og:url" content="{u}">', t, s)
            self.assertIn(f'<a href="{u}">Read the story on FNN</a>', t, s)
            self.assertIn('<meta property="og:image" content="https://richdiskin.github.io/fnn-data/og/', t, s)
        want = [p for p in (ROOT / "s").glob("*/index.html") if p.parent.name in slugs]
        self.assertEqual(n, len(want))
    def test_stub_pages(self):
        stubs = [p for p in (ROOT / "s").glob("*/index.html") if p.parent.name not in {x["slug"] for x in FEED["stories"]} - HELD
                 and '<p class="kick">' not in p.read_text()]
        self.assertEqual(len(stubs), 49)
        for p in stubs:
            t = p.read_text(); s = p.parent.name
            self.assertIn('<meta name="robots" content="noindex">', t, s)
            self.assertIn('<meta name="twitter:card" content="summary_large_image">', t, s)
            hrefs = re.findall(r'<a href="([^"]+)"', t)
            want = f"{SITE}/mogazine/" if s in HELD else f"{SITE}/"
            self.assertIn(want, hrefs, s)
            allowed = {f"{SITE}/", want}
            for h in hrefs:
                self.assertIn(h, allowed, f"{s}: unexpected {h}")

class Validate(unittest.TestCase):
    def setUp(self): self.d = copy_repo()
    def tearDown(self): shutil.rmtree(self.d)
    def edit(self, slug, fn):
        p = self.d / "s" / slug / "index.html"; p.write_text(fn(p.read_text()))
    def test_clean_passes(self):
        code, out = validate(self.d); self.assertEqual(code, 0, out)
    def test_old_redirect_in_story_page_fails(self):
        self.edit(STORY, lambda t: t.replace("</head>", f'<script>location.replace("https://tulip-summit-leaf-blue.grok.me/story/{STORY}");</script>\n</head>'))
        code, out = validate(self.d); self.assertEqual(code, 1, out)
        self.assertIn(f"s/{STORY}/index.html: grok.me", out); self.assertIn(f"s/{STORY}: share page redirects", out)
    def test_grok_link_in_stub_fails(self):
        self.edit(STUB, lambda t: t.replace(f"{SITE}/\"", "https://tulip-summit-leaf-blue.grok.me/\""))
        code, out = validate(self.d); self.assertEqual(code, 1, out); self.assertIn(f"s/{STUB}/index.html: grok.me", out)
    def test_grok_in_any_file_under_s_fails(self):
        (self.d / "s" / STUB / "extra.txt").write_text("see Tulip-Summit-Leaf-Blue.GROK.ME")
        code, out = validate(self.d); self.assertEqual(code, 1, out); self.assertIn(f"s/{STUB}/extra.txt: grok.me", out)
    def test_meta_refresh_fails(self):
        self.edit(STUB, lambda t: t.replace("</head>", '<meta http-equiv="refresh" content="0;url=https://example.com/">\n</head>'))
        code, out = validate(self.d); self.assertEqual(code, 1, out); self.assertIn(f"s/{STUB}: share page redirects", out)
    def test_www_canonical_on_built_story_fails(self):
        self.edit(STORY, lambda t: t.replace(f'<link rel="canonical" href="{SITE}/story/{STORY}/">', f'<link rel="canonical" href="https://www.fnnfakenewsnetwork.com/story/{STORY}">'))
        code, out = validate(self.d); self.assertEqual(code, 1, out); self.assertIn(f"s/{STORY}: missing <link rel=\"canonical\"", out)
    def test_grok_in_404_fails(self):
        p = self.d / "404.html"; p.write_text(p.read_text().replace(f'{SITE}/"', 'https://tulip-summit-leaf-blue.grok.me/"'))
        code, out = validate(self.d); self.assertEqual(code, 1, out); self.assertIn("404.html: grok.me", out)
    def test_missing_s_dir_fails(self):
        shutil.rmtree(self.d / "s"); code, out = validate(self.d); self.assertEqual(code, 1, out); self.assertIn("s/: share-page folder missing", out)

class Generator(unittest.TestCase):
    def setUp(self): self.d = copy_repo()
    def tearDown(self): shutil.rmtree(self.d)
    def test_new_story_page_from_stories_json_matches_the_desk_page(self):
        want = (self.d / "s" / STORY / "index.html").read_text(); shutil.rmtree(self.d / "s" / STORY)
        code, out = gen(self.d, STORY); self.assertEqual(code, 0, out)
        self.assertEqual((self.d / "s" / STORY / "index.html").read_text(), want)
    def test_regenerates_an_old_grok_page(self):
        p = self.d / "s" / STORY / "index.html"; good = p.read_text()
        p.write_text(good.replace(f"{SITE}/story/{STORY}/", f"https://tulip-summit-leaf-blue.grok.me/story/{STORY}")
                     .replace("</head>", f'<script>location.replace("https://tulip-summit-leaf-blue.grok.me/story/{STORY}");</script>\n</head>'))
        code, out = gen(self.d, "--all", "--check"); self.assertEqual(code, 1, out); self.assertIn("WOULD CHANGE " + STORY, out)
        code, out = gen(self.d, "--all"); self.assertEqual(code, 0, out); self.assertEqual(p.read_text(), good)
        code, out = validate(self.d); self.assertEqual(code, 0, out)
    def test_static_fff_pages_untouched(self):
        static = [p for p in (ROOT / "s").glob("*/index.html") if '<p class="kick">' in p.read_text()]
        self.assertEqual(len(static), 5)
        code, out = gen(self.d, "--all"); self.assertEqual(code, 0, out)
        for p in static: self.assertEqual((self.d / "s" / p.parent.name / "index.html").read_bytes(), p.read_bytes())
    def test_unknown_slug_refused(self):
        code, out = gen(self.d, "zz-no-such-story"); self.assertNotEqual(code, 0); self.assertIn("no s/ page and no stories.json record", out)

if __name__ == "__main__":
    unittest.main()

class NowrapDigitHyphens(unittest.TestCase):
    """N2 (RE, Dec 1): h1 and dek never break at a hyphen that touches a digit; card fields stay unwrapped."""
    def setUp(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import gen_share_pages as g
        self.g = g
    def vis(self, s):
        return re.sub(r"<[^>]+>", "", s)
    def test_known_tokens_are_wrapped_and_visible_text_is_unchanged(self):
        cases = {
            "Supreme Court Hears Its First AR-15 Ban Case Wednesday.": ["AR-15"],
            "The Senate passed the bill 62-33, a clear majority.": ["62-33,"],
            "Charges against a 66-Year-Old preacher were dropped.": ["66-Year-Old"],
            "Signs a 40-Year deal": ["40-Year"],
            "a 17-minute talk": ["17-minute"],
            "the 95-year-old teacher": ["95-year-old"],
        }
        for src, want in cases.items():
            out = self.g.nowrap_digit_hyphens(src)
            self.assertEqual(self.vis(out), src, src)
            self.assertEqual(re.findall(r'<span class="nb">([^<]*)</span>', out), want, src)
    def test_ordinary_compounds_are_not_wrapped(self):
        src = "a Pro-Russian line and Notre-Dame, no digits"
        out = self.g.nowrap_digit_hyphens(src)
        self.assertEqual(out, src)
        self.assertNotIn("span", out)
    def test_share_page_h1_and_dek_wrap_but_card_fields_do_not(self):
        t = (ROOT / "s" / "supreme-court-ar15-bans-trump-doj-sides-with-gun-owners" / "index.html").read_text()
        self.assertIn('<span class="nb">AR-15</span>', t)
        self.assertIn('.nb{white-space:nowrap}', t)
        self.assertNotIn('<span class="nb">', t[t.find("<title>"):t.find("</head>")])
        self.assertIn("AR-15", t[t.find("<title>"):t.find("</title>")])

