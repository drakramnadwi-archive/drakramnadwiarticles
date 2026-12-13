"""Write the static site's data files.

docs/data/index.json      one row per post (metadata, excerpt, translated titles)
docs/data/m/YYYY-MM.json  {"t": {id: text}, "tr": {id: {lang: {title, text}}}} per month
docs/data/s/<key>.json    search index shards: {token: [ids]} (original text + translations)
docs/data/s/keys.json     list of shard keys
docs/data/latest.json     latest 60 articles/notes with per-language titles and excerpts (read by the email worker)
docs/feed*.xml            RSS feeds (all languages + one per language)
"""
import json, re, sys, os, collections, shutil, unicodedata
from datetime import datetime, timezone
from email.utils import format_datetime
from html import escape

A = json.load(open(sys.argv[1], encoding='utf-8'))
T = json.load(open(sys.argv[2], encoding='utf-8')) if os.path.exists(sys.argv[2]) else {}
site = sys.argv[3]
SITE_URL = os.environ.get('SITE_URL', 'https://www.drakramnadwiarticles.com').rstrip('/')
for d in ('m', 's'):
    shutil.rmtree(f'{site}/data/{d}', ignore_errors=True)
    os.makedirs(f'{site}/data/{d}', exist_ok=True)
if os.path.exists(f'{site}/data/translations.json'):
    os.remove(f'{site}/data/translations.json')

FOOTER = re.compile(r'\n[^\n]*(whatsapp|channel on|telegram\.me|t\.me/)[^\n]*(\n\s*https?://\S+)?\s*$', re.I)
SKIP = re.compile(r'^(in the name of|bismillah|بسم|by:|بقلم|از:|oxford|أوكسفورد|اوكسفورد|آکسفورڈ|آكسفورڈ|\d{1,2}/\d{1,2}/\d{2,4}|dr\.? mohammad|ڈاکٹر|ڈاكٹر|د\. محمد|محمد أكرم)', re.I)

def strip_footer(t):
    prev = None
    while prev != t:
        prev = t
        t = FOOTER.sub('', t).rstrip()
    return t

def excerpt(text, title, n=220):
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    body = [l for l in lines if l != title and not SKIP.match(re.sub(r'^\W+', '', l))]
    s = re.sub(r'\s+', ' ', re.sub(r'https?://\S+', '', ' '.join(body))).strip()
    return s[:n] + ('…' if len(s) > n else '')

# ---- search normalisation: must match norm()/tokens() in docs/index.html ----
MAP = str.maketrans({'إ': 'ا', 'أ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ی': 'ي', 'ے': 'ي', 'ۓ': 'ي',
                     'ة': 'ه', 'ہ': 'ه', 'ۀ': 'ه', 'ھ': 'ه', 'ک': 'ك', 'ڪ': 'ك', 'ـ': None,
                     '‌': None, '‍': None})
PREFIXES = ('وال', 'بال', 'فال', 'كال', 'لل', 'ال')

def norm(s):
    s = ''.join(c for c in unicodedata.normalize('NFC', s) if not unicodedata.category(c).startswith('M'))
    return s.translate(MAP).lower()

def tokens(s):
    out = set()
    for t in re.findall(r'[^\W_]+', norm(s)):
        for p in PREFIXES:
            if t.startswith(p) and len(t) - len(p) >= 2:
                t = t[len(p):]
                break
        if len(t) >= 2:
            out.add(t)
    return out

def key_of(tok):
    return '-'.join(format(ord(c), 'x') for c in tok[:2])

A.sort(key=lambda a: a['date'])
index, posts = [], []
shards = collections.defaultdict(lambda: {'t': {}, 'tr': {}})
postings = collections.defaultdict(list)
for a in A:
    text = strip_footer(a['text'])
    if not text and not a['photos']:
        continue
    tr = {l: {'title': v['title'], 'text': strip_footer(v['text'])} for l, v in T.get(str(a['id']), {}).items()}
    index.append([a['id'], a['date'][:16], a['lang'], a['kind'], a['cats'], a['title'], excerpt(text, a['title']),
                  len(a['photos']), sorted(tr), {l: v['title'] for l, v in tr.items()}])
    m = a['date'][:7]
    shards[m]['t'][a['id']] = text
    if tr:
        shards[m]['tr'][a['id']] = tr
    if a['kind'] != 'media':
        blob = a['title'] + '\n' + text + '\n' + '\n'.join(v['title'] + '\n' + v['text'] for v in tr.values())
        for t in tokens(blob):
            postings[t].append(a['id'])
        posts.append((a, text, tr))

