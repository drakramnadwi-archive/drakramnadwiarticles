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

REVIEWED = {}
_rv = os.path.join(os.path.dirname(sys.argv[2]) or '.', 'reviewed.json')
if os.path.exists(_rv):
    REVIEWED = {str(k): set(v) for k, v in json.load(open(_rv, encoding='utf-8')).items()}
doc_toks = {}
A.sort(key=lambda a: a['date'])
index, posts = [], []
shards = collections.defaultdict(lambda: {'t': {}, 'tr': {}})
postings = collections.defaultdict(list)
for a in A:
    text = strip_footer(a['text'])
    if not text and not a['photos']:
        continue
    tr = {l: {'title': v['title'], 'text': strip_footer(v['text']), **({'rv': 1} if l in REVIEWED.get(str(a['id']), ()) else {})}
          for l, v in T.get(str(a['id']), {}).items()}
    index.append([a['id'], a['date'][:16], a['lang'], a['kind'], a['cats'], a['title'], excerpt(text, a['title']),
                  len(a['photos']), sorted(tr), {l: v['title'] for l, v in tr.items()}])
    m = a['date'][:7]
    shards[m]['t'][a['id']] = text
    if tr:
        shards[m]['tr'][a['id']] = tr
    if a['kind'] != 'media':
        blob = a['title'] + '\n' + text + '\n' + '\n'.join(v['title'] + '\n' + v['text'] for v in tr.values())
        tk = tokens(blob)
        doc_toks[a['id']] = tk
        for t in tk:
            postings[t].append(a['id'])
        posts.append((a, text, tr))

# related articles: shared rare terms, weighted by idf (cross-language, since translations are included)
import math
ndocs_all = max(1, len(doc_toks))
idf = {t: math.log(ndocs_all / len(ids)) for t, ids in postings.items() if 2 <= len(ids) <= 120}
kind_of = {a['id']: a['kind'] for a, _, _ in posts}
related = {}
for did, tk in doc_toks.items():
    top = sorted((t for t in tk if t in idf), key=idf.get, reverse=True)[:40]
    sc = collections.Counter()
    for t in top:
        w = idf[t]
        for o in postings[t]:
            if o != did:
                sc[o] += w
    best = [o for o, v in sc.most_common(12) if kind_of.get(o) == 'article' and v > 8][:4]
    if best:
        related[did] = best
date_of = {a['id']: a['date'][:7] for a, _, _ in posts}
for did, rel in related.items():
    shards[date_of[did]].setdefault('rel', {})[did] = rel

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

# ---------------- static article pages: /a/<id>/ (link previews, search engines, sharing) ----------------
CATS = {'quran': ["Qur'an & Tafsir", 'القرآن والتفسير', 'قرآن و تفسیر'], 'hadith': ['Hadith & Sunnah', 'الحديث والسنة', 'حدیث و سنت'],
        'fiqh': ['Fiqh & Rulings', 'الفقه والأحكام', 'فقہ و احکام'], 'aqidah': ['Belief & Theology', 'العقيدة والفكر', 'عقیدہ و فکر'],
        'seerah': ['Seerah & History', 'السيرة والتاريخ', 'سیرت و تاریخ'], 'scholars': ['Scholars & Obituaries', 'أعلام وتراجم', 'علماء و تذکرے'],
        'travel': ['Travel Diaries', 'الرحلات', 'سفرنامے'], 'spirituality': ['Spirituality & Character', 'التزكية والأخلاق', 'تزکیہ و اخلاق'],
        'family': ['Women, Family & Society', 'المرأة والأسرة والمجتمع', 'خواتین، خاندان و معاشرہ'], 'education': ['Knowledge & Education', 'العلم والتعليم', 'علم و تعلیم'],
        'language': ['Language & Literature', 'اللغة والأدب', 'زبان و ادب'], 'contemporary': ['Ummah & Current Affairs', 'قضايا الأمة المعاصرة', 'امت اور عصری مسائل'],
        'events': ['Courses & Announcements', 'الدورات والإعلانات', 'کورسز و اعلانات']}
