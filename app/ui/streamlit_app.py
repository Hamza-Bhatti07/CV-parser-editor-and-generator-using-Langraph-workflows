
import os
import tempfile
from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError
from pydantic import BaseModel

from app.workflows.workflow_manager import (
    parse_cv,
    edit_cv,
    match_cv_to_job,
    start_cv_approval,
    resume_cv_approval,
    accept_cv_suggestion,
    revise_cv_suggestion,
)

from app.services.cv_storage import (
    save_cv,
    list_saved_cvs,
    load_cv,
)
from app.schemas.cv_schema import CVExtraction

# --------------------------------------------------
# PAGE CONFIGURATION
# Must be the first Streamlit command.
# --------------------------------------------------

st.set_page_config(
    page_title="CV Intelligence",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)


# --------------------------------------------------
# API CONFIGURATION
# --------------------------------------------------

try:
    streamlit_api_key = st.secrets["GEMINI_API_KEY"]
except (KeyError, StreamlitSecretNotFoundError):
    streamlit_api_key = None

if streamlit_api_key:
    os.environ["GEMINI_API_KEY"] = streamlit_api_key


# --------------------------------------------------
# CUSTOM STYLING
# --------------------------------------------------

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
        }

        .main-title {
            font-size: 2.3rem;
            font-weight: 750;
            margin-bottom: 0.2rem;
        }

        .subtitle {
            color: #8b949e;
            font-size: 1rem;
            margin-bottom: 2rem;
        }

        div[data-testid="stMetric"] {
            background: rgba(128, 128, 128, 0.08);
            padding: 18px;
            border-radius: 12px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

DEFAULT_SESSION_STATE = {
    "cv_data": None,
    "raw_cv": None,
    "cv_id": None,

    # CV Editor
    "editor_result": None,
    "editor_run_id": 0,
    "editor_saved": False,
    "editor_suggestion_status": {},
    "editor_revising_index": None,

    # CV Approval
    "approval_thread_id": None,
    "approval_result": None,
    "approval_started": False,
    "show_rejection": False,
}

for key, default_value in DEFAULT_SESSION_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = default_value


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def make_serializable(value):
    """Convert Pydantic objects and nested structures to JSON-compatible data."""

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


def display_json(value):
    """Display structured information in Streamlit."""

    st.json(make_serializable(value))


def require_cv() -> CVExtraction | None:
    """Ensure that a CV is loaded before running a workflow."""

    cv_data = st.session_state.cv_data
    if cv_data is None:
        st.warning("Please upload and parse a CV first.")
        return None

    return CVExtraction.model_validate(cv_data)


def reset_editor_state():
    """Clear previous editor results."""

    st.session_state.editor_result = None
    st.session_state.editor_saved = False
    st.session_state.editor_suggestion_status = {}
    st.session_state.editor_revising_index = None
    st.session_state.editor_run_id += 1


def reset_approval_state():
    """Clear the current approval workflow."""

    st.session_state.approval_thread_id = None
    st.session_state.approval_result = None
    st.session_state.approval_started = False
    st.session_state.show_rejection = False


def set_active_cv(cv_data, raw_cv, cv_id):
    """Set the active CV and clear workflows belonging to an older CV."""

    st.session_state.cv_data = cv_data
    st.session_state.raw_cv = raw_cv
    st.session_state.cv_id = cv_id

    reset_editor_state()
    reset_approval_state()


def get_value(obj, key, default=None):
    """Read a field from either a dictionary or a Pydantic model."""

    if isinstance(obj, dict):
        return obj.get(key, default)

    return getattr(obj, key, default)


def save_accepted_editor_suggestion(index, suggestion):
    """Apply one accepted suggestion and make its CV the active version."""

    updated_cv = accept_cv_suggestion(
        st.session_state.cv_data,
        st.session_state.raw_cv or "",
        suggestion,
    )
    if (
        updated_cv.model_dump(mode="json")
        == st.session_state.cv_data.model_dump(mode="json")
    ):
        raise ValueError(
            "The suggestion did not produce a CV change, so nothing was saved."
        )

    cv_id = save_cv(
        updated_cv,
        st.session_state.raw_cv or "",
    )
    st.session_state.cv_data = updated_cv
    st.session_state.cv_id = cv_id
    st.session_state.editor_saved = True
    st.session_state.editor_suggestion_status[index] = "accepted"
    reset_approval_state()


# --------------------------------------------------
# SIDEBAR NAVIGATION
# --------------------------------------------------

with st.sidebar:

    st.title("CV Intelligence")

    st.caption("AI-powered CV management")

    st.divider()

    page = st.radio(
        "NAVIGATION",
        [
            "Dashboard",
            "CV Parser",
            "CV Editor",
            "Job Matcher",
            "CV Maker",
            "Saved CVs",
        ],
    )

    st.divider()

    if st.session_state.cv_data is not None:

        st.success("CV loaded")

        candidate_name = (
            st.session_state.cv_data.full_name
            or "Unnamed Candidate"
        )

        st.caption(f"Candidate: {candidate_name}")

        if st.session_state.cv_id:
            st.caption(f"CV ID: {st.session_state.cv_id}")

    else:

        st.info("No CV currently loaded")


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

if page == "Dashboard":

    st.markdown(
        '<div class="main-title">CV Intelligence Dashboard</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="subtitle">'
        'Parse, analyze, improve, and generate professional CVs.'
        '</div>',
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "Current CV",
            "Loaded" if st.session_state.cv_data else "None",
        )

    with col2:

        try:
            saved_count = len(list_saved_cvs())
        except Exception:
            saved_count = 0

        st.metric(
            "Saved CVs",
            saved_count,
        )

    with col3:

        st.metric(
            "AI Engine",
            "Gemini",
        )

    st.divider()

    st.subheader("Get started")

    col1, col2 = st.columns(2)

    with col1:

        st.info(
            "**Upload and parse a CV**\n\n"
            "Extract structured candidate information "
            "from PDF, DOCX, or TXT files."
        )

    with col2:

        st.info(
            "**Match a CV with a job**\n\n"
            "Compare candidate skills and experience "
            "against a job description."
        )


# --------------------------------------------------
# CV PARSER
# --------------------------------------------------

elif page == "CV Parser":

    st.title("CV Parser")

    st.write(
        "Upload a candidate's CV to extract structured information."
    )

    uploaded_file = st.file_uploader(
        "Upload CV",
        type=["pdf", "docx", "txt"],
    )

    if uploaded_file:

        st.caption(f"Selected file: {uploaded_file.name}")

        if st.button(
            "Parse CV",
            type="primary",
            use_container_width=True,
        ):

            temp_path = None

            try:

                suffix = Path(uploaded_file.name).suffix

                with tempfile.NamedTemporaryFile(
                    delete=False,
                    suffix=suffix,
                ) as temp_file:

                    temp_file.write(uploaded_file.getvalue())
                    temp_path = Path(temp_file.name)

                with st.spinner("Extracting and analyzing CV..."):

                    result = parse_cv(str(temp_path))

                if not result.get("is_valid", False):

                    st.error("CV parsing failed.")

                    for error in result.get("errors", []):
                        st.write(f"- {error}")

                else:

                    extracted_data = result.get("extraction_draft")

                    if extracted_data is None:

                        st.error(
                            "No structured CV data was returned."
                        )

                    else:

                        raw_cv = (
                            result.get("raw_cv")
                            or extracted_data.model_dump_json(indent=2)
                        )

                        cv_id = save_cv(
                            extracted_data,
                            raw_cv,
                        )

                        set_active_cv(
                            extracted_data,
                            raw_cv,
                            cv_id,
                        )

                        st.success(
                            "CV parsed and saved successfully!"
                        )

                        st.caption(f"CV ID: {cv_id}")

                        st.subheader("Extracted Information")

                        display_json(extracted_data)

            except Exception as error:

                st.error(
                    f"An error occurred: {error}"
                )

            finally:

                if temp_path and temp_path.exists():
                    temp_path.unlink()


# --------------------------------------------------
# CV EDITOR
# --------------------------------------------------

elif page == "CV Editor":

    st.title("CV Editor")

    cv_data = require_cv()
    if cv_data is not None:

        st.write(
            "Analyze your CV, review AI-generated suggestions, "
            "and selectively apply improvements."
        )

        # --------------------------------------------------
        # ANALYZE CV
        # --------------------------------------------------

        if st.button(
            "Analyze CV",
            type="primary",
            use_container_width=True,
        ):

            try:

                with st.spinner("Analyzing your CV..."):

                    result = edit_cv(
                        cv_data,
                        st.session_state.raw_cv,
                    )

                st.session_state.editor_result = result

                st.session_state.editor_run_id += 1

                st.session_state.editor_saved = False
                st.session_state.editor_suggestion_status = {}
                st.session_state.editor_revising_index = None

                st.success("CV analysis completed!")

            except Exception as error:

                st.error(
                    f"Analysis failed: {error}"
                )

        result = st.session_state.editor_result

        # --------------------------------------------------
        # DISPLAY ANALYSIS
        # --------------------------------------------------

        if result:

            analysis = get_value(
                result,
                "analysis",
            )

            suggestions = get_value(
                result,
                "suggestions",
                [],
            ) or []

            if analysis:

                st.subheader("CV Quality Analysis")

                col1, col2 = st.columns(2)

                with col1:

                    score = get_value(
                        analysis,
                        "overall_score",
                        0,
                    )

                    st.metric(
                        "Overall CV Score",
                        f"{score}/100",
                    )

                with col2:

                    st.metric(
                        "Suggestions",
                        len(suggestions),
                    )

                # ------------------------------------------
                # STRENGTHS
                # ------------------------------------------

                st.subheader("Strengths")

                strengths = get_value(
                    analysis,
                    "strengths",
                    [],
                ) or []

                if strengths:

                    for strength in strengths:
                        st.success(strength)

                else:

                    st.info("No strengths were returned.")

                # ------------------------------------------
                # AREAS FOR IMPROVEMENT
                # ------------------------------------------

                st.subheader("Areas for Improvement")

                issues = get_value(
                    analysis,
                    "issues",
                    [],
                ) or []

                if issues:

                    for issue in issues:

                        section = get_value(
                            issue,
                            "section",
                            "General",
                        )

                        severity = get_value(
                            issue,
                            "severity",
                            "low",
                        )

                        description = get_value(
                            issue,
                            "issue",
                            "",
                        )

                        st.warning(
                            f"**{section}** "
                            f"({severity}): {description}"
                        )

                else:

                    st.info("No major issues identified.")

            # --------------------------------------------------
            # DISPLAY SUGGESTIONS
            # --------------------------------------------------

            st.divider()

            st.subheader("Suggested Improvements")

            if not suggestions:

                st.info(
                    "No improvement suggestions were generated."
                )

            for index, suggestion in enumerate(suggestions):

                section = get_value(
                    suggestion,
                    "section",
                    "General",
                )

                original_text = get_value(
                    suggestion,
                    "original_text",
                )

                suggested_text = get_value(
                    suggestion,
                    "suggested_text",
                    "",
                )

                reason = get_value(
                    suggestion,
                    "reason",
                    "",
                )

                supporting_evidence = get_value(
                    suggestion,
                    "supporting_evidence",
                )

                requires_confirmation = get_value(
                    suggestion,
                    "requires_confirmation",
                    False,
                )

                with st.container(border=True):

                    st.markdown(
                        f"**Suggestion {index + 1}: {section}**"
                    )

                    st.markdown("**Original text / recommendation**")
                    st.write(original_text or suggested_text)

                    if original_text:
                        st.markdown("**Suggested improvement**")
                        st.write(suggested_text)
                    else:
                        st.info(
                            "Manual recommendation — accepting asks AI to "
                            "apply only the evidence-supported change."
                        )

                    st.markdown("**Reason**")
                    st.write(reason)

                    if supporting_evidence:
                        st.caption(f"Supporting evidence: {supporting_evidence}")

                    decision_status = st.session_state.editor_suggestion_status.get(
                        index,
                        "pending",
                    )

                    if decision_status != "pending":
                        st.success(f"Decision saved: {decision_status.title()}")
                        continue

                    if requires_confirmation:
                        confirmed = st.checkbox(
                            "I confirm this suggestion is factually accurate.",
                            key=(
                                f"confirm_{st.session_state.editor_run_id}_"
                                f"{index}"
                            ),
                        )
                    else:
                        confirmed = True

                    revising = (
                        st.session_state.editor_revising_index == index
                    )

                    if revising:
                        with st.form(
                            key=(
                                f"revision_form_{st.session_state.editor_run_id}_"
                                f"{index}"
                            )
                        ):
                            revision_feedback = st.text_area(
                                "How should this suggestion change?",
                                placeholder=(
                                    "Describe the correction or wording you want. "
                                    "AI will re-check it against your CV."
                                ),
                                key=(
                                    f"revision_feedback_"
                                    f"{st.session_state.editor_run_id}_{index}"
                                ),
                            )
                            submit_revision = st.form_submit_button(
                                "Submit revision for AI review",
                                type="primary",
                            )

                        if submit_revision:
                            if not revision_feedback.strip():
                                st.warning("Enter revision instructions first.")
                            else:
                                try:
                                    with st.spinner(
                                        "Re-checking your revision against the CV..."
                                    ):
                                        revised = revise_cv_suggestion(
                                            cv_data,
                                            st.session_state.raw_cv or "",
                                            suggestion,
                                            revision_feedback,
                                        )
                                    result["suggestions"][index] = revised
                                    st.session_state.editor_suggestion_status[
                                        index
                                    ] = "pending"
                                    st.session_state.editor_revising_index = None
                                    st.session_state.editor_run_id += 1
                                    st.success(
                                        "AI returned a revised suggestion. "
                                        "Review it and choose Accept or Reject."
                                    )
                                    st.rerun()
                                except Exception as error:
                                    st.error(f"Could not revise suggestion: {error}")
                    else:
                        accept_col, revise_col, reject_col = st.columns(3)

                        with accept_col:
                            accept_clicked = st.button(
                                "Accept",
                                key=(
                                    f"accept_{st.session_state.editor_run_id}_"
                                    f"{index}"
                                ),
                                disabled=not confirmed,
                                use_container_width=True,
                            )

                        with revise_col:
                            revise_clicked = st.button(
                                "Revise",
                                key=(
                                    f"revise_{st.session_state.editor_run_id}_"
                                    f"{index}"
                                ),
                                use_container_width=True,
                            )

                        with reject_col:
                            reject_clicked = st.button(
                                "Reject",
                                key=(
                                    f"reject_{st.session_state.editor_run_id}_"
                                    f"{index}"
                                ),
                                use_container_width=True,
                            )

                        if accept_clicked:
                            try:
                                with st.spinner(
                                    "Applying and saving this accepted suggestion..."
                                ):
                                    save_accepted_editor_suggestion(
                                        index,
                                        suggestion,
                                    )
                                st.success(
                                    "Accepted suggestion applied and saved. "
                                    "CV Maker will use this updated CV."
                                )
                                st.rerun()
                            except Exception as error:
                                st.error(f"Could not apply suggestion: {error}")

                        if revise_clicked:
                            st.session_state.editor_revising_index = index
                            st.rerun()

                        if reject_clicked:
                            st.session_state.editor_suggestion_status[
                                index
                            ] = "rejected"
                            st.rerun()

            # --------------------------------------------------
            # SAVE STATUS
            # --------------------------------------------------

            if st.session_state.editor_saved:

                st.success(
                    "Your edited CV is now the active CV. "
                    "The previous saved CV remains available "
                    "under Saved CVs."
                )


# --------------------------------------------------
# JOB MATCHER
# --------------------------------------------------

elif page == "Job Matcher":

    st.title("Job Description Matcher")

    cv_data = require_cv()
    if cv_data is not None:

        job_description = st.text_area(
            "Paste the job description",
            height=280,
            placeholder="Paste the complete job description here...",
        )

        if st.button(
            "Analyze Job Match",
            type="primary",
            use_container_width=True,
        ):

            if not job_description.strip():

                st.warning(
                    "Please enter a job description."
                )

            else:

                try:

                    with st.spinner(
                        "Analyzing job compatibility..."
                    ):

                        result = match_cv_to_job(
                            cv_data,
                            job_description,
                            st.session_state.raw_cv,
                        )

                    st.success(
                        "Job matching completed!"
                    )

                    display_json(result)

                except Exception as error:

                    st.error(
                        f"Job matching failed: {error}"
                    )


# --------------------------------------------------
# CV MAKER + HUMAN APPROVAL
# --------------------------------------------------

elif page == "CV Maker":

    st.title("CV Maker")

    st.write(
        "Generate a professional CV, review the AI-generated "
        "content, request revisions, and approve the final documents."
    )

    cv_data = require_cv()
    if cv_data is not None:

        # --------------------------------------------------
        # START NEW CV WORKFLOW
        # --------------------------------------------------

        if not st.session_state.approval_started:

            st.info(
                "Generate your CV to begin the human review process."
            )

            if st.button(
                "Generate CV for Review",
                type="primary",
                use_container_width=True,
            ):

                try:

                    with st.spinner(
                        "Generating CV and starting approval workflow..."
                    ):

                        workflow = start_cv_approval(
                            cv_data,
                            st.session_state.raw_cv,
                        )

                        enriched_cv = workflow["cv_data"]
                        if (
                            enriched_cv.model_dump(mode="json")
                            != cv_data.model_dump(mode="json")
                        ):
                            st.session_state.cv_id = save_cv(
                                enriched_cv,
                                st.session_state.raw_cv or "",
                            )
                            st.session_state.cv_data = enriched_cv
                            reset_editor_state()

                        st.session_state.approval_thread_id = (
                            workflow["thread_id"]
                        )

                    st.session_state.approval_result = (
                        workflow["result"]
                    )

                    st.session_state.approval_started = True

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Could not start CV workflow: {error}"
                    )

        # --------------------------------------------------
        # ACTIVE APPROVAL WORKFLOW
        # --------------------------------------------------

        if st.session_state.approval_started:

            result = st.session_state.approval_result or {}

            interruptions = result.get(
                "__interrupt__",
                [],
            )

            # --------------------------------------------------
            # WAITING FOR HUMAN REVIEW
            # --------------------------------------------------

            if interruptions:

                review = interruptions[0].value

                st.divider()

                st.subheader("CV Review")

                st.info(
                    review.get(
                        "message",
                        "Review the generated CV content.",
                    )
                )

                revision_count = review.get(
                    "revision_count",
                    0,
                )

                st.caption(
                    f"Revision rounds used: {revision_count}/3"
                )

                # ----------------------------------------------
                # CANDIDATE INFORMATION
                # ----------------------------------------------

                with st.expander(
                    "Candidate Information",
                    expanded=False,
                ):

                    display_json(
                        review.get("candidate", {})
                    )

                # ----------------------------------------------
                # GENERATED CONTENT
                # ----------------------------------------------

                st.subheader("Generated CV Content")

                display_json(
                    review.get("generated_content", {})
                )

                st.divider()

                st.subheader("Review Decision")

                # ----------------------------------------------
                # APPROVE
                # ----------------------------------------------

                col1, col2 = st.columns(2)

                with col1:

                    if st.button(
                        "Approve CV",
                        type="primary",
                        use_container_width=True,
                    ):

                        try:

                            with st.spinner(
                                "Approving CV and generating documents..."
                            ):

                                updated_result = resume_cv_approval(
                                    st.session_state.approval_thread_id,
                                    {
                                        "action": "approve",
                                    },
                                )

                            st.session_state.approval_result = (
                                updated_result
                            )

                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Approval failed: {error}"
                            )

                # ----------------------------------------------
                # REJECT
                # ----------------------------------------------

                with col2:

                    if st.button(
                        "Reject CV",
                        use_container_width=True,
                    ):

                        st.session_state.show_rejection = True

                if st.session_state.show_rejection:

                    rejection_feedback = st.text_area(
                        "Reason for rejection",
                        key="rejection_feedback",
                    )

                    if st.button(
                        "Confirm Rejection"
                    ):

                        try:

                            with st.spinner(
                                "Processing rejection..."
                            ):

                                updated_result = resume_cv_approval(
                                    st.session_state.approval_thread_id,
                                    {
                                        "action": "reject",
                                        "feedback": rejection_feedback,
                                    },
                                )

                            st.session_state.approval_result = (
                                updated_result
                            )

                            st.session_state.show_rejection = False

                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Rejection failed: {error}"
                            )

                # ----------------------------------------------
                # REQUEST REVISION
                # ----------------------------------------------

                st.divider()

                st.subheader("Request Changes")

                revision_feedback = st.text_area(
                    "Describe what you want changed",
                    placeholder=(
                        "Example: Make the professional summary "
                        "more concise and emphasize Python experience."
                    ),
                    key="revision_feedback",
                )

                if st.button(
                    "Request Revision",
                    use_container_width=True,
                ):

                    if not revision_feedback.strip():

                        st.warning(
                            "Please provide feedback before requesting a revision."
                        )

                    elif revision_count >= 3:

                        st.error(
                            "Maximum revision rounds reached."
                        )

                    else:

                        try:

                            with st.spinner(
                                "Revising CV content based on your feedback..."
                            ):

                                updated_result = resume_cv_approval(
                                    st.session_state.approval_thread_id,
                                    {
                                        "action": "revise",
                                        "feedback": revision_feedback,
                                    },
                                )

                            st.session_state.approval_result = (
                                updated_result
                            )

                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Revision failed: {error}"
                            )

            # --------------------------------------------------
            # WORKFLOW COMPLETED
            # --------------------------------------------------

            else:

                approval_status = result.get(
                    "approval_status"
                )

                if approval_status == "approved":

                    st.success(
                        "CV approved! Your documents are ready."
                    )

                    st.subheader("Download Final CV")

                    docx_path = result.get("docx_path")

                    pdf_path = result.get("pdf_path")

                    col1, col2 = st.columns(2)

                    with col1:

                        if docx_path and Path(docx_path).is_file():

                            st.download_button(
                                "Download Word CV",
                                data=Path(docx_path).read_bytes(),
                                file_name="approved_cv.docx",
                                mime=(
                                    "application/vnd.openxmlformats-officedocument."
                                    "wordprocessingml.document"
                                ),
                                use_container_width=True,
                            )

                        else:

                            st.error(
                                "Word document not found."
                            )

                    with col2:

                        if pdf_path and Path(pdf_path).is_file():

                            st.download_button(
                                "Download PDF CV",
                                data=Path(pdf_path).read_bytes(),
                                file_name="approved_cv.pdf",
                                mime="application/pdf",
                                use_container_width=True,
                            )

                        else:

                            st.error(
                                "PDF document not found."
                            )

                elif approval_status == "rejected":

                    st.error(
                        "This CV was rejected."
                    )

                    for error in result.get("errors", []):
                        st.write(f"- {error}")

                else:

                    st.warning(
                        "The approval workflow has ended without approval."
                    )

            # --------------------------------------------------
            # START ANOTHER WORKFLOW
            # --------------------------------------------------

            st.divider()

            if st.button(
                "Start New CV Approval",
                use_container_width=True,
            ):

                reset_approval_state()

                st.rerun()


