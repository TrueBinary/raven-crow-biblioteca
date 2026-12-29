"""Translated editions of news articles: public/<lang>/<news|noticias>/<id>/ from the article's "<lang>" block, plus /<lang>/.

The news agent writes e.g. "en": {title, subtitle, facts, analysis, counterpoint, category, photo_captions} (same for "es").
Articles without a complete block get no page in that language. Photos and sources are shared with the Portuguese page.
"""
import html
import re
import unicodedata
import json
from pathlib import Path
from urllib.parse import urlparse

from news_photos import news_figures
from news_videos import news_videos
from plain_title import plain_title, article_text

REQUIRED = ("title", "facts", "analysis", "counterpoint")
LANGS = {
    "en": {"locale": "en_US", "months": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
           "date": "{m} {d}, {y}", "nav": "News in English", "pill": "Analysis and opinion", "category": "ANALYSIS",
           "h": ("What <em>happened</em>", "The Crow's <em>analysis</em>", "<em>Counterpoint</em>", "<em>Sources</em>"),
           "foot": "The Crow Investigator", "edition": "English edition", "index_title": "Raven Crow — Brazil and world news in English",
           "index_desc": "Independent analysis of Brazilian and world news by Raven Crow, in English.", "index_h1": "Brazil and world <em>news</em>",
           "index_lead": "Facts, analysis and counterpoint from The Crow Investigator, translated from our Portuguese edition.",
           "soon": "English articles are coming soon.", "source": "Source"},
    "es": {"locale": "es_ES", "months": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
           "date": "{d} de {m} de {y}", "nav": "Noticias en español", "pill": "Análisis y opinión", "category": "ANÁLISIS",
           "h": ("Qué <em>pasó</em>", "Análisis del <em>Cuervo</em>", "<em>Contrapunto</em>", "<em>Fuentes</em>"),
           "foot": "El Cuervo Investigador", "edition": "Edición en español", "index_title": "Raven Crow — Noticias de Brasil y del mundo en español",
           "index_desc": "Análisis independiente de noticias de Brasil y del mundo por Raven Crow, en español.", "index_h1": "Noticias de Brasil y del <em>mundo</em>",
           "index_lead": "Hechos, análisis y contrapunto de El Cuervo Investigador, traducidos de nuestra edición en portugués.",
           "soon": "Pronto habrá artículos en español.", "source": "Fuente"},
}


def block(a: dict, lang: str):
    b = a.get(lang)
    if isinstance(b, dict) and all(isinstance(b.get(k), str) and b[k].strip() for k in REQUIRED):
        return b
    return None


def langs_of(a: dict) -> list:
    return [l for l in LANGS if block(a, l)]


def fmt_date(d: str, lang: str) -> str:
    y, m, dd = str(d).split("-")[:3]
    L = LANGS[lang]
    return L["date"].format(m=L["months"][int(m) - 1], d=int(dd), y=y)


def hreflang(pt_url: str, alts: dict) -> str:
    """alts: {lang: url} for the translated versions that exist."""
    out = f'<link rel="alternate" hreflang="pt-BR" href="{pt_url}">'
    out += "".join(f'<link rel="alternate" hreflang="{l}" href="{u}">' for l, u in alts.items())
    return out + f'<link rel="alternate" hreflang="x-default" href="{pt_url}">'


def _esc(v):
    return html.escape(str(v or ""), quote=True)


def _head(lang, title, desc, url, alternates, css, extra=""):
    return ('<!doctype html><html lang="' + lang + '"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="theme-color" content="#0d0e12"><title>' + _esc(title) + '</title><meta name="description" content="' + _esc(desc[:155]) + '">'
            '<link rel="canonical" href="' + url + '">' + alternates + '<meta property="og:title" content="' + _esc(title) + '">'
            '<meta property="og:description" content="' + _esc(desc) + '"><meta property="og:url" content="' + url + '"><meta property="og:locale" content="' + LANGS[lang]["locale"] + '"><meta property="og:site_name" content="Raven Crow">'
            + extra + '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@800;900&family=DM+Sans:wght@400;500;600;700;800&display=swap">'
            '<style>' + css + '</style></head>')


def _top(lang, prefix, pt_href):
    return ('<header class="rc-top"><div class="rc-line"><a class="rc-brand" href="' + prefix + lang + '/"><i aria-hidden="true"></i>RAVEN CROW</a>'
            '</div>'  # idioma: seletor PT·EN·ES do Worker (o link "Português" repetia o PT)
            '<img class="rc-logo" src="' + prefix + 'raven-logo.webp" alt="" width="56" height="56"></header>')


# Seções com nome no idioma da edição, para o Google ler a URL na língua certa (/en/news/, /es/columna/).
SECTIONS = {"en": {"noticias": "news", "coluna": "column"}, "es": {"noticias": "noticias", "coluna": "columna"}}


