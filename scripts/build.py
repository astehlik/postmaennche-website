"""Copies public/ to dist/ and fills in the link to the web client and the imprint address."""

import html
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
DIST = ROOT / "dist"

app_url = os.environ.get("APP_URL", "").strip()
if not app_url:
    raise SystemExit("APP_URL is not set")
address = os.environ.get("IMPRINT_ADDRESS", "").strip()

shutil.rmtree(DIST, ignore_errors=True)
shutil.copytree(PUBLIC, DIST)

for page in DIST.glob("*/*.html"):
    if page.name == "legal.html" and not address:
        page.unlink()
        continue
    text = page.read_text(encoding="utf-8")
    text = text.replace('href="../app/"', f'href="{html.escape(app_url)}"')
    # Without an address there is no imprint page, and empty links are hidden by the stylesheet.
    text = text.replace('href="@IMPRINT_URL@"', 'href="legal#imprint"' if address else 'href=""')
    text = text.replace('href="@PRIVACY_URL@"', 'href="legal#privacy"' if address else 'href=""')
    text = text.replace("@IMPRINT_ADDRESS@", html.escape(address))
    if "@IMPRINT" in text or "@PRIVACY" in text:
        raise SystemExit(f"{page} has a placeholder left")
    page.write_text(text, encoding="utf-8")
