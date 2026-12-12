#!/usr/bin/env python3
"""Regenerate the search-engine and AI-crawler content of the site.

The projects and technologies sections are rendered by JavaScript, which most AI
crawlers do not run. This script writes, from assets/json/projects.json and
assets/json/technologies.json:

  - a plain-HTML copy of both lists inside <noscript> in index.html,
  - the schema.org structured data (JSON-LD) in index.html,
  - llms.txt, a plain-text summary of the site for AI tools,
  - sitemap.xml, listing every public page of the site,
  - the Certifications section of index.html, from assets/json/certifications.json,
  - the Education & Awards section of index.html, from assets/json/education.json,
  - about.html, a "Who is Chaker Khachlek?" page of short factual answers (FAQPage) for
    search and AI answer engines.

Run it after any change to the site:  python3 scripts/build_seo.py
Check that the generated files are up to date (used in CI):  python3 scripts/build_seo.py --check
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://chakerkhachlek.github.io/"
INDEX = ROOT / "index.html"
MONTHS = "janfebmaraprmayjunjulaugsepoctnovdec"

PERSON = {
    "@type": "Person",
    "@id": SITE + "#person",
    "name": "Chaker Khachlek",
    "alternateName": ["Chaker KHACHLEK", "Solari"],
    "givenName": "Chaker",
    "familyName": "Khachlek",
    "jobTitle": "Backend Software Engineer",
    "description": "Backend software engineer, web developer and independent game developer based in Paris, "
                   "specialised in PHP, Symfony and real-time web applications. Creator of Guardians of "
                   "Solaria, Loasis, the Symfony 8 Certification Lab and Open Prompt Registry.",
    "knowsLanguage": ["French", "English", "Arabic"],
    "mainEntityOfPage": SITE + "about.html",
    "url": SITE,
    "image": SITE + "assets/img/photo_portfolio.jpg",
    "email": "mailto:chaker.khachlek@gmail.com",
    "address": {"@type": "PostalAddress", "addressLocality": "Paris", "addressCountry": "FR"},
    "sameAs": ["https://www.linkedin.com/in/chaker-khachlek/",
               "https://www.linkedin.com/in/chaker-khachlek-4894821a3/",
               "https://github.com/ChakerKhachlek",
               "https://twitter.com/KhachlekChaker"],
}


def date_key(project):
    """Same order as the page: by the end of the date, year then month when given."""
    date = project.get("date", "")
    years = re.findall(r"\d{4}", date) or ["0"]
    month = re.search(r"([A-Za-z]{3})[a-z]*\.?\s+\d{4}\s*$", date)
    index = MONTHS.find(month.group(1).lower()) // 3 + 1 if month else 0
    return int(years[-1]) * 13 + index


def ordered_projects():
    projects = json.loads((ROOT / "assets/json/projects.json").read_text(encoding="utf-8"))
    by_date = sorted(projects, key=date_key, reverse=True)
    return [p for p in by_date if p.get("featured")] + [p for p in by_date if not p.get("featured")]


def technologies():
    return json.loads((ROOT / "assets/json/technologies.json").read_text(encoding="utf-8"))


def certifications():
    return json.loads((ROOT / "assets/json/certifications.json").read_text(encoding="utf-8"))


def education():
    return json.loads((ROOT / "assets/json/education.json").read_text(encoding="utf-8"))


def tech_list(project):
    return [t.strip() for t in project.get("technologies", "").split(",") if t.strip()]


def absolute(url):
    """Site-relative image paths (assets/...) become full URLs for the JSON-LD."""
    return url if not url or url.startswith("http") else SITE + url


def ai_note(project):
    """' AI-assisted (Claude).' for a project built with AI help, else ''."""
    tools = project.get("ai_assisted") or []
    return f" AI-assisted ({', '.join(tools)})." if tools else ""


def end_year(project):
    years = re.findall(r"\d{4}", project.get("date", ""))
    return years[-1] if years else None


def json_ld(projects, techs, certs, edu):
    items = []
    for i, p in enumerate(projects, 1):
        work = {
            "@type": "CreativeWork",
            "name": p["title"],
            "description": p.get("tagline") or p["description"],
            "creator": {"@id": PERSON["@id"]},
            "keywords": ", ".join(tech_list(p)),
            "image": absolute(p.get("img_link")),
        }
        if end_year(p):
            work["dateCreated"] = end_year(p)
        if p.get("links"):
            work["url"] = p["links"][0]["url"]
            # Further links (press coverage, directories) are pages about the project.
            if p["links"][1:]:
                work["subjectOf"] = [{"@type": "WebPage", "name": l["label"], "url": l["url"]}
                                     for l in p["links"][1:]]
        items.append({"@type": "ListItem", "position": i, "item": work})
    credentials = [{"@type": "EducationalOccupationalCredential", "name": c["title"],
                    "credentialCategory": "certification",
                    "recognizedBy": {"@type": "Organization", "name": c["issuer"]},
                    "dateCreated": end_year(c), "url": c["url"]} for c in certs]
    credentials += [{"@type": "EducationalOccupationalCredential", "name": d["title"],
                     "credentialCategory": d["credential"],
                     "recognizedBy": {"@type": "CollegeOrUniversity", "name": d["school_full"]},
                     "dateCreated": end_year(d)} for d in edu["diplomas"] if d.get("credential")]
    person = dict(PERSON, knowsAbout=[t["title"] for t in techs], hasCredential=credentials,
                  alumniOf=[{"@type": "CollegeOrUniversity", "name": d["school_full"]} for d in edu["diplomas"]],
                  award=[f'{a["title"]}, {a["issuer"]} ({a["date"]})' for a in edu["awards"]])
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": "Chaker Khachlek",
             "publisher": {"@id": PERSON["@id"]}},
            {"@type": "ProfilePage", "@id": SITE + "#profile", "url": SITE,
             "name": "Chaker Khachlek — Backend Software Engineer & Web Developer",
             "isPartOf": {"@id": SITE + "#website"}, "mainEntity": {"@id": PERSON["@id"]}},
            person,
            {"@type": "ItemList", "@id": SITE + "#projects", "name": "Projects by Chaker Khachlek",
             "itemListElement": items},
        ],
    }
    body = json.dumps(graph, indent=2, ensure_ascii=False).replace("</", "<\\/")
    return f'    <script type="application/ld+json">\n{body}\n    </script>\n'


def e(text):
    return html.escape(text, quote=True)


def projects_noscript(projects):
    rows = []
    for p in projects:
        links = "".join(f' <a href="{e(l["url"])}">{e(l["label"])}</a>' for l in p.get("links", []))
        rows.append(
            f'                        <li><strong>{e(p["title"])}</strong> ({e(p.get("date", ""))}): '
            f'{e(p["description"])} <em>Technologies: {e(", ".join(tech_list(p)))}.</em>{e(ai_note(p))}{links}</li>'
        )
    return ("                <noscript>\n                    <ul class=\"seo-static\">\n"
            + "\n".join(rows) + "\n                    </ul>\n                </noscript>\n")


def technologies_noscript(techs):
    groups = {}
    for t in techs:
        groups.setdefault(t.get("category", "Other"), []).append(t["title"])
    rows = [f"                        <li><strong>{e(c)}:</strong> {e(', '.join(names))}</li>"
            for c, names in groups.items()]
    return ("                <noscript>\n                    <ul class=\"seo-static\">\n"
            + "\n".join(rows) + "\n                    </ul>\n                </noscript>\n")


MEDAL = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="9" r="6"/>'
         '<path d="M8.5 13.9 7 22l5-3 5 3-1.5-8.1"/><path d="m12 6 1 2 2.2.3-1.6 1.5.4 2.2-2-1-2 1 .4-2.2'
         '-1.6-1.5L11 8z" class="star"/></svg>')


def certifications_html(certs):
    """The Certifications section: plain HTML, so every visitor and crawler sees it."""
    cards = []
    for c in certs:
        cards.append(
            f'                <a class="cert-card" href="{e(c["url"])}" target="_blank" rel="noopener">\n'
            f'                    <span class="cert-medal">{MEDAL}</span>\n'
            f'                    <span class="cert-issuer">{e(c["issuer"])}</span>\n'
            f'                    <h3 class="cert-title">{e(c["title"])}</h3>\n'
            f'                    <span class="cert-meta">{e(c["date"])} · {e(c["skills"])}</span>\n'
            f'                    <span class="cert-link">View credential ↗</span>\n'
            f'                </a>'
        )
    return '            <div class="cert-grid">\n' + "\n".join(cards) + "\n            </div>\n"


TROPHY = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4h10v5a5 5 0 0 1-10 0z"/>'
          '<path d="M7 6H4v1a3 3 0 0 0 3 3M17 6h3v1a3 3 0 0 1-3 3M12 14v4M8 21h8M9 18h6"/></svg>')
CAP = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m2 9 10-5 10 5-10 5z"/>'
       '<path d="M6 11v5c0 1.5 2.7 3 6 3s6-1.5 6-3v-5M22 9v6"/></svg>')


def education_html(edu):
    """The Education & Awards section: plain HTML, so every visitor and crawler sees it."""
    rows = []
    for a in edu["awards"]:
        rows.append(
            '                <div class="award-card">\n'
            f'                    <span class="award-icon">{TROPHY}</span>\n'
            '                    <div>\n'
            f'                        <span class="award-label">Award · {e(a["issuer"])} · {e(a["date"])}</span>\n'
            f'                        <h3 class="award-title">{e(a["title"])}</h3>\n'
            f'                        <p class="award-detail">{e(a["detail"])}</p>\n'
            '                    </div>\n'
            '                </div>'
        )
    cards = []
    for d in edu["diplomas"]:
        cards.append(
            '                    <div class="edu-card">\n'
            f'                        <span class="edu-icon">{CAP}</span>\n'
            f'                        <span class="edu-school">{e(d["school"])} · {e(d["date"])}</span>\n'
            f'                        <h3 class="edu-title">{e(d["title"])}</h3>\n'
            f'                        <span class="edu-place">{e(d["school_full"])}, {e(d["place"])}</span>\n'
            '                    </div>'
        )
    return ("\n".join(rows) + '\n                <div class="edu-grid">\n' + "\n".join(cards)
            + "\n                </div>\n")


def about_qa(projects, techs, certs, edu):
    """Short factual questions and answers about Chaker Khachlek, from the site's data."""
    featured = [p for p in projects if p.get("featured")]
    def proj(p):
        link = p["links"][0]["url"] if p.get("links") else SITE + "#projects"
        return f'{p["title"]} ({p.get("date", "")}): {p.get("tagline") or p["description"]}', link
    groups = {}
    for t in techs:
        groups.setdefault(t.get("category", "Other"), []).append(t["title"])
    award = edu["awards"][0] if edu["awards"] else None
    return [
        ("Who is Chaker Khachlek?",
         "Chaker Khachlek (also written Chaker KHACHLEK, known online as Solari) is a backend software "
         "engineer, web developer and independent game developer based in Paris, France. Chaker works as a "
         "web developer at SQLI on PHP, Symfony, Ibexa and Shopware projects, and builds and ships personal "
         "products: Guardians of Solaria, a co-op action RPG on Google Play; Loasis, a real-time multiplayer "
         "browser game; the Symfony 8 Certification Lab; and Open Prompt Registry.", []),
        ("What has Chaker Khachlek built?",
         "Featured projects by Chaker Khachlek:", [proj(p) for p in featured]),
        ("What technologies does Chaker Khachlek work with?",
         "; ".join(f"{c}: {', '.join(n)}" for c, n in groups.items()) + ". Also Unity and C# for games, "
         "Next.js and TypeScript for web apps, and AI-assisted development with Claude Code.", []),
        ("Where did Chaker Khachlek study?",
         "; ".join(f'{d["title"]} at {d["school_full"]} ({d["school"]}), {d["place"]}, {d["date"]}'
                   for d in edu["diplomas"]) + ".", []),
        ("What awards and certifications does Chaker Khachlek hold?",
         (f'Award: {award["title"]}, {award["issuer"]}, {award["date"]}. {award["detail"]} ' if award else "")
         + "Certifications: " + "; ".join(f'{c["title"]} ({c["issuer"]}, {c["date"]})' for c in certs) + ".",
         []),
        ("How can I contact Chaker Khachlek?",
         "By email at chaker.khachlek@gmail.com, on LinkedIn (linkedin.com/in/chaker-khachlek) or on "
         "GitHub (github.com/ChakerKhachlek). The portfolio is at chakerkhachlek.github.io.", []),
    ]


