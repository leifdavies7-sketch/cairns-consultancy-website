#!/usr/bin/env python3
"""
Builds the Cairns Consultancy website.

  content/*.json   The words on each page. Kate edits these in Pages CMS
                   (app.pagescms.org); the forms are set up in .pages.yml.
  build/build.py   This file: the page layouts. It fills them with the words
                   and writes the finished site to dist/.
  css/ js/ fonts/ images/
                   Copied into dist/ as they are.

Vercel runs this on every deploy (see vercel.json), so a saved edit goes live
about a minute later. To build and look at the site locally:

    python3 build/build.py          # writes dist/
    python3 -m http.server -d dist  # then open http://localhost:8000/index.html

Plain Python 3.8 or newer; no extra packages.
"""
import html
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "dist")
STATIC = ["css", "js", "fonts", "images", "audio"]
MARKER = ".built-by-build-py"
OG_IMAGE = "https://cairns-consultancy-website.vercel.app/images/web/og-image.jpg"


# ── Reading the content ──────────────────────────────────────────────────────

class C(dict):
    """A content object. A missing or blank field reads as empty, so it never breaks the build."""

    def __getitem__(self, key):
        value = self.get(key)
        if isinstance(value, dict):
            return C(value)
        if isinstance(value, list):
            return [C(v) if isinstance(v, dict) else v for v in value if v not in (None, "")]
        return C() if value is None else value


def load(name):
    with open(os.path.join(ROOT, "content", name + ".json"), encoding="utf-8") as f:
        return C(json.load(f))


def plain(value):
    """A field's value as plain text ('' when empty)."""
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()


def t(value):
    """Plain text for the page: escapes & < > and turns line breaks into <br>."""
    return re.sub(r"[ \t]*\r?\n\s*", "<br>", html.escape(plain(value), quote=False))


def attr(value):
    """Plain text for inside an HTML attribute."""
    return html.escape(plain(value), quote=False).replace('"', "&quot;").replace("\n", " ")


def opt(tag, value, attrs=""):
    """<tag>text</tag> for an optional field, or nothing at all when it is left empty."""
    return f"<{tag}{attrs}>{t(value)}</{tag}>" if plain(value) else ""


# Widths of Exo Bold capitals in em, measured in the browser. They size the roles line at the top of
# the homepage so it runs the full width of the line whatever Kate writes there. Measure them again
# if the site's font changes (e.g. to Myriad Pro).
CAPS_EM = {
    "0": 0.647, "1": 0.372, "2": 0.586, "3": 0.579, "4": 0.619, "5": 0.607, "6": 0.607, "7": 0.554,
    "8": 0.628, "9": 0.607, "A": 0.685, "B": 0.627, "C": 0.586, "D": 0.68, "E": 0.597, "F": 0.583,
    "G": 0.666, "H": 0.703, "I": 0.276, "J": 0.404, "K": 0.645, "L": 0.535, "M": 0.883, "N": 0.704,
    "O": 0.699, "P": 0.621, "Q": 0.699, "R": 0.627, "S": 0.589, "T": 0.587, "U": 0.686, "V": 0.685,
    "W": 0.991, "X": 0.663, "Y": 0.628, "Z": 0.574, " ": 0.258, "&": 0.698, ",": 0.234, ".": 0.234,
    "-": 0.35, "'": 0.218, "’": 0.224, "/": 0.462, "(": 0.387, ")": 0.386, "+": 0.609, ":": 0.234,
    "!": 0.272, "?": 0.529, "\"": 0.4, "“": 0.392, "”": 0.392, "–": 0.517, "—": 0.74, "#": 0.723,
    "@": 0.882, "%": 0.964,
}


def roles(value, classes):
    """'Keynote Speaker | Facilitator | Consultant' -> <p> with one <span> per role.
    The | becomes a bar drawn by the CSS, centred in the space between roles, and screen readers hear a
    comma instead of 'vertical bar'. --em is the line's width in em at the letter-spacing (0.08em) and
    smallest gap (0.9em) set for .hero-roles in site.css, which the CSS turns into a font size that
    fills the line. Kerning makes real text slightly narrower than this, so the line never overflows."""
    parts = [part.strip() for part in plain(value).split("|") if part.strip()]
    em = sum(sum(CAPS_EM.get(c, 0.7) + 0.08 for c in part.upper()) - 0.08 for part in parts)
    em += 0.9 * (len(parts) - 1)
    pause = '<span class="visually-hidden">, </span>'
    spans = "".join(f"<span>{t(part)}{pause if i < len(parts) - 1 else ''}</span>" for i, part in enumerate(parts))
    return f'<p class="{classes}" style="--em: {em:.2f}">{spans}</p>'


def web(value):
    """A web address from a form: www.x.com -> https://www.x.com; javascript: and the like -> ''."""
    url = plain(value)
    if re.match(r"(?i)\s*(javascript|data|vbscript):", url):
        return ""
    if url and not re.match(r"(?i)[a-z][a-z0-9+.-]*:|[/#?]", url) and re.match(r"(?i)[a-z0-9-]+(\.[a-z0-9-]+)+(/|$)", url):
        url = "https://" + url
    return url


def video(value):
    """A YouTube or Vimeo link from a form -> ("youtube" | "vimeo", id), or None."""
    url = plain(value)
    m = re.search(r"(?:youtube(?:-nocookie)?\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})", url)
    if m:
        return "youtube", m.group(1)
    m = re.search(r"vimeo\.com/(?:video/)?(\d+)", url)
    if m:
        return "vimeo", m.group(1)
    return None


def num(value):
    """A number field, without a pointless .0 (50.0 -> 50)."""
    try:
        n = float(value)
    except (TypeError, ValueError):
        return plain(value)
    return str(int(n)) if n.is_integer() else str(n)


def slug(value):
    """'Mark Reynolds' -> 'mark-reynolds': the id of a card that another page links to."""
    return re.sub(r"[^a-z0-9]+", "-", plain(value).lower()).strip("-")


def stage_name(step):
    """'01 · Awareness' -> 'Awareness'."""
    return re.sub(r"^\s*\d+\s*[·.:–-]?\s*", "", plain(step))


