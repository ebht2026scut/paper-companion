"""Source-grounded offline companion: prepare/build/verify/preview. No automatic translation."""
import argparse
import hashlib
import html
import io
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote, urljoin, urlsplit

ASSETS = Path(__file__).resolve().parent.parent / 'assets'
ID = re.compile(r'^[A-Za-z][A-Za-z0-9_-]*$')
TOKEN = re.compile(r'\[\[([A-Za-z][A-Za-z0-9_-]*)\|([^\]]+)\]\]|\\\((.+?)\\\)')
RESERVED = {'top', 'toggle-notes', 'toggle-basics', 'font-down', 'font-up', 'source-dialog',
            'source-title', 'source-prev', 'source-next', 'source-close', 'source-image', 'source-text', 'original-pages'}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def local(root, name):
    path = (root / name).resolve()
    check(path.is_relative_to(root.resolve()), f'Package path escapes output: {name}')
    return path


def dependencies():
    try:
        import pypdf
        import pypdfium2
        from PIL import Image
        return pypdf, pypdfium2
    except ImportError as exc:
        raise ValueError('Need pypdf, pypdfium2 and Pillow: ' + str(exc)) from exc


def source_check(root, m):
    pypdf, _ = dependencies()
    pdf = (root / m['source']['path']).resolve()
    check(pdf.is_file(), f'Source PDF missing: {pdf}')
    check(sha(pdf) == m['source']['sha256'], 'Source PDF SHA-256 changed; review source version')
    check(pdf.stat().st_size == m['source']['bytes'], 'Source size changed')
    check(len(pypdf.PdfReader(pdf).pages) == m['source']['pages'], 'Source page count changed')
    return pdf


def select_pages(spec, count):
    if not spec:
        return list(range(1, count + 1))
    result = set()
    for part in spec.split(','):
        ends = part.split('-')
        check(len(ends) <= 2, 'Invalid page range')
        a, b = int(ends[0]), int(ends[-1])
        check(1 <= a <= b <= count, 'Selected page out of range')
        result.update(range(a, b + 1))
    return sorted(result)


def prepare(a):
    pypdf, pdfium = dependencies()
    pdf, root = Path(a.pdf).resolve(), Path(a.out).resolve()
    check(pdf.is_file(), f'PDF does not exist: {pdf}')
    check(ID.fullmatch(a.document_id), 'document-id: start with letter; use letters, digits, _ or -')
    check(not root.exists() or root.is_dir() and not any(root.iterdir()), 'prepare refuses nonempty output')
    try:
        relative = os.path.relpath(pdf, root).replace('\\', '/')
    except ValueError as exc:
        raise ValueError('PDF/output must share a drive; make a registered reading copy first') from exc
    reader = pypdf.PdfReader(pdf)
    pages, before = select_pages(a.pages, len(reader.pages)), sha(pdf)
    root.mkdir(parents=True, exist_ok=True)
    (root / 'assets/pages').mkdir(parents=True)
    doc, extracted = pdfium.PdfDocument(str(pdf)), []
    try:
        for number in pages:
            page = doc[number - 1]
            bitmap = page.render(scale=1.5)
            name = f'assets/pages/page-{number:04}.jpg'
            bitmap.to_pil().convert('RGB').save(root / name, quality=90)
            extracted.append({'page': number, 'text': reader.pages[number - 1].extract_text() or '', 'image': name})
            bitmap.close()
            page.close()
    finally:
        doc.close()
    check(sha(pdf) == before, 'Source changed during prepare; review preparation')
    m = {'schemaVersion': 1, 'documentId': a.document_id,
         'metadata': {'title': a.title or pdf.stem, 'originalTitle': '', 'authors': '', 'language': a.language,
                      'audience': '', 'sourceLabel': a.source_version},
         'source': {'path': relative, 'sha256': before, 'bytes': pdf.stat().st_size, 'pages': len(reader.pages), 'version': a.source_version},
         'scope': {'mode': 'excerpt' if a.pages else 'full', 'pages': pages},
         'contentPath': 'content.json', 'annotationsPath': 'annotations.json', 'crops': [], 'inventory': {},
         'review': {'status': 'pending', 'checkedPages': [], 'notes': '尚未人工核对正文、附录及对象覆盖'}}
    write(root / 'manifest.json', m)
    write(root / 'source-text.json', extracted)
    write(root / 'content.json', {'sections': []})
    write(root / 'annotations.json', {})
    return {'manifest': str(root / 'manifest.json'), 'pages': pages, 'status': 'prepared; assistant must write content'}


