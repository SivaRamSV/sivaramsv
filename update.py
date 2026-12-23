"""Fills the Videos and Writing sections of index.html from YouTube and Substack.

GitHub runs this every day (.github/workflows/update.yml). If a feed can't be
read, that section is left exactly as it was.
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime

YOUTUBE_CHANNEL = "UCzWvkE1KO8jnyh0lKqZEUwg"  # youtube.com/@imsivaramsv
SUBSTACKS = ["https://sivaramsv.substack.com"]  # add more here, separated by commas
MAX_VIDEOS = 4
MAX_ARTICLES = 6

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "m": "http://search.yahoo.com/mrss/"}
ARROW = ('<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">'
         '<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>')


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; sivaramsv.com updater)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def esc(text):
    return html.escape(text or "", quote=True)


def safe_link(url):
    return esc(url) if (url or "").startswith("https://") else "#"


def short(text, limit=220):
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def videos():
    root = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={YOUTUBE_CHANNEL}"))
    out = []
    for e in root.findall("a:entry", NS):
        link = e.find("a:link", NS).get("href")
        if "/shorts/" in link:
            continue
        vid = e.findtext("yt:videoId", "", NS)
        text = e.findtext("m:group/m:description", "", NS)
        pic = f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"
        try:
            get(pic)
        except Exception:
            pic = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        out.append({"title": e.findtext("a:title", "", NS), "link": link, "pic": pic,
                    "text": short(text.strip().split("\n\n")[0])})
    return out[:MAX_VIDEOS]


def substack(base):
    """The feed itself, or Substack's own post list if the feed is refused."""
    try:
        root = ET.fromstring(get(base + "/feed"))
        return [{"title": i.findtext("title", ""), "link": i.findtext("link", ""), "text": short(i.findtext("description", ""), 180),
                 "date": parsedate_to_datetime(i.findtext("pubDate"))} for i in root.iter("item")]
    except Exception as err:
        print("feed refused, trying the post list:", err)
        posts = json.loads(get(base + "/api/v1/archive?sort=new&limit=12"))
        return [{"title": p["title"], "link": p["canonical_url"], "text": short(p.get("subtitle"), 180),
                 "date": datetime.fromisoformat(p["post_date"].replace("Z", "+00:00"))} for p in posts]


def articles():
    posts = [p for base in SUBSTACKS for p in substack(base)]
    return sorted(posts, key=lambda p: p["date"], reverse=True)[:MAX_ARTICLES]


def video_html(items):
    cards = []
    for v in items:
        cards.append(f'''                <article class="video-card">
                    <a href="{safe_link(v['link'])}" target="_blank" rel="noopener noreferrer" class="video-thumb"><img src="{safe_link(v['pic'])}" width="1280" height="720" loading="lazy" alt="{esc(v['title'])}"></a>
                    <div class="video-body">
                        <h3>{esc(v['title'])}</h3>
                        <p>{esc(v['text'])}</p>
                        <div class="project-links"><a href="{safe_link(v['link'])}" class="project-link primary-link" target="_blank" rel="noopener noreferrer"><span>Watch on YouTube</span></a></div>
                    </div>
                </article>''')
    rest = "\n".join(cards[1:])
    return cards[0] + (f'\n                <div class="video-grid">\n{rest}\n                </div>' if rest else "")


def article_html(items):
    return "\n".join(f'''                    <a href="{safe_link(p['link'])}" target="_blank" rel="noopener noreferrer" class="blog-card">
                        <span class="blog-date">{p['date'].strftime('%b %Y')}</span>
                        <h3>{esc(p['title'])}</h3>
                        <p>{esc(p['text'])}</p>
                        <span class="blog-read-more"><span>Read article</span>{ARROW}</span>
                    </a>''' for p in items)


def fill(page, name, body):
    pattern = re.compile(rf"(<!-- AUTO:{name} -->\n).*?(\n[ ]*<!-- /AUTO:{name} -->)", re.S)
    page, n = pattern.subn(lambda m: m.group(1) + body + m.group(2), page)
    if n != 1:
        sys.exit(f"index.html has lost its AUTO:{name} markers")
    return page


def main():
    page = open("index.html", encoding="utf-8").read()
    failed = 0
    for name, load, draw in (("videos", videos, video_html), ("articles", articles, article_html)):
        try:
            items = load()
        except Exception as err:
            print(f"{name}: could not read the feed, left as it was ({err})")
            failed += 1
            continue
        if items:
            page = fill(page, name, draw(items))
        print(f"{name}: {len(items)} found")
    open("index.html", "w", encoding="utf-8").write(page)
    if failed == 2:
        sys.exit("Neither feed could be read")


if __name__ == "__main__":
    main()
