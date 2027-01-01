
import json
from pathlib import Path

from pydantic import BaseModel

from app.workflows.workflow_manager import (
    parse_cv,
    edit_cv,
    match_cv_to_job,
    make_cv,
    make_and_approve_cv,
)

from app.services.cv_storage import (
    save_cv,
    list_saved_cvs,
    load_cv,
)
from app.schemas.cv_schema import CVExtraction

# ============================================================
# 1. APPLICATION STATE
# ============================================================

# Holds the structured CV information currently being used.
# It remains available until the application exits.
current_cv_data: CVExtraction | None = None
current_raw_cv: str | None = None
current_cv_id: str | None = None


# ============================================================
# 2. DISPLAY HELPERS
# ============================================================

def make_serializable(value):
    """
    Convert Pydantic models and nested Python objects
    into JSON-serializable data.
    """

    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")

    if isinstance(value, dict):
        return {
            key: make_serializable(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [
            make_serializable(item)
            for item in value
        ]

    return value


def display_result(title: str, result):
    """Display workflow results in readable JSON format."""

    print(f"\n{'=' * 60}")
    print(title)
    print("=" * 60)

    serializable_result = make_serializable(result)

    print(
        json.dumps(
            serializable_result,
            indent=2,
            ensure_ascii=False,
            default=str,
        )
    )


def require_cv() -> CVExtraction | None:
    """
    Check whether a CV has already been parsed.

    Returns the parsed CV when available.
    """

    if current_cv_data is None:
        print("\nPlease parse a CV first using option 1.")
        return None

    return current_cv_data


# ============================================================
# 3. CV PARSER
# ============================================================

def handle_parse_cv():
    """Ask for a file path and parse the CV."""

    global current_cv_data, current_raw_cv, current_cv_id

    print("\n========== CV PARSER ==========")

    file_path = input(
        "\nEnter the CV file path: "
    ).strip().strip('"')

    if not file_path:
        print("\nFile path cannot be empty.")
        return

    if not Path(file_path).is_file():
        print("\nFile does not exist.")
        return

    try:
        print("\nParsing CV. Please wait...")

        result = parse_cv(file_path)

        if not result.get("is_valid", False):
            print("\nCV parsing failed.")

            for error in result.get("errors", []):
                print("-", error)

            return

        extracted_data = result.get("extraction_draft")

        if extracted_data is None:
            print("\nParser did not return extracted CV data.")
            return

        current_cv_data = extracted_data
        current_raw_cv = result.get("raw_cv", "")

        current_cv_id = save_cv(current_cv_data, current_raw_cv)

        print(f"\nCV parsed successfully! ID: {current_cv_id}")


        display_result(
            "EXTRACTED CV INFORMATION",
            current_cv_data,
        )

    except Exception as e:
        print(f"\nError while parsing CV: {e}")


# ============================================================
# 4. CV EDITOR
# ============================================================

def handle_edit_cv():
    """Analyze the current CV and display improvement suggestions."""

    cv_data = require_cv()
    if cv_data is None:
        return

    print("\n========== CV EDITOR ==========")

    try:
        print("\nAnalyzing CV. Please wait...")

        result = edit_cv(cv_data, current_raw_cv)

        display_result(
            "CV ANALYSIS AND IMPROVEMENT SUGGESTIONS",
            result,
        )

    except Exception as e:
        print(f"\nError while editing CV: {e}")


# ============================================================
# 5. JOB DESCRIPTION MATCHING
# ============================================================

def handle_job_matching():
    """Compare the current CV against a job description."""

    cv_data = require_cv()
    if cv_data is None:
        return

    print("\n========== JOB DESCRIPTION MATCHING ==========")

    print(
        "\nPaste the job description below."
        "\nWhen finished, enter a blank line and press Enter."
    )

    lines = []

    while True:
        line = input()

        if not line.strip():
            break

        lines.append(line)

    job_description = "\n".join(lines).strip()

    if not job_description:
        print("\nJob description cannot be empty.")
        return

    try:
        print("\nMatching CV against job description...")

        result = match_cv_to_job(
            cv_data,
            job_description,
            current_raw_cv,
        )

        display_result(
            "JOB MATCHING REPORT",
            result,
        )

    except Exception as e:
        print(f"\nError during job matching: {e}")


# ============================================================
# 6. CV CONTENT GENERATION
# ============================================================

def handle_generate_content():
    """
    Generate CV content without starting human approval
    or creating final documents.
    """

    cv_data = require_cv()
    if cv_data is None:
        return

    print("\n========== CV CONTENT GENERATION ==========")

    try:
        print("\nGenerating CV content. Please wait...")

        result = make_cv(cv_data, current_raw_cv)

        if not result.get("is_valid", False):
            print("\nCandidate data validation failed.")

            for error in result.get("errors", []):
                print("-", error)

            return

        display_result(
            "GENERATED CV CONTENT",
            result.get("generated_content"),
        )

    except Exception as e:
        print(f"\nError generating CV content: {e}")


# ============================================================
# 7. CV GENERATION WITH HUMAN APPROVAL
# ============================================================

def handle_approved_cv_generation():
    """
    Generate CV content, request human approval,
    handle revisions, and create final DOCX/PDF files.
    """

    cv_data = require_cv()
    if cv_data is None:
        return

    print("\n========== CV CREATION WITH APPROVAL ==========")

    try:
        result = make_and_approve_cv(cv_data, current_raw_cv)

        print("\n========== WORKFLOW RESULT ==========")

        status = result.get("approval_status")

        if status == "approved":

            print("\nCV approved successfully!")

            print("\nGenerated documents:")

            print("DOCX:", result.get("docx_path"))
            print("PDF:", result.get("pdf_path"))

        else:
            print("\nCV was not approved.")

            print("Status:", status)

            errors = result.get("errors", [])

            if errors:
                print("\nErrors:")
                for error in errors:
                    print("-", error)

    except Exception as e:
        print(f"\nError during CV creation: {e}")


def handle_list_saved_cvs():
    saved_cvs = list_saved_cvs()

    if not saved_cvs:
        print("\nNo saved CVs found.")
        return

    print("\n--- Saved CVs ---")

    for index, cv in enumerate(saved_cvs, start=1):
        print(f"\n{index}. {cv['full_name']}")
        print(f"   ID: {cv['cv_id']}")
        print(f"   Saved: {cv['created_at']}")


def handle_load_saved_cv():
    global current_cv_data, current_raw_cv, current_cv_id

    saved_cvs = list_saved_cvs()

    if not saved_cvs:
        print("\nNo saved CVs found.")
        return

    print("\n--- Select a Saved CV ---")

    for index, cv in enumerate(saved_cvs, start=1):
        print(f"{index}. {cv['full_name']} ({cv['created_at']})")

    try:
        choice = int(input("\nEnter CV number: "))
    except ValueError:
        print("\nPlease enter a valid number.")
        return

    if choice < 1 or choice > len(saved_cvs):
        print("\nInvalid selection.")
        return

    selected_cv = saved_cvs[choice - 1]
    result = load_cv(selected_cv["cv_id"])

    if result is None:
        print("\nCould not load the selected CV.")
        return

    current_cv_id = result["cv_id"]
    current_cv_data = result["cv_data"]
    current_raw_cv = result["raw_cv"]

    print(f"\nLoaded CV: {result['full_name']}")
    print(f"CV ID: {current_cv_id}")


# ============================================================
# 8. MAIN MENU
# ============================================================

def display_menu():
    """Display the main application menu."""

    print("\n")
    print("=" * 60)
    print("           CV INTELLIGENCE SYSTEM")
    print("=" * 60)

    print("\n1. Parse CV")
    print("2. Analyze and Edit CV")
    print("3. Match CV with Job Description")
    print("4. Generate CV Content")
    print("5. Create CV with Human Approval")
    print("6. list Saved CVs")
    print("7. Load a saved CV")
    print("8. Exit. ")

    print("\n" + "=" * 60)


# ============================================================
# 9. APPLICATION ENTRY POINT
# ============================================================

def main():
    """Run the unified CV Intelligence System."""

    print("\nWelcome to the CV Intelligence System!")

    while True:

        display_menu()

        choice = input(
            "\nSelect an option (1-8): "
        ).strip()

        if choice == "1":
            handle_parse_cv()

        elif choice == "2":
            handle_edit_cv()

        elif choice == "3":
            handle_job_matching()

        elif choice == "4":
            handle_generate_content()

        elif choice == "5":
            handle_approved_cv_generation()
       
        elif choice == "6":
            handle_list_saved_cvs()

        elif choice == "7":
            handle_load_saved_cv()
        
        elif choice == "8":
            print("\nThank you for using CV Intelligence System!")
            break

        else:           
            print("\nInvalid choice. Please select an option from 1 to 8.")


if __name__ == "__main__":
    main()
