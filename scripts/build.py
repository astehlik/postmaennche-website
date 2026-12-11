"""Copies public/ to dist/, renders the app's docs into dist/docs/ and fills in the app link and the imprint."""

import hashlib
import html
import json
import os
import posixpath
import re
import shutil
import urllib.request
from pathlib import Path

import markdown
from markdown.extensions import Extension
from markdown.treeprocessors import Treeprocessor

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
DIST = ROOT / "dist"
REPO = "astehlik/postmaennche"

# Pages for users and operators; the docs for contributors stay on GitHub.
DOCS = ["local-bridge", "security", "deployment"]

DELTA_CHAT = '<a href="https://delta.chat" rel="noopener noreferrer">Delta Chat</a>'

# The docs exist in English; the German pages frame them in German so the rest of the site stays German.
TEXTS = {
    "en": {
        "home": "Postmännche, home",
        "how": "How it works",
        "selfhost": "Self-host",
        "docs": "Docs",
        "open": "Open chat",
        "language": "Language",
        "imprint": "Imprint",
        "privacy": "Privacy",
        "footer": f"An independent project, not affiliated with {DELTA_CHAT}. Made in Hesse with Ebbelwoi and WebAssembly.",
        "english_only": "",
        "release": "From release {ref}",
        "main": "From the main branch",
        "github": "View on GitHub",
        "development": 'Building and testing Postmännche: <a href="{url}" rel="noopener noreferrer">development docs on GitHub</a>.',
        "overview": "The documentation of Postmännche.",
        "local-bridge": "Run the bridge on your own computer to reach chatmail relays a server’s bridge does not support.",
        "security": "What Postmännche encrypts, what the bridge sees, and how to check which build a server delivers.",
        "deployment": "Run Postmännche with Docker behind a reverse proxy, next to a chatmail relay and with invites.",
    },
    "de": {
        "home": "Postmännche, Startseite",
        "how": "So funktioniert’s",
        "selfhost": "Selbst betreiben",
        "docs": "Doku",
        "open": "Zum Chat",
        "language": "Sprache",
        "imprint": "Impressum",
        "privacy": "Datenschutz",
        "footer": f"Ein unabhängiges Projekt, ohne Verbindung zu {DELTA_CHAT}. Gemacht in Hessen, mit Ebbelwoi und WebAssembly.",
        "english_only": "Die Doku gibt es zurzeit nur auf Englisch.",
        "release": "Aus Release {ref}",
        "main": "Aus dem main-Branch",
        "github": "Auf GitHub ansehen",
        "development": 'Bauen und testen: <a href="{url}" rel="noopener noreferrer">Entwickler-Doku auf GitHub</a> (Englisch).',
        "overview": "Die Dokumentation zum Postmännche.",
        "local-bridge": "Starte die Bridge auf deinem eigenen Computer, um Chatmail-Relays zu erreichen, die die Bridge eines Servers nicht unterstützt.",
        "security": "Was des Postmännche verschlüsselt, was die Bridge sieht und wie du prüfst, welchen Build ein Server ausliefert.",
        "deployment": "Des Postmännche mit Docker hinter einem Reverse Proxy betreiben, neben einem Chatmail-Relay und mit Einladungen.",
    },
}

app_url = os.environ.get("APP_URL", "").strip()
if not app_url:
    raise SystemExit("APP_URL is not set")
address = os.environ.get("IMPRINT_ADDRESS", "").strip()


def fetch(url, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=30) as res:
        return res.read().decode("utf-8")


def docs_source():
    """The docs of the latest release, or with DOCS_DIR those of a local checkout."""
    local = os.environ.get("DOCS_DIR")
    if local:
        return "main", {name: Path(local, f"{name}.md").read_text(encoding="utf-8") for name in DOCS}
    # Anonymous API requests from shared CI runners run into GitHub's rate limit.
    token = os.environ.get("GITHUB_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    tag = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest", headers))["tag_name"]
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise SystemExit(f"unexpected release tag {tag!r}")
    raw = f"https://raw.githubusercontent.com/{REPO}/{tag}/docs"
    return tag, {name: fetch(f"{raw}/{name}.md") for name in DOCS}


class Links(Treeprocessor):
    """Links between the rendered docs stay on this site, other files of the repository go to GitHub."""

    def __init__(self, md, ref):
        super().__init__(md)
        self.ref = ref

    def run(self, root):
        for a in root.iter("a"):
            href = a.get("href", "")
            if re.match(r"[a-z]+:", href):
                a.set("rel", "noopener noreferrer")
                continue
            path, _, fragment = href.partition("#")
            if not path:
                continue
            anchor = f"#{fragment}" if fragment else ""
            target = posixpath.normpath(posixpath.join("docs", path))
            name = target.removeprefix("docs/").removesuffix(".md")
            if name in DOCS and target == f"docs/{name}.md":
                a.set("href", name + anchor)
            else:
                a.set("href", f"https://github.com/{REPO}/blob/{self.ref}/{target}{anchor}")
                a.set("rel", "noopener noreferrer")


