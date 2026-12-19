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
def analytics_tag() -> str:
    """Cloudflare Web Analytics beacon: free, cookie-free, added only once a token is set."""
    token = (SITE_CFG.get("cloudflare_analytics_token") or "").strip()
    if not re.fullmatch(r"[0-9a-f]{32}", token):
        return ""
    beacon = json.dumps({"token": token})
    return f"<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" data-cf-beacon='{beacon}'></script>"


def page(title: str, body: str, *, description: str, path: str, extra_head: str = "", active: str = "",
         image: str = "/assets/og/site.png") -> str:
    def nav(href, label, key):
        cls = ' class="active"' if key == active else ""
        return f'<a href="{href}"{cls}>{label}</a>'

    img = image if image.startswith("http") else SITE + image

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
<meta property="og:type" content="website">
<meta property="og:site_name" content="Python Decoder">
<meta property="og:image" content="{e(img)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{e(img)}">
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
      <div class="nav-links" id="nav-links">
        {nav("/work/", "work", "work")}
        {nav("/videos/", "videos", "videos")}
        {nav("/projects/", "projects", "projects")}
        {nav("/about/", "about", "about")}
        <a class="btn-sub" href="{SUBSCRIBE_URL}">Subscribe</a>
      </div>
      <a class="btn-hire" href="/hire/">Hire me</a>
      <button class="menu-btn" type="button" aria-expanded="false" aria-controls="nav-links" aria-label="Menu"><span></span><span></span><span></span></button>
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
{analytics_tag()}
</body>
</html>
"""


def video_card(v: dict) -> str:
    tag = '<span class="chip">short</span>' if v.get("short") else ""
    cls = "vcard short" if v.get("short") else "vcard"
    return f"""<a class="{cls}" href="/videos/{v['id']}/">
  <div class="vthumb"><img src="{thumb(v['id'])}" alt="" loading="lazy"><span class="play">▶</span></div>
  <div class="vmeta"><h3>{e(v['title'])}</h3><p>{nice_date(v.get('published', ''))} {tag}</p></div>
</a>"""


def video_sections(videos: list[dict], long_n: int | None = None, short_n: int | None = None) -> str:
    """Full tutorials first, then Shorts in their own row with vertical thumbnails."""
    longs = [v for v in videos if not v.get("short")][:long_n]
    shorts = [v for v in videos if v.get("short")][:short_n]
    out = ""
    if longs:
        out += f'<h3 class="mini first">Tutorials</h3><div class="vgrid">{"".join(video_card(v) for v in longs)}</div>'
    if shorts:
        out += f'<h3 class="mini">Shorts</h3><div class="vgrid shorts">{"".join(video_card(v) for v in shorts)}</div>'
    return out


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
    # Projects that already have a case study are shown once, in the case studies section.
    case_slugs = {c["slug"] for c in CASES}
    featured = [p for p in projects if p.get("featured") and p["slug"] not in case_slugs]
    others = [p for p in projects if not p.get("featured")]
    vids = video_sections(videos, long_n=3, short_n=4) if videos else playlist_embed()
    small = "".join(
        f'<li><a href="{p["repo"]}"><span class="file">{e(p["name"])}</span></a> <span class="dim">{e(p["lang"])}</span> — {e(p["tagline"])}</li>'
        for p in others
    )
    body = f"""
<section class="hero">
  <div class="wrap hero-in">
    <div>
      <p class="kicker"><span class="prompt">$</span> whoami</p>
      <h1><span class="sr-only">Decoding Python by building real things.</span><span aria-hidden="true"><span class="decode" data-text="Decoding Python">Decoding Python</span><br><span class="hl">by building real things.</span></span></h1>
      <p class="lead">I'm Harish, a data engineer and Python developer. I build data pipelines and AI apps in the open, measure how well they work, and explain them on YouTube.</p>
      <div class="actions">
        <a class="btn primary" href="/work/">See my work</a>
        <a class="btn" href="/hire/">Hire me</a>
        <a class="btn" href="{SUBSCRIBE_URL}">▶ Subscribe</a>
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

<section class="sec" id="work">
  <div class="wrap">
    <div class="sec-head"><p class="kicker"><span class="prompt">01</span> // case studies</p><a class="link" href="/work/">all case studies →</a></div>
    <h2>Proof, with numbers</h2>
    <p class="sub">Each case study covers the problem, what I built, the measured result and its limits.</p>
    <div class="pgrid">{"".join(case_card(c) for c in CASES)}</div>
    <div class="sub-band"><p><strong>Need this for your data stack?</strong> I run fixed-scope pipeline audits and build RAG prototypes.</p><a class="btn primary" href="/hire/">Work with me</a></div>
  </div>