UIX = {'en': 0, 'ar': 1, 'ur': 2}
PS = {  # page strings, by the article's original language
    'en': dict(site='Article archive', name='Dr Mohammad Akram Nadwi', orig='Original', mt='Machine translation — not yet reviewed. The original is the authoritative text.',
               rv='Reviewed translation', open='Open in the archive', share='Share', copy='Copy link', copied='Copied', related='Related articles',
               jump='Read in', report='Report a translation problem', home='All articles'),
    'ar': dict(site='أرشيف المقالات', name='الدكتور محمد أكرم الندوي', orig='الأصل', mt='ترجمة آلية لم تُراجع بعد، والنص المعتمد هو الأصل.',
               rv='ترجمة مراجَعة', open='افتح في الأرشيف', share='مشاركة', copy='نسخ الرابط', copied='تم النسخ', related='مقالات ذات صلة',
               jump='اقرأ بـ', report='الإبلاغ عن خطأ في الترجمة', home='كل المقالات'),
    'ur': dict(site='مضامین کا آرکائیو', name='ڈاکٹر محمد اکرم ندوی', orig='اصل', mt='مشینی ترجمہ — ابھی نظرثانی نہیں ہوئی۔ مستند متن اصل ہی ہے۔',
               rv='نظرثانی شدہ ترجمہ', open='آرکائیو میں کھولیں', share='شیئر کریں', copy='لنک کاپی کریں', copied='کاپی ہو گیا', related='متعلقہ مضامین',
               jump='پڑھیں', report='ترجمے میں غلطی کی اطلاع دیں', home='تمام مضامین'),
}
LN = {'en': ['English', 'الإنجليزية', 'انگریزی'], 'ar': ['Arabic', 'العربية', 'عربی'], 'ur': ['Urdu', 'الأردية', 'اردو']}
PREVIEW = os.environ.get('SITE_PREVIEW', '1') == '1'          # keep search engines out until vetting is finished
CF_BEACON = '9ec95cc8dfde448fa3b9dc90041ae137'
SUB_API = 'https://subscribe.drakramnadwiarticles.com'
title_of = {}
for a, text, tr in posts:
    title_of[a['id']] = (a['title'] or excerpt(text, '', 80), a['lang'])

shutil.rmtree(f'{site}/a', ignore_errors=True)
os.makedirs(f'{site}/a', exist_ok=True)
open(f'{site}/a/a.css', 'w', encoding='utf-8').write("""
:root{color-scheme:light dark;--bg:light-dark(#fff,#15191d);--ink:light-dark(#191b1c,#e6e8ea);--mute:light-dark(#595959,#a9b0b6);--band:#212d39;--band2:light-dark(#f2f2f2,#1f262d);--line:light-dark(#ddd,#2e3740);--acc:#ffa600;--acctx:light-dark(#8a5a00,#ffc04d)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.75 "Open Sans",system-ui,sans-serif}
header{background:var(--band);color:#fff;border-bottom:4px solid var(--acc)}header .w{display:flex;align-items:center;gap:16px;padding:12px 16px;flex-wrap:wrap}
header img{height:46px;width:auto}header a{color:#fff;text-decoration:none}header .t{font:600 18px Poppins,"Noto Naskh Arabic",sans-serif}header .home{margin-inline-start:auto;font:500 15px Poppins,sans-serif;background:#ffffff1a;padding:8px 14px;border-radius:4px}
.w{max-width:760px;margin:0 auto}main{padding:8px 16px 60px}.meta{color:var(--mute);font-size:14px;margin-top:22px}.meta a{color:inherit}
h1{font:500 clamp(24px,3.6vw,32px)/1.35 Poppins,"Noto Naskh Arabic",sans-serif;margin:8px 0 16px}h1::after{content:"";display:block;width:50px;height:2px;background:var(--acc);margin-top:12px}
.ar{font-family:"Noto Naskh Arabic",serif}.ur{font-family:"Noto Nastaliq Urdu",serif}h1.ur,h2.ur{line-height:2}
.body{white-space:pre-wrap;overflow-wrap:anywhere}.body.ar{font-size:21px;line-height:1.95}.body.ur{font-size:20px;line-height:2.35}.body a{color:var(--acctx)}
.jump{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0}.jump a,.btn{border:1px solid var(--line);border-radius:4px;padding:6px 12px;color:var(--ink);text-decoration:none;font-size:15px;background:none;cursor:pointer;font-family:inherit;min-height:40px;display:inline-flex;align-items:center;gap:6px}
.share{display:flex;flex-wrap:wrap;gap:8px;margin:26px 0;padding:14px 0;border-block:1px solid var(--line)}.btn.wa{background:#25d366;border-color:#25d366;color:#fff}.btn.tg{background:#229ed9;border-color:#229ed9;color:#fff}.btn.open{background:var(--acc);border-color:var(--acc);color:#212d39;font-weight:600}
section.tr{margin-top:40px;padding-top:8px;border-top:3px solid var(--acc)}section.tr h2{font:500 22px/1.5 Poppins,"Noto Naskh Arabic",sans-serif;margin:10px 0}.note{border-inline-start:3px solid var(--acc);background:var(--band2);padding:8px 12px;font-size:14px;margin:10px 0}.note a{color:var(--acctx)}
.rel h2{font:500 20px Poppins,sans-serif}.rel a{display:block;padding:10px 0;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none}.rel a:hover{color:var(--acctx)}
footer{background:#222;color:#bbb;font-size:13px;padding:18px 16px;margin-top:30px}footer a{color:#ddd}
""")

def para(t):
    return escape(re.sub(r"\n[ \t]*(\n[ \t]*)+", "\n\n", t.strip()))

