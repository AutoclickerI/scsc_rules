#!/usr/bin/env python3
"""Build the active SCSC decision-stage documents; never edit source rules."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import markdown
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
TEMP = Path('/home/jihoon/tmp/tasks/scsc-rules-revision/build')
BASELINES = (
    'rules.md',
    'A_SCSC_임원진_의사결정과정_세칙.md',
    'B_SCSC_지원금_운영방침_및_신청절차_세칙.md',
)
DOCUMENTS = (
    'README.md',
    'research/rule_revision_decision_agenda.md',
    'research/policy_options_review.md',
    'draft/README.md',
    'draft/rules_draft.md',
    'draft/subrules/A_decision_rules_draft.md',
    'draft/subrules/B_funding_rules_draft.md',
    'draft/subrules/C_tax_entity_rules_draft.md',
    'research/draft_traceability.md',
    'research/source_disposition_review.md',
    'revision_plan.md',
    'research/formal_drafting_reference.md',
    'research/validation_report.md',
    'CHANGELOG.md',
    '규정_시행_후_필수_확인_매뉴얼.md',
    'web_rules_comparison.md',
)
BUNDLE = DOCUMENTS[1:9] + ('revision_plan.md',)
BUNDLE_PDF = 'draft/SCSC_rules_draft_bundle.pdf'
CSS = r'''
@page { size: A4; margin: 20mm 18mm 19mm;
  @bottom-left { content: "SCSC 규정 개정 검토자료 · 의결 전";
    font: 8pt "Noto Serif CJK KR", serif; color: #555; }
  @bottom-right { content: counter(page); font-size: 9pt; }
}
body { font-family: "Noto Serif CJK KR", "NanumMyeongjo", serif;
  font-size: 10.5pt; line-height: 1.7; color: #111; overflow-wrap: break-word; }
h1 { font-size: 18pt; text-align: center; line-height: 1.5; margin: 0 0 9mm; }
h2 { font-size: 13pt; margin-top: 7mm; }
h3 { font-size: 11.5pt; margin-top: 5mm; }
h1,h2,h3,h4 { break-after: avoid; }
p { margin: 2mm 0; orphans: 3; widows: 3; }
ul,ol { padding-left: 7mm; margin: 2mm 0; }
li { margin-bottom: 1.5mm; }
table { border-collapse: collapse; width: 100%; font-size: 8.5pt; line-height: 1.55;
  margin: 4mm 0; table-layout: fixed; }
th,td { border: .4pt solid #777; padding: 2mm; vertical-align: top; }
th { background: #f4f4f4; font-weight: bold; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
a { color: inherit; text-decoration: none; }
code { font-family: "Noto Sans Mono CJK KR", monospace; font-size: .88em;
  overflow-wrap: anywhere; }
pre { white-space: pre-wrap; font-size: 9pt; padding: 3mm; border: .4pt solid #aaa; }
blockquote { margin: 3mm 5mm; border-left: 1pt solid #888; padding-left: 3mm; }
.section { break-before: page; }
.section:first-child { break-before: auto; }
.doc-source { font-size: 8pt; color: #555; margin-top: 6mm; }
.cover { break-after: page; padding-top: 30mm; }
.cover p { text-align: center; }
.cover ol { margin-top: 12mm; }
'''


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_body(rel: str) -> tuple[str, str]:
    source = (ROOT / rel).read_text(encoding='utf-8')
    body = markdown.markdown(source, extensions=['tables', 'fenced_code', 'sane_lists'])
    soup = BeautifulSoup(body, 'html.parser')
    # Produce useful PDF navigation without loading any external resources.
    for anchor in soup.find_all('a', href=True):
        href = str(anchor['href'])
        if '://' not in href and not href.startswith(('#', 'mailto:')):
            target = ((ROOT / rel).parent / href.split('#', 1)[0]).resolve()
            if target.suffix == '.md' and target.relative_to(ROOT).as_posix() in DOCUMENTS:
                target = target.with_suffix('.pdf')
            anchor['href'] = target.as_uri()
    title = soup.h1.get_text() if soup.h1 else Path(rel).stem
    source_note = f'<p class="doc-source">편집 원본: {html.escape(rel)}</p>'
    return title, str(soup) + source_note


def write_pdf(rel: str, title: str, body: str) -> None:
    target = ROOT / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    page = '<!doctype html><html lang="ko"><meta charset="utf-8">' + \
        f'<title>{html.escape(title)}</title><style>{CSS}</style><body>{body}</body></html>'
    TEMP.mkdir(parents=True, exist_ok=True)
    html_path = TEMP / (rel.replace('/', '__') + '.html')
    html_path.write_text(page, encoding='utf-8')
    pending = target.with_suffix('.pdf.pending')
    chrome = shutil.which('google-chrome') or shutil.which('chromium')
    if not chrome:
        raise RuntimeError('Chrome or Chromium is required for PDF rendering')
    try:
        with tempfile.TemporaryDirectory(prefix='chrome-', dir=TEMP) as profile:
            subprocess.run([
                chrome, '--headless', '--no-sandbox', '--disable-gpu',
                '--disable-dev-shm-usage', '--no-pdf-header-footer',
                '--disable-background-networking', '--disable-extensions',
                '--no-first-run', f'--user-data-dir={profile}',
                f'--print-to-pdf={pending}', html_path.as_uri(),
            ], check=True, capture_output=True, text=True, timeout=90)
        if not pending.exists() or pending.stat().st_size < 1000:
            raise RuntimeError('Chrome did not produce a usable PDF: ' + rel)
        os.replace(pending, target)
    finally:
        pending.unlink(missing_ok=True)


def build() -> dict:
    missing = [rel for rel in DOCUMENTS if not (ROOT / rel).is_file()]
    if missing:
        raise FileNotFoundError('Missing active documents: ' + ', '.join(missing))
    outputs = {}
    rendered = {}
    for rel in DOCUMENTS:
        title, body = render_body(rel)
        rendered[rel] = (title, body)
        output = str(Path(rel).with_suffix('.pdf'))
        write_pdf(output, title, body)
        outputs[output] = {'sha256': digest(ROOT / output), 'sources': [rel]}
        print(output)
    toc = ''.join(f'<li>{html.escape(rendered[rel][0])}</li>' for rel in BUNDLE)
    cover = '<div class="cover"><h1>SCSC 규정 개정 검토자료</h1>' \
        '<p>2026년 9월 11일</p><p>정책 결정 전 검토자료 · 현행 규정을 대체하지 않음</p>' \
        '<p>조문 정리안과 정책별 권고를 구분하여 심의할 것</p>' \
        f'<ol>{toc}</ol></div>'
    body = cover + ''.join(f'<section class="section">{rendered[rel][1]}</section>' for rel in BUNDLE)
    write_pdf(BUNDLE_PDF, 'SCSC 규정 개정 검토자료', body)
    outputs[BUNDLE_PDF] = {'sha256': digest(ROOT / BUNDLE_PDF), 'sources': list(BUNDLE)}
    manifest = {
        'status': 'decision-stage-not-adopted',
        'built_at_utc': datetime.now(timezone.utc).isoformat(),
        'baseline_sha256': {rel: digest(ROOT / rel) for rel in BASELINES},
        'source_sha256': {rel: digest(ROOT / rel) for rel in DOCUMENTS},
        'outputs': outputs,
    }
    (ROOT / 'build_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(BUNDLE_PDF)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    build()
