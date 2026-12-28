from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

import markdown
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parent
TEMP = Path('/home/jihoon/tmp/tasks/scsc-rules-revision')
BUNDLE_PDF = 'draft/SCSC_rules_draft_bundle.pdf'
NORMATIVE = {
    'SCSC 회칙': 'draft/rules_draft.md',
    'SCSC 의사결정 세칙': 'draft/subrules/A_decision_rules_draft.md',
    'SCSC 지원금 및 재정집행 세칙': 'draft/subrules/B_funding_rules_draft.md',
    '법인으로 보는 단체 SCSC 운영 세칙': 'draft/subrules/C_tax_entity_rules_draft.md',
    'SCSC 징계 및 권리보호 세칙': 'draft/subrules/D_discipline_rights_rules_draft.md',
    'SCSC 회원 등록 및 OB 접근 운영방침': 'draft/policies/P1_membership_registration_OB_access_policy_draft.md',
    'SCSC 학기 회비 운영방침': 'draft/policies/P2_dues_collection_policy_draft.md',
    'SCSC SIG·대회 운영방침': 'draft/policies/P3_SIG_competition_administration_policy_draft.md',
    'SCSC 개인정보 처리방침': 'draft/policies/P4_privacy_policy_draft.md',
}
DOCUMENTS = list(NORMATIVE.values()) + [
    'README.md', 'draft/README.md', 'draft/policies/README.md',
    'draft/forms/TF_installation_notice_template.md',
    'draft/forms/operations_control_record_templates.md',
    'draft/forms/operations_control_manual.md',
    '규정_시행_후_필수_확인_매뉴얼.md', 'revision_plan.md', 'CHANGELOG.md',
    'web_rules_comparison.md', 'research/rule_revision_decision_agenda.md',
    'research/specification_revision_review.md', 'research/validation_report.md',
]
CSS = '''
@page { size: A4; margin: 19mm 19mm 18mm; }
* { box-sizing: border-box; }
body { font-family: "Noto Serif CJK KR", serif; color: #111; font-size: 10pt;
       line-height: 1.65; word-break: keep-all; overflow-wrap: break-word; margin: 0; }
h1 { font-size: 19pt; text-align: center; margin: 0 0 8mm; }
h2 { font-size: 13pt; margin: 6mm 0 3mm; break-after: avoid; }
h3 { font-size: 10.5pt; margin: 4mm 0 1.5mm; break-after: avoid; }
p { margin: 0 0 2mm; orphans: 2; widows: 2; }
ol, ul { margin: 1mm 0 3mm; padding-left: 7mm; }
li { padding-left: 1mm; margin-bottom: 1mm; }
blockquote { border-left: .4mm solid #555; padding-left: 3mm; margin: 3mm 0; }
table { width: 100%; border-collapse: collapse; font-size: 8pt; margin: 3mm 0; }
th, td { border: .2mm solid #777; text-align: left; padding: 1.5mm; vertical-align: top; }
th { background: #eee; }
tr { break-inside: avoid; }
a { color: inherit; text-decoration: none; }
pre, code { font-family: "Noto Sans Mono CJK KR", monospace; font-size: 8pt; }
pre { white-space: pre-wrap; border: .2mm solid #888; padding: 3mm; }
.status { font-size: 8pt; text-align: right; color: #444; margin-bottom: 5mm; }
'''


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(rel: str) -> Path:
    text = (ROOT / rel).read_text(encoding='utf-8')
    body = markdown.markdown(text, extensions=['tables', 'fenced_code', 'sane_lists'])
    # Local links remain useful in Markdown, but must not expose filesystem URLs in PDFs.
    body = re.sub(r'<a href="(?!(?:https?://|mailto:|#))[^\"]*">(.*?)</a>', r'\1', body, flags=re.S)
    title = text.splitlines()[0].lstrip('# ').strip()
    html = TEMP / (rel.replace('/', '__') + '.html')
    html.write_text('<!doctype html><html lang="ko"><meta charset="utf-8">'
                    f'<title>{title}</title><style>{CSS}</style><body>'
                    '<div class="status">개정 검토안 · 의결·시행 전</div>' + body + '</body></html>', encoding='utf-8')
    target = ROOT / Path(rel).with_suffix('.pdf')
    temporary_pdf = html.with_suffix('.pdf')
    subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu',
                    '--no-pdf-header-footer', f'--print-to-pdf={temporary_pdf}', html.as_uri()],
                   check=True, capture_output=True, text=True, timeout=180)
    writer = PdfWriter(clone_from=PdfReader(temporary_pdf))
    writer.add_metadata({'/Title': title, '/Subject': '개정 검토안 — 의결·시행 전', '/Producer': 'SCSC document build'})
    with target.open('wb') as handle:
        writer.write(handle)
    return target


def main() -> None:
    TEMP.mkdir(parents=True, exist_ok=True)
    results = []
    for rel in DOCUMENTS:
        target = render(rel)
        results.append({'source': rel, 'source_sha256': digest(ROOT / rel),
                        'pdf': target.relative_to(ROOT).as_posix(), 'pdf_sha256': digest(target),
                        'pages': len(PdfReader(target).pages)})
        print(f'{rel} -> {target.name}', flush=True)
    writer = PdfWriter()
    for name, rel in NORMATIVE.items():
        writer.append(str(ROOT / Path(rel).with_suffix('.pdf')), outline_item=name)
    writer.add_metadata({'/Title': 'SCSC 규정 개정 검토안', '/Subject': '의결·시행 전', '/Producer': 'SCSC document build'})
    with (ROOT / BUNDLE_PDF).open('wb') as handle:
        writer.write(handle)
    manifest = {'status': 'archived-baseline-revision-not-enacted',
                'documents': results, 'bundle': {'pdf': BUNDLE_PDF,
                'pdf_sha256': digest(ROOT / BUNDLE_PDF), 'sources': list(NORMATIVE.values()),
                'pages': len(PdfReader(ROOT / BUNDLE_PDF).pages)}}
    (ROOT / 'build_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'{len(results)} individual PDFs and one nine-document bundle built.')


if __name__ == '__main__':
    main()
