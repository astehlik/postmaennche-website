"""Copies public/ to dist/, renders the app's docs into dist/docs/ and fills in the app link and the imprint."""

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
DOCS = {
    "local-bridge": "Run the bridge on your own computer to reach chatmail servers the server’s bridge does not.",
    "security": "What Postmännche encrypts, what the bridge sees, and how to check which build a server delivers.",
    "deployment": "Run Postmännche with Docker behind a reverse proxy, next to a chatmail relay and with invites.",
}

app_url = os.environ.get("APP_URL", "").strip()
if not app_url:
    raise SystemExit("APP_URL is not set")
address = os.environ.get("IMPRINT_ADDRESS", "").strip()


def fetch(url):
    with urllib.request.urlopen(url, timeout=30) as res:
        return res.read().decode("utf-8")


def docs_source():
    """The docs of the latest release, or with DOCS_DIR those of a local checkout."""
    local = os.environ.get("DOCS_DIR")
    if local:
        return "main", {name: Path(local, f"{name}.md").read_text(encoding="utf-8") for name in DOCS}
    tag = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest"))["tag_name"]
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


def write_doc(template, name, title, kicker, description, content):
    page = (
        template.replace("@TITLE@", html.escape(title))
        .replace("@KICKER@", kicker)
        .replace("@DESCRIPTION@", html.escape(description))
        .replace("@CONTENT@", content)
    )
    (DIST / "docs" / f"{name}.html").write_text(page, encoding="utf-8")


def build_docs():
    ref, sources = docs_source()
    template = (ROOT / "templates" / "doc.html").read_text(encoding="utf-8")
    (DIST / "docs").mkdir()
    origin = f"From release {ref}" if ref != "main" else "From the main branch"
    cards = []
    for name, description in DOCS.items():
        title, _, body = sources[name].partition("\n")
        if not title.startswith("# "):
            raise SystemExit(f"docs/{name}.md does not start with a title")
        title = title.removeprefix("# ").strip()
        source = f"https://github.com/{REPO}/blob/{ref}/docs/{name}.md"
        content = render(body, ref) + (
            f'\n<p class="doc-source">{origin} · <a href="{source}" rel="noopener noreferrer">View on GitHub</a></p>'
        )
        write_doc(template, name, title, f'<a href="./">Docs</a> · {html.escape(ref)}', description, content)
        cards.append(
            f'<li><a href="{name}"><strong>{html.escape(title)}</strong><span>{html.escape(description)}</span></a></li>'
        )
    development = f"https://github.com/{REPO}/blob/{ref}/docs/development.md"
    index = (
        '<ul class="doc-list">\n'
        + "\n".join(cards)
        + f'\n</ul>\n<p class="doc-source">Building and testing Postmännche: <a href="{development}"'
        ' rel="noopener noreferrer">development docs on GitHub</a>.</p>'
    )
    write_doc(template, "index", "Docs", "Gut zu wisse", "The documentation of Postmännche.", index)


shutil.rmtree(DIST, ignore_errors=True)
shutil.copytree(PUBLIC, DIST)
build_docs()

for page in DIST.glob("*/*.html"):
    if page.name == "legal.html" and not address:
        page.unlink()
        continue
    # The docs are in English and link the English imprint.
    legal = "legal" if page.parent.name in ("de", "en") else "../en/legal"
    text = page.read_text(encoding="utf-8")
    text = text.replace('href="../app/"', f'href="{html.escape(app_url)}"')
    # Without an address there is no imprint page, and empty links are hidden by the stylesheet.
    text = text.replace('href="@IMPRINT_URL@"', f'href="{legal}#imprint"' if address else 'href=""')
    text = text.replace('href="@PRIVACY_URL@"', f'href="{legal}#privacy"' if address else 'href=""')
    text = text.replace("@IMPRINT_ADDRESS@", html.escape(address))
    if "@IMPRINT" in text or "@PRIVACY" in text:
        raise SystemExit(f"{page} has a placeholder left")
    page.write_text(text, encoding="utf-8")