class LinkExtension(Extension):
    def __init__(self, ref):
        super().__init__()
        self.ref = ref

    def extendMarkdown(self, md):
        md.treeprocessors.register(Links(md, self.ref), "postmaennche-links", 0)


def render(text, ref):
    return markdown.markdown(text, extensions=["tables", "fenced_code", "toc", LinkExtension(ref)])


def lang_switch(lang, name):
    """The other language's version of this page, like the switch on the other pages."""
    path = "" if name == "index" else name
    items = []
    for other, label in (("de", "Deutsch"), ("en", "English")):
        if other == lang:
            items.append(f'<span aria-current="page" lang="{other}" title="{label}">{other.upper()}</span>')
        else:
            items.append(
                f'<a href="../../{other}/docs/{path}" hreflang="{other}" lang="{other}" aria-label="{label}">'
                f"{other.upper()}</a>"
            )
    return "".join(items)


def write_doc(template, lang, name, title, kicker, description, content):
    t = TEXTS[lang]
    page = template
    for key in ("home", "how", "selfhost", "docs", "open", "language", "imprint", "privacy"):
        page = page.replace(f"@L_{key.upper()}@", html.escape(t[key]))
    page = (
        page.replace("@L_FOOTER@", t["footer"])
        .replace("@LANG_SWITCH@", lang_switch(lang, name))
        .replace("@CONTENT_LANG@", lang if name == "index" else "en")
        .replace("@LANG@", lang)
        .replace("@TITLE@", html.escape(title))
        .replace("@KICKER@", kicker)
        .replace("@DESCRIPTION@", html.escape(description))
        .replace("@CONTENT@", content)
    )
    (DIST / lang / "docs" / f"{name}.html").write_text(page, encoding="utf-8")


def build_docs():
    ref, sources = docs_source()
    template = (ROOT / "templates" / "doc.html").read_text(encoding="utf-8")
    docs = {}
    for name in DOCS:
        title, _, body = sources[name].partition("\n")
        if not title.startswith("# "):
            raise SystemExit(f"docs/{name}.md does not start with a title")
        docs[name] = title.removeprefix("# ").strip(), render(body, ref)
    for lang, t in TEXTS.items():
        (DIST / lang / "docs").mkdir()
        origin = t["release"].format(ref=ref) if ref != "main" else t["main"]
        note = f'<p class="doc-note">{t["english_only"]}</p>\n' if t["english_only"] else ""
        cards = []
        for name, (title, body) in docs.items():
            source = f"https://github.com/{REPO}/blob/{ref}/docs/{name}.md"
            content = (
                f'<div lang="en">\n{body}\n</div>\n<p class="doc-source">{origin} · '
                f'<a href="{source}" rel="noopener noreferrer">{t["github"]}</a></p>'
            )
            kicker = f'<a href="./">{t["docs"]}</a>'
            write_doc(template, lang, name, title, kicker, t[name], content)
            cards.append(
                f'<li><a href="{name}"><strong lang="en">{html.escape(title)}</strong>'
                f"<span>{html.escape(t[name])}</span></a></li>"
            )
        development = t["development"].format(url=f"https://github.com/{REPO}/blob/{ref}/docs/development.md")
        index = (
            f'{note}<ul class="doc-list">\n' + "\n".join(cards) + f'\n</ul>\n<p class="doc-source">{development}</p>'
        )
        write_doc(template, lang, "index", t["docs"], "Gut zu wisse", t["overview"], index)


def versioned(match):
    """Adds the file's hash to its URL, so browsers load a changed file instead of a cached one."""
    digest = hashlib.sha256((DIST / "landing" / match[2].split("landing/", 1)[1]).read_bytes()).hexdigest()
    return f'{match[1]}?v={digest[:12]}"'


shutil.rmtree(DIST, ignore_errors=True)
shutil.copytree(PUBLIC, DIST)
build_docs()

for page in DIST.glob("*/**/*.html"):
    if page.name == "legal.html" and not address:
        page.unlink()
        continue
    legal = "legal" if page.parent.parent == DIST else "../legal"
    text = page.read_text(encoding="utf-8")
    text = text.replace('href="../app/"', f'href="{html.escape(app_url)}"')
    text = re.sub(r'((?:href|src)="((?:\.\./)+landing/[^"?#]+))"', versioned, text)
    # Without an address there is no imprint page, and empty links are hidden by the stylesheet.
    text = text.replace('href="@IMPRINT_URL@"', f'href="{legal}#imprint"' if address else 'href=""')
    text = text.replace('href="@PRIVACY_URL@"', f'href="{legal}#privacy"' if address else 'href=""')
    text = text.replace("@IMPRINT_ADDRESS@", html.escape(address))
    if "@IMPRINT" in text or "@PRIVACY" in text or re.search(r"@L_[A-Z]+@", text):
        raise SystemExit(f"{page} has a placeholder left")
    page.write_text(text, encoding="utf-8")
