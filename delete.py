"""One-off, owner's order (31 Dec 2026): delete from Instagram ONLY the reels this automation posted (delete_targets.json, from posted.txt).
A reel is deleted only if its caption's first line matches a target exactly AND it was posted within 40 minutes after that target's slot.
If the number of matches is not exactly the number of targets, nothing is deleted. Results go to deleted.txt (no token is ever written)."""
import json, os, sys, urllib.request, urllib.parse, urllib.error, datetime as dt
HOST = 'graph.facebook.com' if os.environ.get('IG_TOKEN', '').startswith('EAA') else 'graph.instagram.com'
API = f"https://{HOST}/v23.0"
def req(method, path, **p):
    p['access_token'] = os.environ['IG_TOKEN']; q = urllib.parse.urlencode(p)
    r = urllib.request.Request(f'{API}/{path}?{q}', method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as x: return json.load(x)
    except urllib.error.HTTPError as e: return {'error': f'{e.code} {e.read().decode()[:300]}'}
T = json.load(open('delete_targets.json', encoding='utf-8'))
uid = os.environ['IG_USER_ID']; media = []; after = None
while True:
    p = {'fields': 'id,caption,timestamp,permalink,media_product_type', 'limit': 100}
    if after: p['after'] = after
    r = req('GET', f'{uid}/media', **p)
    if 'error' in r: sys.exit(f"listing failed: {r['error']}")
    media += r.get('data', []); after = r.get('paging', {}).get('cursors', {}).get('after')
    if not r.get('paging', {}).get('next') or (media and media[-1]['timestamp'] < '2026-12-13'): break
out, used, match = [], set(), []
for t in T:
    w = dt.datetime.fromisoformat(t['when'])
    c = [m for m in media if m['id'] not in used and (m.get('caption') or '').strip().split('\n')[0].strip() == t['first_line']
         and dt.timedelta(0) <= dt.datetime.strptime(m['timestamp'], '%Y-%m-%dT%H:%M:%S%z') - w <= dt.timedelta(minutes=40)]
    if len(c) == 1: used.add(c[0]['id']); match.append((t, c[0]))
    else: out.append(f"NO SINGLE MATCH ({len(c)}) {t['folder']} {t['first_line'][:50]}")
if len(match) != len(T):
    out.insert(0, f'ABORTED: matched {len(match)} of {len(T)}; nothing deleted')
else:
    for t, m in match:
        r = req('DELETE', m['id'])
        out.append(f"{'deleted' if r.get('success') else 'FAILED ' + str(r.get('error', r))} {t['folder']} {m['permalink']}")
    out.insert(0, f"done: {sum(l.startswith('deleted') for l in out)} of {len(T)} deleted")
open('deleted.txt', 'w', encoding='utf-8').write('\n'.join(out) + '\n'); print(out[0])