</section>

<section class="sec alt" id="videos">
  <div class="wrap">
    <div class="sec-head"><p class="kicker"><span class="prompt">02</span> // latest videos</p><a class="link" href="/videos/">all videos →</a></div>
    <h2>Fresh from the channel</h2>
    {vids}
    <div class="sub-band">
      <p><strong>New videos land here automatically.</strong> Subscribe so you see them first.</p>
      <a class="btn primary" href="{SUBSCRIBE_URL}">Subscribe to @pythondecoder101</a>
    </div>
  </div>
</section>

<section class="sec" id="projects">
  <div class="wrap">
    <div class="sec-head"><p class="kicker"><span class="prompt">03</span> // built in the open</p><a class="link" href="/projects/">all projects →</a></div>
    <h2>More projects you can clone and run</h2>
    <p class="sub">Beyond the case studies above: more tools and apps, all open source on <a href="{GITHUB_ORG}">GitHub</a>.</p>
    <div class="pgrid">{"".join(project_card(p) for p in featured)}</div>
    <h3 class="mini">Smaller builds and experiments</h3>
    <ul class="smalllist">{small}</ul>
  </div>
</section>

<section class="sec alt" id="about">
  <div class="wrap about">
    <div>
      <p class="kicker"><span class="prompt">04</span> // about</p>
      <h2>Hi, I'm Harish.</h2>
      <p>I work as a data engineer, with hands-on experience in AI and the cloud. Python Decoder is where I share what I learn: videos that break Python down step by step, and the projects I build under <a href="{GITHUB_ORG}">willowvibe</a>.</p>
      <p><a href="/about/">More about me →</a></p>
      <p>The channel covers Python fundamentals, new Python releases, tools like uv and DuckDB, and coding with AI agents such as Claude Code. The projects show the same ideas at full size, with tests, demos and docs.</p>
    </div>
    <div class="about-card">
      <p class="dim"># find me</p>
      {contact_lines()}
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
                path=f"/videos/{v['id']}/", active="videos", image=thumb(v["id"]),
                extra_head=f'<script type="application/ld+json">{json.dumps(ld)}</script>')


def build_videos_index(videos: list[dict]) -> str:
    grid = video_sections(videos) if videos else playlist_embed()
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



# ----------------------------------------------------------- portfolio pages
CASES: list[dict] = []
SITE_CFG: dict = {}


def contact_items() -> list[tuple[str, str]]:
    items = []
    if SITE_CFG.get("email"):
        items.append(("mailto:" + SITE_CFG["email"], SITE_CFG["email"]))
    if SITE_CFG.get("linkedin"):
        items.append((SITE_CFG["linkedin"], "LinkedIn"))
    items.append((GITHUB_ORG, "github.com/willowvibe"))
    items.append((CHANNEL_URL, "youtube.com/@pythondecoder101"))
    return items


def contact_lines() -> str:
    return "\n      ".join(f'<p><a href="{e(h)}">{e(t)}</a></p>' for h, t in contact_items())


def case_card(c: dict) -> str:
    top = c["results"][0]
    return f"""<a class="pcard case" href="/work/{c['slug']}/">
  <div class="pcard-top"><span class="file">{e(c['slug'])}</span><span class="lang">{e(c.get('tag') or c['for'])}</span></div>
  <div class="metric"><span class="mval">{e(top['value'])}</span><span class="mlab">{e(top['label'])}</span></div>
  <h3>{e(c['name'])}</h3>
  <p>{e(c['headline'])}</p>
  <span class="more">read the case study →</span>
</a>"""


