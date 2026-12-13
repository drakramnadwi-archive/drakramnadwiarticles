"""Append new posts from the public channel page (t.me/s/<channel>) to data/raw_posts.json."""
import json, os, re, sys, time, urllib.request
from datetime import datetime, timezone
from bs4 import BeautifulSoup

CHANNEL = os.environ.get('TG_CHANNEL', 'DrAkramNadwi')
PATH = sys.argv[1] if len(sys.argv) > 1 else 'data/raw_posts.json'
UA = {'User-Agent': 'Mozilla/5.0 (archive updater)'}

posts = json.load(open(PATH, encoding='utf-8'))
known = {p['id'] for p in posts}
last_id = max(known) if known else 0
author = posts[-1]['author'] if posts else CHANNEL

def page(before=None):
    url = f'https://t.me/s/{CHANNEL}' + (f'?before={before}' if before else '')
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return BeautifulSoup(r.read().decode('utf-8'), 'lxml')

def parse(msg):
    mid = int(msg['data-post'].split('/')[-1])
    t = msg.select_one('.tgme_widget_message_date time')
    dt = datetime.fromisoformat(t['datetime']).astimezone(timezone.utc).replace(tzinfo=None) if t else None
    body = msg.select_one('.tgme_widget_message_text')
    text = ''
    if body:
        for br in body.find_all('br'):
            br.replace_with('\n')
        text = body.get_text().strip()
    photos = [f'photo_{mid}_{i}' for i, _ in enumerate(msg.select('.tgme_widget_message_photo_wrap'))]
    if not text and photos:
        text = 'Photo from Mohammad Akram'
    fwd = msg.select_one('.tgme_widget_message_forwarded_from_name')
    return {'id': mid, 'date': dt.isoformat() if dt else None, 'author': author, 'text': text,
            'photos': photos, 'media': [], 'forwarded_from': fwd.get_text(strip=True) if fwd else None,
            'reply_to': None}

new = {}
before = None
for _ in range(50):                      # at most ~1,000 posts per run
    soup = page(before)
    msgs = soup.select('.tgme_widget_message[data-post]')
    if not msgs:
        break
    ids = []
    for m in msgs:
        p = parse(m)
        ids.append(p['id'])
        if p['id'] > last_id and p['date']:
            new[p['id']] = p
    if min(ids) <= last_id + 1:
        break
    before = min(ids)
    time.sleep(1)

if new:
    posts.extend(sorted(new.values(), key=lambda p: p['id']))
    json.dump(posts, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False)
print(f'{len(new)} new posts (last known id {last_id})')
