#!/usr/bin/env python3
"""Build a podcast RSS feed from yt-dlp .info.json files + MP3s in ./audio.

Keeps the MAX_EPISODES newest episodes and deletes older local files.
"""
import json, sys, os, glob, html
from datetime import datetime, timezone
from email.utils import format_datetime

MAX_EPISODES = 20

owner, repo = sys.argv[1], sys.argv[2]
tag = "episodes"
site = f"https://{owner}.github.io/{repo}"
asset_base = f"https://github.com/{owner}/{repo}/releases/download/{tag}"

eps = []
for info_path in glob.glob("audio/*.info.json"):
    with open(info_path, encoding="utf-8") as fh:
        info = json.load(fh)
    vid = info["id"]
    mp3 = f"audio/{vid}.mp3"
    if not os.path.exists(mp3):
        continue
    ts = info.get("timestamp") or info.get("release_timestamp")
    if ts:
        pub = datetime.fromtimestamp(ts, timezone.utc)
    else:
        pub = datetime.strptime(info["upload_date"], "%Y%m%d").replace(tzinfo=timezone.utc)
    eps.append(dict(
        id=vid, title=info.get("title", vid), desc=info.get("description") or "",
        url=info.get("webpage_url", f"https://www.youtube.com/watch?v={vid}"),
        dur=int(info.get("duration") or 0), size=os.path.getsize(mp3), pub=pub,
        # yt-dlp's "thumbnail" is often .webp, which podcast apps may reject; use the JPEG.
        thumb=f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        files=[info_path, mp3],
    ))
eps.sort(key=lambda e: e["pub"], reverse=True)

# Prune anything beyond the newest MAX_EPISODES.
for old in eps[MAX_EPISODES:]:
    for f in old["files"]:
        os.remove(f)
    print(f"Pruned {old['id']} ({old['title']})")
eps = eps[:MAX_EPISODES]

e = html.escape
def hms(s): return f"{s//3600:02d}:{s%3600//60:02d}:{s%60:02d}"

items = []
for ep in eps:
    items.append(f"""    <item>
      <title>{e(ep['title'])}</title>
      <guid isPermaLink="false">yt:{ep['id']}</guid>
      <link>{e(ep['url'])}</link>
      <pubDate>{format_datetime(ep['pub'])}</pubDate>
      <description>{e(ep['desc'] + chr(10) + chr(10) + ep['url'])}</description>
      <enclosure url="{asset_base}/{ep['id']}.mp3" length="{ep['size']}" type="audio/mpeg"/>
      <itunes:duration>{hms(ep['dur'])}</itunes:duration>
      <itunes:image href="{e(ep['thumb'])}"/>
    </item>""")

art = eps[0]["thumb"] if eps else ""
feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:podcast="https://podcastindex.org/namespace/1.0" xmlns:googleplay="http://www.google.com/schemas/play-podcasts/1.0">
  <channel>
    <title>R Consortium (unofficial audio)</title>
    <link>https://www.youtube.com/@rconsortium</link>
    <atom:link href="{site}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>Personal audio-only feed of R Consortium YouTube talks.</description>
    <language>en</language>
    <itunes:author>R Consortium</itunes:author>
    <itunes:explicit>false</itunes:explicit>
    <itunes:block>Yes</itunes:block>
    <podcast:block>yes</podcast:block>
    <googleplay:block>yes</googleplay:block>
    {f'<itunes:image href="{e(art)}"/>' if art else ''}
{chr(10).join(items)}
  </channel>
</rss>
"""
os.makedirs("docs", exist_ok=True)
with open("docs/feed.xml", "w", encoding="utf-8") as fh:
    fh.write(feed)
open("docs/.nojekyll", "w").close()
print(f"Wrote docs/feed.xml with {len(eps)} episodes -> {site}/feed.xml")
