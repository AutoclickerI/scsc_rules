# SCSC 규정 개정 검토자료

## 현재 작업본

`archive/2026-08-draft/`에서 복원한 개정 초안과 기존 웹 조사자료를 기준으로 명세 수준·조문 형식을 정리하였다. 원래 회칙으로 되돌리는 작업이 아니다. 문서는 검토안이며 의결·시행된 규정으로 표시하지 않는다.

- [개정안 안내](draft/README.md)
- [회칙안](draft/rules_draft.md)
- [회칙·세칙·운영방침 합본 PDF](draft/SCSC_rules_draft_bundle.pdf)
- [명세·형식 정리 검토](research/specification_revision_review.md)
- [확인 안건](research/rule_revision_decision_agenda.md)
- [개정 절차](revision_plan.md)

## 비교와 작성 기준

- [대학 동아리 비교](research/korean_university_club_bylaws_benchmark.md)·[비교 요약](web_rules_comparison.md)
- [작성 기준](research/rule_authoring_practices.md)·[공식 형식 참고자료](research/formal_drafting_reference.md)

비교 회칙의 분량은 참고값이다. 검토된 수치·권리·권한을 유지하면서 반복 설명과 운영 체크리스트를 줄인다. 구체적인 정책 충돌은 별도로 표시한다.

## 보존자료

루트의 `rules.md`와 종전 세칙 A·B, TF 대화 원문은 수정하지 않는다. 복원 전후의 자료와 해시는 [전체 복원 기록](research/full_recovery_manifest.json)에 있다. 복원 원본은 `archive/2026-08-draft/`, 복원 직전 작업본은 `archive/pre-full-recovery-20260911-114444/`에 보존되어 있다.

이전의 원문 기준 전면 재검토 자료와 복원 당시의 회수 검토는 작성 경위를 확인하기 위한 자료이다. 그 자료의 일괄 삭제·미결 처리 방침은 현재 작업 기준이 아니다. 현재 변경 결과는 명세·형식 정리 검토와 확인 안건을 따른다.

## 출력과 검증

```text
python build_documents.py
python validate_documents.py
```

Markdown이 편집 원본이며 PDF는 출력물이다. 빌드는 개별 PDF와 아홉 규정 문서의 합본, `build_manifest.json`을 생성한다. 검증 결과는 `research/validation_results.json`에 기록한다. 자동 검사는 원본 보존·조문 참조·일부 수치·출력 대응을 확인하며 정책 승인이나 법적 적합성을 판정하지 않는다.

대화 원문과 비공개 행정정보는 외부 배포물에 포함하지 않는다.
