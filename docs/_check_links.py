"""Fail if a page under SITE/docs links to a file or heading that is not in SITE."""
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class Page(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.links, self.ids = [], set()
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.ids.add(attrs.get("id"))
        self.links += [attrs[k] for k in ("href", "src") if attrs.get(k)]


site = Path(sys.argv[1]).resolve()
pages = {p: Page(p) for p in (site / "docs").rglob("*.html")}
broken = []
for path, page in pages.items():
    for link in page.links:
        url = urlsplit(link)
        if url.scheme or url.netloc:
            continue
        target = (path.parent / unquote(url.path)).resolve() if url.path else path
        if target.is_dir():
            target /= "index.html"
        if not target.exists() or (url.fragment and target in pages
                                   and unquote(url.fragment) not in pages[target].ids):
            broken.append(f"{path.relative_to(site)}: {link}")
if broken:
    sys.exit("Broken links:\n" + "\n".join(sorted(set(broken))))
print(f"{len(pages)} pages, every link within the site works")
