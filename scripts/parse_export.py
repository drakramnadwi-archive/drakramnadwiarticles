"""Parse a Telegram Desktop HTML export into a JSON list of posts."""
import json, re, sys, glob, os
from datetime import datetime
from bs4 import BeautifulSoup

src = sys.argv[1]
out = sys.argv[2]

def page_key(p):
    m = re.search(r'messages(\d*)\.html$', p)
    return int(m.group(1) or 1)

files = sorted(glob.glob(os.path.join(src, 'messages*.html')), key=page_key)
posts = []
last_from = None
for f in files:
    soup = BeautifulSoup(open(f, encoding='utf-8').read(), 'lxml')
    for m in soup.select('div.message.default'):
        mid = int(m['id'].replace('message', ''))
        d = m.select_one('div.pull_right.date.details')
        ts = d['title'] if d else None
        dt = datetime.strptime(ts.split(' UTC')[0], '%d.%m.%Y %H:%M:%S') if ts else None
        fn = m.select_one(':scope > .body > .from_name')
        if fn:
            last_from = fn.get_text(strip=True)
        t = m.select_one(':scope > .body > .text')
        html = ''
        text = ''
        if t:
            for br in t.find_all('br'):
                br.replace_with('\n')
            text = t.get_text().strip()
        photos = [a.get('href') for a in m.select('a.photo_wrap')]
        fwd = m.select_one('.forwarded .from_name')
        reply = m.select_one('.reply_to a')
        media = [x.get_text(' ', strip=True) for x in m.select('.media_wrap .title')]
        posts.append({
            'id': mid,
            'date': dt.isoformat() if dt else None,
            'author': last_from,
            'text': text,
            'photos': photos,
            'media': media,
            'forwarded_from': fwd.get_text(strip=True) if fwd else None,
            'reply_to': reply['href'] if reply else None,
        })

json.dump(posts, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
print(len(posts), 'posts from', len(files), 'files')