# --------------------------------------------------
# SAVED CVS
# --------------------------------------------------

elif page == "Saved CVs":

    st.title("Saved CVs")

    try:

        saved_cvs = list_saved_cvs()

    except Exception as error:

        saved_cvs = []

        st.error(
            f"Could not retrieve saved CVs: {error}"
        )

    if not saved_cvs:

        st.info(
            "No saved CVs found."
        )

    else:

        st.write(
            f"Total saved CVs: {len(saved_cvs)}"
        )

        for cv in saved_cvs:

            with st.container(border=True):

                col1, col2 = st.columns([3, 1])

                with col1:

                    st.subheader(
                        cv.get("full_name") or "Unnamed Candidate"
                    )

                    st.caption(
                        f"Saved: {cv.get('created_at', 'Unknown')}"
                    )

                with col2:

                    if st.button(
                        "Load CV",
                        key=f"load_{cv['cv_id']}",
                    ):

                        try:

                            result = load_cv(
                                cv["cv_id"]
                            )

                            if result:

                                set_active_cv(
                                    result["cv_data"],
                                    result["raw_cv"],
                                    result["cv_id"],
                                )

                                st.success(
                                    f"Loaded {result['full_name']}"
                                )

                                st.rerun()

                            else:

                                st.error(
                                    "Could not load this CV."
                                )

                        except Exception as error:

                            st.error(
                                f"Could not load CV: {error}"
                            )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "CV Intelligence System | Built with Python, "
    "LangGraph, Gemini, and Streamlit"
)