def about_page(projects, techs, certs, edu):
    qa = about_qa(projects, techs, certs, edu)
    def plain(answer, items):
        return answer + ("" if not items else " " + " ".join(f"{t} {u}" for t, u in items))
    faq = {"@context": "https://schema.org", "@graph": [
        {"@type": "ProfilePage", "@id": SITE + "about.html#page", "url": SITE + "about.html",
         "name": "About Chaker Khachlek", "isPartOf": {"@id": SITE + "#website"},
         "mainEntity": {"@id": PERSON["@id"]}},
        {"@type": "FAQPage", "@id": SITE + "about.html#faq", "url": SITE + "about.html",
         "mainEntity": [{"@type": "Question", "name": q,
                         "acceptedAnswer": {"@type": "Answer", "text": plain(a, items)}} for q, a, items in qa]},
        dict(PERSON, url=SITE),
    ]}
    body = []
    for q, a, items in qa:
        lis = "".join(f'\n                <li><a href="{e(u)}">{e(t.split(" (")[0])}</a>{e(t[len(t.split(" (")[0]):])}</li>'
                      for t, u in items)
        body.append(f'        <section>\n            <h2>{e(q)}</h2>\n            <p>{e(a)}</p>'
                    + (f"\n            <ul>{lis}\n            </ul>" if items else "") + "\n        </section>")
    ld = json.dumps(faq, indent=2, ensure_ascii=False).replace("</", "<\\/")
    desc = ("Who is Chaker Khachlek? Backend software engineer, web developer and independent game developer "
            "in Paris: projects, skills, education, awards, certifications and contact.")
    return f"""<!DOCTYPE html>
<html lang="en">

<head>
    <!-- Generated by scripts/build_seo.py from assets/json; do not edit by hand. -->
    <!-- Google tag (gtag.js) -->
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-8K4Z6ZJ7WC"></script>
    <script>
        window.dataLayer = window.dataLayer || [];
        function gtag() {{ dataLayer.push(arguments); }}
        gtag('js', new Date());

        gtag('config', 'G-8K4Z6ZJ7WC');
    </script>
    <meta charset="utf-8">
    <title>Who is Chaker Khachlek? Backend engineer, web and game developer</title>
    <meta name="description" content="{e(desc)}">
    <meta name="author" content="Chaker Khachlek">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="canonical" href="{SITE}about.html">
    <link rel="me" href="https://github.com/ChakerKhachlek">
    <link rel="me" href="https://www.linkedin.com/in/chaker-khachlek/">
    <meta property="og:type" content="profile">
    <meta property="og:url" content="{SITE}about.html">
    <meta property="og:title" content="Who is Chaker Khachlek?">
    <meta property="og:description" content="{e(desc)}">
    <meta property="og:image" content="{SITE}assets/img/photo_portfolio.jpg">
    <meta property="profile:first_name" content="Chaker">
    <meta property="profile:last_name" content="Khachlek">
    <link rel="icon" href="assets/img/icons/favicon.ico" sizes="any">
    <link rel="icon" href="assets/img/icons/favicon-48.png" type="image/png" sizes="48x48">
    <link rel="apple-touch-icon" href="assets/img/icons/apple-touch-icon.png">
    <script type="application/ld+json">
{ld}
    </script>
    <style>
        body {{ margin: 0; background: #121212; color: #e5e7eb; font: 16px/1.7 "Fira Code", ui-monospace, monospace; }}
        main {{ max-width: 820px; margin: 0 auto; padding: 48px 20px 64px; }}
        a {{ color: #4ade80; }}
        h1 {{ color: #fff; font-size: clamp(1.8rem, 5vw, 2.6rem); line-height: 1.2; margin: 0 0 8px; }}
        h1 span {{ color: #4ade80; }}
        .lead {{ color: #9ca3af; margin: 0 0 32px; }}
        section {{ border-top: 1px solid #2a2a2a; padding: 22px 0; }}
        h2 {{ color: #fff; font-size: 1.15rem; margin: 0 0 8px; }}
        p, li {{ color: #c5c9d0; }}
        ul {{ padding-left: 20px; margin: 10px 0 0; }}
        li {{ margin-bottom: 8px; }}
        nav {{ margin-bottom: 32px; }}
    </style>
</head>

<body>
    <main>
        <nav><a href="./">← chakerkhachlek.github.io</a></nav>
        <h1>Who is Chaker Khachlek<span>?</span></h1>
        <p class="lead">Short, factual answers, kept in sync with the portfolio.</p>
{chr(10).join(body)}
    </main>
</body>

</html>
"""