def inputs(manifest):
    path = Path(manifest).resolve()
    root, m = path.parent, read(path)
    check(m['schemaVersion'] == 1 and ID.fullmatch(m['documentId']), 'Invalid schema/document ID')
    pdf = source_check(root, m)
    pages = m['scope']['pages']
    check(pages and pages == sorted(set(pages)) and all(type(p) is int and 1 <= p <= m['source']['pages'] for p in pages), 'Invalid scope pages')
    check(m['scope']['mode'] in ('full', 'excerpt'), 'Invalid scope mode')
    if m['scope']['mode'] == 'full':
        check(pages == list(range(1, m['source']['pages'] + 1)), 'Full scope must include all pages')
    c, notes = read(local(root, m['contentPath'])), read(local(root, m['annotationsPath']))
    ids, blocks = set(), []

    def add(value):
        check(isinstance(value, str) and ID.fullmatch(value) and value not in ids and value not in RESERVED, f'Invalid or duplicate ID: {value}')
        ids.add(value)
    check(c['sections'], 'No content sections; write source-grounded content first')
    for section in c['sections']:
        add(section['id'])
        check(section.get('title') and section['blocks'], 'Section needs title and blocks')
        for b in section['blocks']:
            add(b['id'])
            check(b.get('pages') and all(type(p) is int and p in pages for p in b['pages']), f'Block page outside scope: {b["id"]}')
            check(b.get('kind') in ('text', 'figure', 'table', 'equation', 'algorithm', 'references'), 'Unknown block kind')
            check(b.get('label') in ('译文', '原文', '教学示例'), f'Missing content label: {b["id"]}')
            check(b['id'] in notes and notes[b['id']].get('explain', '').strip(), f'Missing explanation: {b["id"]}')
            if b['kind'] in ('text', 'algorithm'):
                check(b.get('text', '').strip(), 'Missing text')
            if b['kind'] == 'equation':
                check(b.get('latex', '').strip(), 'Empty formula')
            if b['kind'] == 'table':
                check(b.get('headers') and b.get('rows') and all(len(r) == len(b['headers']) for r in b['rows']), 'Ragged/empty table')
            if b['kind'] == 'references':
                check(b.get('items'), 'Empty references')
                for r in b['items']:
                    add(r['id'])
                    check(r.get('text'), 'Empty reference text')
                    if r.get('url'):
                        check(urlsplit(r['url']).scheme in ('http', 'https') and urlsplit(r['url']).netloc, 'Reference URL must use HTTP(S)')
            blocks.append(b)
    check(set(notes) == {b['id'] for b in blocks}, 'Stale or missing annotation IDs')
    check({p for b in blocks for p in b['pages']} == set(pages), 'Some scope pages have no mapped blocks; mapping alone does not prove coverage')
    crop_ids = set()
    for crop in m.get('crops', []):
        check(ID.fullmatch(crop['id']) and crop['id'] not in crop_ids, 'Duplicate/invalid crop ID')
        crop_ids.add(crop['id'])
        check(crop['page'] in pages, 'Crop outside scope')
        check(len(crop['bbox']) == 4 and all(type(v) in (int, float) for v in crop['bbox']), 'Invalid crop bbox')
    for b in blocks:
        if b['kind'] == 'figure':
            check(b.get('crop') in crop_ids and b.get('caption'), 'Figure needs registered crop and caption')
    for kind, expected in m.get('inventory', {}).items():
        check(kind in ('text', 'figure', 'table', 'equation', 'algorithm', 'references'), 'Invalid inventory kind')
        check(len(expected) == len(set(expected)) and set(expected) == {b['id'] for b in blocks if b['kind'] == kind}, f'Inventory mismatch: {kind}')
    check(all(b['kind'] == 'text' or b['kind'] in m['inventory'] for b in blocks), 'Register non-text object inventory')
    review = m['review']
    check(review['status'] in ('pending', 'reviewed'), 'Invalid review state')
    if review['status'] == 'reviewed':
        check(set(review['checkedPages']) == set(pages) and review.get('notes', '').strip(), 'Reviewed state requires checked pages and evidence notes')
    sources = read(root / 'source-text.json')
    check([p['page'] for p in sources] == pages, 'Prepared source pages mismatch')
    for p in sources:
        check(local(root, p['image']).is_file(), 'Prepared page image missing')
    return root, m, pdf, c, notes, ids, sources


