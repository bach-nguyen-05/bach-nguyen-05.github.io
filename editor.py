#!/usr/bin/env python3
"""Local visual editor for the site text.  Run:  python3 editor.py

Opens http://localhost:8765 with a file picker, a text box and a live preview.
Save (Ctrl+S) writes the file in content/ and rebuilds the site pages.
Only listens on this computer. Standard library only, nothing to install.
"""
import http.server
import json
import pathlib
import sys
import webbrowser
from urllib.parse import urlparse, parse_qs

import build

ROOT = pathlib.Path(__file__).parent.resolve()
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765

# file in content/  ->  (label in the picker, page used for the preview)
FILES = {
    "about.txt": ("About Me page", "index"),
    "projects.txt": ("Projects page", "projects"),
    "contact.txt": ("Contact page", "contact"),
    "publications.txt": ("Publications page intro", "publications"),
    "_publications.html": ("Paper list (authors, venues)", "publications"),
    "_layout.html": ("Sidebar, nav and footer", "index"),
}

PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Site editor</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font: 14px/1.4 system-ui, sans-serif; height: 100vh; display: flex; flex-direction: column; color: #222; }
  header { display: flex; align-items: center; gap: 10px; padding: 8px 14px; background: #1f2937; color: #fff; }
  header h1 { font-size: 15px; margin: 0 12px 0 0; font-weight: 600; }
  header .spacer { flex: 1; }
  button { font: inherit; border: 1px solid #cbd5e1; background: #fff; border-radius: 5px; padding: 4px 10px; cursor: pointer; }
  button:hover { background: #f1f5f9; }
  button.primary { background: #2563eb; color: #fff; border-color: #2563eb; }
  button.primary:hover { background: #1d4ed8; }
  button:disabled { opacity: .5; cursor: default; }
  #status { font-size: 13px; color: #cbd5e1; min-width: 150px; text-align: right; }
  #status.dirty { color: #fbbf24; } #status.ok { color: #86efac; } #status.err { color: #fca5a5; }
  main { flex: 1; display: grid; grid-template-columns: 200px minmax(320px, 1fr) minmax(320px, 1.3fr); min-height: 0; }
  nav { background: #f1f5f9; border-right: 1px solid #e2e8f0; padding: 8px; overflow: auto; }
  nav button { display: block; width: 100%; text-align: left; margin-bottom: 4px; border-color: transparent; background: transparent; padding: 7px 9px; }
  nav button:hover { background: #e2e8f0; }
  nav button.active { background: #fff; border-color: #cbd5e1; font-weight: 600; }
  nav small { display: block; font-weight: 400; color: #64748b; font-size: 11px; }
  .pane { display: flex; flex-direction: column; min-height: 0; border-right: 1px solid #e2e8f0; }
  .toolbar { padding: 6px 8px; border-bottom: 1px solid #e2e8f0; display: flex; gap: 6px; flex-wrap: wrap; align-items: center; background: #fafafa; }
  .toolbar span { color: #64748b; font-size: 12px; margin-left: auto; }
  textarea { flex: 1; width: 100%; border: 0; padding: 12px; resize: none; outline: none; font: 13.5px/1.55 ui-monospace, Menlo, Consolas, monospace; tab-size: 2; }
  iframe { flex: 1; width: 100%; border: 0; background: #fff; }
  .help { padding: 8px 12px; font-size: 12px; color: #475569; border-top: 1px solid #e2e8f0; background: #fafafa; max-height: 28%; overflow: auto; }
  .help code { background: #e2e8f0; border-radius: 3px; padding: 0 3px; }
</style></head>
<body>
<header>
  <h1>Site editor</h1>
  <button class="primary" id="save" title="Ctrl+S">Save &amp; rebuild</button>
  <span class="spacer"></span><span id="status">Loading&hellip;</span>
</header>
<main>
  <nav id="files"></nav>
  <div class="pane">
    <div class="toolbar">
      <button data-wrap="**" title="Ctrl+B"><b>B</b></button>
      <button data-wrap="*" title="Ctrl+I"><i>I</i></button>
      <button id="link" title="Ctrl+K">Link</button>
      <span id="fname"></span>
    </div>
    <textarea id="text" spellcheck="true" disabled></textarea>
    <div class="help" id="help"></div>
  </div>
  <div class="pane" style="border-right:0">
    <div class="toolbar">Live preview <span>updates as you type; links open in a new tab</span></div>
    <iframe id="preview"></iframe>
  </div>
</main>
<script>
const $ = id => document.getElementById(id);
const ta = $('text'), statusEl = $('status');
let files = {}, current = null, dirty = false, timer = null, token = 0;

const HELP_TXT = `<b>Syntax:</b> <code># Heading</code> <code>## Section</code> &middot; <code>**bold**</code> <code>*italic*</code> <code>[text](url)</code> &middot; <code>- bullet</code> &middot; <code>&gt; intro paragraph</code> &middot; blank line between blocks.<br>
<b>Project card:</b> <code>@project Title | Tag | link</code> then the description on the next line(s). Leave the link empty for none.<br>
<code>{{include _publications.html}}</code> inserts the paper list.`;
const HELP_HTML = `This file is HTML. Keep the tags, change the text between them. Each author list is in the <code>pub__authors</code> line; <code>&lt;strong&gt;</code> highlights your name.`;

function setStatus(msg, cls) { statusEl.textContent = msg; statusEl.className = cls || ''; }
function markDirty(d) { dirty = d; if (d) setStatus('Unsaved changes', 'dirty'); }

async function api(path, body) {
  const r = await fetch(path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  if (!r.ok) throw new Error(await r.text());
  return r;
}

async function open_(name) {
  if (dirty && !confirm('Discard unsaved changes to ' + current + '?')) return;
  current = name;
  ta.value = await (await api('/api/file?name=' + encodeURIComponent(name))).text();
  ta.disabled = false; dirty = false; setStatus('Loaded', 'ok');
  $('fname').textContent = 'content/' + name;
  $('help').innerHTML = name.endsWith('.txt') ? HELP_TXT : HELP_HTML;
  document.querySelectorAll('#files button').forEach(b => b.classList.toggle('active', b.dataset.name === name));
  preview();
}

function preview() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    const my = ++token;
    try {
      const html = await (await api('/api/preview', {name: current, text: ta.value})).text();
      if (my !== token) return;
      const f = $('preview'), y = f.contentWindow ? f.contentWindow.scrollY : 0;
      f.onload = () => { try { f.contentWindow.scrollTo(0, y); } catch (e) {} };
      f.srcdoc = html;
    } catch (e) { setStatus('Preview error: ' + e.message.slice(0, 60), 'err'); }
  }, 350);
}

async function save() {
  if (!current) return;
  try {
    await api('/api/save', {name: current, text: ta.value});
    dirty = false; setStatus('Saved & rebuilt ' + new Date().toLocaleTimeString(), 'ok');
  } catch (e) { setStatus('Save failed: ' + e.message.slice(0, 60), 'err'); }
}

function wrap(mark) {
  const s = ta.selectionStart, e = ta.selectionEnd, sel = ta.value.slice(s, e) || 'text';
  ta.setRangeText(mark + sel + mark, s, e, 'select'); ta.focus(); ta.dispatchEvent(new Event('input'));
}
function link() {
  const url = prompt('Link URL:', 'https://'); if (!url) return;
  const s = ta.selectionStart, e = ta.selectionEnd, sel = ta.value.slice(s, e) || 'link text';
  ta.setRangeText('[' + sel + '](' + url + ')', s, e, 'end'); ta.focus(); ta.dispatchEvent(new Event('input'));
}

ta.addEventListener('input', () => { markDirty(true); preview(); });
document.querySelectorAll('[data-wrap]').forEach(b => b.onclick = () => wrap(b.dataset.wrap));
$('link').onclick = link; $('save').onclick = save;
document.addEventListener('keydown', e => {
  if (!(e.ctrlKey || e.metaKey)) return;
  const k = e.key.toLowerCase();
  if (k === 's') { e.preventDefault(); save(); }
  else if (document.activeElement === ta && k === 'b') { e.preventDefault(); wrap('**'); }
  else if (document.activeElement === ta && k === 'i') { e.preventDefault(); wrap('*'); }
  else if (document.activeElement === ta && k === 'k') { e.preventDefault(); link(); }
});
window.addEventListener('beforeunload', e => { if (dirty) { e.preventDefault(); e.returnValue = ''; } });

(async () => {
  files = await (await api('/api/files')).json();
  for (const [name, label] of Object.entries(files)) {
    const b = document.createElement('button'); b.dataset.name = name;
    b.innerHTML = label + '<small>' + name + '</small>'; b.onclick = () => open_(name);
    $('files').appendChild(b);
  }
  open_(Object.keys(files)[0]);
})();
</script></body></html>
"""


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):  # keep the terminal quiet
        pass

    # --- helpers
    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("localhost", "127.0.0.1")

    def _send(self, code, body, ctype="text/plain; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _name(self, name):
        if name not in FILES:
            raise ValueError("unknown file")
        return name

    # --- routes
    def do_GET(self):
        if not self._host_ok():
            return self._send(403, "forbidden")
        url = urlparse(self.path)
        if url.path == "/editor" or url.path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if url.path == "/api/files":
            return self._send(200, json.dumps({n: v[0] for n, v in FILES.items()}), "application/json")
        if url.path == "/api/file":
            try:
                name = self._name(parse_qs(url.query).get("name", [""])[0])
            except ValueError as e:
                return self._send(400, str(e))
            return self._send(200, (build.CONTENT / name).read_text())
        super().do_GET()  # static files: styles/, images, built pages

    def do_POST(self):
        if not self._host_ok() or urlparse(self.headers.get("Origin") or "http://localhost").hostname not in ("localhost", "127.0.0.1"):
            return self._send(403, "forbidden")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            name, text = self._name(body["name"]), body["text"]
            if self.path == "/api/preview":
                html = build.build_page(FILES[name][1], {name: text})
                html = html.replace("<head>", '<head>\n  <base href="/" target="_blank">', 1)
                return self._send(200, html, "text/html; charset=utf-8")
            if self.path == "/api/save":
                (build.CONTENT / name).write_text(text if text.endswith("\n") else text + "\n")
                build.build_all()
                return self._send(200, "ok")
            return self._send(404, "not found")
        except Exception as e:  # bad syntax, missing title line, etc.
            return self._send(400, f"{type(e).__name__}: {e}")


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://localhost:{PORT}/"
    print(f"Editor running at {url}   (Ctrl+C to stop)")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
