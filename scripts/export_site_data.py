"""Write the static site's data files: index.json, per-month text shards, translations, meta."""
import json, re, sys, os, collections

A = json.load(open(sys.argv[1], encoding='utf-8'))
T = json.load(open(sys.argv[2], encoding='utf-8'))
site = sys.argv[3]
os.makedirs(f'{site}/data/m', exist_ok=True)

FOOTER = re.compile(r'\n[^\n]*(whatsapp|channel on|telegram\.me|t\.me/)[^\n]*(\n\s*https?://\S+)?\s*$', re.I)
SKIP = re.compile(r'^(in the name of|bismillah|بسم|by:|بقلم|از:|oxford|أوكسفورد|اوكسفورد|آکسفورڈ|آكسفورڈ|\d{1,2}/\d{1,2}/\d{2,4}|dr\.? mohammad|ڈاکٹر|ڈاكٹر|د\. محمد|محمد أكرم)', re.I)

def strip_footer(t):
    prev = None
    while prev != t:
        prev = t
        t = FOOTER.sub('', t).rstrip()
    return t

def excerpt(a):
    lines = [l.strip() for l in a['text'].split('\n') if l.strip()]
    body = [l for l in lines if l != a['title'] and not SKIP.match(re.sub(r'^\W+', '', l))]
    s = ' '.join(body)
    s = re.sub(r'https?://\S+', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s[:220] + ('…' if len(s) > 220 else '')

A.sort(key=lambda a: a['date'])
index = []
shards = collections.defaultdict(dict)
for a in A:
    text = strip_footer(a['text'])
    if not text and not a['photos']:
        continue
    tr = sorted(T.get(str(a['id']), {}).keys())
    index.append([a['id'], a['date'][:16], a['lang'], a['kind'], a['cats'], a['title'], excerpt(a), len(a['photos']), tr])
    shards[a['date'][:7]][a['id']] = text

json.dump(index, open(f'{site}/data/index.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
for m, d in shards.items():
    json.dump(d, open(f'{site}/data/m/{m}.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
for k, v in T.items():
    for lang in v:
        v[lang]['text'] = strip_footer(v[lang]['text'])
json.dump(T, open(f'{site}/data/translations.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
meta = {'months': sorted(shards.keys()), 'count': len(index), 'updated': A[-1]['date'][:10]}
json.dump(meta, open(f'{site}/data/meta.json', 'w', encoding='utf-8'), ensure_ascii=False)
print(len(index), 'entries,', len(shards), 'month shards')
