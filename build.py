#!/usr/bin/env python3
"""Static site builder for andreclaudino.com.

Sources:
  content/meta.json            article metadata (slug, date, pillar, links)
  ../../database/content/articles/<slug>.md   article bodies (career knowledge base)
Home (index.html) stays hand-curated for the profile; this script only replaces
the block between ARTICLES:START and ARTICLES:END and generates:
  /articles/index.html
  /articles/<slug>/index.html
  /resume/index.html
  sitemap.xml
"""
import html as htmllib
import json
import pathlib
import re
import shutil
import subprocess
import datetime

ROOT = pathlib.Path(__file__).resolve().parent
BUILD = "2026-12-22a"
SITE = "https://andreclaudino.com"
KB = pathlib.Path.home() / "Documentos" / "Curriculos" / "database" / "content" / "articles"
ASSETS_OUT = ROOT / "assets" / "articles"

PILLARS = ["ML Engineering", "Backend/Architecture", "MLOps", "Rust+ML", "GenAI/LLMs", "Infra/Data", "AIOps", "FinOps", "Performance Engineering"]
ICONS = {
    "ML Engineering": "🧪", "Backend/Architecture": "🏗️", "MLOps": "⚙️", "Rust+ML": "🦀", "GenAI/LLMs": "💬",
    "Infra/Data": "☸️", "AIOps": "🔭", "FinOps": "💸", "Performance Engineering": "⚡",
}


def esc(s):
    return htmllib.escape(s, quote=True)


def read(path):
    return pathlib.Path(path).read_text(encoding="utf-8")


# ---------------------------------------------------------------- chrome
def chrome():
    home = read(ROOT / "index.html")
    header = re.search(r"  <header class=\"topbar\">.*?\n  </header>", home, re.S).group(0)
    footer = re.search(r"  <footer class=\"footer\">.*?\n  </footer>", home, re.S).group(0)
    consent = re.search(r"  <div class=\"consent\".*?\n  </div>", home, re.S).group(0)
    ga = re.search(r"  <!-- =+ Analytics.*?</noscript>", home, re.S).group(0)
    footer = re.sub(r'build [0-9a-z-]+</span>', f'build {BUILD}</span>', footer)
    return header, footer, consent, ga


HEADER, FOOTER, CONSENT, GA = chrome()


def subpage_chrome():
    header = HEADER.replace('href="#', 'href="/#')
    footer = FOOTER.replace('href="#', 'href="/#')
    return header, footer


