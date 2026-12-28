"""Validate preservation, references, source/PDF correspondence and layout structure.

Policy choices and external legal compliance require separate review.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import unicodedata
from pathlib import Path

import markdown
from bs4 import BeautifulSoup
from pypdf import PdfReader

from build_documents import ROOT, TEMP, NORMATIVE, DOCUMENTS, BUNDLE_PDF, digest

PROTECTED = {
    'rules.md': '8a371b785f1c4bd9d8e3526f68eb5357c7896dba570e624d2b5ae6ecab45e00b',
    'A_SCSC_임원진_의사결정과정_세칙.md': '1da061dfe2e8a9cbb752f01a9e15af18b5e40911e989181f84642d0a181503c8',
    'B_SCSC_지원금_운영방침_및_신청절차_세칙.md': '14a689b7cf2528829f16100f2eb5f0e84350bd2983b0074ac00188cc20f2e25d',
}
MARKS = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮'


def normalize(text: str) -> str:
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text))


def chunks(rel: str) -> list[str]:
    soup = BeautifulSoup(markdown.markdown((ROOT / rel).read_text(),
                         extensions=['tables', 'fenced_code', 'sane_lists']), 'html.parser')
    output = []
    for node in soup.find_all(['h1', 'h2', 'h3', 'p', 'li', 'td', 'th', 'pre']):
        value = normalize(node.get_text())
        output.extend(value[i:i + 32] for i in range(0, len(value), 32) if len(value[i:i + 32]) >= 5)
    return output


def pdf_text(path: Path) -> str:
    # Stream order keeps wrapped table cells together; layout mode interleaves adjacent cells.
    return subprocess.run(['pdftotext', '-raw', str(path), '-'], check=True,
                          capture_output=True, text=True).stdout


def validate(source_only: bool = False) -> dict:
    errors, checks = [], []

    def check(condition: bool, description: str) -> None:
        (checks if condition else errors).append(description)

    for rel, expected in PROTECTED.items():
        check(digest(ROOT / rel) == expected, 'Original unchanged: ' + rel)
    recovery = json.loads((ROOT / 'research/full_recovery_manifest.json').read_text())
    for item in recovery['restored_files']:
        rel = item['path']
        check(digest(ROOT / 'archive/2026-08-draft' / rel) == item['sha256'], 'Archive unchanged: ' + rel)

    articles = {}
    for rel in DOCUMENTS:
        path = ROOT / rel
        check(path.is_file(), 'Active document present: ' + rel)
        if not path.is_file():
            continue
        text = path.read_text()
        check(text.endswith('\n') and '\ufffd' not in text, 'Text encoding/newline: ' + rel)
        soup = BeautifulSoup(markdown.markdown(text, extensions=['tables', 'fenced_code', 'sane_lists']), 'html.parser')
        for anchor in soup.find_all('a', href=True):
            href = str(anchor['href'])
            if '://' not in href and not href.startswith(('#', 'mailto:')):
                target = (path.parent / href.split('#')[0]).resolve()
                check(target.exists() or (source_only and target.suffix == '.pdf'), f'Local link: {rel} -> {href}')

    for name, rel in NORMATIVE.items():
        text = (ROOT / rel).read_text()
        parts = re.split(r'^## 부칙\s*$', text, maxsplit=1, flags=re.M)
        main = parts[0]
        headings = list(re.finditer(r'^### 제(\d+)조(?:의(\d+))?\(([^\n]+)\)\s*$', main, re.M))
        nums = [int(m.group(1)) for m in headings if not m.group(2)]
        check(bool(nums) and nums == list(range(1, len(nums) + 1)), 'Sequential articles: ' + rel)
        body = {}
        for i, match in enumerate(headings):
            end = headings[i + 1].start() if i + 1 < len(headings) else len(main)
            content = main[match.end():end]
            key = (match.group(1) + '의' + match.group(2)) if match.group(2) else int(match.group(1))
            check(key not in body, f'Unique article: {rel} {key}')
            body[key] = content
            marks = re.findall(r'^([' + MARKS + r'])', content, re.M)
            check(marks == list(MARKS[:len(marks)]), f'Paragraph sequence: {rel} article {match.group(1)}')
        articles[name] = body
        check(not re.search(r'\bTBD\b|\bTODO\b|제○조|\[미정\]', text), 'No unresolved placeholders: ' + rel)

    def reference(rel: str, target_name: str, art: str, par: str) -> None:
        if target_name not in articles:
            check('SCSC' not in target_name, f'Known internal document: {rel} -> {target_name}')
            return
        content = articles[target_name].get(art if '의' in art else int(art))
        check(content is not None, f'Reference article: {rel} -> {target_name} {art}')
        if content is not None and par:
            n = int(par)
            check(0 < n <= len(MARKS) and re.search(r'^' + MARKS[n - 1], content, re.M) is not None,
                  f'Reference paragraph: {rel} -> {target_name} {art}({par})')

    atom = r'제(\d+)조(?:의(\d+))?(?:제(\d+)항)?'
    # A quoted title scopes chained and ranged references, not only the first article.
    chain = r'「([^」]+)」\s*' + atom + r'(?:(?:\s*(?:·|,|부터|까지\s*및|및)\s*)' + atom + r')*(?:까지)?'
    for name, rel in NORMATIVE.items():
        text = (ROOT / rel).read_text()
        for match in re.finditer(chain, text):
            for art, sub, par in re.findall(atom, match.group(0)):
                reference(rel, match.group(1), art + ('의' + sub if sub else ''), par)
        local = re.sub(chain, '', text)
        local = re.sub(r'^### 제\d+조[^\n]*', '', local, flags=re.M)
        for art, sub, par in re.findall(atom, local):
            reference(rel, name, art + ('의' + sub if sub else ''), par)

    # Independent retained-value expectations from archived B, not generated from the revision.
    funding = articles['SCSC 지원금 및 재정집행 세칙']
    for art, values in {3: ['300,000'], 5: ['30일', '500,000'], 7: ['3일', '7일'],
                        11: ['14일'], 16: ['50,000'], 20: ['10,000'], 24: ['150,000'],
                        30: ['80%'], 31: ['10,000', '20,000']}.items():
        for value in values:
            check(value in funding.get(art, ''), f'Preserved archived funding value: B {art}: {value}')
    rules = articles['SCSC 회칙']
    for value in ['15명', '10분의 1', '5명', '올린']:
        check(value in rules.get(2, ''), 'Preserved participation rule: ' + value)
    check('과반수' in rules.get(33, '') and '2분의 1 이상' in rules.get(33, ''), 'Distinct dissolution thresholds retained')
    check('관리자' not in rules.get(9, ''), 'TF administrator-position removal reflected')

    pdf_stats = {}
    if not source_only:
        manifest = json.loads((ROOT / 'build_manifest.json').read_text())
        check(manifest['status'] == 'archived-baseline-revision-not-enacted', 'Build status')
        check([x['source'] for x in manifest['documents']] == DOCUMENTS, 'Build source inventory')
        all_entries = manifest['documents'] + [manifest['bundle']]
        for entry in all_entries:
            path = ROOT / entry['pdf']
            check(path.exists() and digest(path) == entry['pdf_sha256'], 'PDF hash: ' + entry['pdf'])
            reader = PdfReader(path)
            raw = pdf_text(path)
            text = normalize(raw)
            check(len([p for p in raw.split('\f') if p.strip()]) == len(reader.pages), 'No blank pages: ' + entry['pdf'])
            check(len(reader.pages) == entry['pages'], 'Page count: ' + entry['pdf'])
            for page in reader.pages:
                check(abs(float(page.mediabox.width) - 595.28) < 2 and abs(float(page.mediabox.height) - 841.89) < 2,
                      'A4 page: ' + entry['pdf'])
                for annot_ref in page.get('/Annots', []):
                    action = annot_ref.get_object().get('/A')
                    uri = str(action.get('/URI', '')) if action else ''
                    check(not re.search(r'file:|localhost|/home/|about:', uri), 'No local PDF URI: ' + entry['pdf'])
            sources = [entry['source']] if 'source' in entry else entry['sources']
            for rel in sources:
                if 'source' in entry:
                    check(digest(ROOT / rel) == entry['source_sha256'], 'Current PDF source: ' + rel)
                missing = [chunk for chunk in chunks(rel) if chunk not in text]
                check(not missing, f'PDF text correspondence: {entry["pdf"]} <- {rel}' + (f' missing {missing[:3]}' if missing else ''))
            pdf_stats[entry['pdf']] = len(reader.pages)
        check(manifest['bundle']['sources'] == list(NORMATIVE.values()), 'All nine normative documents bundled')
        individual_pages = sum(x['pages'] for x in manifest['documents'] if x['source'] in NORMATIVE.values())
        check(individual_pages == manifest['bundle']['pages'], 'Bundle includes every normative page')
    result = {'passed': not errors, 'source_only': source_only, 'checks_passed': len(checks),
              'errors': errors, 'pdf_pages': pdf_stats,
              'scope': 'Preservation, references, selected values, PDF correspondence and page structure; not enactment or legal approval.'}
    (ROOT / 'research/validation_results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-only', action='store_true')
    args = parser.parse_args()
    result = validate(args.source_only)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['passed'] else 1)
