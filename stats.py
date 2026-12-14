"""Daily stats for the studio's daily task: which reels people liked. Run by .github/workflows/stats.yml.
This repo is public, so it saves ONLY numbers Instagram already shows publicly on each reel: views, likes, comments.
Reach, saves, shares and follower details stay private and are never written here. Never prints the token."""
import json, os, sys, urllib.request, urllib.parse, urllib.error, datetime as dt
token, uid = os.environ.get('IG_TOKEN', '').strip(), os.environ.get('IG_USER_ID', '').strip()
if not token or not uid: sys.exit('IG_TOKEN or IG_USER_ID secret is missing')
host = 'graph.facebook.com' if token.startswith('EAA') else 'graph.instagram.com'
def get(path, quiet=False, **p):
    p['access_token'] = token
    try:
        with urllib.request.urlopen(f'https://{host}/v23.0/{path}?' + urllib.parse.urlencode(p), timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        if quiet: return None
        sys.exit(f'Instagram said no ({e.code}) on {path.split("?")[0]}: ' + e.read().decode(errors='replace').replace(token, '***')[:300])
items, page = [], get(f'{uid}/media', fields='id,timestamp,caption,permalink,media_product_type,like_count,comments_count', limit=50)
while page and len(items) < 300:
    items += page.get('data', []); nxt = page.get('paging', {}).get('next')
    if not nxt: break
    with urllib.request.urlopen(nxt, timeout=60) as r: page = json.load(r)
out = []
for m in items:
    if m.get('media_product_type') not in ('REELS', None): continue
    ins = get(f"{m['id']}/insights", quiet=True, metric='views')
    views = next((v['values'][0]['value'] for v in (ins or {}).get('data', []) if v.get('name') == 'views'), None)
    out.append({'date': m['timestamp'][:16], 'views': views, 'likes': m.get('like_count'), 'comments': m.get('comments_count'),
                'first_line': (m.get('caption') or '').split('\n')[0][:120], 'link': m.get('permalink')})
json.dump({'updated': dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'), 'reels': out}, open('stats.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'{len(out)} reels saved to stats.json ({sum(1 for r in out if r["views"] is not None)} with views)')
