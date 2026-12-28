"""Negative controls for the document validator; never edit the working documents."""
from pathlib import Path
import unittest
from unittest.mock import patch

import validate_documents as validator


class DocumentValidatorTests(unittest.TestCase):
    def check_variant(self, relative=None, old='', new=''):
        original = Path.read_text
        target = validator.ROOT / relative if relative else None
        if target:
            self.assertIn(old, original(target))

        def read(path, *args, **kwargs):
            text = original(path, *args, **kwargs)
            return text.replace(old, new, 1) if target and path == target else text

        with patch.object(Path, 'read_text', read), patch.object(Path, 'write_text', return_value=0):
            return validator.validate(source_only=True)

    def test_current_sources_and_chained_references(self):
        result = self.check_variant()
        self.assertTrue(result['passed'], result['errors'])

    def test_missing_article_in_external_range(self):
        result = self.check_variant('draft/subrules/D_discipline_rights_rules_draft.md',
                                    '제27조부터 제29조까지', '제27조부터 제99조까지')
        self.assertTrue(any('SCSC 회칙 99' in e for e in result['errors']))

    def test_missing_inserted_article(self):
        result = self.check_variant('draft/subrules/C_tax_entity_rules_draft.md',
                                    '제36조의2', '제36조의99')
        self.assertTrue(any('36의99' in e for e in result['errors']))

    def test_missing_paragraph(self):
        result = self.check_variant('draft/subrules/A_decision_rules_draft.md',
                                    '「SCSC 회칙」 제16조제2항', '「SCSC 회칙」 제16조제15항')
        self.assertTrue(any('16(15)' in e for e in result['errors']))

    def test_missing_funding_value(self):
        result = self.check_variant('draft/subrules/B_funding_rules_draft.md',
                                    '500,000원', '600,000원')
        self.assertTrue(any('500,000' in e for e in result['errors']))

    def test_article_sequence_gap(self):
        result = self.check_variant('draft/policies/P2_dues_collection_policy_draft.md',
                                    '### 제7조(공개와 보존)', '### 제8조(공개와 보존)')
        self.assertTrue(any('Sequential articles' in e for e in result['errors']))


if __name__ == '__main__':
    unittest.main()