def section(lang: str, kind: str) -> str:
    return SECTIONS[lang][kind]


# Páginas do site inteiro por idioma: /en/about é a tradução de /sobre (build-i18n-site.py).
PAGE_SLUGS = {"en": {"noticias": "news", "coluna": "column", "livros": "library", "apoie": "support", "sobre": "about", "termos": "terms", "privacidade": "privacy"},
              "es": {"noticias": "noticias", "coluna": "columna", "livros": "libros", "apoie": "apoyo", "sobre": "sobre", "termos": "terminos", "privacidade": "privacidad"}}


SLUGS_FILE = "public/news-slugs.json"  # {pt_id: {en: slug, es: slug}}; commitado pelo Publicar site


def slugify(text: str, limit: int = 80) -> str:
    s = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:limit].rsplit("-", 1)[0] if len(s) > limit else s


def assign_slugs(root: Path, articles: list) -> None:
    """URL no idioma (/en/news/lula-fights-alcolumbre-2026-11-12/) a partir do título traduzido, gravada uma vez e nunca
    mais trocada. Página já publicada fica com o id em português. Põe o slug em a[lang]["slug"] para quem monta links."""
    path = root / SLUGS_FILE
    store = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    before = json.dumps(store, sort_keys=True)
    taken = {l: {v[l] for v in store.values() if l in v} for l in LANGS}
    for a in articles:
        aid = str(a.get("id", ""))
        if not re.fullmatch(r"[a-z0-9-]{3,100}", aid):
            continue
        for lang in langs_of(a):
            s = store.setdefault(aid, {}).get(lang)
            if not s:
                if (root / "public" / lang / section(lang, "noticias") / aid / "index.html").is_file():
                    s = aid
                else:
                    date = re.search(r"\d{4}-\d{2}-\d{2}$", aid)
                    base = "-".join(x for x in (slugify(block(a, lang)["title"]), date.group(0) if date else "") if x) or aid
                    s, n = base[:100], 2
                    while s in taken[lang]:
                        s, n = f"{base[:96]}-{n}", n + 1
                store[aid][lang] = s
                taken[lang].add(s)
            a[lang] = {**a[lang], "slug": s}
    store = {k: v for k, v in store.items() if v}
    if json.dumps(store, sort_keys=True) != before:
        path.write_text(json.dumps(store, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def local_slug(a: dict, lang: str) -> str:
    b = block(a, lang) or {}
    return b["slug"] if re.fullmatch(r"[a-z0-9-]{3,100}", str(b.get("slug", ""))) else a["id"]


def url_of(base: str, lang: str, slug: str) -> str:
    return f"{base}/{lang}/{section(lang, 'noticias')}/{slug}/"


def inflation_exercise_link(article: dict, lang: str) -> str:
    """Recommend the introductory exercise only when inflation is a headline topic."""
    if not re.search(r"\b(?:inflação|ipca|igp-m)\b", str(article.get("title", "")), re.I):
        return ""
    path, label = {
        "pt": ("/livros", "Pratique inflação e poder de compra em 2 minutos"),
        "en": ("/en/library", "Try a two-minute exercise on inflation and purchasing power"),
        "es": ("/es/libros", "Practica la inflación y el poder adquisitivo en 2 minutos"),
    }[lang]
    return (f'<p><a href="{path}#inflation-exercise" data-track="library" '
            f'data-placement="article-inflation-exercise">{label} ↗</a></p>')


def render_article(root: Path, a: dict, lang: str, updated: str, credits: dict, css: str, base: str, title_html, corpus: str = "") -> str:
    """Write public/<lang>/noticias/<id>/index.html and return its URL."""
    b, slug, L = block(a, lang), a["id"], LANGS[lang]
    seo = plain_title(b["title"], article_text(b), corpus)  # <title>/og:title/headline em caixa normal; o h1 segue igual
    url, pt_url = url_of(base, lang, local_slug(a, lang)), f"{base}/noticias/{slug}/"
    caps = b.get("photo_captions") if isinstance(b.get("photo_captions"), dict) else {}
    local = dict(credits)
    for n, key in ((1, slug), (2, f"{slug}--2"), (3, f"{slug}--3")):
        if key in local:
            local[key] = {**local[key], "caption": str(caps.get(str(n)) or "")}
    figs = news_figures(slug, local, root / "public", b["title"], prefix="../../../")
    vids = news_videos(a, prefix="../../../", captions=b.get("video_captions") if isinstance(b.get("video_captions"), dict) else None,
                       play_label={"en": "Watch the video", "es": "Ver el video"}[lang])
    figs = {k: figs[k] + vids[k] for k in figs}
    sources = "".join('<li><a rel="noopener noreferrer" target="_blank" href="' + _esc(s["url"]) + '">' + _esc(s.get("name", L["source"])) + "</a></li>"
                      for s in a.get("sources", []) if urlparse(s.get("url", "")).scheme == "https")
    schema = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": seo, "description": b.get("subtitle", ""),
              "inLanguage": lang, "datePublished": a.get("firstSeen") or a["date"], "dateModified": a.get("firstSeen") or a["date"], "author": {"@type": "Organization", "name": "Raven Crow"},
              "publisher": {"@type": "Organization", "name": "Raven Crow"}, "mainEntityOfPage": {"@type": "WebPage", "@id": url}, "isAccessibleForFree": True}
    photo = root / "public" / "editorial" / "photos" / (slug + ".jpg")
    image = f"{base}/editorial/photos/{slug}.jpg" if photo.is_file() else None
    if image:
        schema["image"] = image
    og = (f'<meta property="og:image" content="{image}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{image}">'
          if image else "")
    ld = og + '<meta property="og:type" content="article"><script type="application/ld+json">' + json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c") + "</script>"
    alts = {l: url_of(base, l, local_slug(a, l)) for l in langs_of(a)}
    h = L["h"]
    reading_title, reading_text, reading_link = {
        "en": ("Beyond the headlines", "Explore our reading selection on philosophy, theology and economics.", "Explore the library"),
        "es": ("Más allá de los titulares", "Explora nuestra selección de lecturas sobre filosofía, teología y economía.", "Explorar la biblioteca"),
    }[lang]
    library_path = f"/{lang}/{PAGE_SLUGS[lang]['livros']}"
    reading = (f'<aside class="cta"><h2>{reading_title}</h2><p>{reading_text}</p>'
               f'<a href="{library_path}" data-track="library" data-placement="article_end">{reading_link} ↗</a>'
               + inflation_exercise_link(a, lang) + "</aside>")
    page = (_head(lang, seo + " | Raven Crow", b.get("subtitle", ""), url, hreflang(pt_url, alts), css, ld)
            + '<body class="rc-news">' + _top(lang, "../../../", "../../../noticias/" + slug + "/")
            + '<main><span class="rc-pill">' + _esc(b.get("category") or L["category"]) + " / " + L["pill"] + "</span><h1>" + title_html(b["title"]) + "</h1>"
            + "<p><strong>" + _esc(b.get("subtitle", "")) + "</strong></p>" + figs["style"] + figs["top"]
            + "<h2>" + h[0] + "</h2><p>" + _esc(b["facts"]) + "</p>" + figs["fatos"]
            + "<h2>" + h[1] + "</h2><p>" + _esc(b["analysis"]) + "</p>" + figs["analise"]
            + "<h2>" + h[2] + "</h2><p>" + _esc(b["counterpoint"]) + "</p>" + figs["contraponto"]
            + "<h2>" + h[3] + "</h2><ul>" + sources + "</ul>" + reading
            + '<p><a href="../../../noticias/' + slug + '/" hreflang="pt-BR">Leia em português →</a></p></main>'
            + '<footer class="rc-foot"><span>' + L["foot"] + ' / <time datetime="' + _esc(a["date"]) + '">' + fmt_date(a["date"], lang) + "</time></span><b>Raven Crow</b></footer>"
            + '<script defer src="../../../raven-analytics.js"></script></body></html>')
    dest = root / "public" / lang / section(lang, "noticias") / local_slug(a, lang)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "index.html").write_text(page, encoding="utf-8")
    return url


