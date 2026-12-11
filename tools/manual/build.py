#!/usr/bin/env python3
"""Builds the HTML manual from the LaTeX source into static/manual/.

Usage: build.py <manual-source-dir> [output-dir]

Needs pandoc, and PyMuPDF (pip install pymupdf) for PDF figures. EPS figures need
Ghostscript (`gs`); without it they are left out and listed at the end.
"""
import html, os, re, shutil, subprocess, sys

CHAPTERS = [  # (file, slug, title shown in the menu)
    ("introduction_users.tex", "introduction", "Introduction"),
    ("jmva_users.tex", "jmva", "JMVA"),
    ("jsimgraph_users.tex", "jsimgraph", "JSIMgraph"),
    ("jsimwiz_users.tex", "jsimwiz", "JSIMwiz"),
    ("jmch_users.tex", "jmch", "JMCH"),
    ("jaba_users.tex", "jaba", "JABA"),
    ("jwat_users.tex", "jwat", "JWAT"),
]
BACK_MATTER = [("glossary.tex", "glossary", "Glossary")]


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def pandoc(src, files):
    out = subprocess.run(
        ["pandoc", "-f", "latex", "-t", "html5", "--mathjax", "--number-sections", "--citeproc",
         "--bibliography", os.path.join(src, "manual.bib"), "--section-divs", "--wrap=none"] + [os.path.join(src, f) for f, _, _ in CHAPTERS + BACK_MATTER],
        check=True, capture_output=True, text=True, cwd=src)
    for line in out.stderr.splitlines():
        print("pandoc:", line)
    return out.stdout


def top_level_sections(doc):
    """Splits pandoc's output into its top-level <section> blocks."""
    parts, depth, start = [], 0, None
    for m in re.finditer(r"<section\b|</section>", doc):
        if m.group().startswith("</"):
            depth -= 1
            if depth == 0:
                parts.append(doc[start:m.end()])
        else:
            if depth == 0:
                start = m.start()
            depth += 1
    return parts


def native_dpi(pdf_bytes):
    """Resolution of the finest bitmap inside a figure, so that rendering does not resample it; 200 for pure vector art."""
    import fitz  # PyMuPDF
    found = [72 * i["width"] / (i["bbox"][2] - i["bbox"][0])
             for i in fitz.open("pdf", pdf_bytes)[0].get_image_info() if i["bbox"][2] - i["bbox"][0] > 1]
    return min(600, max(72, round(max(found)))) if found else 200


def latex_scales(src):
    """Maps each figure to the options of its first \\includegraphics (pandoc drops `scale`)."""
    found = {}
    for f, _, _ in CHAPTERS + BACK_MATTER:
        tex = re.sub(r"(?<!\\)%.*", "", open(os.path.join(src, f), encoding="utf-8", errors="replace").read())
        for opts, ref in re.findall(r"\\includegraphics\s*(?:\[([^\]]*)\])?\s*\{([^}]*)\}", tex):
            found.setdefault(ref, opts)
    return found


def display_width(natural, opts):
    """CSS width of a figure. LaTeX's usual scale=.5 becomes 1:1 (sharpest); smaller scales shrink in proportion."""
    m = re.search(r"scale\s*=\s*([\d.]+)", opts)
    return max(1, round(natural * min(1, 2 * float(m[1])))) if m else round(natural)


assert [display_width(400, o) for o in ("scale=.5", "scale=0.1", "")] == [400, 80, 400]


def convert_image(src, ref, out_images, missing):
    """Returns (web path, natural width) of a figure, or None if it cannot be converted here."""
    import fitz  # PyMuPDF
    base = os.path.join(src, ref)
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", ref.replace("img/", "", 1)) + ".png"
    dest = os.path.join(out_images, name)
    # LaTeX finds files without regard to case on some systems; so do we
    folder, stem = os.path.split(base)
    try:
        listing = os.listdir(folder)
    except OSError:
        listing = []
    candidates = {}
    for f in listing:
        s, e = os.path.splitext(f)
        if s.lower() == stem.lower() or f.lower() == stem.lower():
            candidates[e.lower()] = os.path.join(folder, f)
    for ext in (".png", ".jpg", ".jpeg", ".pdf", ".eps", ""):
        path = candidates.get(ext)
        if not path:
            continue
        if ext in (".png", ".jpg", ".jpeg", ""):
            if ext == "":
                continue
            target = dest if ext == ".png" else dest[:-4] + ext
            shutil.copyfile(path, target)
            return "images/" + os.path.basename(target), fitz.Pixmap(path).width
        if ext == ".pdf":
            doc = fitz.open(path)
            doc[0].get_pixmap(dpi=native_dpi(doc.tobytes()), alpha=False).save(dest)
            return "images/" + name, doc[0].rect.width
        if ext == ".eps":
            if shutil.which("gs"):
                gs = ["gs", "-q", "-dBATCH", "-dNOPAUSE", "-dEPSCrop"]
                pdf = run(gs + ["-sDEVICE=pdfwrite", "-sOutputFile=-", path], capture_output=True).stdout
                run(gs + ["-sDEVICE=png16m", f"-r{native_dpi(pdf)}",
                          "-dTextAlphaBits=4", "-dGraphicsAlphaBits=4", "-sOutputFile=" + dest, path])
                return "images/" + name, fitz.open("pdf", pdf)[0].rect.width
            missing.append(ref + " (EPS, needs Ghostscript)")
            return None
    missing.append(ref + " (file not found)")
    return None


