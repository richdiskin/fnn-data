#!/usr/bin/env python3
"""Tests for validate.py: optional full_body (long reads, RE + Developer, Nov 30, 2026) and the removal of 'edge' and 'lean'
from BANNED (Rich's order, Nov 30, 2026, 9:55 PM ET; fnn-data ab66711).

Every case runs the real validate.py on a temporary copy of this repo's data. Fixture stories are test-only (slug
test-fixture-longread, headline marked TEST FIXTURE), live only in the temp copy, and are never published. The long
real-text fixture reuses the words already published on s/goodwin-no-one-is-left-behind/index.html.
Run: python3 -m unittest -v tests/test_validate_longread.py   (from the repo root)"""
import copy, html, json, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FEED = json.loads((ROOT / "stories.json").read_text())
PROV_3_5 = "Trust in the LORD with all thine heart; and lean not unto thine own understanding."   # KJV, exact

def goodwin_text():
    t = (ROOT / "s" / "goodwin-no-one-is-left-behind" / "index.html").read_text()
    paras = re.findall(r'<p class="(?:lede|body)">(.*?)</p>', t, re.S)
    return "\n\n".join(html.unescape(re.sub(r"<[^>]+>", "", p)).strip() for p in paras)

def base_story():
    s = copy.deepcopy(next(x for x in FEED["stories"] if x.get("section") == "faith" and "then" not in x))
    s["slug"] = "test-fixture-longread"
    s["headline"] = "TEST FIXTURE: long read layout check (never published)"
    s.pop("headline_now", None)
    return s

