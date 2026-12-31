
from copy import deepcopy

from app.schemas.cv_schema import CVExtraction, CVSuggestion


def replace_unique_text(
    text: str,
    original_text: str,
    replacement_text: str,
) -> tuple[str, bool]:
    """Replace text in the original/raw CV only when it has one exact match."""

    if not text or not original_text or original_text not in text:
        return text, False

    if text.count(original_text) != 1:
        return text, False

    return text.replace(original_text, replacement_text, 1), True


def apply_cv_suggestions(
    cv_data: CVExtraction,
    suggestions: list[CVSuggestion],
) -> tuple[CVExtraction, list[str], list[str]]:
    """
    Apply suggestions only when original_text matches
    exactly one existing text value in the structured CV.

    Returns:
        updated_cv
        applied_suggestions
        skipped_suggestions
    """

    updated_data = deepcopy(cv_data.model_dump())

    applied = []
    skipped = []

    for suggestion in suggestions:

        original = suggestion.original_text
        replacement = suggestion.suggested_text

        if not original or not original.strip():
            skipped.append(
                f"{suggestion.section}: Original text is missing."
            )
            continue

        if not replacement or not replacement.strip():
            skipped.append(
                f"{suggestion.section}: Suggested text is empty."
            )
            continue

        # Find exact matches in the structured CV.
        matches = []

        def find_matches(value, path=()):
            if isinstance(value, dict):
                for key, child in value.items():
                    find_matches(child, path + (key,))

            elif isinstance(value, list):
                for index, child in enumerate(value):
                    find_matches(child, path + (index,))

            elif isinstance(value, str) and value == original:
                matches.append(path)

        find_matches(updated_data)

        if len(matches) != 1:
            skipped.append(
                f"{suggestion.section}: Expected one exact match, "
                f"but found {len(matches)}. No change applied."
            )
            continue

        # Update the uniquely matched field.
        path = matches[0]
        target = updated_data

        for key in path[:-1]:
            target = target[key]

        target[path[-1]] = replacement

        applied.append(suggestion.section)

    # Validate the modified data against the original schema.
    updated_cv = CVExtraction.model_validate(updated_data)

    return updated_cv, applied, skipped
