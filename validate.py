#!/usr/bin/env python3
"""Validate stories.json against stories.schema.json plus FNN writer rules. Exit 1 on any error."""
import json,os,re,sys
from jsonschema import Draft202012Validator, FormatChecker
feed=json.load(open('stories.json')); sch=json.load(open('stories.schema.json'))
errs=[f"schema: {'/'.join(map(str,e.path))}: {e.message}" for e in Draft202012Validator(sch,format_checker=FormatChecker()).iter_errors(feed)]
BANNED=r'\b(satire|satirical|parody|Kern|Chado|Mak|Stu|Rayb|H[1-5]|sidecar|prototype)\b'
CAPS=r'\b(NEEDS|TODO|EXAMPLE)\b'
# Optional long-read body (RE + Developer, Nov 30, 2026). 'body' stays the 80-100 word short version of every story;
# 'full_body' carries the full text and is shown on the stories.* article page when present.
FULL_MIN,FULL_MAX=150,2500
slugs=[s['slug'] for s in feed['stories']]
if len(slugs)!=len(set(slugs)): errs.append('duplicate slugs')
if feed.get('lead') and feed['lead'] not in slugs: errs.append('lead not in stories')
for s in feed['stories']:
    p=s['slug']; wc=len(s['body'].split())
    if not 80<=wc<=100: errs.append(f'{p}: body {wc} words')
    if re.search(r'https?://|www\.|\]\(|Sources:',s['body']): errs.append(f'{p}: link in body')
    if 'full_body' in s:
        fb=s['full_body']; fw=len(re.sub(r'(?m)^[ \t]*(?:## |- |~ )','',fb).split()) if isinstance(fb,str) else 0   # markers are not words
        if not FULL_MIN<=fw<=FULL_MAX: errs.append(f'{p}: full_body {fw} words (allowed {FULL_MIN}-{FULL_MAX})')
        elif fw<=wc: errs.append(f'{p}: full_body is not longer than body')
        if isinstance(fb,str):
            if re.search(r'https?://|www\.|\]\(|Sources:',fb): errs.append(f'{p}: link in full_body')
            if re.search(r'<[a-zA-Z/!]',fb): errs.append(f'{p}: markup in full_body (plain text only; > lines for scripture)')
            for para in re.split(r'\n\s*\n',fb):
                lines=[l for l in para.strip().split('\n') if l.strip()]
                q=[l.lstrip().startswith('>') for l in lines]
                if any(q) and not all(q): errs.append(f'{p}: full_body paragraph mixes > quote lines and plain lines'); break
                # Long-read blocks (Hoax Files rebuild, RE M2, Dec 1, 2026; parsed by fnn-stories words.longread_blocks):
                # '## ' = a one-line section subhead; every line '- ' = a list; every line '~ ' = a tag line. No mixing.
                st=[l.strip() for l in lines]
                if any(l.startswith('## ') for l in st) and (len(st)!=1 or len(st[0][3:].split())>12 or not st[0][3:].strip()):
                    errs.append(f'{p}: full_body subhead (## ) must be a one-line paragraph of 1-12 words'); break
                bad=False
                for mk,nm in (('- ','list'),('~ ','tag line')):
                    m=[l.startswith(mk) for l in st]
                    if any(m) and not all(m): errs.append(f'{p}: full_body paragraph mixes {nm} ({mk.strip()}) lines and plain lines'); bad=True; break
                    if all(m) and any(not l[2:].strip() for l in st): errs.append(f'{p}: full_body has an empty {nm} item'); bad=True; break
                if bad: break
                if len(' '.join(lines).split())>400: errs.append(f'{p}: full_body has a paragraph over 400 words'); break
    # The json.dumps scan below sees a newline as the two characters '\\n', so a word that opens a paragraph or line has
    # no word boundary there and is missed (e.g. '\\n\\nKern'). Line starts in body and full_body are checked here (RE, Nov 30, 2026).
    for fld in ('body','full_body'):
        tx=s.get(fld)
        if not isinstance(tx,str): continue
        for m in re.finditer(BANNED,tx,re.I):
            if re.search(r'\n[ \t>]*$',tx[:m.start()]): errs.append(f'{p}: banned word {m.group(0)!r} ({fld} line start)')
        for m in re.finditer(CAPS,tx):   # same blind spot for the internal markers (RE, Nov 30, 2026, 10:25 PM ET)
            if re.search(r'\n[ \t>]*$',tx[:m.start()]): errs.append(f'{p}: internal marker {m.group(0)!r} ({fld} line start)')
    roles=[r.get('role') for r in s['record']]
    if 'then' in s:
        if roles[:2]!=['then','now']: errs.append(f'{p}: record must start then, now')
    elif any(roles): errs.append(f'{p}: then/now roles without then/now')
    for m in re.finditer(BANNED,json.dumps(s,ensure_ascii=False),re.I): errs.append(f'{p}: banned word {m.group(0)!r}')
    for m in re.finditer(CAPS,json.dumps(s,ensure_ascii=False)): errs.append(f'{p}: internal marker {m.group(0)!r}')
    if re.search(r'grok\.me',json.dumps(s)): errs.append(f'{p}: grok.me URL')

