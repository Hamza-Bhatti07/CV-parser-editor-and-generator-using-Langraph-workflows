import unittest

from app.nodes.editor_nodes import _parse_cv_date
from app.schemas.cv_schema import CVExtraction, CVSuggestion
from app.services.cv_edit_service import apply_cv_suggestions, replace_unique_text


class EditorFixTests(unittest.TestCase):
    def test_supported_cv_dates_parse(self):
        assert _parse_cv_date("June 2025").year == 2025
        assert _parse_cv_date("Jun 2026").month == 6
        assert _parse_cv_date("2026-06-01").day == 1
        assert _parse_cv_date("2026").year == 2026
        assert _parse_cv_date("Present") is None

    def test_suggestion_applies_exact_unique_match(self):
        cv = CVExtraction(full_name="Test User", technical_skills=["Python", "SQL"])
        suggestion = CVSuggestion(
            section="Skills",
            original_text="Python",
            suggested_text="Python 3",
            reason="Improve clarity",
        )

        updated, applied, skipped = apply_cv_suggestions(cv, [suggestion])

        assert updated.technical_skills == ["Python 3", "SQL"]
        assert applied == ["Skills"]
        assert skipped == []

    def test_raw_text_requires_one_exact_match(self):
        raw = "Skills: Python, SQL"
        updated, replaced = replace_unique_text(raw, "Python", "Python 3")

        assert replaced is True
        assert updated == "Skills: Python 3, SQL"

        _, replaced = replace_unique_text("Python and Python", "Python", "Python 3")
        assert replaced is False


if __name__ == "__main__":
    unittest.main()
