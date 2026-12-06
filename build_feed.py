#!/usr/bin/env python3
"""Build a podcast RSS feed from yt-dlp .info.json files + MP3s in ./audio.

Keeps the MAX_EPISODES newest episodes from each source and deletes older
local files. A video belongs to a source by the playlist it was downloaded from
(the .info.json "playlist_id"); anything not listed in PLAYLIST_SOURCES counts as
R Consortium.
"""
import json, sys, os, glob, html
from datetime import datetime, timezone
from email.utils import format_datetime

MAX_EPISODES = 20  # per source
PLAYLIST_SOURCES = {"PLNjMehEh2qT0": "posit::conf(2026)"}
DEFAULT_SOURCE = "R Consortium"
# Prepended to episode titles. A trailing "| <suffix>" is stripped from titles.
TITLE_PREFIX = {"posit::conf(2026)": ("Posit::conf: ", "| posit::conf(2026)"),
                "R Consortium": ("R+AI: ", None)}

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
        source=PLAYLIST_SOURCES.get(info.get("playlist_id"), DEFAULT_SOURCE),
    ))
    prefix, suffix = TITLE_PREFIX.get(eps[-1]["source"], ("", None))
    t = eps[-1]["title"]
    if suffix and t.endswith(suffix):
        t = t[: -len(suffix)].rstrip()
    eps[-1]["title"] = prefix + t
eps.sort(key=lambda e: e["pub"], reverse=True)

# Prune anything beyond the newest MAX_EPISODES of each source.
kept, counts = [], {}
for ep in eps:
    counts[ep["source"]] = counts.get(ep["source"], 0) + 1
    if counts[ep["source"]] <= MAX_EPISODES:
        kept.append(ep)
        continue
    for f in ep["files"]:
        os.remove(f)
    print(f"Pruned {ep['id']} ({ep['title']})")
eps = kept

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

art = f"{site}/cover.jpg"
feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:podcast="https://podcastindex.org/namespace/1.0" xmlns:googleplay="http://www.google.com/schemas/play-podcasts/1.0">
  <channel>
    <title>R Consortium + posit::conf (unofficial audio)</title>
    <link>https://www.youtube.com/@rconsortium</link>
    <atom:link href="{site}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>Personal audio-only feed of R Consortium and posit::conf(2026) YouTube talks.</description>
    <language>en</language>
    <itunes:author>R Consortium and Posit</itunes:author>
    <itunes:explicit>false</itunes:explicit>
    <itunes:block>Yes</itunes:block>
    <podcast:block>yes</podcast:block>
    <googleplay:block>yes</googleplay:block>
    <itunes:image href="{e(art)}"/>
    <image><url>{e(art)}</url><title>R Consortium + posit::conf (unofficial audio)</title><link>https://www.youtube.com/@rconsortium</link></image>
{chr(10).join(items)}
  </channel>
</rss>
"""
os.makedirs("docs", exist_ok=True)
with open("docs/feed.xml", "w", encoding="utf-8") as fh:
    fh.write(feed)
open("docs/.nojekyll", "w").close()
by_src = ", ".join(f"{k}: {min(v, MAX_EPISODES)}" for k, v in counts.items())
print(f"Wrote docs/feed.xml with {len(eps)} episodes ({by_src}) -> {site}/feed.xml")