def math_render(expressions, katex, node):
    if not expressions:
        return {}
    katex = katex or os.environ.get('PAPER_COMPANION_KATEX')
    check(katex and Path(katex).is_file(), 'Math needs local KaTeX JS: --katex or PAPER_COMPANION_KATEX')
    node = node or os.environ.get('PAPER_COMPANION_NODE') or shutil.which('node')
    check(node, 'Math needs Node: --node or PAPER_COMPANION_NODE')
    js = "const k=require(process.argv[1]);let s='';process.stdin.setEncoding('utf8');process.stdin.on('data',x=>s+=x);process.stdin.on('end',()=>{try{process.stdout.write(JSON.stringify(JSON.parse(s).map(([t,d])=>k.renderToString(t,{output:'mathml',displayMode:d,throwOnError:true,trust:false,strict:'error'}))));}catch(e){process.stderr.write(String(e));process.exitCode=1;}});"
    ordered = sorted(expressions)
    result = subprocess.run([str(node), '-e', js, str(Path(katex).resolve())], input=json.dumps(ordered), encoding='utf-8', capture_output=True, timeout=60)
    check(result.returncode == 0, 'KaTeX failed: ' + result.stderr[:1500])
    return dict(zip(ordered, json.loads(result.stdout)))


def build(a):
    root, m, pdf, c, notes, ids, sources = inputs(a.manifest)
    expressions = set()

    def collect(v):
        if isinstance(v, str):
            expressions.update((x[3], False) for x in TOKEN.finditer(v) if x[3])
        elif isinstance(v, dict):
            for value in v.values():
                collect(value)
        elif isinstance(v, list):
            for value in v:
                collect(value)
    collect(c)
    collect(notes)
    for section in c['sections']:
        expressions.update((b['latex'], True) for b in section['blocks'] if b['kind'] == 'equation')
    maths = math_render(expressions, a.katex, a.node)

    def inline(value):
        value, parts, start = str(value), [], 0
        for x in TOKEN.finditer(value):
            parts.append(html.escape(value[start:x.start()]))
            if x[1]:
                check(x[1] in ids, f'Unknown internal reference: {x[1]}')
                parts.append(f'<a href="#{x[1]}">{html.escape(x[2])}</a>')
            else:
                parts.append(maths[(x[3], False)])
            start = x.end()
        parts.append(html.escape(value[start:]))
        return ''.join(parts).replace('\n', '<br>')
    state_path = root / '.build-state.json'
    old = read(state_path) if state_path.exists() else None
    if old:
        check(old['documentId'] == m['documentId'], 'Build ownership differs')
        for name, value in old['files'].items():
            check(local(root, name).is_file() and sha(local(root, name)) == value, f'Generated file edited/missing; preserve it before rebuild: {name}')
    managed = ['index.html', 'reader.css', 'reader.js'] + [f'assets/crops/{x["id"]}.png' for x in m['crops']]
    for name in managed:
        check(not local(root, name).exists() or old and name in old['files'], f'Refusing unfamiliar output: {name}')
    _, pdfium = dependencies()
    doc, generated = pdfium.PdfDocument(str(pdf)), {}
    try:
        for crop in m['crops']:
            page = doc[crop['page'] - 1]
            w, h = page.get_size()
            l, t, r, b = crop['bbox']
            check(0 <= l < r <= w and 0 <= t < b <= h, 'Crop bbox outside page')
            bitmap = page.render(scale=2)
            stream = io.BytesIO()
            bitmap.to_pil().crop(tuple(round(v * 2) for v in (l, t, r, b))).save(stream, format='PNG')
            generated[f'assets/crops/{crop["id"]}.png'] = stream.getvalue()
            bitmap.close()
            page.close()
    finally:
        doc.close()
    toc, sections = [], []
    for s in c['sections']:
        toc.append(f'<a href="#{s["id"]}">{inline(s["title"])}</a>')
        rows = []
        for b in s['blocks']:
            kind = b['kind']
            if kind in ('text', 'algorithm'):
                body = f'<div class="{kind}">{inline(b["text"])}</div>'
            elif kind == 'equation':
                body = '<div class="scroll formula">' + maths[(b['latex'], True)] + '</div><p>' + inline(b.get('number', '')) + '</p>'
            elif kind == 'figure':
                body = f'<figure><img src="assets/crops/{b["crop"]}.png" alt="{html.escape(b["caption"], quote=True)}"><figcaption>{inline(b["caption"])}</figcaption></figure>'
            elif kind == 'table':
                heads = ''.join(f'<th scope="col">{inline(v)}</th>' for v in b['headers'])
                cells = ''.join('<tr>' + ''.join(f'<td>{inline(v)}</td>' for v in row) + '</tr>' for row in b['rows'])
                body = f'<div class="scroll"><table><caption>{inline(b.get("caption", ""))}</caption><thead><tr>{heads}</tr></thead><tbody>{cells}</tbody></table></div>'
            else:
                body = '<ol>' + ''.join(f'<li id="{r["id"]}">{inline(r["text"])}' + (f' <a href="{html.escape(r["url"], quote=True)}" rel="noreferrer noopener" target="_blank">来源 ↗</a>' if r.get('url') else '') + '</li>' for r in b['items']) + '</ol>'
            n = notes[b['id']]
            explain = '<h3>助手解释</h3><p>' + inline(n['explain']) + '</p>'
            for basic in n.get('basics', []):
                explain += f'<details class="basic"><summary>基础 · {inline(basic["title"])}</summary><p>{inline(basic["text"])}</p></details>'
            if n.get('evaluation'):
                explain += '<div class="evaluation"><h3>研究评价 / 待核实</h3><p>' + inline(n['evaluation']) + '</p></div>'
            buttons = ' '.join(f'<button class="page-link" data-page="{p}" type="button">原页 {p}</button>' for p in b['pages'])
            rows.append(f'<article class="reading-row" id="{b["id"]}"><div class="paper"><div class="block-meta">{inline(b["label"])} · {b["id"]} {buttons}</div>{body}</div><aside class="notes">{explain}</aside></article>')
        sections.append(f'<section id="{s["id"]}"><h2>{inline(s["title"])}</h2>{"".join(rows)}</section>')
    meta = m['metadata']
    data = {'TITLE': html.escape(meta['title']), 'LANG': html.escape(meta.get('language', 'zh-CN'), quote=True),
            'SUBTITLE': html.escape(meta.get('originalTitle', '')), 'AUTHORS': html.escape(meta.get('authors', '')),
            'META': html.escape(meta.get('sourceLabel', '')), 'TOC': ''.join(toc), 'CONTENTS': ''.join(sections),
            'PDF': quote(os.path.relpath(pdf, root).replace('\\', '/'), safe='/'),
            'REVIEW': html.escape('人工覆盖核对：' + m['review']['status'] + ' · ' + m['review'].get('notes', '')),
            'SOURCE_JSON': json.dumps(sources, ensure_ascii=False).replace('<', '\\u003c'),
            'MARKER': 'paper-companion:v1:' + m['documentId'] + ':' + m['source']['sha256']}
    template = (ASSETS / 'reader.html').read_text(encoding='utf-8')
    generated['index.html'] = re.sub(r'@@([A-Z_]+)@@', lambda x: data[x[1]], template).encode('utf-8')
    for name in ('reader.css', 'reader.js'):
        generated[name] = (ASSETS / name).read_bytes()
    hashes = {p['image']: sha(local(root, p['image'])) for p in sources}
    for name in generated:
        target = local(root, name)
        check(not target.with_suffix(target.suffix + '.tmp').exists(), f'Temporary output already exists: {name}.tmp')
    for name, value in generated.items():
        target = local(root, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(target.suffix + '.tmp')
        temp.write_bytes(value)
        os.replace(temp, target)
        hashes[name] = sha(target)
    write(state_path, {'documentId': m['documentId'], 'sourceHash': m['source']['sha256'],
                      'inputs': {str(Path(a.manifest).resolve().relative_to(root)): sha(a.manifest), m['contentPath']: sha(local(root, m['contentPath'])), m['annotationsPath']: sha(local(root, m['annotationsPath'])), 'source-text.json': sha(root / 'source-text.json')}, 'files': hashes})
    return verify(a)


def verify(a):
    root, m, _, _, _, _, _ = inputs(a.manifest)
    check((root / '.build-state.json').is_file(), 'No build state; run build first')
    state = read(root / '.build-state.json')
    check(state['documentId'] == m['documentId'] and state['sourceHash'] == m['source']['sha256'], 'Build provenance mismatch')
    for name, value in {**state['inputs'], **state['files']}.items():
        check(local(root, name).is_file() and sha(local(root, name)) == value, f'Stale/missing/changed input or resource: {name}')
    from html.parser import HTMLParser

    class Inspector(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids, self.links, self.resources = [], [], []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if 'id' in attrs:
                self.ids.append(attrs['id'])
            if tag == 'a' and 'href' in attrs:
                self.links.append(attrs['href'])
            if tag in ('img', 'script') and attrs.get('src'):
                self.resources.append(attrs['src'])
            if tag == 'link':
                self.resources.append(attrs['href'])
    parser = Inspector()
    parser.feed((root / 'index.html').read_text(encoding='utf-8'))
    check(len(parser.ids) == len(set(parser.ids)), 'Duplicate output HTML IDs')
    for link in parser.links:
        if link.startswith('#'):
            check(link[1:] in parser.ids, f'Missing output anchor: {link}')
        elif not urlsplit(link).scheme:
            check((root / unquote(link)).is_file(), f'Missing linked file: {link}')
    for resource in parser.resources:
        check(not urlsplit(resource).scheme and not resource.startswith('//'), f'External runtime dependency: {resource}')
        check(local(root, unquote(resource)).is_file(), f'Missing runtime resource: {resource}')
    return {'status': 'structural-checks-passed', 'documentId': m['documentId'], 'scopePages': m['scope']['pages'], 'manualReview': m['review'],
            'semanticCoverage': 'Requires original-page comparison; not certified by script', 'html': str(root / 'index.html')}


def preview(a):
    verify(a)
    root, m, pdf, _, _, _, _ = inputs(a.manifest)
    routes = {'/' + quote(name, safe='/'): local(root, name) for name in read(root / '.build-state.json')['files']}
    routes['/'] = root / 'index.html'
    pdf_route = urlsplit(urljoin('http://localhost/index.html', quote(os.path.relpath(pdf, root).replace('\\', '/'), safe='/'))).path
    check(pdf_route not in routes, 'PDF preview route collides with generated resource')
    routes[pdf_route] = pdf

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.serve(False)

        def do_HEAD(self):
            self.serve(True)

        def do_POST(self):
            self.send_error(405)

        def serve(self, head):
            if self.headers.get('Host', '') not in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'):
                self.send_error(403)
                return
            target = routes.get(urlsplit(self.path).path)
            if target is None or not target.is_file():
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', mimetypes.guess_type(target.name)[0] or 'application/octet-stream')
            self.send_header('Content-Length', str(target.stat().st_size))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            if not head:
                self.wfile.write(target.read_bytes())

        def log_message(self, *_):
            pass
    server = ThreadingHTTPServer(('127.0.0.1', a.port), Handler)
    print(f'http://127.0.0.1:{server.server_port}/', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('prepare')
    for name in ('pdf', 'out', 'document-id'):
        p.add_argument('--' + name, required=True)
    p.add_argument('--title')
    p.add_argument('--language', default='zh-CN')
    p.add_argument('--source-version', default='用户提供版本；出版信息待核对')
    p.add_argument('--pages', help='Excerpt, e.g. 1,3-5; omit for full PDF')
    for name in ('build', 'verify', 'preview'):
        p = sub.add_parser(name)
        p.add_argument('--manifest', required=True)
        if name == 'build':
            p.add_argument('--katex')
            p.add_argument('--node')
        if name == 'preview':
            p.add_argument('--port', type=int, default=0)
    a = parser.parse_args()
    try:
        result = globals()[a.command](a)
        if result is not None:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
