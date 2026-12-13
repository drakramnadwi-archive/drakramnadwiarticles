"""Merge split Telegram messages into articles, detect language, extract titles."""
import json, re, sys, hashlib
from datetime import datetime

posts = json.load(open(sys.argv[1], encoding='utf-8'))
out = sys.argv[2]

AR_RANGE = r'[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]'
UR_LETTERS = r'[ٹڈڑںےہھکگیپچژۓ]'
UR_WORDS = re.compile(r'(?:^|\s)(?:کے|كے|کی|كى|کا|كا|ہے|هے|ہیں|هين|ہیں|میں|مين|ميں|سے|اور|نہیں|نهين|کو|كو|یہ|يه|وہ|وه|تھا|تها|ہوں|هون|آپ|ایک|ايكـ|ايك)(?=\s|$|[،۔.])')
AR_WORDS = re.compile(r'(?:^|\s)(?:الذي|التي|هذا|هذه|إلى|على|عن|قال|كان|ذلك|ثم|لم|لا|إن|أن)(?=\s|$|[،.])')

def lang_of(t):
    ar = len(re.findall(AR_RANGE, t)); la = len(re.findall(r'[A-Za-z]', t))
    bn = len(re.findall(r'[ঀ-৿]', t))
    if bn > max(ar, la): return 'bn'
    if ar + la < 20: return None
    if la > ar: return 'en'
    u = len(UR_WORDS.findall(t)) + 2 * len(re.findall(UR_LETTERS, t)) / 10
    a = len(AR_WORDS.findall(t))
    return 'ur' if u > a else 'ar'

HEADER = re.compile(r'^\s*(?:\W{0,3})\s*(?:بسم\s*الله|بسم\s*اللّه|in the name of allah|by:|بقلم|از:|تحریر:|تحرير:|کتبه|كتبه|oxford|أوكسفورد|اوكسفورد|آکسفورڈ|آكسفورڈ)', re.I | re.M)

def has_header(t):
    return bool(HEADER.search(t[:400]))

posts = [p for p in posts if p['date']]
for p in posts:
    p['dt'] = datetime.fromisoformat(p['date'])
    p['lang'] = lang_of(p['text']) if p['text'] else None

articles = []
cur = None
for p in posts:
    if cur:
        prev = cur['_parts'][-1]
        gap = (p['dt'] - prev['dt']).total_seconds()
        same = (p['lang'] is None) or (p['lang'] == cur['lang']) or cur['lang'] is None
        cont = False
        if same and not has_header(p['text']):
            if gap <= 900 and len(prev["text"]) >= 3000:
                cont = True        # previous part hit Telegram's length limit
            elif gap <= 5 and p['text']:
                cont = True        # rapid follow-up without a new heading
            elif gap <= 60 and not p['text'] and p['photos']:
                cont = True        # photo belonging to the article
        if cont:
            cur['_parts'].append(p)
            if cur['lang'] is None: cur['lang'] = p['lang']
            continue
    cur = {'_parts': [p], 'lang': p['lang']}
    articles.append(cur)

def clean_line(s):
    return re.sub(r'^[\s\*•📜✍️📘🟦#\-–—:|]+|[\s\*:|]+$', '', s).strip()

SKIP_TITLE = re.compile(r'^(in the name of|bismillah|assalam|as-salam|salam|shaykh|sheikh|dr\.? mohammad|بسم\s*الله|بسم\s*اللّه|by:|بقلم|از:|تحریر|تحرير|oxford|أوكسفورد|آکسفورڈ|آكسفورڈ|mohammad akram|محمد أكرم|محمد اكرم|محمد اکرم|ڈاکٹر محمد|د\. محمد|---)', re.I)

def title_of(text):
    for line in text.split('\n')[:8]:
        l = clean_line(line)
        if not l or SKIP_TITLE.match(l) or len(l) < 3:
            continue
        if len(l) <= 120:
            return l
        return l[:90].rsplit(' ', 1)[0] + '…'
    return ''

result = []
for a in articles:
    parts = a['_parts']
    text = '\n\n'.join(x['text'] for x in parts if x['text']).strip()
    photos = [ph for x in parts for ph in x['photos']]
    if not text and not photos:
        continue
    first = parts[0]
    result.append({
        'id': first['id'],
        'msg_ids': [x['id'] for x in parts],
        'date': first['date'],
        'lang': a['lang'] or 'none',
        'title': title_of(text),
        'text': text,
        'photos': photos,
        'chars': len(text),
    })

json.dump(result, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
import collections
print(len(result), 'articles')
print(collections.Counter(r['lang'] for r in result))
print('short (<200 chars):', sum(r['chars'] < 200 for r in result))
