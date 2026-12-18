#!/usr/bin/env python3
"""Build pythondecoder.com: home page, a page per project, and a page per video.

Standard library only. Videos come from the channel's public YouTube RSS feed
(no API key). If the feed can't be fetched, the last saved list in
data/videos.json is used, so a build never wipes the videos.

    python3 scripts/build.py            # fetch feed, then build
    python3 scripts/build.py --offline  # build from data/videos.json only
"""
from __future__ import annotations

import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

SITE = "https://pythondecoder.com"
CHANNEL_ID = "UCPZkusaUv8NhcoBJDma4m1g"
CHANNEL_URL = "https://www.youtube.com/@pythondecoder101"
SUBSCRIBE_URL = CHANNEL_URL + "?sub_confirmation=1"
FEED_URL = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
UPLOADS_PLAYLIST = "UU" + CHANNEL_ID[2:]
GITHUB_ORG = "https://github.com/willowvibe"

NS = {
    "a": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}

e = html.escape


# --------------------------------------------------------------------- videos
def fetch_videos() -> list[dict] | None:
    try:
        req = urllib.request.Request(FEED_URL, headers={"User-Agent": "pythondecoder-site-build"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
    except Exception as exc:  # network trouble: keep the saved list
        print(f"feed fetch failed: {exc}", file=sys.stderr)
        return None
    return parse_feed(raw)


def parse_feed(raw: bytes) -> list[dict]:
    root = ET.fromstring(raw)
    videos = []
    for entry in root.findall("a:entry", NS):
        vid = entry.findtext("yt:videoId", default="", namespaces=NS).strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", vid):
            continue
        link = entry.find("a:link", NS)
        href = link.get("href", "") if link is not None else ""
        group = entry.find("media:group", NS)
        desc = group.findtext("media:description", default="", namespaces=NS) if group is not None else ""
        videos.append({
            "id": vid,
            "title": entry.findtext("a:title", default="", namespaces=NS).strip(),
            "published": entry.findtext("a:published", default="", namespaces=NS).strip(),
            "description": desc.strip(),
            "short": "/shorts/" in href,
        })
    return videos


def merge_videos(saved: list[dict], fresh: list[dict] | None) -> list[dict]:
    """The feed only lists the latest 15 uploads, so keep older ones we saved."""
    if fresh is None:
        return saved
    by_id = {v["id"]: v for v in saved}
    for v in fresh:
        by_id[v["id"]] = v
    return sorted(by_id.values(), key=lambda v: v.get("published", ""), reverse=True)


def nice_date(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%d %b %Y").lstrip("0")
    except ValueError:
        return ""


URL_RE = re.compile(r"https?://[^\s<>\"')]+")


def linkify(text: str) -> str:
    out, last = [], 0
    for m in URL_RE.finditer(text):
        out.append(e(text[last:m.start()]))
        url = m.group(0).rstrip(".,;:")
        out.append(f'<a href="{e(url)}" rel="nofollow noopener">{e(url)}</a>')
        out.append(e(m.group(0)[len(url):]))
        last = m.end()
    out.append(e(text[last:]))
    return "".join(out).replace("\n", "<br>\n")


def code_links(text: str) -> list[str]:
    links = []
    for m in URL_RE.finditer(text):
        url = m.group(0).rstrip(".,;:")
        if re.match(r"https?://(www\.)?(github\.com|gist\.github\.com|colab\.research\.google\.com)/", url) and url not in links:
            links.append(url)
    return links


def thumb(vid: str) -> str:
    return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"


# ------------------------------------------------------------------- template
def page(title: str, body: str, *, description: str, path: str, extra_head: str = "", active: str = "") -> str:
    def nav(href, label, key):
        cls = ' class="active"' if key == active else ""
        return f'<a href="{href}"{cls}>{label}</a>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{SITE}{path}">
<meta name="theme-color" content="#0a0e1a">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;800&family=Inter:wght@400;500;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/style.css">
{extra_head}
</head>
<body>
<header class="top">
  <div class="wrap top-in">
    <a class="brand" href="/"><span class="prompt">&gt;&gt;&gt;</span> python<span class="hl">.decode</span>()</a>
    <nav>
      {nav("/videos/", "videos", "videos")}
      {nav("/projects/", "projects", "projects")}
      {nav("/#about", "about", "about")}
      <a class="btn-sub" href="{SUBSCRIBE_URL}">Subscribe</a>
    </nav>
  </div>
</header>
<main>
{body}
</main>
<footer class="foot">
  <div class="wrap foot-in">
    <p><span class="prompt">#</span> Python Decoder · built in the open by Harish</p>
    <p class="foot-links"><a href="{CHANNEL_URL}">YouTube</a><a href="{GITHUB_ORG}">GitHub</a><a href="https://github.com/willowvibe/pythondecoder-site">Site source</a></p>
  </div>
</footer>
<script src="/assets/site.js" defer></script>
</body>
</html>
"""


def video_card(v: dict) -> str:
    tag = '<span class="chip">short</span>' if v.get("short") else ""
    return f"""<a class="vcard" href="/videos/{v['id']}/">
  <div class="vthumb"><img src="{thumb(v['id'])}" alt="" loading="lazy"><span class="play">▶</span></div>
  <div class="vmeta"><h3>{e(v['title'])}</h3><p>{nice_date(v.get('published', ''))} {tag}</p></div>
</a>"""


def playlist_embed() -> str:
    return f"""<div class="embed"><iframe src="https://www.youtube-nocookie.com/embed/videoseries?list={UPLOADS_PLAYLIST}" title="Latest videos from Python Decoder" loading="lazy" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>"""


def project_card(p: dict) -> str:
    stack = "".join(f"<li>{e(s)}</li>" for s in p.get("stack", [])[:4])
    return f"""<a class="pcard" href="/projects/{p['slug']}/">
  <div class="pcard-top"><span class="file">{e(p['slug'])}.py</span><span class="lang">{e(p['lang'])}</span></div>
  <h3>{e(p['name'])}</h3>
  <p>{e(p['tagline'])}</p>
  <ul class="stack">{stack}</ul>
  <span class="more">read the build →</span>
</a>"""


# ---------------------------------------------------------------------- pages
def build_home(projects: list[dict], videos: list[dict]) -> str:
    featured = [p for p in projects if p.get("featured")]
    others = [p for p in projects if not p.get("featured")]
    latest = videos[:6]
    if latest:
        vids = f'<div class="vgrid">{"".join(video_card(v) for v in latest)}</div>'
    else:
        vids = playlist_embed()
    small = "".join(
        f'<li><a href="{p["repo"]}"><span class="file">{e(p["name"])}</span></a> <span class="dim">{e(p["lang"])}</span> — {e(p["tagline"])}</li>'
        for p in others
    )
    body = f"""
<section class="hero">
  <div class="wrap hero-in">
    <div>
      <p class="kicker"><span class="prompt">$</span> whoami</p>
      <h1><span class="decode" data-text="Decoding Python">Decoding Python</span><br><span class="hl">by building real things.</span></h1>
      <p class="lead">I'm Harish, a data engineer and Python developer. I build data tools and AI apps in the open, and I explain how they work on YouTube.</p>
      <div class="actions">
        <a class="btn primary" href="{SUBSCRIBE_URL}">▶ Subscribe on YouTube</a>
        <a class="btn" href="/projects/">See the projects</a>
      </div>
    </div>
    <div class="term" aria-hidden="true">
      <div class="term-bar"><i></i><i></i><i></i><span>~/pythondecoder</span></div>
<pre><span class="prompt">&gt;&gt;&gt;</span> from pythondecoder import harish
<span class="prompt">&gt;&gt;&gt;</span> harish.role
<span class="str">'data engineer · Python developer'</span>
<span class="prompt">&gt;&gt;&gt;</span> harish.builds
[<span class="str">'data pipelines'</span>, <span class="str">'AI apps'</span>, <span class="str">'open source'</span>]
<span class="prompt">&gt;&gt;&gt;</span> len(harish.projects)
<span class="num">{len(projects)}</span>
<span class="prompt">&gt;&gt;&gt;</span> harish.channel
<span class="str">'@pythondecoder101'</span><span class="cursor">▌</span></pre>
    </div>
  </div>
</section>

<section class="sec" id="videos">
  <div class="wrap">
    <div class="sec-head"><p class="kicker"><span class="prompt">01</span> // latest videos</p><a class="link" href="/videos/">all videos →</a></div>
    <h2>Fresh from the channel</h2>
    {vids}
    <div class="sub-band">
      <p><strong>New videos land here automatically.</strong> Subscribe so you see them first.</p>
      <a class="btn primary" href="{SUBSCRIBE_URL}">Subscribe to @pythondecoder101</a>
    </div>
  </div>
</section>

<section class="sec alt" id="projects">
  <div class="wrap">
    <div class="sec-head"><p class="kicker"><span class="prompt">02</span> // built in the open</p><a class="link" href="{GITHUB_ORG}">github.com/willowvibe →</a></div>
    <h2>Projects you can clone and run</h2>
    <p class="sub">Real tools with real demos. Each one has a page that explains what it does and how to run it.</p>
    <div class="pgrid">{"".join(project_card(p) for p in featured)}</div>
    <h3 class="mini">Smaller builds and experiments</h3>
    <ul class="smalllist">{small}</ul>
  </div>
</section>

<section class="sec" id="about">
  <div class="wrap about">
    <div>
      <p class="kicker"><span class="prompt">03</span> // about</p>
      <h2>Hi, I'm Harish.</h2>
      <p>I work as a data engineer, with hands-on experience in AI and the cloud. Python Decoder is where I share what I learn: videos that break Python down step by step, and the projects I build under <a href="{GITHUB_ORG}">willowvibe</a>.</p>
      <p>The channel covers Python fundamentals, new Python releases, tools like uv and DuckDB, and coding with AI agents such as Claude Code. The projects show the same ideas at full size, with tests, demos and docs.</p>
    </div>
    <div class="about-card">
      <p class="dim"># find me</p>
      <p><a href="{CHANNEL_URL}">youtube.com/@pythondecoder101</a></p>
      <p><a href="{GITHUB_ORG}">github.com/willowvibe</a></p>
    </div>
  </div>
</section>
"""
    ld = {
        "@context": "https://schema.org", "@type": "WebSite", "name": "Python Decoder", "url": SITE + "/",
        "sameAs": [CHANNEL_URL, GITHUB_ORG],
    }
    return page(
        "Python Decoder: learn Python by building real things",
        body,
        description="Python tutorials on YouTube and open-source data tools and AI apps by Harish, a data engineer.",
        path="/",
        extra_head=f'<script type="application/ld+json">{json.dumps(ld)}</script>',
    )


def build_project(p: dict) -> str:
    points = "".join(f"<li>{e(x)}</li>" for x in p.get("points", []))
    stack = "".join(f"<li>{e(s)}</li>" for s in p.get("stack", []))
    code = ""
    if p.get("code"):
        code = f"""<h2>Run it</h2>
<div class="term"><div class="term-bar"><i></i><i></i><i></i><span>bash</span></div><pre>{"".join(f'<span class="prompt">$</span> {e(line)}' + chr(10) for line in p["code"].splitlines())}</pre></div>
<p class="dim">Full setup steps are in the README on GitHub.</p>"""
    demo = f'<a class="btn primary" href="{e(p["demo"])}">Live demo</a>' if p.get("demo") else ""
    body = f"""
<section class="sec page-head">
  <div class="wrap">
    <p class="kicker"><a href="/projects/">projects</a> / {e(p['slug'])}</p>
    <h1>{e(p['name'])}</h1>
    <p class="lead">{e(p['tagline'])}</p>
    <div class="actions">{demo}<a class="btn" href="{e(p['repo'])}">View the code</a></div>
    <ul class="stack big">{stack}</ul>
  </div>
</section>
<section class="sec">
  <div class="wrap narrow">
    <h2>What it does</h2>
    <ul class="ticks">{points}</ul>
    {code}
    <div class="sub-band"><p>I explain builds like this on YouTube.</p><a class="btn primary" href="{SUBSCRIBE_URL}">Subscribe</a></div>
  </div>
</section>
"""
    return page(f"{p['name']} · Python Decoder", body, description=p["tagline"], path=f"/projects/{p['slug']}/", active="projects")


def build_projects_index(projects: list[dict]) -> str:
    featured = [p for p in projects if p.get("featured")]
    others = [p for p in projects if not p.get("featured")]
    small = "".join(
        f'<li><a href="{p["repo"]}"><span class="file">{e(p["name"])}</span></a> <span class="dim">{e(p["lang"])}</span> — {e(p["tagline"])}</li>'
        for p in others
    )
    body = f"""
<section class="sec page-head"><div class="wrap">
  <p class="kicker"><span class="prompt">$</span> ls projects/</p>
  <h1>Built in the open</h1>
  <p class="lead">Data tools and AI apps from <a href="{GITHUB_ORG}">willowvibe</a>. Clone them, run the demos, and open an issue or a pull request.</p>
</div></section>
<section class="sec"><div class="wrap">
  <div class="pgrid">{"".join(project_card(p) for p in featured)}</div>
  <h3 class="mini">Smaller builds and experiments</h3>
  <ul class="smalllist">{small}</ul>
</div></section>
"""
    return page("Projects · Python Decoder", body, description="Open-source data tools and AI apps by Harish.", path="/projects/", active="projects")


def build_video(v: dict, videos: list[dict]) -> str:
    links = code_links(v.get("description", ""))
    if links:
        code = "<ul class=\"ticks\">" + "".join(f'<li><a href="{e(u)}" rel="nofollow noopener">{e(u)}</a></li>' for u in links) + "</ul>"
    else:
        code = f'<p class="dim">No code is linked for this video yet. Browse the projects on <a href="{GITHUB_ORG}">GitHub</a>.</p>'
    desc = linkify(v.get("description", "")) or '<span class="dim">No description.</span>'
    more = [x for x in videos if x["id"] != v["id"]][:3]
    more_html = f'<h2>More videos</h2><div class="vgrid">{"".join(video_card(x) for x in more)}</div>' if more else ""
    ld = {
        "@context": "https://schema.org", "@type": "VideoObject", "name": v["title"],
        "description": (v.get("description") or v["title"])[:500], "thumbnailUrl": thumb(v["id"]),
        "uploadDate": v.get("published", ""), "embedUrl": f"https://www.youtube.com/embed/{v['id']}",
    }
    body = f"""
<section class="sec page-head"><div class="wrap narrow">
  <p class="kicker"><a href="/videos/">videos</a> / {nice_date(v.get('published', ''))}</p>
  <h1 class="vtitle">{e(v['title'])}</h1>
  <div class="embed{' tall' if v.get('short') else ''}"><iframe src="https://www.youtube-nocookie.com/embed/{v['id']}" title="{e(v['title'])}" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>
  <div class="actions"><a class="btn primary" href="{SUBSCRIBE_URL}">▶ Subscribe</a><a class="btn" href="https://www.youtube.com/watch?v={v['id']}">Watch on YouTube</a></div>
</div></section>
<section class="sec"><div class="wrap narrow">
  <h2>Code for this video</h2>
  {code}
  <h2>Notes</h2>
  <div class="desc">{desc}</div>
  {more_html}
</div></section>
"""
    return page(f"{v['title']} · Python Decoder", body, description=(v.get("description") or v["title"])[:160],
                path=f"/videos/{v['id']}/", active="videos",
                extra_head=f'<script type="application/ld+json">{json.dumps(ld)}</script>')


def build_videos_index(videos: list[dict]) -> str:
    grid = f'<div class="vgrid">{"".join(video_card(v) for v in videos)}</div>' if videos else playlist_embed()
    body = f"""
<section class="sec page-head"><div class="wrap">
  <p class="kicker"><span class="prompt">$</span> ls videos/</p>
  <h1>Videos</h1>
  <p class="lead">Every upload from <a href="{CHANNEL_URL}">@pythondecoder101</a>, each with its own page for notes and code.</p>
  <div class="actions"><a class="btn primary" href="{SUBSCRIBE_URL}">▶ Subscribe on YouTube</a></div>
</div></section>
<section class="sec"><div class="wrap">{grid}</div></section>
"""
    return page("Videos · Python Decoder", body, description="Python tutorials from the Python Decoder YouTube channel.", path="/videos/", active="videos")


def write(rel: str, text: str) -> None:
    out = ROOT / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def main() -> None:
    offline = "--offline" in sys.argv
    projects = json.loads((DATA / "projects.json").read_text(encoding="utf-8"))
    saved = json.loads((DATA / "videos.json").read_text(encoding="utf-8"))
    videos = merge_videos(saved, None if offline else fetch_videos())
    (DATA / "videos.json").write_text(json.dumps(videos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    write("index.html", build_home(projects, videos))
    write("projects/index.html", build_projects_index(projects))
    for p in projects:
        if p.get("featured"):
            write(f"projects/{p['slug']}/index.html", build_project(p))
    write("videos/index.html", build_videos_index(videos))
    for v in videos:
        write(f"videos/{v['id']}/index.html", build_video(v, videos))

    write("404.html", page("Not found · Python Decoder", f"""
<section class="sec page-head"><div class="wrap narrow">
  <p class="kicker"><span class="prompt">&gt;&gt;&gt;</span> page</p>
  <h1>NameError: <span class="hl">page</span> is not defined</h1>
  <p class="lead">That page doesn't exist. Try the <a href="/videos/">videos</a> or the <a href="/projects/">projects</a>.</p>
  <div class="actions"><a class="btn primary" href="/">Go home</a></div>
</div></section>""", description="Page not found.", path="/404.html"))

    urls = ["/", "/projects/", "/videos/"] + [f"/projects/{p['slug']}/" for p in projects if p.get("featured")] + [f"/videos/{v['id']}/" for v in videos]
    today = datetime.now(timezone.utc).date().isoformat()
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    print(f"built: {len(projects)} projects, {len(videos)} videos")


if __name__ == "__main__":
    main()
