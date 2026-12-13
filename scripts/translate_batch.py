"""Translate missing languages with the Claude Message Batches API (half price).
Each run: (1) if a batch is pending, collect its results when it has ended; (2) if no batch is
pending, submit one batch with everything still missing (up to the character budget).
State lives in data/batch_state.json; translations in data/translations.json."""
import json, os, re, sys, urllib.request, urllib.error
from datetime import datetime, timezone

TAGGED, TRANS = sys.argv[1], sys.argv[2]
STATE = os.path.join(os.path.dirname(TRANS), 'batch_state.json')
KEY = os.environ.get('ANTHROPIC_API_KEY', '').strip()
MODEL = os.environ.get('TRANSLATE_MODEL', 'claude-sonnet-5-5')
BUDGET = int(os.environ.get('TRANSLATE_BUDGET_CHARS', '60000000'))  # source chars x languages per batch
API = 'https://api.anthropic.com/v1/messages/batches'
if not KEY:
    print('ANTHROPIC_API_KEY not set — skipping translation'); sys.exit(0)
HDR = {'x-api-key': KEY, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'}

NAMES = {'en': 'English', 'ar': 'Arabic', 'ur': 'Urdu'}
FOOTER = re.compile(r'\n[^\n]*(whatsapp|channel on|t\.me/)[^\n]*(\n\s*https?://\S+)?\s*$', re.I)
SYSTEM = ("You translate the writings of an Islamic scholar (Shaykh Dr Mohammad Akram Nadwi, Oxford) between "
          "English, Arabic and Urdu for a public archive. Translate faithfully and completely, in a natural, "
          "dignified scholarly register. Keep Qur'anic verses and hadith quoted in Arabic exactly as written, "
          "followed by their translation in brackets when the target is not Arabic. Keep honorifics such as ﷺ and "
          "names of people and books accurate, using common transliteration in English. Keep the line breaks, "
          "headings, the byline, place and date lines. Do not add commentary or notes. "
          "Reply with JSON only: {\"title\": \"...\", \"text\": \"...\"}.")

def strip_footer(t):
    prev = None
    while prev != t:
        prev, t = t, FOOTER.sub('', t).rstrip()
    return t

def req(url, data=None, method=None):
    r = urllib.request.Request(url, data=data, headers=HDR, method=method)
    try:
        return urllib.request.urlopen(r, timeout=600)
    except urllib.error.HTTPError as e:
        # e.g. out of API credit: never fail the site build, just try again on the next run
        print(f'API error {e.code}: {e.read()[:300]!r} — skipping translation this run'); sys.exit(0)
    except urllib.error.URLError as e:
        print(f'API unreachable ({e.reason}) — skipping translation this run'); sys.exit(0)

def parse(raw):
    m = re.search(r'\{.*\}', raw, re.S)
    if m:
        try:
            out = json.loads(m.group(0), strict=False)   # tolerate raw line breaks inside strings
            return out['title'], out['text']
        except Exception:
            pass
    t = re.search(r'"title"\s*:\s*"(.*?)"\s*,\s*"text"\s*:\s*"(.*)"\s*\}?\s*$', raw, re.S)
    if t:
        un = lambda x: x.replace('\\n', '\n').replace('\\"', '"').replace('\\\\', '\\')
        return un(t.group(1)), un(t.group(2))
    raise ValueError('unparseable')

def save(obj, path):
    json.dump(obj, open(path, 'w', encoding='utf-8'), ensure_ascii=False)

T = json.load(open(TRANS, encoding='utf-8')) if os.path.exists(TRANS) else {}
state = json.load(open(STATE)) if os.path.exists(STATE) else {}

# 1) collect a pending batch
if state.get('batch_id'):
    with req(f"{API}/{state['batch_id']}") as r:
        b = json.loads(r.read())
    print('batch', b['id'], b['processing_status'], b.get('request_counts'))
    if b['processing_status'] != 'ended':
        sys.exit(0)
    ok = bad = 0
    with req(b['results_url']) as r:
        for line in r:
            if not line.strip():
                continue
            item = json.loads(line)
            aid, tgt = item['custom_id'].rsplit('_', 1)
            res = item.get('result', {})
            if res.get('type') != 'succeeded':
                bad += 1; continue
            raw = ''.join(c.get('text', '') for c in res['message']['content'])
            try:
                title, text = parse(raw)
                if res['message'].get('stop_reason') == 'max_tokens':
                    raise ValueError('truncated')
                T.setdefault(aid, {})[tgt] = {'title': title.strip(), 'text': text.strip(),
                                              'machine': True, 'model': MODEL}
                ok += 1
            except Exception:
                bad += 1
    save(T, TRANS)
    os.remove(STATE)
    print(f'collected {ok} translations, {bad} failed (will be retried in the next batch)')
    state = {}

# 2) submit a new batch with whatever is still missing
A = json.load(open(TAGGED, encoding='utf-8'))
todo = sorted([a for a in A if a['kind'] == 'article' and a['lang'] in NAMES], key=lambda a: a['date'], reverse=True)
requests, used = [], 0
for a in todo:
    missing = [l for l in NAMES if l != a['lang'] and l not in T.get(str(a['id']), {})]
    if not missing:
        continue
    text = strip_footer(a['text'])
    if used + len(text) * len(missing) > BUDGET and requests:
        break
    for tgt in missing:
        requests.append({'custom_id': f"{a['id']}_{tgt}", 'params': {
            'model': MODEL, 'max_tokens': 16000, 'system': SYSTEM,
            'messages': [{'role': 'user', 'content':
                f"Translate from {NAMES[a['lang']]} into {NAMES[tgt]}.\n\nTITLE:\n{a['title']}\n\nTEXT:\n{text}"}]}})
        used += len(text)

if not requests:
    print('nothing left to translate'); sys.exit(0)
with req(API, data=json.dumps({'requests': requests}, ensure_ascii=False).encode('utf-8'), method='POST') as r:
    b = json.loads(r.read())
save({'batch_id': b['id'], 'submitted': datetime.now(timezone.utc).isoformat(), 'requests': len(requests),
      'source_chars': used}, STATE)
print(f"submitted batch {b['id']}: {len(requests)} translations, {used:,} source characters")
