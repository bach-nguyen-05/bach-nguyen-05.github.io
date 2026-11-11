#!/usr/bin/env python3
"""Build the site pages from the plain-text files in content/.

    python3 build.py

Edit content/*.txt (and content/_layout.html for the sidebar/footer), run this,
then open index.html in a browser to preview. See content/README.md for syntax.
"""
import datetime, pathlib, re

ROOT = pathlib.Path(__file__).parent
CONTENT = ROOT / "content"
PAGES = [("index", "About", "about"), ("publications", "Publications", "publications"),
         ("projects", "Projects", "projects"), ("contact", "Contact", "contact")]


def inline(t):
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)

    def link(m):
        text, url = m.group(1), m.group(2)
        ext = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
        return f'<a href="{url}"{ext}>{text}</a>'
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, t)


def render(text, overrides=None):
    overrides = overrides or {}
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip("\n").split("\n")
        first = lines[0]
        if first.startswith("{{include "):
            name = first[len("{{include "):].rstrip("}").strip()
            out.append(overrides.get(name, (CONTENT / name).read_text()).strip())
        elif first.startswith("<"):                       # raw HTML passthrough
            out.append(block.strip())
        elif first.startswith("@project "):
            title, _, rest = first[len("@project "):].partition("|")
            tag, _, url = (x.strip() for x in rest.partition("|"))
            title = inline(title.strip())
            if url:
                ext = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
                title = f'<a href="{url}"{ext}>{title}</a>'
            desc = inline(" ".join(l.strip() for l in lines[1:]))
            tag_html = f'\n    <span class="tag">{tag}</span>' if tag else ""
            out.append(f'<div class="project-item">\n  <h3>\n    {title}{tag_html}\n'
                       f'  </h3>\n  <p>{desc}</p>\n</div>')
        elif re.match(r"#{1,3} ", first):
            n = len(first.split(" ")[0])
            out.append(f"<h{n}>{inline(first[n+1:])}</h{n}>")
        elif first.startswith("- "):
            items = []
            for l in lines:
                if l.startswith("- "):
                    items.append(l[2:].strip())
                else:
                    items[-1] += " " + l.strip()
            out.append("<ul>\n" + "\n".join(f"  <li>{inline(i)}</li>" for i in items) + "\n</ul>")
        elif first.startswith("> "):
            out.append(f'<p class="lead">{inline(" ".join(l.lstrip("> ") for l in lines))}</p>')
        elif first.startswith("button: "):
            label, _, url = first[len("button: "):].partition("|")
            out.append(f'<p><a class="btn" href="{url.strip()}" download target="_blank" '
                       f'rel="noopener"><i class="fa-solid fa-download"></i>{label.strip()}</a></p>')
        else:
            out.append(f"<p>{inline(' '.join(l.strip() for l in lines))}</p>")
    return "\n\n".join(out)


def build_page(slug, overrides=None):
    """Return the finished HTML for one page. `overrides` maps a content file
    name (e.g. "about.txt") to unsaved text, used by the editor's live preview."""
    overrides = overrides or {}
    read = lambda name: overrides.get(name, (CONTENT / name).read_text())
    source = next(src for s, _, src in PAGES if s == slug)
    src = read(f"{source}.txt")
    m = re.match(r"title:\s*(.+)\n", src)
    if not m:
        raise ValueError('the first line of the file must be "title: Page title"')
    title = m.group(1)
    body = src.split("\n", 1)[1]
    nav = "\n".join(
        f'        <a href="{s}.html"{" class=" + chr(34) + "is-active" + chr(34) if s == slug else ""}>{l}</a>'
        for s, l, _ in PAGES)
    content = "\n".join("      " + l if l else l for l in render(body, overrides).split("\n"))
    return (read("_layout.html").replace("{{title}}", title).replace("{{nav}}", nav)
            .replace("{{content}}", content)
            .replace("{{year}}", str(datetime.date.today().year)))


def build_all():
    for slug, _label, _src in PAGES:
        (ROOT / f"{slug}.html").write_text(build_page(slug))
        print("built", f"{slug}.html")


if __name__ == "__main__":
    build_all()
