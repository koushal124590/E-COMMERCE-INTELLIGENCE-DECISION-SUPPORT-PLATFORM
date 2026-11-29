"""Export this dashboard with its artwork, modules, styles and snapshots in one HTML file."""
import argparse
import base64
import gzip
import json
import mimetypes
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent / "static"


def inline_asset(name):
    media = mimetypes.guess_type(name)[0] or "application/octet-stream"
    return f"data:{media};base64," + base64.b64encode((STATIC / name).read_bytes()).decode()


def export(target, edition="studio"):
    entry = "index.html" if edition == "workspace" else "studio-live.html"
    html = (STATIC / entry).read_text(encoding="utf-8")
    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', lambda m: "<style>\n" +
                  (STATIC / m[1]).read_text(encoding="utf-8") + "\n</style>", html)
    bundle = {}
    embedded = """
export async function snapshot(name) {
  if (!files.has(name)) {
    const block = document.getElementById('snapshot-' + name);
    if (!block) throw Error('Missing saved dataset: ' + name);
    const bytes = Uint8Array.from(atob(block.textContent), c => c.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    files.set(name, new Response(stream).json().catch(error => { files.delete(name); throw error; }));
  }
  return files.get(name);
}
"""
    def include(name):
        if name in bundle:
            return
        source = (STATIC / name).read_text(encoding="utf-8")
        if name == "data.js":
            start = source.index("export function snapshot(")
            source = source[:start] + embedded + source[source.index("export const apiOrigin", start):]
            source = source.replace("const start=performance.now();", "if(location.protocol==='file:'){connection.checked=new Date();return} const start=performance.now();")
        def dependency(match):
            module = match[1]
            include(module)
            return "from 'ecomiq/" + module + "'"
        source = re.sub(r"from '\./([^']+\.js)'", dependency, source)
        source = re.sub(r"assets/[a-zA-Z0-9_-]+\.(?:svg|webp)", lambda m: inline_asset(m[0]), source)
        bundle[name] = "data:text/javascript;base64," + base64.b64encode(source.encode()).decode()

    include("app.js")
    html = re.sub(r"assets/[a-zA-Z0-9_-]+\.(?:svg|webp)", lambda m: inline_asset(m[0]), html)
    blocks = []
    for file in sorted((STATIC / "data").glob("*.json")):
        data = base64.b64encode(gzip.compress(file.read_bytes(), mtime=0)).decode()
        blocks.append(f'<script type="application/octet-stream" id="snapshot-{file.stem}">{data}</script>')
    imports = json.dumps({"imports": {"ecomiq/" + name: uri for name, uri in bundle.items()}})
    if edition == "workspace":
        from plotly.offline import get_plotlyjs

        report_dir = STATIC.parent.parent / "powerbi" / "reports"
        for kind, name in [("pdf", "EcomIQ_Executive_Report.pdf"), ("html", "EcomIQ_Management_Report.html")]:
            payload = (report_dir / name).read_bytes()
            if kind == "html":
                page = payload.decode("utf-8")
                page = re.sub(r'<script[^>]+src="https://cdn\.plot\.ly/[^"]+"[^>]*>\s*</script>',
                              lambda _: "<script>" + get_plotlyjs() + "</script>", page)
                payload = page.encode("utf-8")
            encoded = base64.b64encode(gzip.compress(payload, mtime=0)).decode()
            blocks.append(f'<script type="application/octet-stream" id="report-{kind}">{encoded}</script>')
    boot = 'import "ecomiq/app.js";'
    if edition == "workspace":
        boot = 'await import(location.protocol === "file:" ? "ecomiq/app.js" : "./app.js");'
    scripts = '\n'.join(blocks) + '\n<script type="importmap">' + imports + '</script>\n<script type="module">' + boot + '</script>'
    html = html.replace('<script type="module" src="app.js"></script>', scripts)
    target.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", choices=["studio", "workspace"], default="studio")
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    if args.output is None:
        args.output = STATIC / ("simple.html" if args.edition == "workspace" else "studio.html")
    if args.output.resolve() == (STATIC / "classic.html").resolve():
        parser.error("classic.html is the preserved edition. Choose another output name.")
    export(args.output, args.edition)