J = dict(ensure_ascii=False, separators=(',', ':'))
json.dump(index, open(f'{site}/data/index.json', 'w', encoding='utf-8'), **J)
for m, d in shards.items():
    json.dump(d, open(f'{site}/data/m/{m}.json', 'w', encoding='utf-8'), **J)

# search shards (very common words are dropped: they match almost everything)
ndocs = len(posts)
by_key = collections.defaultdict(dict)
for t, ids in postings.items():
    if len(ids) > 0.35 * ndocs:
        continue
    by_key[key_of(t)][t] = ids
for k, d in by_key.items():
    json.dump(d, open(f'{site}/data/s/{k}.json', 'w', encoding='utf-8'), **J)
json.dump(sorted(by_key), open(f'{site}/data/s/keys.json', 'w', encoding='utf-8'), **J)

meta = {'months': sorted(shards.keys()), 'count': len(index), 'updated': A[-1]['date'][:10]}
json.dump(meta, open(f'{site}/data/meta.json', 'w', encoding='utf-8'), **J)

# latest posts for the email subscription worker
latest = []
for a, text, tr in reversed(posts[-60:]):
    v = {'o': {'title': a['title'] or excerpt(text, '', 80), 'ex': excerpt(text, a['title'], 400)}}
    for l, t in tr.items():
        v[l] = {'title': t['title'], 'ex': excerpt(t['text'], t['title'], 400)}
    latest.append({'id': a['id'], 'date': a['date'][:16], 'lang': a['lang'], 'kind': a['kind'], 'v': v})
json.dump(latest, open(f'{site}/data/latest.json', 'w', encoding='utf-8'), **J)

# RSS feeds: latest 50 articles and notes, full text included
TITLE = {'': 'Dr Mohammad Akram Nadwi — articles', 'en': 'Dr Mohammad Akram Nadwi — English articles',
         'ar': 'مقالات الدكتور محمد أكرم الندوي', 'ur': 'ڈاکٹر محمد اکرم ندوی — اردو مضامین'}
def feed(lang):
    items = [p for p in reversed(posts) if not lang or p[0]['lang'] == lang][:50]
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom"><channel>',
           f'<title>{escape(TITLE[lang])}</title><link>{SITE_URL}/</link>',
           f'<atom:link href="{SITE_URL}/feed{"-" + lang if lang else ""}.xml" rel="self" type="application/rss+xml"/>',
           f'<description>{escape(TITLE[lang])}</description><language>{lang or "mul"}</language>',
           f'<lastBuildDate>{format_datetime(datetime.now(timezone.utc))}</lastBuildDate>']
    for a, text, tr in items:
        dt = datetime.fromisoformat(a['date']).replace(tzinfo=timezone.utc)
        link = f'{SITE_URL}/#a-{a["id"]}'
        title = a['title'] or excerpt(text, '', 80)
        d = 'rtl' if a['lang'] in ('ar', 'ur') else 'ltr'
        html = f'<div dir="{d}">' + ''.join(f'<p>{escape(p)}</p>' for p in text.split('\n') if p.strip()) + \
               f'</div><p><a href="{link}">Read on the archive</a></p>'
        out.append(f'<item><title>{escape(title)}</title><link>{link}</link><guid isPermaLink="false">post-{a["id"]}</guid>'
                   f'<pubDate>{format_datetime(dt)}</pubDate><description>{escape(excerpt(text, a["title"], 400))}</description>'
                   + ''.join(f'<category>{escape(c)}</category>' for c in a['cats'])
                   + f'<content:encoded><![CDATA[{html.replace("]]>", "]]&gt;")}]]></content:encoded></item>')
    out.append('</channel></rss>')
    open(f'{site}/feed{"-" + lang if lang else ""}.xml', 'w', encoding='utf-8').write('\n'.join(out))
for l in ('', 'en', 'ar', 'ur'):
    feed(l)

print(f'{len(index)} entries, {len(shards)} month shards, {len(by_key)} search shards, {len(postings):,} search terms')
