#!/usr/bin/env python
"""Pagina Apps Store (index.html) trebuie să fie la zi cu readme/HISTORY.md.

`tb-gen-index` rulează doar la cerere (stage manual), așa că o intrare nouă în
`readme/HISTORY.md` poate ajunge în commit fără `static/description/index.html`
regenerat, iar Odoo Apps arată istoricul vechi. Hook-ul pică dacă prima versiune
din HISTORY.md diferă de prima versiune din tabul Versions al paginii.

Fără argumente verifică toate modulele din directorul curent (suitele exclud
`readme/*.md` la nivel global, deci hook-ul nu primește HISTORY.md ca fișier);
cu argumente verifică doar modulele fișierelor date. Paginile fără tab Versions
(scrise de mână, de exemplu la modulele retrase) sunt sărite.
"""

import re
import sys
from pathlib import Path

HISTORY_RE = re.compile(r"^#+\s*(\d+(?:\.\d+)+)", re.MULTILINE)
VERSIONS_TAB = 'id="tb-panel-versions"'
# Ambele șabloane tb-gen-index: `19.0.1.0.0 <span>(data)</span>` și `19.0.1.0.0 (data)`.
INDEX_RE = re.compile(r"<h2[^>]*>\s*(\d+(?:\.\d+)+)[\s<(]")

REGENERATE = (
    "pre-commit run tb-gen-readme --hook-stage manual --all-files && "
    "pre-commit run tb-gen-index --hook-stage manual --all-files"
)


def module_dirs(paths):
    if not paths:
        return sorted(p.parent for p in Path(".").glob("*/__manifest__.py"))
    return sorted({Path(Path(p).parts[0]) for p in paths if len(Path(p).parts) > 1})


def history_version(module):
    history = module / "readme" / "HISTORY.md"
    if not history.is_file():
        return None
    match = HISTORY_RE.search(history.read_text(encoding="utf-8"))
    return match.group(1) if match else None


def index_version(module):
    """Prima versiune din tabul Versions; "" dacă tabul nu are versiuni; None fără tab."""
    index = module / "static" / "description" / "index.html"
    if not index.is_file():
        return None
    html = index.read_text(encoding="utf-8")
    pos = html.find(VERSIONS_TAB)
    if pos < 0:
        return None
    match = INDEX_RE.search(html, pos)
    return match.group(1) if match else ""


def check(module):
    history = history_version(module)
    page = index_version(module)
    if history is None or page is None or history == page:
        return None
    return f"{module}: HISTORY.md {history}, index.html {page or 'fără versiuni'}"


def main(argv):
    errors = [err for err in map(check, module_dirs(argv)) if err]
    if not errors:
        return 0
    sys.stdout.write("Pagina Apps Store (index.html) e în urma readme/HISTORY.md:\n")
    for err in errors:
        sys.stdout.write(f"  {err}\n")
    sys.stdout.write(f"Regenerează: {REGENERATE}\n")
    return 1


def cli():
    sys.exit(main(sys.argv[1:]))


if __name__ == "__main__":
    cli()