def render_index(root: Path, lang: str, items: list, css: str, base: str) -> str:
    """Write public/<lang>/index.html listing the articles in that language (newest first) and return its URL."""
    L, url = LANGS[lang], f"{base}/{lang}/"
    rows = "".join('<li><a href="' + section(lang, "noticias") + '/' + _esc(local_slug(a, lang)) + '/"><strong>' + _esc(block(a, lang)["title"]) + "</strong></a><br><small>"
                   + fmt_date(a["date"], lang) + " · " + _esc(block(a, lang).get("subtitle", "")) + "</small></li>"
                   for a in sorted(items, key=lambda x: x.get("date", ""), reverse=True))
    alts = {l: f"{base}/{l}/" for l in LANGS}
    page = (_head(lang, L["index_title"], L["index_desc"], url, hreflang(base + "/", alts), css)
            + '<body class="rc-news">' + _top(lang, "../", "/")
            + '<main><span class="rc-pill">Raven Crow / ' + L["edition"] + "</span><h1>" + L["index_h1"] + "</h1>"
            + "<p><strong>" + L["index_lead"] + "</strong></p>"
            + "<ul>" + (rows or "<li>" + L["soon"] + "</li>") + "</ul></main>"
            + '<footer class="rc-foot"><span>Raven Crow / ' + L["edition"] + "</span><b>Raven Crow</b></footer>"
            + '<script defer src="../raven-analytics.js"></script></body></html>')
    (root / "public" / lang).mkdir(parents=True, exist_ok=True)
    (root / "public" / lang / "index.html").write_text(page, encoding="utf-8")
    return url