def build_case(c: dict) -> str:
    metrics = "".join(f'<div class="metric big"><span class="mval">{e(r["value"])}</span><span class="mlab">{e(r["label"])}</span></div>' for r in c["results"])
    flow = '<span class="arrow">→</span>'.join(f'<span class="node">{e(x)}</span>' for x in c["flow"])
    built = "".join(f"<li>{e(x)}</li>" for x in c["built"])
    limits = "".join(f"<li>{e(x)}</li>" for x in c["limits"])
    stack = "".join(f"<li>{e(s)}</li>" for s in c["stack"])
    demo = f'<a class="btn primary" href="{e(c["demo"])}">Live demo</a>' if c.get("demo") else ""
    others = [x for x in CASES if x["slug"] != c["slug"]][:3]
    body = f"""
<section class="sec page-head"><div class="wrap narrow">
  <p class="kicker"><a href="/work/">case studies</a> / {e(c['slug'])}</p>
  <h1>{e(c['name'])}</h1>
  <p class="lead">{e(c['headline'])}</p>
  <div class="actions">{demo}<a class="btn" href="{e(c['repo'])}">View the code</a></div>
  <ul class="stack big">{stack}</ul>
</div></section>
<section class="sec"><div class="wrap narrow">
  <div class="metrics">{metrics}</div>
  <h2>The problem</h2>
  <p class="body">{e(c['problem'])}</p>
  <h2>What I built</h2>
  <div class="flow">{flow}</div>
  <ul class="ticks">{built}</ul>
  <h2>Limits, stated plainly</h2>
  <ul class="limits">{limits}</ul>
  <h2>What I'd do next</h2>
  <p class="body">{e(c['next'])}</p>
  <div class="sub-band"><p><strong>Want this for your stack?</strong> I take on audits and builds like this one.</p><a class="btn primary" href="/hire/">Hire me</a></div>
  <h2>More case studies</h2>
  <div class="pgrid three">{"".join(case_card(x) for x in others)}</div>
</div></section>
"""
    ld = {"@context": "https://schema.org", "@type": "CreativeWork", "name": c["name"], "headline": c["headline"],
          "author": {"@type": "Person", "name": "Harish"}, "url": f"{SITE}/work/{c['slug']}/", "codeRepository": c["repo"]}
    og = f"/assets/og/work-{c['slug']}.png"
    return page(f"{c['name']}: case study · Python Decoder", body, description=c["headline"], path=f"/work/{c['slug']}/",
                active="work", image=og if (ROOT / og.lstrip("/")).exists() else "/assets/og/site.png", extra_head=f'<script type="application/ld+json">{json.dumps(ld)}</script>')


def build_work_index() -> str:
    body = f"""
<section class="sec page-head"><div class="wrap">
  <p class="kicker"><span class="prompt">$</span> ls work/</p>
  <h1>Case studies</h1>
  <p class="lead">Data pipelines, observability and AI systems I built, each with the measured result and its limits.</p>
  <div class="actions"><a class="btn primary" href="/hire/">Hire me</a></div>
</div></section>
<section class="sec"><div class="wrap"><div class="pgrid">{"".join(case_card(c) for c in CASES)}</div></div></section>
"""
    return page("Case studies · Python Decoder", body, description="Case studies in data engineering and AI by Harish.", path="/work/", active="work")


def build_hire() -> str:
    price = SITE_CFG.get("audit_price") or "On request"
    contact = "".join(f'<li><a href="{e(h)}">{e(t)}</a></li>' for h, t in contact_items())
    resume = f'<a class="btn" href="{e(SITE_CFG["resume"])}">Download my résumé</a>' if SITE_CFG.get("resume") else ""
    body = f"""
<section class="sec page-head"><div class="wrap narrow">
  <p class="kicker"><span class="prompt">$</span> hire --harish</p>
  <h1>Work with me</h1>
  <p class="lead">I help small data teams find what is wrong in their pipelines, and build AI features they can measure.</p>
</div></section>
<section class="sec"><div class="wrap narrow">
  <div class="offer main">
    <p class="kicker">offer 01</p>
    <h2>Data pipeline health audit</h2>
    <p class="body">A read-only review of your Airflow, dbt and warehouse using <a href="/work/pipelineprobe/">PipelineProbe</a>. Nothing in your stack is changed.</p>
    <ul class="ticks">
      <li>A full audit report with a 0 to 100 health score.</li>
      <li>A prioritized fix list naming each resource and the fix.</li>
      <li>A 30-minute walkthrough call.</li>
    </ul>
    <p class="dim">Fixed scope, about one week · Price: {e(price)}</p>
  </div>
  <div class="offer">
    <p class="kicker">offer 02</p>
    <h2>RAG prototype with an eval</h2>
    <p class="body">A chatbot over your own documents that cites its sources, delivered with a golden question set and a reproducible score, like the <a href="/work/rag-docs-chatbot/">RAG docs chatbot</a>.</p>
  </div>
  <div class="offer">
    <p class="kicker">roles</p>
    <h2>Open to remote roles</h2>
    <p class="body">I'm a data engineer with hands-on AI and cloud experience, open to remote data engineering and AI roles. My India time zone overlaps with European afternoons.</p>
    <div class="actions">{resume}<a class="btn" href="/about/">About me</a></div>
  </div>
  <h2>Get in touch</h2>
  <ul class="contact">{contact}</ul>
</div></section>
"""
    return page("Hire me · Python Decoder", body, description="Pipeline health audits and RAG prototypes by Harish, a data engineer.", path="/hire/", active="hire")