def llms_txt(projects, techs, certs, edu):
    lines = [
        "# Chaker Khachlek",
        "",
        "> Backend software engineer and web developer based in Paris, France. Works on PHP, Symfony, "
        "Ibexa and Shopware projects with AI-assisted workflows, and builds real-time web products: "
        "Loasis, a multiplayer browser game, and Open Prompt Registry, a platform for managing AI prompts.",
        "",
        "## Links",
        "",
        f"- [Portfolio]({SITE})",
        f"- [Who is Chaker Khachlek? (facts page)]({SITE}about.html)",
        f"- [CV (English and French)]({SITE}cv.html)",
        f"- [Plain-text resume]({SITE}cv-ats.html)",
        "- [LinkedIn](https://www.linkedin.com/in/chaker-khachlek/)",
        "- [GitHub](https://github.com/ChakerKhachlek)",
        "- Email: chaker.khachlek@gmail.com",
        "",
        "## Projects",
        "",
    ]
    for p in projects:
        url = p["links"][0]["url"] if p.get("links") else SITE + "#projects"
        lines.append(f"- [{p['title']}]({url}) ({p.get('date', '')}): {p['description']} "
                     f"Technologies: {', '.join(tech_list(p))}.{ai_note(p)}"
                     + "".join(f" {l['label']}: {l['url']}" for l in p.get("links", [])[1:]))
    groups = {}
    for t in techs:
        groups.setdefault(t.get("category", "Other"), []).append(t["title"])
    lines += ["", "## Skills", ""] + [f"- {c}: {', '.join(n)}" for c, n in groups.items()]
    lines += ["", "## Education and awards", ""]
    lines += [f"- Award: {a['title']}, {a['issuer']} ({a['date']}). {a['detail']}" for a in edu["awards"]]
    lines += [f"- {d['title']}, {d['school_full']} ({d['school']}), {d['place']}, {d['date']}"
              for d in edu["diplomas"]]
    lines += ["", "## Certifications", ""] + [f"- [{c['title']}]({c['url']}), {c['issuer']} ({c['date']})"
                                              for c in certs]
    return "\n".join(lines) + "\n"