def page(a, text, tr):
    aid, lg = a['id'], a['lang'] if a['lang'] in PS else 'en'
    S, ux = PS[lg], UIX[lg]
    d = 'rtl' if lg in ('ar', 'ur') else 'ltr'
    title = a['title'] or excerpt(text, '', 80)
    desc = excerpt(text, a['title'], 200)
    url = f'{SITE_URL}/a/{aid}/'
    cls = lambda l: l if l in ('ar', 'ur') else 'en'
    cats = ' · '.join(f'<a href="/#t-{c}">{escape(CATS[c][ux])}</a>' for c in a['cats'] if c in CATS)
    langs_avail = [l for l in ('en', 'ar', 'ur') if l != a['lang'] and l in tr]
    jump = ''.join(f'<a href="#{l}" lang="{l}" class="{cls(l)}">{escape(LN[l][ux])}</a>' for l in langs_avail)
    secs = ''
    for l in langs_avail:
        t = tr[l]; dl = 'rtl' if l in ('ar', 'ur') else 'ltr'
        note = f'<div class="note">✓ {escape(PS[l]["rv"])}</div>' if t.get('rv') else \
               f'<div class="note">{escape(PS[l]["mt"])} <a href="/#a-{aid}">{escape(PS[l]["report"])}</a></div>'
        secs += (f'<section class="tr" id="{l}" lang="{l}" dir="{dl}"><h2 class="{cls(l)}">{escape(t["title"])}</h2>{note}'
                 f'<div class="body {cls(l)}">{para(t["text"])}</div></section>')
    rel = ''.join(f'<a href="/a/{r}/" dir="auto" class="{cls(title_of[r][1])}">{escape(title_of[r][0])}</a>' for r in related.get(aid, []) if r in title_of)
    share_text = escape(title)
    return f"""<!doctype html><html lang="{a['lang']}" dir="{d}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} — {escape(S['name'])}</title><meta name="description" content="{escape(desc)}">
{'<meta name="robots" content="noindex">' if PREVIEW else ''}<link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:site_name" content="{escape(S['name'])} — {escape(S['site'])}"><meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{SITE_URL}/og.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="article:published_time" content="{a['date']}Z">
<meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/favicon.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#212d39">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?family=Poppins:wght@500;600&family=Open+Sans:wght@400;600&family=Noto+Naskh+Arabic:wght@400;600&family=Noto+Nastaliq+Urdu&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/a/a.css"></head><body>
<header><div class="w"><a href="https://www.cambridgeislamiccollege.org"><img src="/cic-logo.png" alt="Cambridge Islamic College" width="121" height="46"></a><a class="t" href="/">{escape(S['name'])} — {escape(S['site'])}</a><a class="home" href="/">{escape(S['home'])}</a></div></header>
<main class="w"><div class="meta">{a['date'][:10]}{' · ' + cats if cats else ''}</div>
<h1 class="{cls(a['lang'])}" dir="auto">{escape(title)}</h1>
{f'<nav class="jump"><span style="align-self:center;color:var(--mute)">{escape(S["jump"])}:</span>{jump}</nav>' if jump else ''}
<div class="body {cls(a['lang'])}" dir="auto">{para(text)}</div>
<div class="share"><a class="btn wa" href="https://wa.me/?text={quote(title + ' ' + url)}" target="_blank" rel="noopener">WhatsApp</a><a class="btn tg" href="https://t.me/share/url?url={quote(url)}&text={quote(title)}" target="_blank" rel="noopener">Telegram</a><button class="btn" id="cp" type="button">{escape(S['copy'])}</button><a class="btn open" href="/#a-{aid}">{escape(S['open'])}</a></div>
{secs}
{f'<div class="rel"><h2>{escape(S["related"])}</h2>{rel}</div>' if rel else ''}
</main><footer><div class="w">© Cambridge Islamic College · <a href="/">{escape(S['site'])}</a> · <a href="https://t.me/DrAkramNadwi">Telegram</a></div></footer>
<script>document.getElementById('cp').onclick=async e=>{{try{{await navigator.clipboard.writeText('{url}');e.target.textContent='{S['copied']}'}}catch(x){{}}}};
try{{navigator.sendBeacon('{SUB_API}/api/hit?id={aid}')}}catch(x){{}}</script>
<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{{"token": "{CF_BEACON}"}}'></script></body></html>"""

from urllib.parse import quote
for a, text, tr in posts:
    os.makedirs(f'{site}/a/{a["id"]}', exist_ok=True)
    open(f'{site}/a/{a["id"]}/index.html', 'w', encoding='utf-8').write(page(a, text, tr))

sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">', f'<url><loc>{SITE_URL}/</loc></url>']
sm += [f'<url><loc>{SITE_URL}/a/{a["id"]}/</loc><lastmod>{a["date"][:10]}</lastmod></url>' for a, _, _ in posts]
sm.append('</urlset>')
open(f'{site}/sitemap.xml', 'w', encoding='utf-8').write('\n'.join(sm))
print(f'{len(posts)} article pages, {len(related)} with related articles')