def build_about() -> str:
    contact = "".join(f'<li><a href="{e(h)}">{e(t)}</a></li>' for h, t in contact_items())
    resume = f'<a class="btn primary" href="{e(SITE_CFG["resume"])}">Download my résumé</a>' if SITE_CFG.get("resume") else ""
    same = [GITHUB_ORG, CHANNEL_URL] + ([SITE_CFG["linkedin"]] if SITE_CFG.get("linkedin") else [])
    ld = {"@context": "https://schema.org", "@type": "Person", "name": "Harish", "jobTitle": "Data engineer",
          "url": SITE + "/about/", "sameAs": same,
          "knowsAbout": ["Python", "Data engineering", "Airflow", "dbt", "RAG", "LLM evaluation"]}
    skills = [
        ("Data", ["Python", "SQL", "Airflow", "dbt", "Postgres", "DuckDB", "BigQuery", "Snowflake", "PySpark"], "/work/pipelineprobe/"),
        ("Data quality", ["dbt tests", "freshness and volume checks", "anomaly detection"], "/work/observakit/"),
        ("AI", ["RAG", "pgvector", "reranking", "LLM evals", "MCP servers"], "/work/rag-docs-chatbot/"),
        ("Delivery", ["Docker", "GitHub Actions CI", "FastAPI", "Copier templates"], "/work/data-pipeline-template/"),
    ]
    sk = "".join(f'<li><a href="{href}"><strong>{e(g)}</strong></a> {e(", ".join(items))}</li>' for g, items, href in skills)
    body = f"""
<section class="sec page-head"><div class="wrap narrow">
  <p class="kicker"><span class="prompt">$</span> cat about.md</p>
  <h1>Hi, I'm Harish.</h1>
  <p class="lead">I'm a data engineer and Python developer with hands-on AI and cloud experience, working remotely from India.</p>
  <div class="actions">{resume}<a class="btn" href="/hire/">Hire me</a></div>
</div></section>
<section class="sec"><div class="wrap narrow">
  <p class="body">By day I build data pipelines. Outside work I build open-source data tools and AI apps under <a href="{GITHUB_ORG}">willowvibe</a>, and I explain Python on the <a href="{CHANNEL_URL}">Python Decoder</a> YouTube channel.</p>
  <p class="body">I care about measuring what I build: a health score for a pipeline, an eval score for a chatbot, a test that fails for exactly one reason. The <a href="/work/">case studies</a> show that in practice.</p>
  <h2>Skills</h2>
  <ul class="ticks">{sk}</ul>
  <h2>Contact</h2>
  <ul class="contact">{contact}</ul>
</div></section>
"""
    return page("About Harish · Python Decoder", body, description="Harish is a data engineer and Python developer building data tools and AI apps in the open.",
                path="/about/", active="about", extra_head=f'<script type="application/ld+json">{json.dumps(ld)}</script>')


def write(rel: str, text: str) -> None:
    out = ROOT / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def main() -> None:
    offline = "--offline" in sys.argv
    projects = json.loads((DATA / "projects.json").read_text(encoding="utf-8"))
    CASES[:] = json.loads((DATA / "case_studies.json").read_text(encoding="utf-8"))
    SITE_CFG.update(json.loads((DATA / "site.json").read_text(encoding="utf-8")))
    for key in ("email", "linkedin", "resume", "cloudflare_analytics_token"):
        if not SITE_CFG.get(key):
            print(f"note: data/site.json has no {key} yet; it is left off the pages", file=sys.stderr)
    saved = json.loads((DATA / "videos.json").read_text(encoding="utf-8"))
    videos = merge_videos(saved, None if offline else fetch_videos())
    (DATA / "videos.json").write_text(json.dumps(videos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    write("index.html", build_home(projects, videos))
    write("projects/index.html", build_projects_index(projects))
    for p in projects:
        if p.get("featured"):
            write(f"projects/{p['slug']}/index.html", build_project(p))
    write("work/index.html", build_work_index())
    for c in CASES:
        write(f"work/{c['slug']}/index.html", build_case(c))
    write("hire/index.html", build_hire())
    write("about/index.html", build_about())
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

    urls = ["/", "/work/", "/hire/", "/about/", "/projects/", "/videos/"] + [f"/work/{c['slug']}/" for c in CASES] + [f"/projects/{p['slug']}/" for p in projects if p.get("featured")] + [f"/videos/{v['id']}/" for v in videos]
    today = datetime.now(timezone.utc).date().isoformat()
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    print(f"built: {len(projects)} projects, {len(videos)} videos")


if __name__ == "__main__":
    main()
