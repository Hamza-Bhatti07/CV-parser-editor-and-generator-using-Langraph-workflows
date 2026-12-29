from app.services.document_service import (
    extract_text_from_file
)

from app.graphs.parser_graph import cv_parser_graph


def parse_cv(file_path: str):

    print("\n========== DOCUMENT PROCESSING ==========\n")

    print("Reading:", file_path)

    # Step 1: Extract text from document
    raw_cv = extract_text_from_file(file_path)

    print("\nDocument text extracted successfully.")

    # Step 2: Send extracted text to LangGraph
    initial_state = {
        "raw_cv": raw_cv
    }

    result = cv_parser_graph.invoke(initial_state)

    # Step 3: Display results
    print("\n========== CV PARSER RESULTS ==========\n")

    print("Valid:", result["is_valid"])

    print("\nExtracted Information:\n")

    if result.get("extraction_draft"):

        print(
            result["extraction_draft"].model_dump_json(
                indent=4
            )
        )

    print("\nErrors:", result["errors"])


if __name__ == "__main__":

    file_path = "data/input/sample_cv.pdf"

    try:
        parse_cv(file_path)

    except Exception as error:
        print("\nERROR:", error)