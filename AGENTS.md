# AGENTS
SCSC 회칙·세칙·운영방침 개정 검토자료. 모든 초안은 검토안이며 의결·시행된 규정으로 표시하지 않는다. Owner: Jihoon.
`README.md`(현재 작업본과 기준), `revision_plan.md`(채택 절차), `research/rule_revision_decision_agenda.md`(확인 안건) 순서로 읽는다.

## Layout
- `draft/` — 개정안: `rules_draft.md`, `subrules/`, `policies/`, `forms/`
- `research/` — 비교 자료, 작성 기준, 검토 기록, 검증 결과
- `archive/` — 복원 원본과 작업 이전본
- `rules.md`, `A_*.md`, `B_*.md` — 종전 회칙과 세칙

## Rules
- 루트의 `rules.md`, 종전 세칙 A·B, TF 대화 원문과 `archive/`는 수정하지 않는다. 검증 스크립트가 종전 회칙·세칙과 복원 원본의 해시를 확인한다.
- Markdown이 편집 원본이고 PDF는 출력물이다. PDF를 직접 고치지 않는다.
- 검토된 수치·권리·권한은 유지하고, 정책 충돌은 임의로 정하지 말고 확인 안건에 따로 적는다.
- 대화 원문(`KakaoTalk_*.txt`)과 비공개 행정정보는 외부 배포물에 넣지 않는다.

## Commands
- 출력: `python build_documents.py` (Chrome 필요, PDF와 `build_manifest.json` 생성)
- 검증: `python validate_documents.py`, `python -m unittest test_documents`
