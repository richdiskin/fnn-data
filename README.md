# FNN stories feed

Public story feed for the FNN Fake News Network app (www.fnnfakenewsnetwork.com).

- `stories.json`: the current edition. The app reads it from
  https://raw.githubusercontent.com/richdiskin/fnn-data/main/stories.json
- `stories.schema.json`: JSON Schema (draft 2020-12) for the feed.
- `validate.py`: checks the feed against the schema and the writing rules. Run `python3 validate.py` before every push; it must report 0 errors.

Rules: story bodies carry no links (every source goes in `record`), `slug` never changes after publish, and `then`/`now` are optional but come as a pair.

## Long reads: `full_body` (optional)

`body` stays required and stays 80-100 words on every story: it is the short version used on cards, feeds and share text.
A story may also carry `full_body`, the full-length text, which the stories.* article page shows instead of `body`.

- 150-2500 words (counted by `validate.py`), and longer than `body`. Schema: string, 600-20000 characters.
- Plain text. No URLs, no `Sources:`, no HTML. Paragraphs are separated by one blank line; no paragraph over 400 words.
- Scripture or a long quote: a paragraph whose every line starts with `> `. A last line starting with `> — ` is the citation:

      > Trust in the LORD with all thine heart; and lean not unto thine own understanding.
      > — Proverbs 3:5 (KJV)

- The same banned-word rules apply as everywhere else in the story. Stories without `full_body` are unchanged.
- Tests: `python3 -m unittest -v tests/test_validate_longread.py`.

## Share pages `s/<slug>/` (S3, Review Everything, Dec 1, 2026)

- Write them only with `python3 tools/gen_share_pages.py <new slugs>` (a desk run) or `--all` (idempotent). Never copy an old page.
- A built story's page links to `https://stories.fnnfakenewsnetwork.com/story/<slug>/` (canonical, og:url, "Read the story on FNN").
- A stub (an s/ slug with no stories.* page: old share cards and `tools/held_as_published.txt`) is a self-contained noindex FNN page with one link to stories.*.
- No page redirects and nothing under `s/` (or `404.html`) may contain grok.me: `validate.py` fails on it.
- Keep `tools/held_as_published.txt` equal to fnn-stories `builder/config.json` `held_as_published`.
- Tests: `python3 -m unittest -v tests/test_share_pages.py`.

## Today’s Paper page `today/index.html` (Dec 26, 2026)

- The home page “Today’s Paper” heading links to https://richdiskin.github.io/fnn-data/today/.
- `today/index.html` is a fixed forwarding page to https://stories.fnnfakenewsnetwork.com/todays-paper/, which the stories site rebuilds from `stories.json` on every publish. It carries no date and no story text, so it cannot go stale.
- Do not write a dated snapshot of the day’s stories into `today/index.html`. `python3 tools/build_today.py --check` confirms the forwarding page is in place; `python3 tools/build_today.py` restores it if it changed.