CSS = """
:root{--teal-900:#123c3a;--teal-700:#1f5f5b;--teal-600:#26706b;--teal-100:#dcefed;--teal-50:#f0f7f6;--warm:#fdfaf3;--ink:#26312f;--soft:#5b6b68;--line:#d9e2e0}
*{box-sizing:border-box}body{margin:0;font:16px/1.65 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:var(--ink);background:var(--warm)}
a{color:var(--teal-600)}a:hover{color:var(--teal-900)}
.layout{display:flex;align-items:flex-start;max-width:1280px;margin:0 auto}
nav.side{flex:0 0 270px;position:sticky;top:2.9rem;max-height:calc(100vh - 2.9rem);overflow:auto;padding:1.2rem 1rem;border-right:1px solid var(--line);background:#fff;font-size:.93rem}
nav.side h2{font-size:.8rem;letter-spacing:.06em;text-transform:uppercase;color:var(--soft);margin:1rem 0 .3rem}
nav.side ul{list-style:none;margin:0;padding:0}nav.side li a{display:block;padding:.18rem .5rem;border-radius:6px;text-decoration:none}
nav.side li a:hover{background:var(--teal-50)}nav.side li.cur>a{background:var(--teal-100);font-weight:600;color:var(--teal-900)}
nav.side ul ul{margin:.15rem 0 .3rem .7rem;font-size:.88rem}
main{flex:1;min-width:0;padding:1.5rem 2.2rem 4rem;background:#fff}
h1,h2,h3,h4{color:var(--teal-900);line-height:1.25}h1{border-bottom:3px solid var(--teal-100);padding-bottom:.3rem}
main img{display:inline;vertical-align:middle;max-width:100%;height:auto}figure{margin:1.2rem 0;text-align:center}main figure img{display:block;margin:0 auto;max-width:min(100%,700px)}figcaption{color:var(--soft);font-size:.92rem}
table{border-collapse:collapse;margin:1rem 0;display:block;overflow-x:auto}th,td{border:1px solid var(--line);padding:.35rem .6rem}th{background:var(--teal-50)}
pre,code{background:var(--teal-50);border-radius:4px}pre{padding:.7rem;overflow:auto}code{padding:.05rem .25rem}
.pager{display:flex;justify-content:space-between;margin-top:3rem;padding-top:1rem;border-top:1px solid var(--line)}
.notice{background:#fff7e6;border:1px solid #f0d9a8;padding:.6rem .9rem;border-radius:8px}
@media(max-width:820px){.layout{display:block}nav.side{position:static;max-height:none;border-right:0;border-bottom:1px solid var(--line)}main{padding:1rem}}
"""


SITE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def site_header():
    """The site's own header and nav (layouts/partials), so manual pages look like the other pages."""
    import tomllib
    cfg = tomllib.load(open(os.path.join(SITE, "hugo.toml"), "rb"))
    gh = cfg["params"]["githubRepo"]
    items = "".join(f'<li><a href="{m["pageRef"].rstrip("/") + "/"}"{" class=active" if m["pageRef"] == "/documentation" else ""}>{m["name"]}</a></li>'
                    for m in sorted(cfg["menu"]["main"], key=lambda m: m["weight"]))
    return ('<header class="site-header"><a class="brand" href="/"><img src="/img/logo.png" alt="JMT logo" width="48" height="48">'
            '<span class="brand-text"><strong>Java Modelling Tools</strong><small>Performance evaluation &amp; capacity planning suite</small></span></a>'
            f'<div class="header-links"><a class="gh-link" href="{gh}" title="Source code on GitHub"><span>GitHub</span></a></div></header>'
            '<nav class="site-nav" aria-label="Main navigation"><input type="checkbox" id="nav-toggle" class="nav-toggle" aria-hidden="true">'
            '<label for="nav-toggle" class="nav-toggle-label" aria-hidden="true"><span></span><span></span><span></span><span class="visually-hidden">Menu</span></label>'
            f'<ul class="nav-menu">{items}</ul></nav>')


