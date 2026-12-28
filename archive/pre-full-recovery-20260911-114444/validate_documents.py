#!/usr/bin/env python3
"""Check source preservation and document/PDF correspondence, not policy approval."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import markdown
from bs4 import BeautifulSoup
from pypdf import PdfReader

from build_documents import ROOT, TEMP, DOCUMENTS, BUNDLE_PDF, BUNDLE, digest

# Pinned independently from the pre-revision originals, not learned from a build.
BASELINE_HASHES = {
    'rules.md': '8a371b785f1c4bd9d8e3526f68eb5357c7896dba570e624d2b5ae6ecab45e00b',
    'A_SCSC_임원진_의사결정과정_세칙.md': '1da061dfe2e8a9cbb752f01a9e15af18b5e40911e989181f84642d0a181503c8',
    'B_SCSC_지원금_운영방침_및_신청절차_세칙.md': '14a689b7cf2528829f16100f2eb5f0e84350bd2983b0074ac00188cc20f2e25d',
}
NORMATIVE = (
    'draft/rules_draft.md',
    'draft/subrules/A_decision_rules_draft.md',
    'draft/subrules/B_funding_rules_draft.md',
    'draft/subrules/C_tax_entity_rules_draft.md',
)


def normalize(text: str) -> str:
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text))


def source_chunks(rel: str) -> list[str]:
    text = (ROOT / rel).read_text(encoding='utf-8')
    soup = BeautifulSoup(markdown.markdown(text, extensions=['tables', 'fenced_code', 'sane_lists']), 'html.parser')
    chunks = []
    for node in soup.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'li', 'td', 'th', 'pre']):
        value = normalize(node.get_text())
        # Fixed windows survive page breaks and repeated running headers.
        chunks.extend(value[i:i + 36] for i in range(0, len(value), 36) if len(value[i:i + 36]) >= 8)
    return chunks


def validate(source_only: bool = False) -> dict:
    errors = []
    checks = []
    def check(ok: bool, message: str) -> None:
        (checks if ok else errors).append(message)

    for rel, expected in BASELINE_HASHES.items():
        check((ROOT / rel).exists() and digest(ROOT / rel) == expected, 'Immutable source: ' + rel)
    for rel in DOCUMENTS:
        path = ROOT / rel
        check(path.exists(), 'Active source exists: ' + rel)
        if not path.exists():
            continue
        text = path.read_text(encoding='utf-8')
        check('\ufffd' not in text, 'No replacement characters: ' + rel)
        soup = BeautifulSoup(markdown.markdown(text, extensions=['tables', 'fenced_code', 'sane_lists']), 'html.parser')
        for anchor in soup.find_all('a', href=True):
            href = str(anchor['href'])
            if '://' in href or href.startswith(('#', 'mailto:')):
                continue
            target = (path.parent / href.split('#', 1)[0]).resolve()
            # PDF links can precede initial generation during a source-only check.
            check(target.exists() or (source_only and target.suffix == '.pdf'), f'Local link: {rel} -> {href}')
    for rel in NORMATIVE:
        path = ROOT / rel
        if not path.exists():
            continue
        text = path.read_text(encoding='utf-8')
        check('검토' in text[:600], 'Decision-stage notice: ' + rel)
        check(not re.search(r'\bTODO\b|\bTBD\b|제○조|\[미정\]', text), 'No executable-looking placeholders: ' + rel)
        # Inspect article headings rather than references in prose.
        headings = re.findall(r'^(?:#{1,6}\s*|\*\*)?(제\d+조(?:의\d+)?)\(', text, re.M)
        check(bool(headings), 'Article headings present: ' + rel)
        # Supplementaries restart numbering; parent review checks their references.
        main = re.split(r'^#+\s*부\s*칙', text, maxsplit=1, flags=re.M)[0]
        ids = re.findall(r'^(?:#{1,6}\s*|\*\*)?(제\d+조(?:의\d+)?)\(', main, re.M)
        check(len(ids) == len(set(ids)), 'Unique main article identifiers: ' + rel)
    for rel in ['research/rule_revision_decision_agenda.md', 'research/policy_options_review.md']:
        path = ROOT / rel
        if path.exists():
            text = path.read_text(encoding='utf-8')
            check(all(re.search(rf'\bD{i}\b', text) for i in range(1, 15)), 'All D1–D14 covered: ' + rel)
    obsolete = list((ROOT / 'draft/policies').glob('*.md')) + list((ROOT / 'draft/forms').glob('*.md'))
    check(not obsolete and not (ROOT / 'draft/subrules/D_discipline_rights_rules_draft.md').exists(), 'Withdrawn drafts excluded from active tree')

    pdf_stats = {}
    if not source_only:
        manifest_path = ROOT / 'build_manifest.json'
        check(manifest_path.exists(), 'Build manifest exists')
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            check(manifest.get('status') == 'decision-stage-not-adopted', 'Manifest status is not adopted')
            check(manifest.get('baseline_sha256') == BASELINE_HASHES, 'Build baseline matches independent source hashes')
            check(set(manifest.get('source_sha256', {})) == set(DOCUMENTS), 'Manifest active source inventory')
            expected_outputs = {str(Path(rel).with_suffix('.pdf')) for rel in DOCUMENTS} | {BUNDLE_PDF}
            check(set(manifest.get('outputs', {})) == expected_outputs, 'Manifest output inventory')
            for rel in DOCUMENTS:
                if (ROOT / rel).exists():
                    check(manifest.get('source_sha256', {}).get(rel) == digest(ROOT / rel), 'Built source current: ' + rel)
            for rel in sorted(expected_outputs):
                pdf = ROOT / rel
                check(pdf.exists(), 'PDF exists: ' + rel)
                if not pdf.exists():
                    continue
                entry = manifest.get('outputs', {}).get(rel, {})
                sources = list(BUNDLE) if rel == BUNDLE_PDF else [str(Path(rel).with_suffix('.md'))]
                check(entry.get('sources') == sources, 'PDF source inventory: ' + rel)
                check(entry.get('sha256') == digest(pdf), 'PDF hash: ' + rel)
                reader = PdfReader(pdf)
                check(bool(reader.pages), 'PDF has pages: ' + rel)
                check(all(abs(float(p.mediabox.width) - 595.28) < 1 and abs(float(p.mediabox.height) - 841.89) < 1 for p in reader.pages), 'A4 pages: ' + rel)
                # Raw content order keeps a table cell's wrapped lines together;
                # layout order interleaves neighbouring columns and creates false omissions.
                result = subprocess.run(['pdftotext', '-raw', str(pdf), '-'], capture_output=True, text=True, check=True)
                extracted = result.stdout
                TEMP.mkdir(parents=True, exist_ok=True)
                (TEMP / (rel.replace('/', '__') + '.txt')).write_text(extracted, encoding='utf-8')
                cleaned = normalize(extracted.replace('SCSC 규정 개정 검토자료 · 의결 전', ''))
                check('\ufffd' not in extracted, 'PDF text decoding: ' + rel)
                chunks = [chunk for source in sources for chunk in source_chunks(source)]
                missing = [chunk for chunk in chunks if chunk not in cleaned]
                check(not missing, f'PDF source text coverage: {rel}; missing {len(missing)}/{len(chunks)}' + (f' examples={missing[:3]}' if missing else ''))
                pdf_stats[rel] = {'pages': len(reader.pages), 'checked_chunks': len(chunks), 'missing_chunks': len(missing)}
    result = {
        'scope': 'structure-source-integrity-output-correspondence; not policy or legal approval',
        'passed': not errors,
        'passed_checks': len(checks),
        'errors': errors,
        'pdfs': pdf_stats,
    }
    TEMP.mkdir(parents=True, exist_ok=True)
    (TEMP / 'validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--source-only', action='store_true')
    group.add_argument('--pdf', action='store_true', help='Check source and PDF outputs (the default)')
    args = parser.parse_args()
    sys.exit(0 if validate(args.source_only)['passed'] else 1)