def run(mutate=None, hubs_mutate=None):
    d = Path(tempfile.mkdtemp(prefix="fnn-validate-"))
    try:
        for f in ("validate.py", "stories.schema.json", "hubs.json", "404.html"):
            shutil.copy(ROOT / f, d / f)
        shutil.copytree(ROOT / "s", d / "s"); (d / "tools").mkdir()   # S3 share-page checks (Dec 1) need s/ and the held list
        shutil.copy(ROOT / "tools" / "held_as_published.txt", d / "tools" / "held_as_published.txt")
        feed = copy.deepcopy(FEED)
        if mutate: mutate(feed)
        (d / "stories.json").write_text(json.dumps(feed, ensure_ascii=False))
        if hubs_mutate:
            h = json.loads((d / "hubs.json").read_text()); hubs_mutate(h)
            (d / "hubs.json").write_text(json.dumps(h, ensure_ascii=False))
        r = subprocess.run([sys.executable, "validate.py"], cwd=d, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr
    finally:
        shutil.rmtree(d)

def with_story(**fields):
    def m(feed):
        s = base_story(); s.update(fields); feed["stories"].append(s)
    return m

def words(n, label="Test fixture filler word"):
    w = label.split(); return " ".join(w[i % len(w)] for i in range(n))

class ExistingData(unittest.TestCase):
    def test_existing_feed_still_validates(self):
        code, out = run()
        self.assertEqual(code, 0, out); self.assertIn(" 0 errors", out)

class FullBody(unittest.TestCase):
    def test_long_real_text_passes(self):
        t = goodwin_text(); self.assertGreater(len(t.split()), 400)
        code, out = run(with_story(full_body=t)); self.assertEqual(code, 0, out)
    def test_long_with_scripture_block_passes(self):
        t = goodwin_text() + "\n\n> " + PROV_3_5 + "\n> \u2014 Proverbs 3:5 (KJV)"
        code, out = run(with_story(full_body=t)); self.assertEqual(code, 0, out)
    def test_900_words_passes(self):
        t = "\n\n".join(words(90) + "." for _ in range(10))
        code, out = run(with_story(full_body=t)); self.assertEqual(code, 0, out)
    def test_2500_words_passes(self):
        t = "\n\n".join(words(250) + "." for _ in range(10))
        code, out = run(with_story(full_body=t)); self.assertEqual(code, 0, out)
    def test_over_max_fails(self):
        t = "\n\n".join(words(250) + "." for _ in range(10)) + "\n\nOne more."
        code, out = run(with_story(full_body=t)); self.assertEqual(code, 1, out); self.assertIn("full_body 2502 words", out)
    def test_under_min_fails(self):
        code, out = run(with_story(full_body=words(149) + ".")); self.assertEqual(code, 1, out); self.assertIn("full_body 149 words", out)
    def test_not_a_string_fails(self):
        code, out = run(with_story(full_body=["a", "b"])); self.assertEqual(code, 1, out); self.assertIn("schema", out)
    def test_link_in_full_body_fails(self):
        code, out = run(with_story(full_body=goodwin_text() + "\n\nMore at https://example.com/x"))
        self.assertEqual(code, 1, out); self.assertIn("link in full_body", out)
    def test_markup_in_full_body_fails(self):
        code, out = run(with_story(full_body=goodwin_text() + "\n\n<b>bold</b> words"))
        self.assertEqual(code, 1, out); self.assertIn("markup in full_body", out)
    def test_mixed_quote_paragraph_fails(self):
        code, out = run(with_story(full_body=goodwin_text() + "\n\n> " + PROV_3_5 + "\nplain line"))
        self.assertEqual(code, 1, out); self.assertIn("mixes > quote lines", out)
    def test_short_body_still_80_to_100_with_full_body(self):
        for n in (79, 101):
            code, out = run(with_story(body=words(n) + ".", full_body=goodwin_text()))
            self.assertEqual(code, 1, out); self.assertIn(f"body {n} words", out)
    def test_short_body_still_80_to_100_without_full_body(self):
        for n in (40, 101):
            code, out = run(with_story(body=words(n) + "."))
            self.assertEqual(code, 1, out); self.assertIn(f"body {n} words", out)
    def test_short_body_80_and_100_pass(self):
        for n in (80, 100):
            code, out = run(with_story(body=words(n) + ".")); self.assertEqual(code, 0, out)
    def test_body_still_required(self):
        def m(feed):
            s = base_story(); s.pop("body"); s["full_body"] = goodwin_text(); feed["stories"].append(s)
        code, out = run(m); self.assertEqual(code, 1, out)

class BannedWords(unittest.TestCase):
    def test_kjv_proverbs_3_5_passes_in_full_body(self):
        code, out = run(with_story(full_body=goodwin_text() + "\n\n> " + PROV_3_5 + "\n> \u2014 Proverbs 3:5 (KJV)"))
        self.assertEqual(code, 0, out)
    def test_kjv_proverbs_3_5_passes_as_pull_quote(self):
        code, out = run(with_story(pull_quote=PROV_3_5)); self.assertEqual(code, 0, out)
    def test_prose_edge_and_lean_pass(self):
        for phrase in ("They sat at the water's edge and prayed.", "He played edge rusher at Ohio State.",
                       "We lean on the Lord in hard seasons.", "I lean on my wife every day.",
                       "Her lean years ended.", "The city stood on the edge of the river.", "She gave her sister an edge of lace."):
            code, out = run(with_story(full_body=goodwin_text() + "\n\n" + phrase)); self.assertEqual(code, 0, phrase + "\n" + out)
    def test_banned_word_at_body_paragraph_start_refused(self):
        base = base_story()["body"].split()
        for w in ("Kern", "H2", "satire"):
            b = " ".join(base[:40]) + "\n\n" + w + " " + " ".join(base[41:])
            self.assertTrue(80 <= len(b.split()) <= 100)
            code, out = run(with_story(body=b))
            self.assertEqual(code, 1, w + out); self.assertIn(f"banned word '{w}' (body line start)", out)
    def test_body_paragraphs_without_banned_words_pass(self):
        base = base_story()["body"].split()
        code, out = run(with_story(body=" ".join(base[:40]) + "\n\n" + " ".join(base[40:])))
        self.assertEqual(code, 0, out)
    def test_marker_at_body_paragraph_start_refused(self):
        base = base_story()["body"].split()
        for w in ("NEEDS", "TODO", "EXAMPLE"):
            b = " ".join(base[:40]) + "\n\n" + w + " " + " ".join(base[41:])
            code, out = run(with_story(body=b))
            self.assertEqual(code, 1, w + out); self.assertIn(f"internal marker '{w}' (body line start)", out)
    def test_marker_at_full_body_paragraph_start_refused(self):
        for tail in ("\n\nTODO check this.", "\n\nNEEDS a source.", "\n\n> EXAMPLE verse\n> \u2014 x"):
            code, out = run(with_story(full_body=goodwin_text() + tail))
            self.assertEqual(code, 1, repr(tail) + out); self.assertIn("internal marker", out)
    def test_kern_still_refused(self):
        code, out = run(with_story(deck="Kern says yes")); self.assertEqual(code, 1, out); self.assertIn("banned word 'Kern'", out)
    def test_h1_to_h5_still_refused(self):
        for h in ("H1", "H2", "H3", "H4", "H5"):
            code, out = run(with_story(deck=f"The {h} pick holds")); self.assertEqual(code, 1, out); self.assertIn(f"banned word '{h}'", out)
    def test_h6_and_other_words_unchanged(self):
        code, out = run(with_story(deck="The H6 line holds")); self.assertEqual(code, 0, out)
        for w in ("satire", "satirical", "parody", "Chado", "Mak", "Stu", "Rayb", "sidecar", "prototype"):
            code, out = run(with_story(deck=f"a {w} here")); self.assertEqual(code, 1, w + out); self.assertIn("banned word", out)
    def test_banned_word_at_full_body_paragraph_start_refused(self):
        # json.dumps writes a newline as '\\n', which hid a word at the start of a paragraph from the old scan
        for tail in ("\n\nKern said so.", "\n\n> H3 here\n> \u2014 x", "\n\nAt the start.\nsatire on a new line"):
            code, out = run(with_story(full_body=goodwin_text() + tail))
            self.assertEqual(code, 1, repr(tail) + out); self.assertIn("banned word", out)

class LongReadBlocks(unittest.TestCase):
    """Subheads, lists and tag lines in full_body (Hoax Files rebuild, RE M2, Dec 1, 2026)."""
    def test_subhead_list_and_tag_pass(self):
        fb = "~ Outlet \u00b7 SPIN\n~ As printed on the graphic: X\n\n## What they sold\n\n" + goodwin_text() + "\n\nIntro:\n\n- one item\n- two item"
        code, out = run(with_story(full_body=fb)); self.assertEqual(code, 0, out)
    def test_existing_hoax_entry_passes(self):
        code, out = run(); self.assertEqual(code, 0, out)
    def test_multiline_subhead_fails(self):
        code, out = run(with_story(full_body=goodwin_text() + "\n\n## What they sold\nmore words"))
        self.assertEqual(code, 1, out); self.assertIn("subhead (## ) must be a one-line paragraph", out)
    def test_long_subhead_fails(self):
        code, out = run(with_story(full_body=goodwin_text() + "\n\n## " + words(13)))
        self.assertEqual(code, 1, out); self.assertIn("subhead (## )", out)
    def test_mixed_list_fails(self):
        code, out = run(with_story(full_body=goodwin_text() + "\n\n- an item\nplain line"))
        self.assertEqual(code, 1, out); self.assertIn("mixes list (-) lines", out)
    def test_mixed_tag_fails(self):
        code, out = run(with_story(full_body=goodwin_text() + "\n\n~ a tag\nplain line"))
        self.assertEqual(code, 1, out); self.assertIn("mixes tag line (~) lines", out)
    def test_markers_are_not_words(self):
        # 149 words plus 2 markers: counting the markers would make it 151 and pass; it must fail at 149
        fb = "## Head\n\n" + words(147) + "\n\n- " + "x"
        code, out = run(with_story(full_body=fb)); self.assertEqual(code, 1, out); self.assertIn("full_body 149 words", out)

if __name__ == "__main__":
    unittest.main(verbosity=2)