def sitemap():
    """Every public HTML page; 404 pages and files under scripts/ are left out."""
    pages = sorted({
        p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html")
        if p.name != "404.html" and not p.relative_to(ROOT).parts[0].startswith((".", "scripts"))
    } | {"about.html"})
    urls = [SITE + ("" if p == "index.html" else p) for p in pages]
    rows = "".join(f"  <url><loc>{html.escape(u)}</loc></url>\n" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</urlset>\n")


def missing_tags():
    """Every public page needs a title, a meta description and a canonical address."""
    problems = []
    for loc in re.findall(r"<loc>(.*?)</loc>", sitemap()):
        rel = loc[len(SITE):] or "index.html"
        text = (ROOT / rel).read_text(encoding="utf-8")
        for label, pattern in [("<title>", r"<title>[^<]+</title>"),
                               ("meta description", r'<meta name="description" content="[^"]+"'),
                               ("canonical link", r'<link rel="canonical" href="[^"]+"')]:
            if not re.search(pattern, text):
                problems.append(f"{rel}: missing {label}")
    return problems


def replace_block(text, name, content):
    """Replace everything between <!-- seo:NAME:start --> and <!-- seo:NAME:end -->."""
    pattern = re.compile(rf"(<!-- seo:{name}:start[^>]*-->\n)(.*?)(\s*<!-- seo:{name}:end -->)", re.S)
    if not pattern.search(text):
        raise SystemExit(f"Marker seo:{name} not found in index.html")
    return pattern.sub(lambda m: m.group(1) + content.rstrip("\n") + m.group(3), text, count=1)


def main():
    check = "--check" in sys.argv[1:]
    projects, techs, certs, edu = ordered_projects(), technologies(), certifications(), education()
    page = INDEX.read_text(encoding="utf-8")
    page = replace_block(page, "jsonld", json_ld(projects, techs, certs, edu))
    page = replace_block(page, "education", education_html(edu))
    page = replace_block(page, "certifications", certifications_html(certs))
    page = replace_block(page, "projects", projects_noscript(projects))
    page = replace_block(page, "technologies", technologies_noscript(techs))
    outputs = {INDEX: page, ROOT / "llms.txt": llms_txt(projects, techs, certs, edu), ROOT / "sitemap.xml": sitemap(),
               ROOT / "about.html": about_page(projects, techs, certs, edu)}

    stale = [p for p, text in outputs.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
    if check:
        problems = missing_tags()
        for problem in problems:
            print(problem)
        if stale:
            names = ", ".join(p.relative_to(ROOT).as_posix() for p in stale)
            print(f"SEO/GEO content is out of date in: {names}\nRun: python3 scripts/build_seo.py")
            sys.exit(1)
        if problems:
            sys.exit(1)
        print("SEO/GEO content is up to date.")
        return
    for p in stale:
        p.write_text(outputs[p], encoding="utf-8")
    print(f"{len(projects)} projects, {len(techs)} technologies, {sitemap().count('<loc>')} pages in the sitemap. "
          f"Updated: {', '.join(p.relative_to(ROOT).as_posix() for p in stale) or 'nothing (already up to date)'}.")


if __name__ == "__main__":
    main()
