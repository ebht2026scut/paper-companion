"""Self-authored synthetic PDFs only. Set PAPER_COMPANION_TEST_ROOT to an empty scratch dir.

PAPER_COMPANION_KATEX and PAPER_COMPANION_NODE configure the math test dependency.
Run with Python containing reportlab plus the production PDF dependencies.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request

spec = importlib.util.spec_from_file_location('companion', Path(__file__).with_name('companion.py'))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def fixture(pdf, count):
    from reportlab.pdfgen.canvas import Canvas
    c = Canvas(str(pdf), pagesize=(600, 800))
    for p in range(1, count + 1):
        c.setFont('Helvetica', 17)
        c.drawString(40, 750, f'Self-authored fixture / Page {p}')
        c.setFont('Helvetica', 12)
        c.drawString(40, 710, 'A deterministic routing toy example. This is not a published paper.')
        c.drawString(40, 685, 'Input: three nodes. Output: a feasible visiting order.')
        if p == 2:
            c.drawString(40, 640, 'Figure 1: a toy route, not experimental evidence.')
            c.line(60, 580, 170, 610)
            c.line(170, 610, 250, 550)
            for x, y in [(60, 580), (170, 610), (250, 550)]:
                c.circle(x, y, 5, fill=1)
            c.drawString(40, 480, 'Table 1: Toy A = 10; Toy B = 12. Lower is better here.')
            c.drawString(40, 450, 'Equation 1: L = sum_i x_i. Algorithm 1: start; select; stop.')
        if p == count:
            c.drawString(40, 400, 'Appendix A: This toy example cannot establish generalization.')
            c.drawString(40, 370, '[1] Fixture author. Self-authored testing note. 2026.')
        c.showPage()
    c.save()


def fill(root, count, math=False):
    m = tool.read(root / 'manifest.json')
    sections, notes, inventory = [], {}, {}
    for p in range(1, count + 1):
        blocks = [{'id': f'page-p{p}', 'kind': 'text', 'pages': [p], 'label': '译文',
                   'text': '自有教学样例：输入三个节点，输出可行访问顺序。此示例不构成论文实验证据。'}]
        if p == count:
            blocks[0]['text'] += '附录A：该玩具示例无法证明泛化。参见[[ref-toy|测试著录1]]。'
            blocks.append({'id': 'refs-main', 'kind': 'references', 'label': '原文', 'pages': [p],
                           'items': [{'id': 'ref-toy', 'text': 'Fixture author. Self-authored testing note. 2026.'}]})
        if p == 2:
            blocks.extend([
                {'id': 'fig-route', 'kind': 'figure', 'pages': [2], 'label': '教学示例', 'crop': 'route-crop', 'caption': '图1 自有三节点路线'},
                {'id': 'table-toy', 'kind': 'table', 'pages': [2], 'label': '教学示例', 'caption': '表1 玩具值；不代表算法表现', 'headers': ['指标'] + [f'长列名{i}' for i in range(12)], 'rows': [['Toy A'] + ['10'] * 12, ['Toy B'] + ['12'] * 12]},
                {'id': 'alg-toy', 'kind': 'algorithm', 'pages': [2], 'label': '教学示例', 'text': '1. 开始\n2. 选择节点\n3. 停止'}])
            m['crops'] = [{'id': 'route-crop', 'page': 2, 'bbox': [35, 145, 360, 270]}]
            if math:
                blocks.append({'id': 'eq-toy', 'kind': 'equation', 'pages': [2], 'label': '教学示例',
                               'latex': 'L=' + '+'.join(f'x_{{{i}}}' for i in range(35)), 'number': '(1) 长公式滚动测试'})
                blocks[0]['text'] += r' 行内数学 \(x_i\)。'
        for b in blocks:
            notes[b['id']] = {'explain': '助手解释：这是工具验证材料，不能用于推断科研结论。',
                              'basics': [{'title': '教学类比', 'text': '教学示例：可把节点选择想成逐步构造路径。'}],
                              'evaluation': '待验证假设：真实研究需另行设计对照与预算。'}
            if b['kind'] != 'text':
                inventory.setdefault(b['kind'], []).append(b['id'])
        sections.append({'id': f'sec-p{p}', 'title': '附录A与参考资料' if p == count else f'{p} 方法入门', 'blocks': blocks})
    m['inventory'] = inventory
    tool.write(root / 'manifest.json', m)
    tool.write(root / 'content.json', {'sections': sections})
    tool.write(root / 'annotations.json', notes)


class CompanionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ.get('PAPER_COMPANION_TEST_ROOT') or tempfile.mkdtemp(prefix='paper-companion-')).resolve()
        tool.check(not cls.root.exists() or not any(cls.root.iterdir()), 'Tests require an empty scratch directory')
        cls.root.mkdir(parents=True, exist_ok=True)
        for count in (1, 2, 5):
            pdf = cls.root / f'自有示例{count}.pdf'
            fixture(pdf, count)
            out = cls.root / f'base{count}'
            tool.prepare(argparse.Namespace(pdf=str(pdf), out=str(out), document_id=f'toy-{count}', title=f'通用伴读验证 · {count}页', pages=None, language='zh-CN', source_version='自有验证材料，非发表论文'))
            fill(out, count, math=count == 5)
            tool.build(argparse.Namespace(manifest=str(out / 'manifest.json'), katex=None, node=None))

    def setUp(self):
        self.out = self.root / self._testMethodName
        shutil.copytree(self.root / 'base5', self.out)
        self.args = argparse.Namespace(manifest=str(self.out / 'manifest.json'), katex=None, node=None)

    def mutate(self, name, operation):
        path = self.out / name
        value = tool.read(path)
        operation(value)
        tool.write(path, value)

    def test_full_and_variable_pages(self):
        for count in (1, 2, 5):
            self.args.manifest = str(self.root / f'base{count}' / 'manifest.json')
            self.assertEqual(tool.verify(self.args)['scopePages'], list(range(1, count + 1)))

    def test_duplicate_id(self):
        self.mutate('content.json', lambda c: c['sections'][1]['blocks'][0].update(id='page-p1'))
        with self.assertRaisesRegex(ValueError, 'duplicate ID'):
            tool.build(self.args)

    def test_page_out_of_scope(self):
        self.mutate('content.json', lambda c: c['sections'][0]['blocks'][0].update(pages=[6]))
        with self.assertRaisesRegex(ValueError, 'outside scope'):
            tool.build(self.args)

    def test_reserved_id(self):
        self.mutate('content.json', lambda c: c['sections'][0].update(id='top'))
        with self.assertRaisesRegex(ValueError, 'duplicate ID'):
            tool.build(self.args)

    def test_crop_outside_page(self):
        self.mutate('manifest.json', lambda m: m['crops'][0].update(bbox=[0, 0, 900, 800]))
        with self.assertRaisesRegex(ValueError, 'bbox outside page'):
            tool.build(self.args)

    def test_ragged_table(self):
        self.mutate('content.json', lambda c: c['sections'][1]['blocks'][2]['rows'][0].append('extra'))
        with self.assertRaisesRegex(ValueError, 'Ragged/empty table'):
            tool.build(self.args)

    def test_missing_explanation(self):
        self.mutate('annotations.json', lambda n: n.pop('page-p1'))
        with self.assertRaisesRegex(ValueError, 'Missing explanation'):
            tool.build(self.args)

    def test_source_changed(self):
        pdf = self.root / 'changed.pdf'
        shutil.copyfile(self.root / '自有示例5.pdf', pdf)
        pdf.write_bytes(pdf.read_bytes() + b'\nchanged')
        self.mutate('manifest.json', lambda m: m['source'].update(path='../changed.pdf'))
        with self.assertRaisesRegex(ValueError, 'SHA-256 changed'):
            tool.verify(self.args)

    def test_missing_resource(self):
        (self.out / 'assets/pages/page-0002.jpg').unlink()
        with self.assertRaisesRegex(ValueError, 'image missing'):
            tool.verify(self.args)

    def test_foreign_html_protection(self):
        (self.out / '.build-state.json').unlink()
        (self.out / 'index.html').write_text('foreign', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'unfamiliar output'):
            tool.build(self.args)
        self.assertEqual((self.out / 'index.html').read_text(), 'foreign')

    def test_manually_edited_output_protection(self):
        (self.out / 'reader.js').write_text('custom', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'edited/missing'):
            tool.build(self.args)

    def test_stale_build(self):
        self.mutate('annotations.json', lambda n: n['page-p1'].update(explain='更新解释'))
        with self.assertRaisesRegex(ValueError, 'Stale/missing/changed'):
            tool.verify(self.args)
        tool.build(self.args)
        self.assertIn('更新解释', (self.out / 'index.html').read_text(encoding='utf-8'))

    def test_missing_math_dependency(self):
        self.args.katex = str(self.root / 'does-not-exist.js')
        with self.assertRaisesRegex(ValueError, 'local KaTeX'):
            tool.build(self.args)

    def test_no_math_needs_no_node(self):
        self.args.manifest = str(self.root / 'base1/manifest.json')
        self.args.katex, self.args.node = 'missing-katex.js', 'missing-node.exe'
        self.assertEqual(tool.build(self.args)['scopePages'], [1])

    def test_prepare_nonempty_and_package_escape(self):
        with self.assertRaisesRegex(ValueError, 'nonempty output'):
            tool.prepare(argparse.Namespace(pdf=str(self.root / '自有示例5.pdf'), out=str(self.out), document_id='safe', title='不会覆盖', pages=None, language='zh-CN', source_version='测试'))
        self.mutate('manifest.json', lambda m: m.update(contentPath='../private.json'))
        with self.assertRaisesRegex(ValueError, 'escapes output'):
            tool.build(self.args)

    def test_inventory_and_bad_reference(self):
        self.mutate('manifest.json', lambda m: m['inventory']['figure'].append('missing-fig'))
        with self.assertRaisesRegex(ValueError, 'Inventory mismatch'):
            tool.build(self.args)

    def test_escape_and_internal_links(self):
        self.mutate('content.json', lambda c: c['sections'][0]['blocks'][0].update(text='<script>bad()</script> @@TITLE@@ [[fig-route|图1]]'))
        tool.build(self.args)
        rendered = (self.out / 'index.html').read_text(encoding='utf-8')
        self.assertIn('&lt;script&gt;bad()', rendered)
        self.assertIn('@@TITLE@@', rendered)
        self.assertIn('href="#fig-route"', rendered)

    def test_unknown_reference(self):
        self.mutate('annotations.json', lambda n: n['page-p1'].update(explain='[[missing|错误引用]]'))
        with self.assertRaisesRegex(ValueError, 'Unknown internal reference'):
            tool.build(self.args)

    def test_excerpt(self):
        out = self.root / '节选目录'
        tool.prepare(argparse.Namespace(pdf=str(self.root / '自有示例5.pdf'), out=str(out), document_id='excerpt', title='节选', pages='1,3-4', language='zh-CN', source_version='测试'))
        m = tool.read(out / 'manifest.json')
        self.assertEqual(m['scope'], {'mode': 'excerpt', 'pages': [1, 3, 4]})
        c = {'sections': [{'id': 'sec-excerpt', 'title': '节选', 'blocks': [{'id': f'p{p}', 'kind': 'text', 'pages': [p], 'label': '教学示例', 'text': '自有样例节选。'} for p in m['scope']['pages']]}]}
        tool.write(out / 'content.json', c)
        tool.write(out / 'annotations.json', {f'p{p}': {'explain': '节选并非全文。'} for p in m['scope']['pages']})
        result = tool.build(argparse.Namespace(manifest=str(out / 'manifest.json'), katex=None, node=None))
        self.assertEqual(result['scopePages'], [1, 3, 4])

    def test_preview_read_only_whitelist(self):
        command = [sys.executable, str(Path(tool.__file__)), 'preview', '--manifest', self.args.manifest, '--port', '0']
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')
        try:
            url = proc.stdout.readline().strip()
            self.assertTrue(url.startswith('http://127.0.0.1:'), url)
            with urllib.request.urlopen(url) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("default-src 'none'", response.headers['Content-Security-Policy'])
            with urllib.request.urlopen(url + 'assets/pages/page-0001.jpg') as response:
                self.assertEqual(response.status, 200)
            pdf_url = tool.urljoin(url, tool.quote('../自有示例5.pdf', safe='/'))
            with urllib.request.urlopen(urllib.request.Request(pdf_url, method='HEAD')) as response:
                self.assertEqual(response.headers['Content-Type'], 'application/pdf')
            for route in ('manifest.json', 'content.json', '.build-state.json', '../AGENTS.md', 'assets/'):
                with self.assertRaises(urllib.error.HTTPError) as cm:
                    urllib.request.urlopen(url + route)
                self.assertEqual(cm.exception.code, 404)
            for request, code in [(urllib.request.Request(url, data=b'write'), 405), (urllib.request.Request(url, headers={'Host': 'evil.invalid'}), 403)]:
                with self.assertRaises(urllib.error.HTTPError) as cm:
                    urllib.request.urlopen(request)
                self.assertEqual(cm.exception.code, code)
        finally:
            proc.terminate()
            proc.communicate(timeout=10)


if __name__ == '__main__':
    unittest.main(verbosity=2)