def page(title, body, slug, chapters, toc_html, prev_next):
    menu = []
    for s, t in chapters:
        cls = ' class="cur"' if s == slug else ""
        sub = toc_html if s == slug else ""
        menu.append(f'<li{cls}><a href="{s}.html">{html.escape(t)}</a>{sub}</li>')
    pager = '<div class="pager">' + "".join(prev_next) + "</div>" if prev_next else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} - JMT manual</title><link rel="stylesheet" href="site.css"><link rel="stylesheet" href="manual.css">
<script>window.MathJax={{tex:{{tags:'ams'}}}}</script><script async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script></head><body>
{site_header()}
<div class="layout"><nav class="side"><h2>Contents</h2><ul><li><a href="index.html">Overview</a></li>{''.join(menu)}</ul></nav><main>{body}{pager}</main></div></body></html>"""


def main():
    src = os.path.abspath(sys.argv[1])
    out = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "..", "static", "manual"))
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(os.path.join(out, "images"))
    doc = pandoc(src, CHAPTERS)
    body = doc[doc.index("<body>") + 6:] if "<body>" in doc else doc
    blocks = top_level_sections(doc)
    allc = CHAPTERS + BACK_MATTER
    if len(blocks) < len(allc):
        print(f"warning: {len(blocks)} top-level sections for {len(allc)} chapters", file=sys.stderr)
    # which page holds which anchor, to rewrite links between chapters
    anchors, pages = {}, []
    for (f, slug, title), block in zip(allc, blocks):
        pages.append((slug, title, block))
        for a in re.findall(r'\bid="([^"]+)"', block):
            anchors[a] = slug
    missing, nimg = [], 0
    scales = latex_scales(src)
    chapters = [(s, t) for s, t, _ in pages]
    for i, (slug, title, block) in enumerate(pages):
        def fix_link(m):
            a = m.group(1)
            return f'href="{anchors[a]}.html#{a}"' if a in anchors and anchors[a] != slug else m.group(0)
        block = re.sub(r'href="#([^"]+)"', fix_link, block)
        def fix_img(m):
            global_ref = m.group(1)
            found = convert_image(src, global_ref, os.path.join(out, "images"), missing)
            if found:
                path, natural = found
                opts = scales.get(global_ref, "")
                if "linewidth" in opts or "textwidth" in opts:  # pandoc already writes a percentage width
                    return f'src="{path}"'
                return f'src="{path}" width="{display_width(natural, opts)}"'
            return 'src="" alt="figure not available" hidden'
        block, n = re.subn(r'src="(img/[^"]+)"', fix_img, block)
        nimg += n
        heads = re.findall(r'<section id="([^"]+)"[^>]*class="level2"[^>]*>\s*<h2[^>]*>(.*?)</h2>', block, flags=re.S)
        toc = "<ul>" + "".join(f'<li><a href="#{a}">{re.sub("<[^>]+>", "", t)}</a></li>' for a, t in heads) + "</ul>"
        pn = []
        if i > 0: pn.append(f'<a href="{pages[i-1][0]}.html">&larr; {html.escape(pages[i-1][1])}</a>')
        else: pn.append("<span></span>")
        if i < len(pages) - 1: pn.append(f'<a href="{pages[i+1][0]}.html">{html.escape(pages[i+1][1])} &rarr;</a>')
        open(os.path.join(out, slug + ".html"), "w", encoding="utf-8").write(page(title, block, slug, chapters, toc, pn))
    index = ('<h1>JMT user manual</h1><p>The manual of Java Modelling Tools, one page per tool. '
             'The same text is available as a <a href="/papers/JMT_users_Manual.pdf">PDF</a>.</p><ul>' +
             "".join(f'<li><a href="{s}.html">{html.escape(t)}</a></li>' for s, t in chapters) + "</ul>")
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(page("Overview", index, "index", chapters, "", []))
    open(os.path.join(out, "manual.css"), "w").write(CSS)
    shutil.copy(os.path.join(SITE, "assets", "css", "main.css"), os.path.join(out, "site.css"))
    done = nimg - len(missing)
    print(f"{len(pages)} pages, {nimg} figures referenced, {done} converted, {len(missing)} not")
    for m in sorted(set(missing)): print("  missing:", m)
    return 2 if missing else 0  # 2: the site is built, but some figures are not in it


if __name__ == "__main__":
    sys.exit(main())
