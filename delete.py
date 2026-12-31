"""One-off, owner's order (31 Dec 2026): delete from Instagram ONLY the reels this automation posted (delete_targets.json, from posted.txt).
A reel is deleted only if its caption's first line matches a target exactly AND it was posted within 3 h 05 min after that target's slot (the poster skips anything later). Extra copies in that window are the automation's double posts and are deleted too.
If any target is not found, nothing is deleted. Results go to deleted.txt (no token is ever written)."""
import json, os, sys, urllib.request, urllib.parse, urllib.error, datetime as dt
# Instagram only allows deleting through Facebook Login (graph.facebook.com, permission instagram_manage_contents),
# so this uses the IG_DELETE_TOKEN secret (a Facebook user token), not the posting token.
TOKEN = os.environ.get('IG_DELETE_TOKEN', '')
if not TOKEN.startswith('EAA'): sys.exit('IG_DELETE_TOKEN secret is not set yet (a Facebook token starting EAA): nothing done')
API = "https://graph.facebook.com/v24.0"
def req(method, path, **p):
    p['access_token'] = TOKEN; q = urllib.parse.urlencode(p)
    r = urllib.request.Request(f'{API}/{path}?{q}', method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as x: return json.load(x)
    except urllib.error.HTTPError as e: return {'error': f'{e.code} {e.read().decode()[:300]}'}
T = json.load(open('delete_targets.json', encoding='utf-8'))
pages = req('GET', 'me/accounts', fields='instagram_business_account{id,username}').get('data', [])
ig = [p['instagram_business_account'] for p in pages if p.get('instagram_business_account', {}).get('username') == 'islamic.sage']
if len(ig) != 1: sys.exit(f'could not find islamic.sage through the token\'s Facebook Pages ({len(pages)} pages seen)')
uid = ig[0]['id']; media = []; after = None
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
         and dt.timedelta(0) <= dt.datetime.strptime(m['timestamp'], '%Y-%m-%dT%H:%M:%S%z') - w <= dt.timedelta(hours=3, minutes=5)]
    # several copies of one reel in its window are the automation's own double posts: all go
    if c: used.update(m['id'] for m in c); match += [(t, m) for m in c]; out.append(f"found {len(c)} {t['folder']}") if len(c) > 1 else None
    else: out.append(f"NOT FOUND {t['folder']} {t['first_line'][:50]}")
if len({t['folder'] for t, _ in match}) != len(T):
    out.insert(0, f"ABORTED: found {len({t['folder'] for t, _ in match})} of {len(T)} reels; nothing deleted")
else:
    for t, m in match:
        r = req('DELETE', m['id'])
        out.append(f"{'deleted' if r.get('success') else 'FAILED ' + str(r.get('error', r))} {t['folder']} {m['permalink']}")
    out.insert(0, f"done: {sum(l.startswith('deleted') for l in out)} of {len(match)} posts deleted ({len(T)} reels)")
open('deleted.txt', 'w', encoding='utf-8').write('\n'.join(out) + '\n'); print(out[0])
