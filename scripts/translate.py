"""Translate articles into the missing languages (English, Arabic, Urdu) with the Claude API.
Newest articles first; stops at a per-run character budget. Results go to data/translations.json."""
import json, os, re, sys, time, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

TAGGED, TRANS = sys.argv[1], sys.argv[2]
KEY = os.environ.get('ANTHROPIC_API_KEY', '').strip()
MODEL = os.environ.get('TRANSLATE_MODEL', 'claude-sonnet-5-5')
BUDGET = int(os.environ.get('TRANSLATE_BUDGET_CHARS', '300000'))  # source characters per run
WORKERS = int(os.environ.get('TRANSLATE_WORKERS', '6'))
if not KEY:
    print('ANTHROPIC_API_KEY not set — skipping translation'); sys.exit(0)

NAMES = {'en': 'English', 'ar': 'Arabic', 'ur': 'Urdu'}
FOOTER = re.compile(r'\n[^\n]*(whatsapp|channel on|t\.me/)[^\n]*(\n\s*https?://\S+)?\s*$', re.I)

def strip_footer(t):
    prev = None
    while prev != t:
        prev, t = t, FOOTER.sub('', t).rstrip()
    return t

SYSTEM = ("You translate the writings of an Islamic scholar (Shaykh Dr Mohammad Akram Nadwi, Oxford) between "
          "English, Arabic and Urdu for a public archive. Translate faithfully and completely, in a natural, "
          "dignified scholarly register. Keep Qur'anic verses and hadith quoted in Arabic exactly as written, "
          "followed by their translation in brackets when the target is not Arabic. Keep honorifics such as ﷺ and "
          "names of people and books accurate, using common transliteration in English. Keep the line breaks, "
          "headings, the byline, place and date lines. Do not add commentary or notes. "
          "Reply with JSON only: {\"title\": \"...\", \"text\": \"...\"}.")

def call(title, text, src, tgt):
    body = json.dumps({
        'model': MODEL, 'max_tokens': 16000, 'system': SYSTEM,
        'messages': [{'role': 'user', 'content':
            f'Translate from {NAMES[src]} into {NAMES[tgt]}.\n\nTITLE:\n{title}\n\nTEXT:\n{text}'}],
    }).encode()
    req = urllib.request.Request('https://api.anthropic.com/v1/messages', data=body, headers={
        'x-api-key': KEY, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                out = json.loads(r.read())
            raw = ''.join(b.get('text', '') for b in out['content'])
            m = re.search(r'\{.*\}', raw, re.S)
            res = json.loads(m.group(0))
            return {'title': res['title'].strip(), 'text': res['text'].strip(), 'machine': True, 'model': MODEL}
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 529):
                time.sleep(20 * (attempt + 1)); continue
            print('API error', e.code, e.read()[:300]); return None
        except (json.JSONDecodeError, AttributeError, KeyError):
            time.sleep(2); continue
    return None

A = json.load(open(TAGGED, encoding='utf-8'))
T = json.load(open(TRANS, encoding='utf-8')) if os.path.exists(TRANS) else {}
todo = [a for a in A if a['kind'] == 'article' and a['lang'] in NAMES]
todo.sort(key=lambda a: a['date'], reverse=True)

jobs, used = [], 0
for a in todo:
    have = T.get(str(a['id']), {})
    missing = [l for l in NAMES if l != a['lang'] and l not in have]
    if not missing:
        continue
    text = strip_footer(a['text'])
    if used + len(text) * len(missing) > BUDGET and jobs:
        break
    for tgt in missing:
        jobs.append((a, text, tgt))
        used += len(text)

lock = threading.Lock()
done = [0]
def work(job):
    a, text, tgt = job
    r = call(a['title'], text, a['lang'], tgt)
    if r:
        with lock:
            T.setdefault(str(a['id']), {})[tgt] = r
            done[0] += 1
            if done[0] % 20 == 0:
                json.dump(T, open(TRANS, 'w', encoding='utf-8'), ensure_ascii=False)

with ThreadPoolExecutor(WORKERS) as ex:
    list(ex.map(work, jobs))
json.dump(T, open(TRANS, 'w', encoding='utf-8'), ensure_ascii=False)
print(f'translated {done[0]} of {len(jobs)} article-language pairs, {used:,} source characters queued')
