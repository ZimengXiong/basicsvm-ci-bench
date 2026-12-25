import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.anchors = set()
        self.links = []
        self.assets = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        line = self.getpos()[0]
        if attrs.get("id"):
            self.anchors.add(attrs["id"])
        if tag == "a":
            if attrs.get("name"):
                self.anchors.add(attrs["name"])
            if attrs.get("href"):
                self.links.append((line, attrs["href"]))
        elif tag == "link" and attrs.get("href"):
            self.assets.append((line, attrs["href"]))
        elif tag in ("audio", "embed", "iframe", "img", "script", "source", "video"):
            for name in ("src", "poster"):
                if attrs.get(name):
                    self.assets.append((line, attrs[name]))


def is_external(href):
    parts = urlsplit(href)
    return bool(parts.scheme or parts.netloc)


root = Path(sys.argv[1]).resolve()
pages = {
    path.relative_to(root).as_posix(): Page(path.read_text(encoding="utf-8"))
    for path in root.rglob("*.html")
}
if not pages:
    sys.exit(f"No HTML pages in {root}")

problems = []
checked = 0
for filename, page in sorted(pages.items()):
    route = "/" + re.sub(r"(^|/)index\.html$", r"\1", filename)
    clean_route = route.removesuffix(".html").rstrip("/") or "/"
    for line, href in page.links:
        if is_external(href):
            continue
        link = urlsplit(urljoin(route, href))
        target = unquote(link.path.lstrip("/"))
        candidates = (target, f"{target}.html", f"{target.rstrip('/')}/index.html".lstrip("/"))
        target_page = next((pages[path] for path in candidates if path in pages), None)
        if target_page is None:
            if not (root / target).is_file():
                problems.append(f"{filename}:{line}: missing page or file {href}")
        elif link.fragment and unquote(link.fragment) not in target_page.anchors:
            problems.append(f"{filename}:{line}: missing anchor {href}")
    for line, src in page.assets:
        if is_external(src):
            continue
        checked += 1
        for base in {route, clean_route}:
            target = unquote(urlsplit(urljoin(base, src)).path.lstrip("/"))
            if not (root / target).is_file():
                problems.append(f"{filename}:{line}: missing asset {src} from {base}")

simulator = root / "fpga-simulator"
for script in sorted(simulator.glob("*.js")):
    source = script.read_text(encoding="utf-8")
    relative = script.relative_to(root).as_posix()
    modules = re.findall(r"\bfrom\s*['\"](\.{1,2}/[^'\"]+)", source)
    modules += re.findall(r"\bimport\s*\(?\s*['\"](\.{1,2}/[^'\"]+)", source)
    for module in modules:
        checked += 1
        if not (script.parent / module).is_file():
            problems.append(f"{relative}: missing module {module}")
    for worker in re.findall(r"new Worker\(\s*['\"]([^'\"]+)", source):
        checked += 1
        for base in ("/fpga-simulator", "/fpga-simulator/"):
            target = urljoin(base, worker).lstrip("/")
            if not (root / target).is_file():
                problems.append(f"{relative}: missing worker {worker} from {base}")
    for asset in re.findall(r"['\"`](/(?:fpga-simulator|images|videos)/[\w./-]+\.\w+)['\"`]", source):
        checked += 1
        if not (root / asset.lstrip("/")).is_file():
            problems.append(f"{relative}: missing asset {asset}")

if problems:
    sys.exit("\n".join(problems))
print(f"Checked links in {len(pages)} pages and {checked} asset references.")
