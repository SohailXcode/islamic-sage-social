#!/usr/bin/env python3
"""Posts Islamic Sage's queued Instagram posts when they are due (run by .github/workflows/post.yml).

Queue: posts/YYYY-MM-DD/HHMM/ (India time) holding 1.jpg, 2.jpg ... (JPEG, 1080 x 1350) and caption.txt.
One image is a photo post; several make a carousel (one post); a 1.mp4 instead is a Reel (9:16 video).
An optional thumb.txt holds the Reel's cover frame in milliseconds (default 3000).
Only reels the owner approved are queued here (Scripts/queue_reel.py in the private studio repo).
An empty `story` file makes it a story (one 9:16 image or video, no caption). Published folders are listed in posted.txt.
Uses Instagram's own Content Publishing API (free): IG_TOKEN and IG_USER_ID come from the repo's secrets.
Images are fetched by Instagram from this public repo's raw URLs.
"""
import glob
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

# Instagram-login tokens (IGAA...) use graph.instagram.com; Facebook/system-user tokens (EAA...) use graph.facebook.com.
HOST = 'graph.facebook.com' if os.environ.get('IG_TOKEN', '').startswith('EAA') else 'graph.instagram.com'
API = f"https://{HOST}/" + os.environ.get('IG_API_VERSION', 'v23.0')
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
LATE = dt.timedelta(hours=3)  # a post more than this late is skipped, so a long outage never floods the feed
RAW = f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', '')}/main/"


def call(method, path, **params):
    params['access_token'] = os.environ['IG_TOKEN']
    data = urllib.parse.urlencode(params).encode()
    url = f'{API}/{path}'
    req = urllib.request.Request(url, data=data) if method == 'POST' else urllib.request.Request(f'{url}?{data.decode()}')
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f'Instagram said no ({e.code}) on {path}: {e.read().decode()[:500]}')


def wait_ready(container, tries=30):
    for _ in range(tries):
        status = call('GET', container, fields='status_code').get('status_code')
        if status == 'FINISHED':
            return
        if status == 'ERROR':
            sys.exit(f'Instagram could not process {container}')
        time.sleep(4)
    sys.exit(f'{container} was not ready after {tries * 4} s')


def publish(folder):
    user = os.environ['IG_USER_ID']
    images = sorted((f for f in os.listdir(folder) if f.endswith('.jpg')), key=lambda f: int(f.split('.')[0]))
    urls = [RAW + folder + '/' + f for f in images]
    # Videos go through jsDelivr (GitHub's mirror), pinned to this commit: raw.githubusercontent.com sends MP4 as
    # application/octet-stream, which Instagram may refuse; jsDelivr sends video/mp4.
    cdn = f"https://cdn.jsdelivr.net/gh/{os.environ.get('GITHUB_REPOSITORY', '')}@{os.environ.get('GITHUB_SHA', 'main')}/"
    video = cdn + folder + '/1.mp4' if os.path.exists(os.path.join(folder, '1.mp4')) else None
    if os.path.exists(os.path.join(folder, 'story')):  # a story: one 9:16 image or video, no caption
        media = {'video_url': video} if video else {'image_url': urls[0]}
        container = call('POST', f'{user}/media', media_type='STORIES', **media)['id']
        wait_ready(container, 75 if video else 30)  # videos take Instagram longer to process
        return call('POST', f'{user}/media_publish', creation_id=container)['id']
    caption = open(os.path.join(folder, 'caption.txt'), encoding='utf-8').read().strip()
    thumb = open(os.path.join(folder, 'thumb.txt')).read().strip() if os.path.exists(os.path.join(folder, 'thumb.txt')) else '3000'
    if video:
        container = call('POST', f'{user}/media', media_type='REELS', video_url=video, caption=caption, share_to_feed='true', thumb_offset=thumb)['id']
        wait_ready(container, 75)
        return call('POST', f'{user}/media_publish', creation_id=container)['id']
    if len(urls) == 1:
        container = call('POST', f'{user}/media', image_url=urls[0], caption=caption)['id']
    else:
        children = [call('POST', f'{user}/media', image_url=u, is_carousel_item='true')['id'] for u in urls]
        for c in children:
            wait_ready(c)
        container = call('POST', f'{user}/media', media_type='CAROUSEL', children=','.join(children), caption=caption)['id']
    wait_ready(container)
    return call('POST', f'{user}/media_publish', creation_id=container)['id']


def mark(folder):
    """Record a folder as done straight away, so a later failure in the same run can never post it twice."""
    with open('posted.txt', 'a') as f:
        f.write(folder + '\n')


def main():
    now = dt.datetime.now(IST)
    posted = set(open('posted.txt').read().split()) if os.path.exists('posted.txt') else set()
    queue = []
    for folder in sorted(glob.glob('posts/????-??-??/????/')):
        folder = folder.rstrip('/')
        when = dt.datetime.strptime(folder[6:], '%Y-%m-%d/%H%M').replace(tzinfo=IST)
        if folder not in posted:
            queue.append((when, folder))
    due = [(w, f) for w, f in queue if w <= now]
    for when, folder in due:
        if now - when > LATE:
            print(f'skipped (too late): {folder}'); mark(folder); continue
        print(f'posted {folder}: {publish(folder)}'); mark(folder)
        # Every reel's Story goes up in the same run, right after the reel (queued a few minutes later),
        # so a slow or missed scheduler run can never leave a reel without its Story.
        if not os.path.exists(os.path.join(folder, 'story')):
            for w2, f2 in queue:
                if when < w2 <= when + dt.timedelta(minutes=15) and os.path.exists(os.path.join(f2, 'story')) and (w2, f2) not in due:
                    print(f'posted story {f2}: {publish(f2)}'); mark(f2)
                    posted.add(f2)
    if not due:
        print('nothing due')


if __name__ == '__main__':
    main()