# Optional hubs.json checks (The MOGazine evergreen hubs). 'Elo' is allowed.
# Existing paths under https://stories.fnnfakenewsnetwork.com/mogazine/ from the
# live sitemap (fetched 2026-11-30), live HEAD checks, and fnn-stories-site build trees.
EXISTING_MOGAZINE_PATHS = {'', 'index', 'index.html', 'feed', 'feed.xml'}
KEBAB = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
if os.path.exists('hubs.json'):
    hubsdoc = json.load(open('hubs.json'))
    reserved = set(hubsdoc.get('reserved') or [])
    for req in ('feed', 'feed.xml'):
        if req not in reserved:
            errs.append(f'hubs.json: reserved missing {req!r}')
    hubs = hubsdoc.get('hubs')
    if not isinstance(hubs, list):
        errs.append('hubs.json: missing hubs list')
        hubs = []
    seen_hubs = set()
    seen_names = set()
    by_slug = {s['slug']: s for s in feed['stories']}
    for i, h in enumerate(hubs):
        if not isinstance(h, dict):
            errs.append(f'hubs.json: hub[{i}] is not an object')
            continue
        slug = h.get('slug')
        loc = slug or f'hub[{i}]'
        if not slug or not isinstance(slug, str):
            errs.append(f'hubs.json: hub[{i}] missing slug')
            continue
        if slug in seen_hubs:
            errs.append(f'hubs.json: duplicate hub slug {slug}')
        seen_hubs.add(slug)
        if not KEBAB.match(slug):
            errs.append(f'hubs.json: {loc}: not kebab-case')
        if slug in reserved:
            errs.append(f'hubs.json: {loc}: reserved slug')
        if slug in by_slug:
            errs.append(f'hubs.json: {loc}: collides with a story slug')
        if slug in EXISTING_MOGAZINE_PATHS:
            errs.append(f'hubs.json: {loc}: collides with existing /mogazine/{slug or "index"} path')
        name = h.get('name')
        if not isinstance(name, str) or not name.strip():
            errs.append(f'hubs.json: {loc}: missing name')
        blurb = h.get('blurb', '')
        if not isinstance(blurb, str) or not blurb.strip():
            errs.append(f'hubs.json: {loc}: missing blurb')
        else:
            if re.search(r'https?://|www\.|\]\(', blurb):
                errs.append(f'hubs.json: {loc}: URL in blurb')
            if '\n' in blurb.strip():
                errs.append(f'hubs.json: {loc}: blurb is not one line')
        for m in re.finditer(BANNED, json.dumps(h, ensure_ascii=False), re.I):
            errs.append(f'hubs.json: {loc}: banned word {m.group(0)!r}')
        blob = json.dumps(h, ensure_ascii=False)
        if re.search(r'\bdesk\b', blob, re.I):
            errs.append(f'hubs.json: {loc}: banned word \'desk\'')
        if re.search(r'Page Six', blob, re.I):
            errs.append(f'hubs.json: {loc}: banned phrase \'Page Six\'')
        if re.search(r'(?:www\.fnnfakenewsnetwork\.com|github\.io|grok\.me)', blob, re.I):
            errs.append(f'hubs.json: {loc}: www, github.io or grok.me link')
        hname = (name or '').strip().casefold()
        if hname and hname in seen_names:
            errs.append(f'hubs.json: {loc}: duplicate hub name {name!r}')
        seen_names.add(hname)
        stories = h.get('stories')
        if not isinstance(stories, list):
            errs.append(f'hubs.json: {loc}: missing stories list')
            stories = []
        dupes = sorted({p for p in stories if stories.count(p) > 1})
        for p in dupes:
            errs.append(f'hubs.json: {loc}: story listed twice {p}')
        for p in stories:
            if p not in by_slug:
                errs.append(f'hubs.json: {loc}: unknown story {p}')
            elif by_slug[p].get('section') != 'mogazine':
                errs.append(f'hubs.json: {loc}: {p} is not section mogazine')
        published = h.get('published')
        if published is not True and published is not False:
            errs.append(f'hubs.json: {loc}: published must be a boolean')
        elif len(stories) < 2 and published is not False:
            errs.append(f'hubs.json: {loc}: published must be false with fewer than 2 stories')
        dates = [by_slug[p]['date'] for p in stories if p in by_slug]
        if dates != sorted(dates, reverse=True):
            errs.append(f'hubs.json: {loc}: stories are not newest first')