def page(title, description, canonical, content, jsonld="", body_class="", robots=""):
    header, footer = subpage_chrome()
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}" />
  <link rel="canonical" href="{canonical}" />
  {robots}
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{canonical}" />
  <meta property="og:image" content="{SITE}/assets/og-image.png" />
  <meta name="twitter:card" content="summary_large_image" />
  <link rel="icon" href="/assets/favicon.svg" type="image/svg+xml" />
  <link rel="apple-touch-icon" href="/assets/apple-touch-icon.png" />
  <link rel="manifest" href="/site.webmanifest" />
  <meta name="theme-color" content="#6d28d9" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="/assets/site.css" />
  <script>
    (function () {{ try {{ var t = localStorage.getItem("ac-theme"); if (t !== "light" && t !== "dark") {{ t = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"; }} document.documentElement.setAttribute("data-theme", t); }} catch (e) {{}} }})();
  </script>
{GA}
{jsonld}
</head>
<body{(' class="' + body_class + '"') if body_class else ''}>
{header}
  <main class="container" id="top">
{content}
  </main>
{footer}
{CONSENT}
  <script src="/assets/vendor/mermaid.min.js"></script>
  <script src="/assets/site.js" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------- articles
def parse_md(path):
    raw = read(path)
    m = re.match(r"^---\n(.*?)\n---\n", raw, re.S)
    front, body = "", raw
    if m:
        front, body = m.group(1), raw[m.end():]
    meta = {}
    key = None
    for line in front.splitlines():
        mm = re.match(r"^([a-z_]+):\s*(.*)$", line)
        if mm:
            key, val = mm.group(1), mm.group(2).strip()
            meta[key] = val
        elif key and line.startswith("  "):
            meta[key] = (meta[key] + " " + line.strip()).strip()
    if "description" in meta:
        meta["description"] = meta["description"].lstrip(">-").strip().strip('"')
    meta["title"] = meta.get("title", "").strip('"')
    return meta, body


def sanitize(body):
    # truncate everything from the trailing metadata sections onwards
    for head in ("## Medium metadata", "## LinkedIn metadata", "## Assets"):
        i = body.find(head)
        if i != -1:
            body = body[:i]
    # remove only the SEO block (it sits before the article body)
    m = re.search(r"^## SEO\s*$.*?(?=^## )", body, re.S | re.M)
    if m:
        body = body[:m.start()] + body[m.end():]
    body = re.sub(r"^# .*\n+", "", body, flags=re.M)
    # drop the cover image (rendered by the template)
    body = re.sub(r"!\[Cover[^\]]*\]\([^)]*\)\n*", "", body)
    return body.strip()


def md2html(md):
    out = subprocess.run(
        ["pandoc", "-f", "markdown+pipe_tables+smart", "-t", "html5", "--wrap=none"],
        input=md, text=True, capture_output=True, check=True,
    ).stdout
    out = out.replace('src="assets/', 'src="/assets/articles/')
    out = re.sub(r'href="\.\./articles/([a-z0-9-]+)\.md"', r'href="/articles/\1/"', out)
    out = re.sub(r'href="([a-z0-9-]+)\.md"', r'href="/articles/\1/"', out)
    return out


def card(a, compact=False):
    links = []
    if a.get("linkedin"):
        links.append(f'<a href="{esc(a["linkedin"])}" target="_blank" rel="noopener">LinkedIn ↗</a>')
    if a.get("medium"):
        links.append(f'<a href="{esc(a["medium"])}" target="_blank" rel="noopener">Medium ↗</a>')
    date = datetime.date.fromisoformat(a["date"]).strftime("%b %Y")
    badge = "" if a.get("published", True) else f'<span class="pill pill--draft">Publishing {datetime.date.fromisoformat(a["date"]).strftime("%d %b")}</span>'
    cover = ""
    if (ASSETS_OUT / f"{a['slug']}-cover.png").exists():
        cover = f'<img class="card__cover" src="/assets/articles/thumbs/{a["slug"]}-cover.png" alt="" loading="lazy" width="720" height="376" />'
    return f"""        <article class="card card--post" data-pillar="{esc(a['pillar'])}">
          {cover}
          <div class="card__body">
            <span class="pill pill--sm">{esc(a['pillar'])}</span>{badge}
            <h3 class="card__title"><a class="card__link" href="/articles/{a['slug']}/">{esc(a['title'])}</a></h3>
            <p>{esc(a['summary'])}</p>
            <p class="card__foot"><a href="/articles/{a['slug']}/">Read the article →</a> · {date}</p>
          </div>
        </article>"""


def build_article(a, prev=None, nxt=None):
    meta, body = parse_md(KB / f"{a['slug']}.md")
    fragment = md2html(sanitize(body))
    words = len(re.sub(r"<[^>]+>", " ", fragment).split())
    minutes = max(3, round(words / 220))
    date_h = datetime.date.fromisoformat(a["date"]).strftime("%d %b %Y")
    links = ""
    if a.get("linkedin"):
        links += f'<a class="btn btn--secondary btn--sm" href="{esc(a["linkedin"])}" target="_blank" rel="noopener">Read on LinkedIn</a> '
    if a.get("medium"):
        links += f'<a class="btn btn--ghost btn--sm" href="{esc(a["medium"])}" target="_blank" rel="noopener">Read on Medium</a>'
    cover = ""
    if (ASSETS_OUT / f"{a['slug']}-cover.png").exists():
        cover = f'<figure class="article__cover"><img src="/assets/articles/{a["slug"]}-cover.png" alt="{esc(a["title"])}" loading="lazy" width="1200" height="627" /></figure>'
    pn = []
    if nxt:
        pn.append(f'<a class="prevnext__item" href="/articles/{nxt["slug"]}/"><span>Newer</span><strong>{esc(nxt["title"])}</strong></a>')
    if prev:
        pn.append(f'<a class="prevnext__item prevnext__item--right" href="/articles/{prev["slug"]}/"><span>Older</span><strong>{esc(prev["title"])}</strong></a>')
    prevnext = ('<nav class="prevnext">' + "".join(pn) + "</nav>") if pn else ""
    content = f"""    <article class="article">
      <nav class="breadcrumb" aria-label="Breadcrumb"><a href="/articles/">Articles</a> <span>/</span> <span>{esc(a['pillar'])}</span></nav>
      <header class="article__head">
        <span class="pill">{esc(a['pillar'])}</span>
        <h1 class="article__title">{esc(a['title'])}</h1>
        <p class="article__lead">{esc(a['description'])}</p>
        <p class="article__meta">{date_h} · {minutes} min read · André Claudino</p>
        <div class="btn-row">{links}</div>
      </header>
      {cover}
      <div class="prose">
{fragment}
      </div>
      <footer class="article__foot">
        {prevnext}
        <div class="article__cta">
          <h2>Building something like this?</h2>
          <p>I consult on AI/ML platforms, LLM systems and the cost and reliability work around them.</p>
          <p><a class="btn btn--primary" href="/contact/">Start a conversation</a> <a class="btn btn--ghost" href="/articles/">More articles</a></p>
          <p class="article__elsewhere">Open source: <a href="https://github.com/andreclaudino" target="_blank" rel="noopener">GitHub</a> · <a href="https://github.com/neurono-ml" target="_blank" rel="noopener">neurono-ml</a> · <a href="https://neurono-ml.github.io/typed-lm/" target="_blank" rel="noopener">typed-lm</a> · <a href="https://neurono-ml.github.io/sciencekit/" target="_blank" rel="noopener">sciencekit</a></p>
        </div>
      </footer>
    </article>"""
    jsonld = f"""  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    "headline": {json.dumps(a['title'])},
    "description": {json.dumps(a['description'])},
    "image": "{SITE}/assets/articles/{a['slug']}-cover.png",
    "datePublished": "{a['date']}",
    "inLanguage": "en",
    "author": {{"@type": "Person", "name": "André Claudino", "url": "{SITE}/"}},
    "mainEntityOfPage": "{SITE}/articles/{a['slug']}/"
  }}
  </script>"""
    out = ROOT / "articles" / a["slug"] / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    robots = "" if a.get("published", True) else '<meta name="robots" content="noindex,follow" />'
    out.write_text(page(a["title"], a["summary"], f"{SITE}/articles/{a['slug']}/", content, jsonld, robots=robots), encoding="utf-8")


def build_articles_index(articles):
    chips = "".join(
        f'<button class="chip chip--filter" type="button" data-filter="{esc(p)}">{esc(p)}</button>'
        for p in PILLARS if any(a["pillar"] == p for a in articles)
    )
    cards = "\n".join(card(a) for a in articles)
    content = f"""    <section class="page-head">
      <span class="section__eyebrow">Writing</span>
      <h1 class="page-title">Articles</h1>
      <p class="section__lead">Field notes on machine learning engineering, LLM systems, data and the infrastructure that makes them survive production. Every piece is published here and mirrored on LinkedIn and Medium.</p>
      <div class="filterbar">
        <button class="chip chip--filter is-active" type="button" data-filter="all">All</button>
        {chips}
      </div>
    </section>
    <section class="section">
      <div class="grid grid--2" id="post-grid">
{cards}
      </div>
      <p class="empty" id="post-empty" hidden>No articles in this pillar yet.</p>
    </section>
    <script>
      (function () {{
        var grid = document.getElementById("post-grid");
        var empty = document.getElementById("post-empty");
        document.querySelectorAll(".chip--filter").forEach(function (btn) {{
          btn.addEventListener("click", function () {{
            document.querySelectorAll(".chip--filter").forEach(function (b) {{ b.classList.remove("is-active"); }});
            btn.classList.add("is-active");
            var f = btn.getAttribute("data-filter");
            var shown = 0;
            grid.querySelectorAll(".card").forEach(function (c) {{
              var ok = f === "all" || c.getAttribute("data-pillar") === f;
              c.hidden = !ok; if (ok) shown++;
            }});
            empty.hidden = shown !== 0;
          }});
        }});
      }})();
    </script>"""
    out = ROOT / "articles" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page("Articles · André Claudino", "Articles on machine learning engineering, LLM systems, data and infrastructure.", f"{SITE}/articles/", content), encoding="utf-8")


# ---------------------------------------------------------------- resume
def partial(name):
    return read(ROOT / "content" / "sections" / f"{name}.html").replace('href="#', 'href="/#')


def build_resume():
    about = partial("about")
    skills = partial("skills")
    experience = partial("experience")
    education = partial("education")
    content = f"""    <section class="page-head">
      <span class="section__eyebrow">Resume</span>
      <h1 class="page-title">André Claudino</h1>
      <p class="section__lead">AI/ML engineer working across generative AI, machine learning, backend and distributed systems, data and cloud infrastructure. Thirteen years shipping software, eight of them running ML in production.</p>
      <div class="btn-row">
        <a class="btn btn--primary js-email" href="#" data-user="claudino" data-domain="d2x.com.br">Email me</a>
        <a class="btn btn--secondary" href="https://www.linkedin.com/in/andreclaudino" target="_blank" rel="noopener">LinkedIn</a>
        <a class="btn btn--ghost" href="https://github.com/andreclaudino" target="_blank" rel="noopener">GitHub</a>
      </div>
    </section>
{about}
{experience}
{skills}
{education}
    <section class="section reveal">
      <div class="cta">
        <h2 class="cta__title">Open to consulting and senior roles</h2>
        <p>Remote, working from Brazil, for teams building AI and data products.</p>
        <p><a class="btn btn--primary" href="/contact/">Get in touch</a></p>
      </div>
    </section>"""
    out = ROOT / "resume" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page("Resume · André Claudino", "Resume of André Claudino, AI/ML engineer: experience, skills and education.", f"{SITE}/resume/", content), encoding="utf-8")


def build_about():
    content = f"""    {partial("hero")}
    {partial("stats")}
    {partial("roles")}
    {partial("about")}
    {partial("skills")}
    {partial("experience")}
    {partial("education")}
    <section class="section reveal">
      <div class="cta">
        <h2 class="cta__title">Let's work together</h2>
        <p>Open to consulting and senior AI/ML roles, remote from Brazil.</p>
        <p><a class="btn btn--primary" href="/contact/">Contact me</a> <a class="btn btn--ghost" href="/resume/">Resume</a></p>
      </div>
    </section>"""
    out = ROOT / "about" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page("About · André Claudino", "About André Claudino: AI/ML engineer across generative AI, machine learning, backend and data.", f"{SITE}/about/", content), encoding="utf-8")


def build_work():
    projects = partial("projects")
    projects = projects.replace('<span class="section__eyebrow">Open source</span>', "")
    projects = re.sub(r'\s*<h2 id="projects-title">.*?</h2>', "", projects, flags=re.S)
    content = f"""    <section class="page-head">
      <span class="section__eyebrow">Work</span>
      <h1 class="page-title">Things I build</h1>
      <p class="section__lead">Open source, products and the systems behind them. Most of it runs in production or is used by teams shipping ML.</p>
    </section>
    {partial("stats")}
    {projects}
    <section class="section reveal" id="elsewhere">
      <span class="section__eyebrow">Elsewhere</span>
      <h2>Profiles and project sites</h2>
      <p class="section__lead">Where the code, the docs and the releases live.</p>
      <div class="grid grid--3" style="margin-top:24px">
        <a class="linkcard" href="https://github.com/andreclaudino" target="_blank" rel="noopener">
          <strong>GitHub · andreclaudino</strong><span>Profile, repositories and experiments</span>
        </a>
        <a class="linkcard" href="https://github.com/neurono-ml" target="_blank" rel="noopener">
          <strong>GitHub · neurono-ml</strong><span>Rust-first ML and LLM tooling</span>
        </a>
        <a class="linkcard" href="https://neurono-ml.github.io/typed-lm/" target="_blank" rel="noopener">
          <strong>typed-lm docs</strong><span>Typed LLM routing in Rust</span>
        </a>
        <a class="linkcard" href="https://neurono-ml.github.io/sciencekit/" target="_blank" rel="noopener">
          <strong>sciencekit docs</strong><span>scikit-learn in Rust</span>
        </a>
        <a class="linkcard" href="https://crates.io/crates/serde-onnx" target="_blank" rel="noopener">
          <strong>serde-onnx on crates.io</strong><span>Serde-first ONNX IR</span>
        </a>
        <a class="linkcard" href="https://indie-sync.pages.dev/" target="_blank" rel="noopener">
          <strong>IndieSync</strong><span>Audiobook and podcast production</span>
        </a>
      </div>
    </section>
    <section class="section reveal">
      <div class="cta">
        <h2 class="cta__title">Need something built?</h2>
        <p>I take AI and data systems from prototype to production, and keep them fast and cheap.</p>
        <p><a class="btn btn--primary" href="/contact/">Start a conversation</a> <a class="btn btn--ghost" href="/articles/">Read the articles</a></p>
      </div>
    </section>"""
    out = ROOT / "work" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page("Work · André Claudino", "Open source projects and products by André Claudino: typed-lm, sciencekit, serde-onnx, k8s-maestro, IndieSync.", f"{SITE}/work/", content), encoding="utf-8")


def build_contact():
    content = f"""    <section class="page-head">
      <span class="section__eyebrow">Contact</span>
      <h1 class="page-title">Get in touch</h1>
      <p class="section__lead">Consulting, senior AI/ML roles and technical collaborations. Email and LinkedIn both reach me.</p>
    </section>
    {partial("contact")}"""
    out = ROOT / "contact" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page("Contact · André Claudino", "Contact André Claudino for consulting, senior AI/ML roles and technical collaborations.", f"{SITE}/contact/", content), encoding="utf-8")


# ---------------------------------------------------------------- home + assets
def update_home(articles):
    p = ROOT / "index.html"
    s = read(p)
    start, end = s.index("<!-- ARTICLES:START -->"), s.index("<!-- ARTICLES:END -->")
    latest = [a for a in articles if a.get("published", True)][:6]
    grid = '      <div class="grid grid--2" style="margin-top:26px">\n' + "\n".join(card(a) for a in latest) + '\n      </div>\n'
    s = s[:start] + "<!-- ARTICLES:START -->\n" + grid + "      <!-- ARTICLES:END -->" + s[end + len("<!-- ARTICLES:END -->"):]
    s = re.sub(r'<span class="footer__build">build [0-9a-z-]+</span>', f'<span class="footer__build">build {BUILD}</span>', s)
    s = s.replace(
        '<p class="section__lead">Field notes on building and operating AI systems in production. Full versions live on LinkedIn Pulse; mirrored on Medium.</p>',
        '<p class="section__lead">Field notes on machine learning engineering, LLM systems and the infrastructure that makes them survive production. Full versions live here; mirrored on LinkedIn and Medium.</p>\n      <p><a class="btn btn--secondary btn--sm" href="/articles/">All articles →</a></p>'
    )
    s = update_home_jsonld(s, articles)
    p.write_text(s, encoding="utf-8")


def update_home_jsonld(s, articles):
    import json as _json
    m = re.search(r'(  <script type="application/ld\+json">\n)(.*?)(\n  </script>)', s, re.S)
    if not m:
        return s
    try:
        data = _json.loads(m.group(2))
    except Exception:
        return s
    graph = data.get("@graph", [])
    published = [a for a in articles if a.get("published", True)]
    for node in graph:
        if node.get("@type") == "ItemList":
            node["itemListElement"] = [
                {"@type": "ListItem", "position": i + 1, "item": {
                    "@type": "BlogPosting", "headline": a["title"], "datePublished": a["date"],
                    "inLanguage": "en", "author": {"@id": f"{SITE}/#person"},
                    "url": f"{SITE}/articles/{a['slug']}/"}}
                for i, a in enumerate(published)
            ]
    return s[:m.start(2)] + _json.dumps(data, indent=2, ensure_ascii=False) + s[m.end(2):]


def copy_assets():
    ASSETS_OUT.mkdir(parents=True, exist_ok=True)
    for f in (KB / "assets").glob("*"):
        dst = ASSETS_OUT / f.name
        if not dst.exists() or f.stat().st_mtime > dst.stat().st_mtime:
            shutil.copy2(f, dst)
    make_thumbs()


def make_thumbs():
    thumbs = ASSETS_OUT / "thumbs"
    thumbs.mkdir(exist_ok=True)
    for cover in ASSETS_OUT.glob("*-cover.png"):
        dst = thumbs / cover.name
        if dst.exists() and dst.stat().st_mtime >= cover.stat().st_mtime:
            continue
        subprocess.run(["convert", str(cover), "-resize", "720x", "-strip", "-quality", "82", str(dst)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def build_sitemap(articles):
    urls = [f"{SITE}/", f"{SITE}/articles/", f"{SITE}/about/", f"{SITE}/work/", f"{SITE}/resume/", f"{SITE}/contact/", f"{SITE}/privacy.html"]
    urls += [f"{SITE}/articles/{a['slug']}/" for a in articles if a.get("published", True)]
    today = datetime.date.today().isoformat()
    items = "\n".join(
        f'  <url><loc>{u}</loc><lastmod>{today}</lastmod><changefreq>weekly</changefreq></url>' for u in urls
    )
    (ROOT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{items}\n</urlset>\n',
        encoding="utf-8")


def main():
    articles = json.loads(read(ROOT / "content" / "meta.json"))
    articles.sort(key=lambda a: a["date"], reverse=True)
    copy_assets()
    for i, a in enumerate(articles):
        build_article(a, prev=articles[i + 1] if i + 1 < len(articles) else None,
                      nxt=articles[i - 1] if i > 0 else None)
    build_articles_index(articles)
    build_resume()
    build_about()
    build_work()
    build_contact()
    update_home(articles)
    build_sitemap(articles)
    print(f"built {len(articles)} articles, index, resume, sitemap ({BUILD})")


if __name__ == "__main__":
    main()