def _link_tag(match):
    """<a ...> from the editor -> <a href="...">; links to other websites open in a new tab."""
    found = re.search(r"""(?i)\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", match.group(0))
    url = next((g for g in found.groups() if g is not None), "").strip() if found else ""
    if re.match(r"(?i)\s*(javascript|data|vbscript):", url):
        url = "#"
    tag = '<a href="' + url.replace('"', "&quot;") + '"'
    if re.match(r"(?i)https?://", url):
        tag += ' target="_blank" rel="noopener"'
    return tag + ">"


def rich(value):
    """Formatted text from the editor (HTML). Strips anything that could run code."""
    s = plain(value)
    s = re.sub(r"(?is)<(script|style|iframe|object|embed|form)\b.*?</\1\s*>", "", s)
    s = re.sub(r"(?is)</?(script|style|iframe|object|embed|form|input|button|textarea|select)\b[^>]*>", "", s)
    s = re.sub(r"""(?i)\s+on[a-z]+\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""", "", s)
    s = re.sub(r"""(?i)(href|src)\s*=\s*(["'])\s*javascript:[^"']*\2""", r'\1="#"', s)
    s = re.sub(r"(?i)<a\b[^>]*>", _link_tag, s)                     # links: same attributes whatever the editor wrote
    s = re.sub(r"(?i)<p>(\s|&nbsp;|<br\s*/?>)*</p>", "", s)          # empty paragraphs
    if s and not s.startswith("<"):                                  # plain text: make paragraphs
        s = "\n".join("<p>" + t(p) + "</p>" for p in re.split(r"\n\s*\n", s) if p.strip())
    return s.strip()


def indent(block, spaces):
    """Indents every line after the first, so the built HTML stays readable."""
    return block.replace("\n", "\n" + " " * spaces)


def first_paragraph_class(block, cls):
    return re.sub(r"^<p>", '<p class="' + cls + '">', block, count=1)


def keep_hyphenated(text_html):
    """Stops words like thought-provoking from breaking across two lines."""
    return re.sub(r"(\w+(?:-\w+)+)", r'<span class="nowrap">\1</span>', text_html)


def keep_ranges(text_html):
    """Keeps a number range such as 60–75 or 50–100+ on one line."""
    return re.sub(r"(\d+–\d+\+?)", r'<span class="nowrap">\1</span>', text_html)


SITE = load("site")
EMAIL = plain(SITE["email"])
LINKEDIN = web(SITE["linkedin"])
QUALS = plain(SITE["qualifications"])
SERVICES = load("services")["services"]


def service_label(s, sep):
    """'Inspire · Keynote Speaking' style label for a service."""
    return plain(s["title"]) + sep + plain(s["service"])


def service_cta(s):
    """The words on the enquiry link under a service (Services and Home): set per service in Pages CMS, with a plain fallback."""
    return plain(s["cta"]) or "Enquire about " + plain(s["title"])


# ── Icons ────────────────────────────────────────────────────────────────────

def svg(body, cls=""):
    c = f' class="{cls}"' if cls else ""
    return f'<svg{c} viewBox="0 0 24 24" aria-hidden="true">{body}</svg>'


ARROW = svg('<path d="M5 12h14M13 6l6 6-6 6"/>')
ARROW_LEFT = svg('<path d="M19 12H5M11 18l-6-6 6-6"/>')
ARROW_UR = svg('<path d="M7 17 17 7M8 7h9v9"/>')
ARROW_DOWN = svg('<path d="M12 5v14M6 13l6 6 6-6"/>')
CHEV = svg('<path d="m9 6 6 6-6 6"/>')
CHECK = svg('<path d="M20 6 9 17l-5-5"/>')
PAUSE = svg('<path d="M9 5v14M15 5v14"/>', "icon-pause")
PLAY = svg('<path d="M7 4.5v15l12-7.5z"/>', "icon-play")
LINKEDIN_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/></svg>')
MIC = svg('<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/>')
COMPASS = svg('<circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>')
TARGET = svg('<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>')
LEAF = svg('<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/>')
HARDHAT = svg('<path d="M2 18a1 1 0 0 0 1 1h18a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1H3a1 1 0 0 0-1 1v2z"/><path d="M10 10V5a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v5"/><path d="M4 15v-3a6 6 0 0 1 6-6"/><path d="M14 6a6 6 0 0 1 6 6v3"/>')
HANDSHAKE = svg('<path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.25L21 4"/><path d="m21 3 1 11h-2"/><path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3"/><path d="M3 4h8"/>')
STAR = svg('<path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>')
BADGE = svg('<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.75Z"/><path d="m9 12 2 2 4-4"/>')
USERS = svg('<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>')
CAP = svg('<path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/>')
BUILDING = svg('<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M9 22v-4h6v4M8 6h.01M16 6h.01M12 6h.01M12 10h.01M12 14h.01M16 10h.01M16 14h.01M8 10h.01M8 14h.01"/>')
LAYERS = svg('<path d="m12 2 10 5-10 5L2 7l10-5Z"/><path d="m2 17 10 5 10-5"/><path d="m2 12 10 5 10-5"/>')
TRUCK = svg('<path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/>')
AWARD = svg('<circle cx="12" cy="8" r="6"/><path d="M15.477 12.89 17 22l-5-3-5 3 1.523-9.11"/>')
MAIL = svg('<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>')
GLOBE = svg('<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>')

SERVICE_ICONS = {"inspire": MIC, "align": COMPASS, "embed": TARGET}
CREDENTIAL_ICONS = {"star": STAR, "badge": BADGE, "leaf": LEAF, "people": USERS, "graduation": CAP,
                    "building": BUILDING, "layers": LAYERS, "truck": TRUCK, "award": AWARD}
TESTIMONIAL_TYPES = {"workshops": "Workshops", "advisory": "Advisory", "speaking": "Speaking", "campaigning": "Campaigning"}
# Photos a Media group can show beside its heading (the "photo" choice in Pages CMS): file, alt text, width, height
MEDIA_PHOTOS = {"lbc-radio": ("kate-lbc-radio.webp", "Kate Cairns being interviewed on LBC radio", 1024, 683)}
# The radio clip on the Media page: the sound file, its length, and the headphones photo that plays it when clicked.
# images/web/headphones-photo.webp is a light copy of images/headphones-photo.jpg.
LISTEN_AUDIO = "audio/radio4.mp3"
LISTEN_SECONDS = 93.4   # the bar shows this until the browser has read the file's own length
LISTEN_PHOTO = ("headphones-photo.webp", "Kate Cairns in the radio studio, wearing headphones at the microphone", 1000, 1332)

NEWTAB = '<span class="visually-hidden"> (opens in a new tab)</span>'

PILLARS = f"""<div class="pillars{{center}}">
            <span class="pillars-label">Across three pillars</span>
            <span class="chips">
              <span class="chip">{LEAF} Sustainability</span>
              <span class="chip">{HARDHAT} Safety</span>
              <span class="chip">{HANDSHAKE} Inclusivity</span>
            </span>
          </div>"""

NAV = [("about", "About"), ("services", "Services"), ("speaking", "Speaking"), ("impact", "Impact"),
       ("media", "Media"), ("testimonials", "Testimonials")]


# ── Shared parts ─────────────────────────────────────────────────────────────

def head(b, title, description, og_description=None, extra=""):
    og_description = description if og_description is None else og_description
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{t(title)}</title>
  <meta name="description" content="{attr(description)}">
  <meta property="og:title" content="{attr(title)}">
  <meta property="og:description" content="{attr(og_description)}">
  <meta property="og:type" content="website">
  <meta property="og:image" content="{OG_IMAGE}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="theme-color" content="#3A464E">
  <link rel="icon" type="image/png" sizes="32x32" href="{b}images/web/favicon-32.png">
  <link rel="icon" type="image/png" sizes="48x48" href="{b}images/web/favicon-48.png">
  <link rel="apple-touch-icon" href="{b}images/web/apple-touch-icon.png">
  <link rel="preload" href="{b}fonts/exo-variable.woff2" as="font" type="font/woff2" crossorigin>
  <!-- BRAND FONT: Exo (from Kate's banner and slides) is used until Myriad Pro is set up.
       For Myriad Pro: create a Web Project at fonts.adobe.com containing Myriad Pro (Regular, Italic, Semibold, Bold),
       then replace XXXXXXX below with the project ID and uncomment the line (in head() in build/build.py). -->
  <!-- <link rel="stylesheet" href="https://use.typekit.net/XXXXXXX.css"> -->
  <link rel="stylesheet" href="{b}css/site.css">
  <script>document.documentElement.classList.add('js');</script>
  <script src="{b}js/site.js" defer></script>
{extra}</head>
"""


def header(b, current, home):
    def link(slug, label, drawer=False):
        cur = ' aria-current="page"' if slug == current else ""
        tail = f" {CHEV}" if drawer else ""
        return f'<a href="{b}{slug}"{cur}>{label}{tail}</a>'
    nav = "\n".join(f"          <li>{link(s, l)}</li>" for s, l in NAV)
    home_cur = ' aria-current="page"' if current == "home" else ""
    drawer = "\n".join(
        [f'      <li><a href="{home}"{home_cur}>Home {CHEV}</a></li>']
        + [f"      <li>{link(s, l, True)}</li>" for s, l in NAV]
        + [f"      <li>{link('contact', 'Contact', True)}</li>"])
    return f"""<body data-page="{current}">
  <a class="skip-link" href="#main">Skip to content</a>
  <div id="progress" aria-hidden="true"></div>

  <!-- ═════════════ HEADER & MENU ═════════════ -->
  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{home}">
        <img src="{b}images/web/logo-cc.webp" alt="Cairns Consultancy home" width="186" height="40">
      </a>
      <nav class="main-nav" aria-label="Main">
        <ul>
{nav}
        </ul>
      </nav>
      <div class="header-actions">
        <a class="social-link" href="{attr(LINKEDIN)}" target="_blank" rel="noopener" aria-label="Kate Cairns on LinkedIn">{LINKEDIN_ICON}</a>
        <a class="btn btn--primary btn--sm" href="{b}contact">Book Kate</a>
        <button class="burger" type="button" aria-label="Open menu" aria-expanded="false" aria-controls="drawer"><span></span><span></span><span></span></button>
      </div>
    </div>
  </header>

  <nav class="drawer" id="drawer" aria-label="Menu">
    <ul>
{drawer}
    </ul>
    <a class="btn btn--primary" href="{b}contact">Book Kate {ARROW}</a>
    <div class="drawer-meta">
      <a href="mailto:{attr(EMAIL)}">{t(EMAIL)}</a>
      <a href="{attr(LINKEDIN)}" target="_blank" rel="noopener">Kate on LinkedIn</a>
    </div>
  </nav>
"""


def footer(b, home, float_cta=True):
    service_links = "\n".join(f'            <li><a href="{b}services#{attr(s["slug"])}">{keep_hyphenated(t(service_label(s, " — ")))}</a></li>' for s in SERVICES)
    cta = f'\n  <aside aria-label="Quick booking"><a class="float-cta" href="{b}contact">Book Kate {ARROW_UR}</a></aside>\n' if float_cta else "\n"
    return f"""
  <!-- ═════════════ FOOTER ═════════════ -->
  <footer class="site-footer">
    <div class="container">
      <div class="footer-grid">
        <div class="footer-brand">
          <img src="{b}images/web/logo-cc.webp" alt="Cairns Consultancy" width="195" height="42" loading="lazy">
          {f'<p class="footer-tagline">{tie_dash(t(SITE["footer_tagline"]))}</p>' if plain(SITE['footer_tagline']) else ''}
        </div>
        <div class="footer-col">
          <p class="footer-head">Services</p>
          <ul>
{service_links}
          </ul>
        </div>
        <div class="footer-col">
          <p class="footer-head">Explore</p>
          <ul>
            <li><a href="{b}about">About Kate</a></li>
            <li><a href="{b}speaking">Speaking</a></li>
            <li><a href="{b}media">Media &amp; Publications</a></li>
            <li><a href="{b}impact">Impact</a></li>
            <li><a href="{b}impact#awards">Awards</a></li>
            <li><a href="{b}testimonials">Testimonials</a></li>
          </ul>
        </div>
        <div class="footer-col footer-contact">
          <p class="footer-head">Contact</p>
          <ul>
            <li><a href="mailto:{attr(EMAIL)}">{t(EMAIL)}</a></li>
            <li><a href="https://www.cairnsconsultancy.com">www.cairnsconsultancy.com</a></li>
            <li><a href="{attr(LINKEDIN)}" target="_blank" rel="noopener">LinkedIn</a></li>
            <li><a href="{b}contact">Send an enquiry</a></li>
          </ul>
        </div>
      </div>
      <div class="footer-bottom">
        <p>&copy; <span data-year>2026</span> Kate Cairns, trading as Cairns Consultancy. All rights reserved. · <a href="{b}privacy">Privacy notice</a></p>
        <p>Kate Cairns · {t(QUALS)}</p>
      </div>
    </div>
  </footer>
{cta}</body>
</html>
"""


def actions(hero, button_href, link_href, second_href=None, third_href=None):
    """The button(s) and the arrow link under a page's main heading."""
    parts = []
    if plain(hero["button"]):
        parts.append(f'<a class="btn btn--accent" href="{button_href}">{t(hero["button"])} {ARROW}</a>')
    if second_href and plain(hero["second_button"]):
        parts.append(f'<a class="btn btn--light" href="{second_href}">{t(hero["second_button"])} {ARROW}</a>')
    if third_href and plain(hero["third_button"]):
        parts.append(f'<a class="btn btn--light" href="{third_href}">{t(hero["third_button"])} {ARROW}</a>')
    if plain(hero["link"]):
        parts.append(f'<a class="link-arrow" href="{link_href}">{t(hero["link"])} {ARROW}</a>')
    return "\n            ".join(parts)


def page_hero(hero, actions_html, img=None, extra_cls=" hero--page"):
    figure = ""
    if img:
        src, alt, w, h, focus = img
        figure = f"""
        <figure class="hero-figure reveal d2">
          <div class="hero-photo" data-parallax>
            <img src="images/web/{src}" alt="{alt}" width="{w}" height="{h}" style="--focus: {focus}" fetchpriority="high">
          </div>
        </figure>"""
    return f"""
  <main id="main" tabindex="-1">

    <!-- ═════════════ HERO ═════════════ -->
    <section class="hero{extra_cls} on-dark" aria-labelledby="page-title">
      <div class="container hero-grid">
        <div class="hero-text">
          <p class="kicker reveal">{t(hero['kicker'])}</p>
          <h1 id="page-title" class="reveal d1">{t(hero['heading'])}</h1>
          <p class="lede reveal d2">{t(hero['intro'])}</p>
          <div class="hero-actions reveal d3">
            {actions_html}
          </div>
        </div>{figure}
      </div>
    </section>
"""


def tie_dash(text_html):
    """Keeps a spaced dash or separator dot with the word before it ("supply chain —", "Safety ·"), so no line of text ever starts with one."""
    return re.sub(r"([^\s<>]+) (—|–|·) ", r'<span class="nowrap">\1 \2</span> ', text_html)    # never reaches into a tag, so the markup stays well formed


def cta_band(cta, href, light=False):
    cls, btn = ("cta-band cta-band--light", "btn--primary") if light else ("cta-band on-dark", "btn--accent")
    return f"""
    <!-- ═════════════ CALL TO ACTION ═════════════ -->
    <section class="{cls}" aria-labelledby="cta-title">
      <div class="container reveal">
        <h2 id="cta-title">{t(cta['heading'])}</h2>
        <p>{tie_dash(t(cta['text']))}</p>
        <a class="btn {btn}" href="{href}">{t(cta['button'])} {ARROW}</a>
      </div>
    </section>

  </main>
"""


def logo_word(name):
    """One name in a logo grid, in capitals. A short form in brackets at the end ("Transport for London (TfL)")
    goes on a small line of its own, in its own spelling; screen readers still hear it in brackets."""
    m = re.match(r"^(.*?)\s*\(([^()]+)\)$", name)
    if not m or not m.group(1).strip():
        return f'<span class="logo-word">{t(name)}</span>'
    return (f'<span class="logo-word">{t(m.group(1).strip())}<span class="logo-abbr"><span class="visually-hidden"> (</span>'
            f'{t(m.group(2).strip())}<span class="visually-hidden">)</span></span></span>')


def balanced(n, most):
    """Columns for n names in rows of at most `most`, as even as possible (14 -> 7 + 7, 12 -> 6 + 6, 14 by 5 -> 5 + 5 + 4)."""
    rows = -(-n // most)
    return -(-n // rows)


def logo_grid(block, sid, bg):
    """Organisation names in grey ("Trusted By & Delivered With", "As Featured In"), in even rows:
    up to 7 a row on wide screens, 5 on laptops, 4 on tablets and 2 on phones; a shorter last row is centred."""
    names = [n for n in (plain(x) for x in block["names"]) if n]
    if not names:
        return ""
    title = plain(block["heading"])
    heading = f'\n          <h2 class="kicker" id="{sid}-title">{t(title)}</h2>' if title else ""
    label = f' aria-labelledby="{sid}-title"' if title else ' aria-label="Organisations"'
    items = "\n".join(f"            <li>{logo_word(n)}</li>" for n in names)
    cols = f"--cols: {balanced(len(names), 7)}; --cols-lg: {balanced(len(names), 5)}; --cols-md: {balanced(len(names), 4)}"
    return f"""
    <!-- ═════════════ {(title or 'Organisations').upper()} ═════════════ -->
    <section class="logos {bg}" id="{sid}"{label}>
      <div class="container">
        <div class="logos-inner reveal">{heading}
          <ul class="logo-grid" style="{cols}">
{items}
          </ul>
        </div>
      </div>
    </section>
"""


def proof_of(s):
    """The example under a service ("In practice"): the client, what Kate did, and whose testimonial to link to.
    Returns {} when "what Kate did" is left empty, so nothing is shown. It is written once on the Services
    page and shown there and on Home."""
    pr = s["proof"]
    did = plain(pr["did"])
    if not did:
        return {}
    name = plain(pr["testimonial_name"])
    return {"client": plain(pr["client"]), "did": did, "name": name,
            "href": "testimonials#" + slug(name) if slug(name) else "testimonials"}


def proof_link(pr):
    text = f"Read the testimonial from {t(pr['name'])}" if pr["name"] else "Read the testimonials"
    return f'<a class="link-arrow" href="{attr(pr["href"])}">{text} {ARROW}</a>'


def initials(name):
    return "".join(w[0] for w in name.replace(".", "").split() if w[0].isalpha() and w[0].isupper())[:2]


def slide(i, item, total):
    kind = plain(item["type"]) or "speaking"
    name = plain(item["name"])
    active = " is-active" if i == 0 else ""
    return f"""            <figure class="tc-slide{active}" data-category="{attr(kind)}" aria-roledescription="slide" aria-label="{i + 1} of {total}">
              <span class="tc-cat">{t(TESTIMONIAL_TYPES.get(kind, kind.title()))}</span>
              <blockquote class="tc-quote">{t(item['quote'])}</blockquote>
              <figcaption class="tc-person">
                <span class="tc-initials" aria-hidden="true">{t(initials(name))}</span>
                <span><span class="tc-name">{t(name)}</span>{opt('span', item['role'], ' class="tc-role"')}</span>
              </figcaption>
            </figure>"""


# ══════════════════════════════════════════════════════════════════════════════
#  HOME
# ══════════════════════════════════════════════════════════════════════════════
def home_page():
    b, home = "", "./"
    p = load("home")
    seo, hero, quote = p["seo"], p["hero"], p["hero"]["quote"]
    challenge, framework, meet, press, tm = p["challenge"], p["framework"], p["meet"], p["press"], p["testimonials"]
    trusted = logo_grid(p["trusted"], "trusted", "bg-white")
    proof = p["proof"]
    share = plain(seo["share_description"]) or plain(seo["description"])
    redirect = """  <script>
    /* Links to the old one-page site (e.g. /#services) open the matching new page */
    (function () {
      var moved = { '#about': 'about', '#services': 'services', '#speaking': 'speaking', '#impact': 'impact', '#awards': 'impact#awards', '#contact': 'contact' };
      if (moved[location.hash]) location.replace(moved[location.hash]);
    })();
  </script>
"""
    person = {
        "@context": "https://schema.org",
        "@type": "Person",
        "name": "Kate Cairns",
        "honorificSuffix": QUALS.replace(" · ", " "),
        "jobTitle": "Keynote Speaker, Facilitator and Consultant",
        "description": share,
        "worksFor": {"@type": "Organization", "name": "Cairns Consultancy", "url": "https://www.cairnsconsultancy.com", "email": EMAIL},
        "sameAs": [LINKEDIN],
    }
    ld = '  <script type="application/ld+json">' + json.dumps(person, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    out = head(b, seo["title"], seo["description"], og_description=share, extra=redirect + ld)
    out += header(b, "home", home)

    heading = t(hero["heading"])
    if plain(hero["heading_green"]):
        heading += f" <em>{t(hero['heading_green'])}</em>"
    badges = "\n".join(f"              <li>{t(x)}</li>" for x in hero["badges"])
    if badges:
        badges = f"""
            <ul class="hero-badges">
{badges}
            </ul>"""
    figcaption = ""
    if plain(quote["text"]):
        role = f'\n            <span class="hero-quote-role">{t(quote["role"])}</span>' if plain(quote["role"]) else ""
        text = keep_hyphenated(t(plain(quote["text"]).strip('"“”')))
        figcaption = f"""
          <figcaption class="hero-quote">
            <span class="hero-quote-text">“{text}”</span>
            {opt('span', quote['name'], ' class="hero-quote-by"')}{role}
          </figcaption>"""

    offers = "\n".join(f"""          <article class="offer reveal d{i + 1}">
            <div class="offer-top"><span class="tag">{t(s['step'])}</span><span class="offer-icon">{SERVICE_ICONS.get(plain(s['slug']), MIC)}</span></div>
            <h3>{t(s['title'])}</h3>
            <p class="meta">{t(s['service'])}</p>
            <p class="desc">{keep_hyphenated(t(s['description']))}</p>
            <div class="offer-foot"><a class="link-arrow" href="contact?service={attr(s['slug'])}">{t(service_cta(s))} {ARROW}</a></div>
          </article>""" for i, s in enumerate(SERVICES))

    rows = "\n".join(f"""            <li class="reveal d{i + 1}">
              <span class="num">{i + 1:02d}</span>
              <h3>{t(step['word'])}{opt('span', step['detail'], ' class="sub"')}</h3>
              <p>{t(service_label(SERVICES[i], ' · ')) if i < len(SERVICES) else ''}</p>
            </li>""" for i, step in enumerate(challenge["steps"]))

    buttons = sum(1 for k in ("button", "second_button", "third_button") if plain(hero[k]))
    pair = " hero-actions--pair" if buttons > 1 else ""
    if buttons == 3:
        pair += " hero-actions--trio"          # three buttons share two columns; the arrow link sits in the fourth place
    names = "\n".join(f"            <li>{t(n)}</li>" for n in press["names"])
    cards = []
    for s_ in SERVICES:
        pr = proof_of(s_)
        if pr:
            client = f'\n            <p class="proof-client">{t(pr["client"])}</p>' if pr["client"] else ""
            cards.append(f"""          <article class="proof-card reveal d{len(cards) + 1}" data-service="{attr(s_['slug'])}">
            <p class="proof-label">{t(s_['title'])}</p>{client}
            <p class="proof-did">{t(pr['did'])}</p>
            {proof_link(pr)}
          </article>""")
    examples = ""
    if cards:
        head_ = ""
        if plain(proof["kicker"]) or plain(proof["heading"]):
            head_ = f"""
        <div class="section-head reveal">
          {opt('p', proof['kicker'], ' class="kicker"')}
          {opt('h2', proof['heading'], ' id="proof-title"')}
        </div>"""
        labelled = ' aria-labelledby="proof-title"' if plain(proof["heading"]) else ""
        cards_html = "\n".join(cards)
        examples = f"""
    <!-- ═════════════ IN PRACTICE: ONE EXAMPLE FOR EACH SERVICE ═════════════ -->
    <section class="section section--tight bg-white"{labelled}>
      <div class="container">{head_}
        <div class="proofs">
{cards_html}
        </div>
      </div>
    </section>
"""
    items = tm["items"]
    slides = "\n\n".join(slide(i, item, len(items)) for i, item in enumerate(items))

    out += f"""
  <main id="main" tabindex="-1">

    <!-- ═════════════ HERO ═════════════ -->
    <section class="hero on-dark" aria-labelledby="page-title">
      <div class="container hero-grid">
        <div class="hero-text">
          {roles(hero['kicker'], 'kicker hero-roles reveal')}
          <h1 id="page-title" class="reveal d1">{heading}</h1>
          <p class="lede reveal d2">{t(hero['intro'])}</p>
          <div class="hero-actions{pair} reveal d3">
            {actions(hero, "contact?service=inspire", "services", "contact?service=align", "contact?service=embed")}
          </div>
          <div class="hero-meta reveal d4">
            <p class="hero-creds"><strong>Kate Cairns</strong> {t(QUALS)}</p>{badges}
          </div>
        </div>
        <figure class="hero-figure reveal d2">
          <div class="hero-photo" data-parallax>
            <img src="images/web/kate-speaking-podium-portrait.webp" alt="Kate Cairns speaking at a conference" width="1000" height="1250" style="--focus: 50% 20%" fetchpriority="high">
          </div>{figcaption}
        </figure>
      </div>
    </section>
{trusted}
    <!-- ═════════════ THE CHALLENGE ═════════════ -->
    <section class="section bg-paper" aria-labelledby="gap-title">
      <div class="container">
        <div class="measure">
          <p class="kicker reveal">{t(challenge['kicker'])}</p>
          <h2 id="gap-title" class="reveal">{t(challenge['heading'])}</h2>
          <p class="lede intro reveal">{t(challenge['intro'])}</p>
          <ol class="rows rows--map">
{rows}
          </ol>
        </div>
      </div>
    </section>

    <!-- ═════════════ HOW WE WORK TOGETHER ═════════════ -->
    <section class="section bg-dark on-dark" aria-labelledby="work-title">
      <div class="container">
        <div class="section-head center reveal">
          <p class="kicker">{t(framework['kicker'])}</p>
          <h2 id="work-title">{t(framework['heading'])}</h2>
          {opt('p', framework['intro'], ' class="mission"')}
          {PILLARS.replace('{center}', ' center')}
        </div>
        <div class="offerings">
{offers}
        </div>
        <div class="offerings-cta reveal">
          <a class="btn btn--accent" href="services">{t(framework['button'])} {ARROW}</a>
        </div>
      </div>
    </section>

    <!-- ═════════════ MEET KATE ═════════════ -->
    <section class="section section--flush-bottom bg-white" aria-labelledby="meet-title">
      <div class="container feature">
        <div class="feature-media reveal">
          <img src="images/web/kate-global-engineering-congress.webp" alt="Kate Cairns speaking at the Global Engineering Congress" width="1366" height="768" loading="lazy" style="--focus: 74% 50%">
        </div>
        <div class="feature-text reveal d1">
          <h2 class="kicker" id="meet-title">{t(meet['heading'])}</h2>
          <p class="big-copy">{t(meet['big_text'])}</p>
          {opt('p', meet['text'])}
          <a class="link-arrow" href="about">{t(meet['link'])} {ARROW}</a>
        </div>
      </div>
    </section>

    <!-- ═════════════ AS SEEN IN ═════════════ -->
    <section class="press bg-white" aria-labelledby="press-title">
      <div class="container">
        <div class="press-inner reveal">
          <h2 class="kicker" id="press-title">{t(press['heading'])}</h2>
          <ul class="press-grid">
{names}
            <li><img src="images/web/logo-clocs.webp" alt="CLOCS — Construction Logistics and Community Safety" title="CLOCS — Construction Logistics and Community Safety" width="240" height="240" loading="lazy"></li>
          </ul>
        </div>
      </div>
    </section>

{examples}
    <!-- ═════════════ TESTIMONIALS ═════════════ -->
    <section class="section bg-paper" id="testimonials" aria-labelledby="tc-title">
      <div class="container testimonials">
        <div class="section-head reveal">
          <p class="kicker">{t(tm['kicker'])}</p>
          <h2 id="tc-title">{t(tm['heading'])}</h2>
          {opt('p', tm['intro'])}
        </div>
        <div class="tc reveal d1" data-carousel role="region" aria-roledescription="carousel" aria-label="Testimonials">
          <div class="tc-track" aria-live="off">

{slides}

          </div>
          <div class="tc-controls">
            <button class="tc-btn" type="button" data-tc="prev" aria-label="Previous testimonial">{ARROW_LEFT}</button>
            <button class="tc-btn" type="button" data-tc="next" aria-label="Next testimonial">{ARROW}</button>
            <div class="tc-progress" aria-hidden="true"><span></span></div>
            <button class="tc-btn" type="button" data-tc="pause" aria-pressed="false" aria-label="Pause testimonials">{PAUSE}{PLAY}</button>
            <span class="tc-count">1 / {len(items)}</span>
          </div>
        </div>
        <a class="link-arrow tc-more reveal" href="testimonials">Read all testimonials {ARROW}</a>
      </div>
    </section>
"""
    out += cta_band(p["cta"], "contact")
    out += footer(b, home)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  ABOUT
# ══════════════════════════════════════════════════════════════════════════════
def about_page():
    b, home = "", "./"
    p = load("about")
    seo, hero, purpose, campaign, story = p["seo"], p["hero"], p["purpose"], p["campaign"], p["story"]
    values, creds = p["values"], p["credentials"]
    out = head(b, seo["title"], seo["description"])
    out += header(b, "about", home)
    out += page_hero(hero, actions(hero, "contact", "impact"),
                     ("kate-global-engineering-congress.webp", "Kate Cairns giving a keynote at the Global Engineering Congress", 1366, 768, "72% 40%"))
    def qualification(q):
        """A qualification card; when Kate adds a link, the whole card opens that profile or article in a new tab."""
        body = f'<span class="qual-abbr">{t(q["abbr"])}</span><span class="qual-title">{t(q["title"])}</span>'
        href = web(q["link"])
        if not href:
            return f'              <li><div class="qual-body">{body}</div></li>'
        words = t(plain(q["link_text"]) or "Read the profile")
        return (f'              <li><a class="qual-body" href="{attr(href)}" target="_blank" rel="noopener">{body}'
                f'<span class="qual-out">{words} {ARROW_UR}{NEWTAB}</span></a></li>')

    quals = "\n".join(qualification(q) for q in creds["qualifications"])
    roles = []
    for c in creds["items"]:
        note = f' <small>{t(c["note"])}</small>' if plain(c["note"]) else ""     # the space keeps the title and note apart for screen readers and copy-and-paste
        icon = CREDENTIAL_ICONS.get(plain(c["icon"]), BADGE)
        href = web(c["link"])
        link = (f' <a class="link-arrow link-arrow--out cred-link" href="{attr(href)}" target="_blank" rel="noopener">'
                f'{t(plain(c["link_text"]) or "Read the profile")} {ARROW_UR}{NEWTAB}</a>') if href else ""
        roles.append(f'              <li>{icon}<span><span class="cred-title">{t(c["title"])}</span>{note}{link}</span></li>')
    roles = "\n".join(roles)
    value_items = "\n".join(
        f'            <li class="reveal d{min(i + 1, 4)}"><span class="num">{i + 1:02d}</span><p>{t(v)}</p></li>'
        for i, v in enumerate(values["items"]))
    quals_block = f"""
          <h3 class="creds-sub">Professional qualifications</h3>
          <ul class="quals">
{quals}
          </ul>""" if quals else ""
    body = indent(first_paragraph_class(rich(story["body"]), "big-copy"), 10)
    smsm = indent(rich(campaign["body"]), 10)
    why_block = f"""
        <div class="purpose-why reveal">
          {opt('h2', purpose['why_label'], ' class="kicker" id="why-title"')}
          <p class="purpose-text">{t(purpose['why'])}</p>
        </div>""" if plain(purpose["why"]) else ""
    vision_block = f"""
        <div class="purpose-vision on-dark reveal d1">
          {opt('h2', purpose['vision_label'], ' class="kicker" id="vision-title"')}
          <p>{t(purpose['vision'])}</p>
        </div>""" if plain(purpose["vision"]) else ""
    why_label_attr = ' aria-labelledby="why-title"' if (why_block and plain(purpose["why_label"])) else ""
    purpose_section = f"""
    <!-- ═════════════ WHY AND VISION ═════════════ -->
    <section class="section bg-white"{why_label_attr}>
      <div class="container purpose">{why_block}{vision_block}
      </div>
    </section>
""" if (why_block or vision_block) else ""
    bridge = opt('p', campaign['bridge'])      # the step from the campaign to today's consultancy work, just above the link
    campaign_link = (f'<a class="link-arrow" href="impact#see-me-save-me">{t(campaign["link"])} {ARROW}</a>'
                     if plain(campaign["link"]) else "")
    campaign_section = f"""
    <!-- ═════════════ SEE ME SAVE ME ═════════════ -->
    <section class="section bg-paper" id="campaign" aria-labelledby="campaign-title">
      <div class="container split">
        <div class="split-head reveal">
          {opt('p', campaign['kicker'], ' class="kicker"')}
          <h2 id="campaign-title">{t(campaign['heading'])}</h2>
        </div>
        <div class="prose reveal d1">
          {smsm}
          {bridge}
          {campaign_link}
        </div>
      </div>
    </section>
""" if plain(campaign["body"]) else ""
    values_section = f"""
    <!-- ═════════════ VALUES ═════════════ -->
    <section class="section bg-paper" aria-labelledby="values-title">
      <div class="container">
        <div class="section-head reveal">
          {opt('p', values['kicker'], ' class="kicker"')}
          <h2 id="values-title">{t(values['heading'])}</h2>
        </div>
        <ol class="values">
{value_items}
        </ol>
      </div>
    </section>
""" if value_items else ""
    out += purpose_section + campaign_section + f"""
    <!-- ═════════════ BACKGROUND ═════════════ -->
    <section class="section bg-white" aria-labelledby="story-title">
      <div class="container split">
        <div class="split-head reveal">
          <p class="kicker">{t(story['kicker'])}</p>
          <h2 id="story-title">{t(story['heading'])}</h2>
        </div>
        <div class="prose reveal d1">
          {body}
        </div>
      </div>
      <div class="container">
        <figure class="story-wide reveal">
          <img src="images/web/kate-keynote-expo-wide.webp" alt="Kate Cairns giving a keynote at the Safety &amp; Health Expo" width="1408" height="800" loading="lazy">
        </figure>
      </div>
    </section>

    {values_section}
    <!-- ═════════════ CREDENTIALS ═════════════ -->
    <section class="section bg-white" aria-labelledby="creds-title">
      <div class="container split">
        <div class="split-head reveal">
          <p class="kicker">{t(creds['kicker'])}</p>
          <h2 id="creds-title">{t(creds['heading'])}</h2>
          <p>{t(QUALS)}</p>
        </div>
        <div class="creds reveal d1">{quals_block}
          <h3 class="creds-sub">Roles and standards</h3>
          <ul class="creds-list">
{roles}
          </ul>
        </div>
      </div>
    </section>
"""
    out += cta_band(p["cta"], "contact")
    out += footer(b, home)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  SERVICES
# ══════════════════════════════════════════════════════════════════════════════
def services_page():
    b, home = "", "./"
    p = load("services")
    seo, hero, shift = p["seo"], p["hero"], p["shift"]
    out = head(b, seo["title"], seo["description"])
    out += header(b, "services", home)
    out += page_hero(hero, actions(hero, "contact", "#approach"),
                     ("kate-global-engineering-congress.webp", "Kate Cairns giving a keynote at the Global Engineering Congress", 1366, 768, "72% 40%"))
    letters = "ABCDEFGH"

    def route_item(i, s):
        return (f'            <li><a href="#{attr(s["slug"])}"><span class="route-letter" aria-hidden="true">{letters[i]}</span>'
                f'<span class="route-text"><span class="route-name">{t(s["title"])}</span> '      # the space keeps the name and its subheading apart in copied text
                f'<span class="route-sub">{t(s["service"])}</span></span>{ARROW_DOWN}</a></li>')

    def example_row(s):
        """The example under a pillar: client and "In practice" on the left, what Kate did and the testimonial link on the right."""
        pr = proof_of(s)
        if not pr:
            return ""
        client = f'\n            <p class="proof-client">{t(pr["client"])}</p>' if pr["client"] else ""
        return f"""
        <div class="split proof reveal">
          <div class="proof-head">
            <p class="proof-label">In practice</p>{client}
          </div>
          <div class="proof-body">
            <p class="proof-did">{t(pr['did'])}</p>
            {proof_link(pr)}
          </div>
        </div>"""

    def engage_box(e):
        """The box under the three route cards: how clients engage Kate, as a single session or a phased rollout. Each stage has
        its label, title, format, length and what happens in it. Nothing is drawn when no stage has any words."""
        level = "h4" if plain(e["heading"]) else "h3"

        def txt(tag, value, attrs=""):
            return f"<{tag}{attrs}>{keep_hyphenated(keep_ranges(t(value)))}</{tag}>" if plain(value) else ""
        stages = []
        for st in e["stages"]:
            if not any(plain(st[k]) for k in ("label", "title", "format", "length", "text")):
                continue
            fmt = txt("span", st["format"], ' class="stage-format"')
            length = txt("span", st["length"], ' class="stage-length"')
            gap = '<span class="visually-hidden">, </span>' if fmt and length else ""
            meta = f'\n                <p class="stage-meta">{fmt}{gap}{length}</p>' if fmt or length else ""
            stages.append(f"""
              <li class="stage">
                {txt('p', st['label'], ' class="stage-label"')}
                {txt(level, st['title'], ' class="stage-title"')}{meta}
                {txt('p', st['text'], ' class="stage-text"')}
              </li>""")
        if not stages:
            return ""
        body = "".join(stages)
        head = ""
        if plain(e["heading"]) or plain(e["intro"]):
            title = keep_hyphenated(keep_ranges(t(e["heading"]))).replace(": ", ':<span class="engage-sub"> ', 1)     # "Title: subtitle" breaks after the colon
            title = f'<h3 id="engage-title">{title}{"</span>" if "engage-sub" in title else ""}</h3>' if plain(e["heading"]) else ""
            head = f"""
          <div class="engage-head">
            {title}
            {txt('p', e['intro'], ' class="engage-intro"')}
          </div>"""
        name = ' aria-labelledby="engage-title"' if plain(e["heading"]) else ' aria-label="How clients engage Kate"'
        return f"""
        <section class="engage reveal"{name}>{head}
          <ol class="stages">{body}
          </ol>
        </section>"""

    def category(i, s):
        slug_ = attr(s["slug"])
        kicker = f"{letters[i]} · {stage_name(s['step'])}"
        end = s["endorsement"]
        label = f'<p class="list-label">{t(s["list_heading"])}</p>'
        banner = f"<!-- ═════════════ {plain(s['title']).upper()} ═════════════ -->"
        items = s["items"]
        # The same heading block for every pillar: name, what it is, what it is for, and one plain enquiry link.
        head = f"""<p class="kicker">{t(kicker)}</p>
          <h2 id="{slug_}-title">{t(s['title'])}</h2>
          <p class="cat-sub" id="{slug_}-sub">{t(s['service'])}</p>
          <p class="cat-desc">{keep_hyphenated(t(s['description']))}</p>
          <a class="link-arrow cat-link" href="contact?service={slug_}">{t(service_cta(s))} {ARROW}</a>"""
        if not (plain(s["example"]) or plain(end["quote"])):
            bg = "bg-paper" if i % 2 == 0 else "bg-white"
            rows = "\n".join(f'            <li><span class="num">{n + 1:02d}</span><h3>{t(it)}</h3></li>' for n, it in enumerate(items))
            return f"""
    {banner}
    <section class="section {bg}" id="{slug_}" aria-labelledby="{slug_}-title {slug_}-sub">
      <div class="container">
        <div class="split">
          <div class="split-head reveal">
            {head}
          </div>
          <div class="reveal d1">
            {label}
            <ol class="rows rows--titles">
{rows}
            </ol>
          </div>
        </div>{example_row(s)}
      </div>
    </section>
"""
        # The service with a concrete example and a client endorsement (Embed) gets the full width
        try:
            beside = int(float(end["beside"]))
        except (TypeError, ValueError):
            beside = 0
        if not 1 <= beside <= len(items):
            beside = len(items)
        rows = []
        for n, it in enumerate(items):
            quote, cls = "", ""
            if plain(end["quote"]) and n + 1 == beside:
                role = f"<span>{t(end['role'])}</span>" if plain(end["role"]) else ""
                quote = f"""
              <figure class="scope-quote">
                <blockquote>{t(end['quote'])}</blockquote>
                <figcaption>{t(end['name'])}{role}</figcaption>
              </figure>"""
                cls = ' class="has-quote"'
            rows.append(f"""            <li{cls}><span class="num">{n + 1:02d}</span><h3>{t(it)}</h3>{quote}</li>""")
        rows = "\n".join(rows)
        example = f'<p class="example reveal"><span class="example-label">For example</span>{t(s["example"])}</p>' if plain(s["example"]) else ""
        return f"""
    {banner}
    <section class="section bg-dark on-dark" id="{slug_}" aria-labelledby="{slug_}-title {slug_}-sub">
      <div class="container">
        <div class="cat-head reveal">
          {head}
        </div>
        {example}
        <div class="reveal">
          {label}
          <ol class="rows rows--scope">
{rows}
          </ol>
        </div>{example_row(s)}
      </div>
    </section>
"""

    route = "\n".join(route_item(i, s) for i, s in enumerate(SERVICES))
    engage = engage_box(p["engage"])
    sections = "".join(category(i, s) for i, s in enumerate(SERVICES))
    out += f"""
    <!-- ═════════════ THE SHIFT AND THE THREE SERVICES ═════════════ -->
    <section class="section bg-white" id="approach" aria-labelledby="shift-title">
      <div class="container">
        <div class="approach-head">
          <p class="kicker reveal">{t(shift['kicker'])}</p>
          <h2 id="shift-title" class="reveal">{t(shift['heading'])}</h2>
          <p class="lede intro reveal">{t(shift['intro'])}</p>
        </div>
        <nav class="route-wrap reveal" aria-label="The three services">
          <p class="route-label">{t(p['journey']['kicker'])}: Inspire <span class="arw" aria-hidden="true">→</span> Align <span class="arw" aria-hidden="true">→</span> Embed</p>
          <ol class="route">
{route}
          </ol>
        </nav>{engage}
        <div class="pillars-wrap reveal">
          {PILLARS.replace('{center}', '')}
        </div>
      </div>
    </section>
{sections}"""
    out += logo_grid(load("home")["trusted"], "trusted", "bg-paper")      # one list, written on the Home page form
    out += cta_band(p["cta"], "contact", light=True)
    out += footer(b, home)
    return out


def video_section(videos, section_id, bg):
    """The video player: one large video, thumbnails to choose from, and the title, running time and takeaway
    of the one playing. Used by the Speaking page and by the clips at the top of the Impact page. A link that is not
    YouTube or Vimeo cannot be played here, so it is listed as a plain link instead of being dropped. Returns
    nothing when there is no usable link."""
    clips = [(c, video(c["url"])) for c in videos["items"]]
    others = [c for c in videos["items"] if not video(c["url"]) and web(c["url"])]
    clips = [(c, v) for c, v in clips if v]
    def clip_src(v):
        kind, vid = v
        if kind == "youtube":
            return f"https://www.youtube-nocookie.com/embed/{vid}?rel=0&amp;autoplay=1"
        return f"https://player.vimeo.com/video/{vid}?autoplay=1&amp;dnt=1"
    def clip_thumb(v):
        kind, vid = v
        return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg" if kind == "youtube" else ""
    def thumb_time(c):
        return f' <span class="video-time"><span class="visually-hidden">Running time </span>{t(c["duration"])}</span>' if plain(c["duration"]) else ""
    def video_info(c):
        take = f'<p class="video-info-takeaway">{t(c["takeaway"])}</p>' if plain(c["takeaway"]) else ""
        return f'<p class="video-info-title">{t(c["title"])}{thumb_time(c)}</p>{take}'
    def clip_img(v, title, lazy=True):
        src = clip_thumb(v)
        if src:
            loading = ' loading="lazy"' if lazy else ""
            return f'<img src="{src}" alt="" width="480" height="360"{loading}>'
        return f'<span class="video-tile" aria-hidden="true">{PLAY}</span>'
    if not clips and not others:
        return ""
    player = ""
    if clips:
        first, fv = clips[0]
        thumbs = "\n".join(
            f"""            <li><button class="video-thumb{' is-active' if i == 0 else ''}" type="button" data-src="{clip_src(v)}" data-thumb="{clip_thumb(v)}" data-title="{attr(c['title'])}" data-duration="{attr(c['duration'])}" data-takeaway="{attr(c['takeaway'])}" aria-pressed="{'true' if i == 0 else 'false'}">{clip_img(v, c['title'])}<span class="video-thumb-title">{t(c['title'])}{thumb_time(c)}</span></button></li>"""
            for i, (c, v) in enumerate(clips))
        thumb_list = f"""
        <ul class="video-thumbs reveal d1" aria-label="Choose a video">
{thumbs}
        </ul>""" if len(clips) > 1 else ""
        info_html = ""
        if len(clips) == 1 or any(plain(c["duration"]) or plain(c["takeaway"]) for c, _ in clips):     # a lone video has no thumbnail list to name it, so its title is shown under the player
            info_html = f"""
        <div class="video-info" data-video-info aria-live="polite">{video_info(first)}</div>"""
        player = f"""
        <div class="video-stage reveal" data-video-stage>
          <button class="video-poster" type="button" data-src="{clip_src(fv)}" data-title="{attr(first['title'])}" aria-label="Play video: {attr(first['title'])}">
            {clip_img(fv, first['title'], lazy=True)}
            <span class="video-play">{PLAY}</span>
          </button>
        </div>{info_html}{thumb_list}"""
    links = ""
    if others:
        rows = "\n".join(f"""            <li><a class="link-arrow link-arrow--out" href="{attr(web(c['url']))}" target="_blank" rel="noopener">{t(c['title'])} {ARROW_UR}{NEWTAB}</a></li>""" for c in others)
        links = f"""
        <ul class="video-links reveal">
{rows}
        </ul>"""
    return f"""
    <!-- ═════════════ VIDEOS ═════════════ -->
    <section class="section {bg} {section_id}" id="{section_id}" aria-labelledby="{section_id}-title">
      <div class="container">
        <div class="section-head reveal">
          <p class="kicker">{t(videos['kicker'])}</p>
          <h2 id="{section_id}-title">{t(videos['heading'])}</h2>
          {opt('p', videos['intro'])}
        </div>{player}{links}
      </div>
    </section>
"""


# ══════════════════════════════════════════════════════════════════════════════
#  SPEAKING
# ══════════════════════════════════════════════════════════════════════════════
def speaking_page():
    b, home = "", "./"
    p = load("speaking")
    seo, hero, media, photos, videos = p["seo"], p["hero"], p["media"], p["photos"], p["videos"]
    inspire = SERVICES[0] if SERVICES else C()
    out = head(b, seo["title"], seo["description"])
    out += header(b, "speaking", home)
    out += page_hero(hero, actions(hero, "contact?service=inspire", "#topics"),
                     ("kate-speaking-podium-portrait.webp", "Kate Cairns speaking at a conference", 1000, 1250, "50% 20%"))
    topics = "\n".join(f"""            <li class="reveal d{min(i + 1, 4)}"><span class="num">{i + 1:02d}</span><h3>{t(x)}</h3></li>""" for i, x in enumerate(inspire["items"]))
    items = []
    for m in media["items"]:
        note = f"<small>{t(m['note'])}</small>" if plain(m["note"]) else ""
        items.append(f"""            <li><a class="media-item" href="{attr(web(m['url']))}" target="_blank" rel="noopener"><span class="media-tag">{t(m['tag'])}</span><span class="media-title">{t(m['title'])}{note}</span><span class="media-go">{ARROW_UR}{NEWTAB}</span></a></li>""")
    items = "\n".join(items)
    out += f"""
    <!-- ═════════════ SIGNATURE TOPICS ═════════════ -->
    <section class="section bg-white" id="topics" aria-labelledby="topics-title">
      <div class="container split">
        <div class="split-head reveal">
          <p class="kicker">{t(service_label(inspire, ' · '))}</p>
          <h2 id="topics-title">{t(p['topics']['heading'])}</h2>
          <p>{t(inspire['description'])}</p>
        </div>
        <ol class="rows rows--titles">
{topics}
        </ol>
      </div>
    </section>

{video_section(videos, "videos", "bg-paper")}
    <!-- ═════════════ PODCASTS & WEBINARS ═════════════ -->
    <section class="section bg-white" id="podcasts" aria-labelledby="media-title">
      <div class="container split">
        <div class="split-head reveal">
          <p class="kicker">{t(media['kicker'])}</p>
          <h2 id="media-title">{t(media['heading'])}</h2>
          {opt('p', media['intro'])}
        </div>
        <div class="reveal d1">
          <ul class="media-list">
{items}
          </ul>
          <a class="link-arrow media-more" href="media">Press coverage, articles &amp; interviews {ARROW}</a>
        </div>
      </div>
    </section>

    <!-- ═════════════ PHOTO STRIP ═════════════ -->
    <div class="strip">
      <figure><img src="images/web/kate-keynote-expo.webp" alt="Kate Cairns giving a keynote at the Safety &amp; Health Expo" width="1600" height="900" loading="lazy" style="--focus: 52% 40%">{opt('figcaption', photos['expo'])}</figure>
      <figure><img src="images/web/kate-global-engineering-congress.webp" alt="Kate Cairns speaking at the Global Engineering Congress" width="1366" height="768" loading="lazy" style="--focus: 52% 40%">{opt('figcaption', photos['congress'])}</figure>
      <figure><img src="images/web/kate-lbc-radio.webp" alt="Kate Cairns being interviewed on LBC radio" width="1024" height="683" loading="lazy" style="--focus: 65% 30%">{opt('figcaption', photos['radio'])}</figure>
    </div>
"""
    out += cta_band(p["cta"], "contact?service=inspire")
    out += footer(b, home)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  IMPACT
# ══════════════════════════════════════════════════════════════════════════════
def impact_page():
    b, home = "", "./"
    p = load("impact")
    seo, hero, results, campaign, awards = p["seo"], p["hero"], p["results"], p["campaign"], p["awards"]
    out = head(b, seo["title"], seo["description"])
    out += header(b, "impact", home)
    out += page_hero(hero, actions(hero, "contact", "#see-me-save-me"),
                     ("kate-hgv.webp", "Kate Cairns showing the blind spot on a lorry", 1800, 1200, "38% 50%"))
    def stat_card(i, s):
        n, suffix, source, url = num(s["number"]), plain(s["suffix"]), plain(s["source"]), web(s["url"])
        arrow = "&nbsp;↗" if url else ""          # the arrow only when the number links to its source
        source_line = f'\n            <span class="stat-source">Source: {t(source)}{arrow}</span>' if source else ""
        if url:
            title = f' title="Source: {attr(source)}"' if source else ""
            tag = f'a class="stat reveal d{i % 4 + 1}" href="{attr(url)}" target="_blank" rel="noopener"{title}'
            close = "a"
        else:
            tag, close = f'div class="stat reveal d{i % 4 + 1}"', "div"
        return f"""          <{tag}>
            {opt('span', s['tag'], f' class="stat-tag stat-tag--{i % 4 + 1}"')}
            <span class="stat-num" data-count="{attr(n)}" data-suffix="{attr(suffix)}">{t(n)}{t(suffix)}</span>
            <span class="stat-label">{t(s['label'])}</span>{opt('span', s['detail'], ' class="stat-detail"')}{source_line}
          </{close}>"""
    stats = "\n".join(stat_card(i, x) for i, x in enumerate(results["stats"]))
    survey = results["survey"]
    survey_stats = "\n".join(stat_card(i, x) for i, x in enumerate(survey["stats"]))
    survey_html = f"""
    <!-- ═════════════ FLEET MANAGER SURVEY ═════════════ -->
    <section class="section bg-paper" aria-labelledby="survey-title">
      <div class="container">
        <div class="section-head reveal">
          <p class="kicker">{t(survey['kicker'])}</p>
          <h2 id="survey-title">{t(survey['heading'])}</h2>
          {opt('p', survey['intro'])}
        </div>
        <div class="stats stats--duo stats--survey">
{survey_stats}
        </div>
      </div>
    </section>
""" if survey_stats else ""
    res_html = "\n".join(f"                <li>{CHECK}<span>{t(r)}</span></li>" for r in campaign["achievements"])
    aw_html = "\n".join(f"""          <div class="award reveal d{i % 2 + 1}">
            {AWARD}
            <div>
              <h3>{t(a['title'])}</h3>
              {opt('p', a['description'])}
            </div>
          </div>""" for i, a in enumerate(awards["items"]))
    body = indent(rich(campaign["body"]), 12)
    # The 2010 European Parliament interview: a plain link under the story, in the same style as the site's other arrow links
    interview_url = web(campaign["video_url"])
    interview = (f'\n            <a class="link-arrow link-arrow--out" href="{attr(interview_url)}" target="_blank" rel="noopener">'
                 f'{t(plain(campaign["video_link"]) or "Watch the interview")} {ARROW_UR}{NEWTAB}</a>') if interview_url else ""
    out += video_section(p["clips"], "clips", "bg-paper")     # Kate's TV clips, right under the heading; nothing is shown until she adds some
    out += f"""
    <!-- ═════════════ THE VISION AND THE RESULTS ═════════════ -->
    <section class="section bg-white" aria-labelledby="results-title">
      <div class="container">
        <div class="vision reveal">
          <p class="kicker">{t(results['kicker'])}</p>
          {opt('p', results['vision'], ' class="vision-text"')}
          {opt('p', results['intro'], ' class="vision-intro"')}
        </div>
        <h2 class="kicker reveal" id="results-title">{t(results['heading'])}</h2>
        <div class="stats stats--duo">
{stats}
        </div>
      </div>
    </section>
{survey_html}
    <!-- ═════════════ SEE ME SAVE ME ═════════════ -->
    <section class="section bg-dark on-dark" id="see-me-save-me" aria-labelledby="smsm-title">
      <div class="container smsm">
        <div class="reveal">
          <p class="kicker">{t(campaign['kicker'])}</p>
          <h2 id="smsm-title">{t(campaign['heading'])}</h2>
          <div class="prose" style="margin-top: 1.75rem">
            {body}{interview}
          </div>
          <div class="results">
            <p class="results-head">{t(campaign['achievements_heading'])}</p>
            <ul class="checklist">
{res_html}
            </ul>
          </div>
        </div>
        <figure class="framed reveal d2">
          <div class="framed-media"><img src="images/web/kate-nce-cover.webp" alt="Kate Cairns on the cover of New Civil Engineer magazine" width="1000" height="1370" loading="lazy"></div>
          {opt('figcaption', campaign['caption'])}
        </figure>
      </div>
    </section>

    <!-- ═════════════ AWARDS ═════════════ -->
    <section class="section bg-white" id="awards" aria-labelledby="awards-title">
      <div class="container">
        <div class="section-head reveal">
          <p class="kicker">{t(awards['kicker'])}</p>
          <h2 id="awards-title">{t(awards['heading'])}</h2>
        </div>
        <img class="awards-photo reveal" src="images/web/kate-princess-anne.webp" alt="Kate Cairns in conversation with HRH Princess Anne" width="2000" height="1333" loading="lazy">
        <div class="awards">
{aw_html}
        </div>
      </div>
    </section>
"""
    out += cta_band(p["cta"], "contact")
    out += footer(b, home)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  TESTIMONIALS
# ══════════════════════════════════════════════════════════════════════════════
def testimonials_page():
    b, home = "", "./"
    p = load("testimonials")
    seo, hero = p["seo"], p["hero"]
    out = head(b, seo["title"], seo["description"])
    out += header(b, "testimonials", home)
    out += page_hero(hero, actions(hero, "contact", "speaking#videos"),
                     ("kate-global-engineering-congress.webp", "Kate Cairns giving a keynote at the Global Engineering Congress", 1366, 768, "72% 40%"))
    cards, used = [], set()
    for item in p["testimonials"]["items"]:
        kind = plain(item["type"]) or "speaking"
        anchor = slug(item["name"]) or "testimonial"
        while anchor in used:
            anchor += "-2"
        used.add(anchor)
        role = f'<span class="quote-role">{t(item["role"])}</span>' if plain(item["role"]) else ""
        cards.append(f"""          <figure class="quote-card reveal" id="{anchor}">
            <span class="tc-cat">{t(TESTIMONIAL_TYPES.get(kind, kind.title()))}</span>
            <blockquote>{t(item['quote'])}</blockquote>
            <figcaption><span class="quote-name">{t(item['name'])}</span>{role}</figcaption>
          </figure>""")
    cards = "\n".join(cards)
    out += f"""
    <!-- ═════════════ ALL TESTIMONIALS ═════════════ -->
    <section class="section bg-paper" aria-label="Testimonials">
      <div class="container">
        <div class="quote-grid">
{cards}
        </div>
      </div>
    </section>
"""
    out += cta_band(p["cta"], "contact")
    out += footer(b, home)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  MEDIA
# ══════════════════════════════════════════════════════════════════════════════
def media_page():
    b, home = "", "./"
    p = load("media")
    seo, hero, feat, listen = p["seo"], p["hero"], p["featured"], p["listen"]
    out = head(b, seo["title"], seo["description"])
    out += header(b, "media", home)
    out += page_hero(hero, actions(hero, "contact", "speaking#podcasts"),
                     ("kate-nce-cover.webp", "Kate Cairns on the cover of New Civil Engineer magazine", 1000, 1370, "50% 30%"))
    out += logo_grid(p["featured_in"], "featured-in", "bg-white")
    has_clip = os.path.exists(os.path.join(ROOT, LISTEN_AUDIO)) and bool(plain(listen["title"]))
    cards = []
    for i, it in enumerate(feat["items"]):
        url = web(it["url"])
        if not url:
            continue
        meta = " · ".join(x for x in (plain(it["source"]), plain(it["date"])) if x)
        link_text = plain(it["link_text"]) or "Read more"
        cards.append(f"""          <li class="reveal d{i % 4 + 1}">
            <a class="feature-card" href="{attr(url)}" target="_blank" rel="noopener">
              <span class="feature-label">{t(it['label'])}</span>
              <span class="feature-meta">{t(meta)}</span>
              <h3>{t(it['title'])}</h3>
              <span class="feature-summary">{t(it['summary'])}</span>
              <span class="feature-link">{t(link_text)} {ARROW_UR}{NEWTAB}</span>
            </a>
          </li>""")
    groups = []
    for g, group in enumerate(p["groups"]):
        rows = []
        for m in group["items"]:
            url = web(m["url"])
            if not url:
                continue
            note = f"<small>{t(m['note'])}</small>" if plain(m["note"]) else ""
            rows.append(f"""            <li><a class="press-item" href="{attr(url)}" target="_blank" rel="noopener"><span class="press-source">{t(m['source'])}</span><span class="press-title">{t(m['title'])}{note}</span><span class="media-go">{ARROW_UR}{NEWTAB}</span></a></li>""")
        if rows:
            groups.append((g, group, "\n".join(rows)))
    jump = ([f'            <li><a href="#featured">{t(feat["kicker"])}</a></li>'] if cards else []) + \
           ([f'            <li><a href="#listen">{t(plain(listen["kicker"]) or "Listen")}</a></li>'] if has_clip else []) + \
           [f'            <li><a href="#group-{g}">{t(group["heading"])}</a></li>' for g, group, _ in groups]
    if len(jump) > 1:
        jump = "\n".join(jump)
        out += f"""
    <!-- ═════════════ JUMP LINKS ═════════════ -->
    <nav class="jump" aria-label="On this page">
      <div class="container">
        <ul>
{jump}
        </ul>
      </div>
    </nav>
"""
    if cards:
        cards = "\n".join(cards)
        out += f"""
    <!-- ═════════════ FEATURED ═════════════ -->
    <section class="section bg-white" id="featured" aria-labelledby="featured-title">
      <div class="container">
        <div class="section-head reveal">
          <p class="kicker">{t(feat['kicker'])}</p>
          <h2 id="featured-title">{t(feat['heading'])}</h2>
          {opt('p', feat['intro'])}
        </div>
        <ul class="featured">
{cards}
        </ul>
      </div>
    </section>
"""
    if has_clip:
        src, alt, w, h = LISTEN_PHOTO
        secs = int(LISTEN_SECONDS)
        length = f"{secs // 60}:{secs % 60:02d}"
        kicker = opt('p', listen['kicker'], ' class="kicker listen-kicker reveal"')
        out += f"""
    <!-- ═════════════ LISTEN: THE RADIO CLIP ═════════════ -->
    <section class="section bg-paper" id="listen" aria-labelledby="listen-title">
      <div class="container listen">
        {kicker}
        <div class="listen-card reveal d1">
          <div class="listen-photo">
            <img src="images/web/{src}" alt="{alt}" width="{w}" height="{h}" loading="lazy">
          </div>
          <div class="listen-body">
            <h2 class="listen-title" id="listen-title">{t(listen['title'])}</h2>
            {opt('p', listen['subtitle'], ' class="listen-sub"')}
            <audio id="listen-audio" controls preload="metadata" aria-label="{attr(plain(listen['title']))}">
              <source src="{LISTEN_AUDIO}" type="audio/mpeg">
              <a href="{LISTEN_AUDIO}">Download the clip (MP3)</a>
            </audio>
            <div class="player" hidden>
              <button class="player-toggle" type="button" aria-controls="listen-audio">{PLAY}{PAUSE}<span class="visually-hidden" data-label>Play the interview</span></button>
              <span class="player-time" data-current aria-hidden="true">0:00</span>
              <input class="player-seek" type="range" min="0" max="{LISTEN_SECONDS}" step="1" value="0" aria-label="Position in the interview" aria-valuetext="0:00 of {length}">
              <span class="player-time player-time--end" data-duration aria-hidden="true">{length}</span>
            </div>
          </div>
        </div>
      </div>
    </section>
"""
    for n, (g, group, rows) in enumerate(groups):
        bg = "bg-paper" if (n + has_clip) % 2 == 0 else "bg-white"   # after the paper Listen band, the groups start on white
        photo, figure = MEDIA_PHOTOS.get(plain(group["photo"])), ""
        if photo:
            src, alt, w, h = photo
            figure = f"""
          <figure class="media-photo">
            <img src="images/web/{src}" alt="{alt}" width="{w}" height="{h}" loading="lazy">
            {opt('figcaption', group['photo_caption'])}
          </figure>"""
        out += f"""
    <!-- ═════════════ {plain(group['heading']).upper()} ═════════════ -->
    <section class="section {bg}" id="group-{g}" aria-labelledby="media-{g}">
      <div class="container split">
        <div class="split-head reveal">
          <h2 id="media-{g}">{t(group['heading'])}</h2>
          {opt('p', group['intro'])}{figure}
        </div>
        <ul class="press-list reveal d1">
{rows}
        </ul>
      </div>
    </section>
"""
    out += cta_band(p["cta"], "contact")
    out += footer(b, home)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  CONTACT
# ══════════════════════════════════════════════════════════════════════════════
def contact_page():
    b, home = "", "./"
    p = load("contact")
    seo, form = p["seo"], p["form"]
    out = head(b, seo["title"], seo["description"])
    out += header(b, "contact", home)
    note = f'\n          <p class="hero-note reveal d2">{t(p["note"])}</p>' if plain(p["note"]) else ""
    options = "\n".join(f'                <option data-service="{attr(s["slug"])}">{t(service_label(s, " — "))}</option>' for s in SERVICES)
    guidance = plain(form["message_guidance"])
    hint = f'\n              <p class="field-hint" id="f-msg-hint">{t(guidance)}</p>' if guidance else ""
    described = ' aria-describedby="f-msg-hint"' if guidance else ""
    out += f"""
  <main id="main" tabindex="-1">

    <!-- ═════════════ CONTACT ═════════════ -->
    <section class="hero hero--page on-dark" aria-labelledby="page-title">
      <div class="container contact-grid">
        <div class="hero-text">
          <p class="kicker reveal">{t(p['kicker'])}</p>
          <h1 id="page-title" class="reveal d1">{t(p['heading'])}</h1>
          <p class="lede reveal d2">{tie_dash(t(p['intro']))}</p>{note}
          <div class="contact-direct reveal d3">
            <a href="mailto:{attr(EMAIL)}">{MAIL}{t(EMAIL)}</a>
            <a href="https://www.cairnsconsultancy.com">{GLOBE}www.cairnsconsultancy.com</a>
            <a href="{attr(LINKEDIN)}" target="_blank" rel="noopener">{LINKEDIN_ICON.replace('<svg ', '<svg class="fill" ')}Kate Cairns on LinkedIn</a>
          </div>
        </div>

        <div class="form-card reveal d2">
          <h2>{t(form['heading'])}</h2>
          {opt('p', form['intro'], ' class="form-intro"')}
          <form id="contactForm" class="form-grid" action="https://formspree.io/f/xbdvedll" method="POST">
            <input type="hidden" name="_subject" value="New enquiry via cairnsconsultancy.com">
            <div class="hp" aria-hidden="true">
              <label for="f-gotcha">Leave this field empty</label>
              <input type="text" id="f-gotcha" name="_gotcha" tabindex="-1" autocomplete="off">
            </div>
            <div class="field">
              <label for="f-name">Your name</label>
              <input type="text" id="f-name" name="name" placeholder="Jane Smith" autocomplete="name" required>
            </div>
            <div class="field">
              <label for="f-email">Email address</label>
              <input type="email" id="f-email" name="email" placeholder="jane@organisation.com" autocomplete="email" required>
            </div>
            <div class="field field--full">
              <label for="f-org">Organisation <span class="optional">(optional)</span></label>
              <input type="text" id="f-org" name="organisation" placeholder="Company / event name" autocomplete="organization">
            </div>
            <div class="field field--full">
              <label for="f-type">I'm interested in…</label>
              <select id="f-type" name="service">
                <option value="">Select a service</option>
{options}
                <option data-service="other">General / Other Enquiry</option>
              </select>
            </div>
            <div class="field field--full">
              <label for="f-msg">Tell me more <span class="optional">(optional)</span></label>{hint}
              <textarea id="f-msg" name="message"{described} placeholder="Briefly describe what you're working on — project, event date, audience…"></textarea>
            </div>
            <div class="field--full form-actions">
              <button type="submit" class="btn btn--primary">{t(form['button'])} {ARROW}</button>
              {opt('small', form['reply_note'])}
            </div>
            <p class="field--full form-privacy">Your details are only used to reply to your enquiry. See the <a href="privacy">privacy notice</a>.</p>
            <div class="field--full form-status" role="status" aria-live="polite" aria-atomic="true">
              <p class="form-success" id="form-success" tabindex="-1" hidden>✓ {t(form['thank_you'])}</p>
              <p class="form-error" id="form-error" tabindex="-1" hidden>Something went wrong, and your message has not been sent. Please email <a href="mailto:{attr(EMAIL)}">{t(EMAIL)}</a> directly.</p>
            </div>
          </form>
        </div>
      </div>
    </section>

  </main>
"""
    out += footer(b, home, float_cta=False)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  PRIVACY NOTICE
# ══════════════════════════════════════════════════════════════════════════════
def privacy_page():
    b, home = "", "./"
    p = load("privacy")
    seo = p["seo"]
    out = head(b, seo["title"], seo["description"])
    out += header(b, "privacy", home)
    updated = f'\n\n          <p class="updated">Last updated: {t(p["last_updated"])}</p>' if plain(p["last_updated"]) else ""
    out += f"""
  <main id="main" tabindex="-1">

    <!-- ═════════════ HERO ═════════════ -->
    <section class="hero hero--page on-dark" aria-labelledby="page-title">
      <div class="container">
        <div class="hero-text measure-left">
          <p class="kicker reveal">{t(p['kicker'])}</p>
          <h1 id="page-title" class="reveal d1">{t(p['heading'])}</h1>
          <p class="lede reveal d2">{t(p['intro'])}</p>
        </div>
      </div>
    </section>

    <!-- ═════════════ THE NOTICE ═════════════
         Keep this page true: if analytics, cookies, Adobe Fonts, video embeds or a mailing list are added, update it. -->
    <section class="section bg-white" aria-label="Privacy notice details">
      <div class="container">
        <div class="legal">
          {indent(rich(p['body']), 10)}{updated}
        </div>
      </div>
    </section>

  </main>
"""
    out += footer(b, home)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  404 (not edited in the CMS)
# ══════════════════════════════════════════════════════════════════════════════
def not_found_page():
    b, home = "/", "/"
    out = head(b, "Page not found · Cairns Consultancy", "Sorry, that page can't be found.",
               extra='  <meta name="robots" content="noindex">\n')
    out += header(b, "404", home)
    out += f"""
  <main id="main" tabindex="-1">
    <section class="hero hero--page on-dark" aria-labelledby="page-title">
      <div class="container">
        <div class="hero-text measure-left">
          <p class="kicker">Page not found</p>
          <h1 id="page-title">Sorry, that page can't be found.</h1>
          <p class="lede">It may have moved when the site was reorganised. Everything is still here — try one of these:</p>
          <div class="hero-actions">
            <a class="btn btn--accent" href="/">Go to the home page {ARROW}</a>
            <a class="link-arrow" href="/contact">Contact Kate {ARROW}</a>
          </div>
        </div>
      </div>
    </section>
  </main>
"""
    out += footer(b, home)
    return out


PAGES = {
    "index.html": home_page,
    "about.html": about_page,
    "services.html": services_page,
    "speaking.html": speaking_page,
    "impact.html": impact_page,
    "media.html": media_page,
    "testimonials.html": testimonials_page,
    "contact.html": contact_page,
    "privacy.html": privacy_page,
    "404.html": not_found_page,
}


def prepare_output():
    """Empties the output folder, but only one this script made (never the project itself)."""
    if OUT in (ROOT, os.path.dirname(ROOT), os.path.abspath(os.sep)) or ROOT.startswith(OUT + os.sep):
        sys.exit("build.py: refusing to write into " + OUT)
    if os.path.isdir(OUT) and os.listdir(OUT):
        if not os.path.exists(os.path.join(OUT, MARKER)):
            sys.exit("build.py: " + OUT + " has other files in it; choose an empty folder")
        shutil.rmtree(OUT)
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, MARKER), "w").close()


def prune_unused_images():
    """Leaves out of the published site any picture that no page, style sheet or script mentions.
    images/ also holds the full-size originals (20 MB and more each) that images/web/ is made from;
    they stay in the project but are not worth publishing. A file is kept if its name appears anywhere."""
    img_dir = os.path.join(OUT, "images")
    if not os.path.isdir(img_dir):
        return
    text = []
    for root, dirs, files in os.walk(OUT):
        if os.path.normpath(root) == os.path.normpath(img_dir):
            dirs[:] = []                                   # do not read the pictures themselves
        for name in files:
            if name.endswith((".html", ".css", ".js", ".json", ".xml", ".txt", ".webmanifest")):
                with open(os.path.join(root, name), encoding="utf-8", errors="ignore") as f:
                    text.append(f.read())
    text = "\n".join(text)
    dropped = 0
    for root, dirs, files in os.walk(img_dir, topdown=False):
        for name in files:
            if name not in text:
                dropped += os.path.getsize(os.path.join(root, name))
                os.remove(os.path.join(root, name))
        if root != img_dir and not os.listdir(root):
            os.rmdir(root)
    if dropped:
        print(f"left out {dropped / 1e6:.0f} MB of pictures that no page uses")


def main():
    pages = {name: fn() for name, fn in PAGES.items()}     # build everything first, then write
    prepare_output()
    for name, page in pages.items():
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(page)
        print(f"{name:14s} {len(page.splitlines()):5d} lines")
    for folder in STATIC:
        if os.path.isdir(os.path.join(ROOT, folder)):
            shutil.copytree(os.path.join(ROOT, folder), os.path.join(OUT, folder))
    prune_unused_images()
    print("site written to " + os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