# Share pages s/<slug>/ (S3, Review Everything, Dec 1, 2026). Rich's rule: no link ever points at grok.me.
# Every file under s/ (and 404.html) is scanned. Share pages never redirect (no location.replace, no meta refresh).
# The share page of a built story (in stories.json, not in tools/held_as_published.txt) has canonical, og:url and the
# read link on https://stories.fnnfakenewsnetwork.com/story/<slug>/. Write pages with tools/gen_share_pages.py.
GROK=re.compile(r'grok\.me',re.I)
REDIR=re.compile(r'location\.(?:replace|href|assign)|http-equiv\s*=\s*["\']?refresh',re.I)
if not os.path.isdir('s'): errs.append('s/: share-page folder missing')
else:
    held_p=os.path.join('tools','held_as_published.txt')
    held={l.strip() for l in open(held_p) if l.strip() and not l.startswith('#')} if os.path.exists(held_p) else set()
    if not os.path.exists(held_p): errs.append('tools/held_as_published.txt missing')
    stories_by_slug={s['slug']:s for s in feed['stories']}
    for root,_,files in os.walk('s'):
        for fn in files:
            fp=os.path.join(root,fn); raw=open(fp,'rb').read().decode('utf-8','replace')
            if GROK.search(raw): errs.append(f'{fp}: grok.me')
    for slug in sorted(os.listdir('s')):
        ip=os.path.join('s',slug,'index.html')
        if not os.path.isfile(ip): errs.append(f's/{slug}: no index.html'); continue
        t=open(ip,encoding='utf-8').read()
        if REDIR.search(t): errs.append(f's/{slug}: share page redirects (location.* or meta refresh)')
        if slug in stories_by_slug and slug not in held:
            u=f'https://stories.fnnfakenewsnetwork.com/story/{slug}/'
            for want in (f'<link rel="canonical" href="{u}">', f'<meta property="og:url" content="{u}">', f'<a href="{u}">'):
                if want not in t: errs.append(f's/{slug}: missing {want}')
for fp in ('404.html',):
    if os.path.exists(fp) and GROK.search(open(fp,encoding='utf-8').read()): errs.append(f'{fp}: grok.me')

# KJV-only scripture (Rich, Dec 26, 2026): Faith, Family and Freedom scripture must be King James Version only.
# Fails any story that cites the New King James Version (NKJV / New King James), and any Bible Gateway passage link
# whose version= is anything other than KJV (ESV, NIV, NKJV, NLT, CSB, NASB, ...). Bible Gateway passage links with no
# version= at all also fail. Bible Gateway news/article pages (/learn/...) are not passage links and are not checked.
# Attributed news reports of another translation's wording (e.g. a label noting YouVersion published its NIV text)
# are not blocked, as long as FNN's own Bible Gateway citation links the KJV.
NKJV=re.compile(r'NKJV|New King James',re.I)
BG_PASSAGE=re.compile(r'biblegateway[.]com/passage/[^\s"\'<>]*',re.I)
BG_VERSION=re.compile(r'[?&](?:amp;)?version=([^&\s"\'<>]*)',re.I)
def kjv_problems(blob):
    probs=[]
    if NKJV.search(blob): probs.append('cites NKJV / New King James Version')
    for u in BG_PASSAGE.findall(blob):
        vs=BG_VERSION.findall(u)
        if not vs: probs.append(f'Bible Gateway passage link without version=KJV: {u}')
        for v in vs:
            if v.upper()!='KJV': probs.append(f'Bible Gateway link to non-KJV version {v or "(empty)"}: {u}')
    return probs
for s in feed['stories']:
    for pr in kjv_problems(json.dumps(s,ensure_ascii=False)):
        errs.append(f"{s['slug']}: {pr} (scripture must be KJV only)")
if os.path.exists('hubs.json'):
    for pr in kjv_problems(open('hubs.json',encoding='utf-8').read()):
        errs.append(f'hubs.json: {pr} (scripture must be KJV only)')

for e in errs: print('ERROR',e)
print(f"{len(feed['stories'])} stories, {sum('then' in s for s in feed['stories'])} THEN|NOW, {len(errs)} errors")
sys.exit(1 if errs else 0)
