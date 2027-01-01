# CV Intelligence

An AI-powered CV parser, editor, job matcher, and generator built with
Streamlit, LangGraph, and Gemini.

## CV workflow and review behavior

Gemini performs semantic CV extraction, analysis, suggestion writing, revision,
and CV content generation. Pydantic validates the structured Gemini responses;
it does not parse the uploaded document. The extraction schema preserves links,
skill groups, education details, experience/project bullets, honors, coursework,
activities, languages, and additional source sections. Literal URLs are also
recovered from extracted source text if the model misses one. Older saved CVs
are re-extracted into the expanded schema when passed to CV Maker; existing
structured information is merged rather than discarded.

Each suggestion has independent **Accept**, **Revise**, and **Reject** actions:

- **Accept** applies and saves that suggestion to the active structured CV.
  The CV Maker and Job Matcher then receive the updated CV. Manual additions
  are checked against the source text and accepted evidence before saving.
- **Revise** submits the user's instructions to Gemini for a new evidence-based
  suggestion. The revised suggestion returns for a fresh Accept/Reject choice;
  it is not applied until accepted.
- **Reject** marks only that suggestion as rejected. Other suggestions remain
  available for review.

The exported DOCX/PDF uses the Hamza CV as a candidate-neutral presentation
baseline: a centered name/contact header, an unlabelled summary, categorized
skills, then education, experience, projects, and certifications. Candidate
facts and section content come from the current CV, not the example. Certification
variants are normalized to one credential entry, with a verification URL
retained only once. The export uses a restrained, single-column, text-first
layout with conventional headings, standard fonts, no tables or graphics, and
preserved education/employment dates, location, and links. These are broadly
ATS-compatible practices, not a guarantee of any particular ATS score or
hiring outcome.

### Workflow overview

```mermaid
flowchart LR
    U[Upload PDF, DOCX, or TXT] --> P[Parser graph: text extraction + Gemini extraction]
    P --> D[(Active structured CV and saved CV)]
    D --> E[Editor graph: Gemini analysis and suggestions]
    E -->|Accept: apply and save| D
    E -->|Revise: user feedback -> Gemini re-review| E
    E -->|Reject: reject only this item| E
    D --> M[CV Maker graph: Gemini CV writing]
    M --> A[Approval graph: human review]
    A -->|Request revision| M
    A -->|Approve| X[DOCX and PDF export]
    A -->|Reject| Z[Stop without export]
    D --> J[Job Matcher graph: requirements, evidence, and score]
```

### LangGraph topology

Counts below include application nodes only. “Explicit edges” include
transitions to/from LangGraph's virtual `START` and `END`; conditional routes
are listed separately.

| Graph | Nodes | Explicit edges | Conditional routes | Route purpose |
|---|---:|---:|---:|---|
| Parser | 2 | 2 | 2 | Extract only when source text is valid; otherwise stop. |
| Editor | 2 | 3 | 0 | Always proceed from analysis to suggestions. |
| Job Matcher | 4 | 5 | 0 | Validate, analyze requirements, match evidence, calculate score. |
| CV Maker | 2 | 2 | 2 | Generate only when candidate data passes validation. |
| Approval | 3 | 3 | 3 | Approve to export, revise back to review, or reject/stop. |
| **Total** | **13** | **15** | **7** | **22 graph transitions across the five compiled graphs.** |

These are five separate compiled graphs, not one monolithic LangGraph. Their
interlink is the active `CVExtraction`: parsing creates it, accepted editor
changes replace it, and the matcher and maker consume the current value.
Approval receives Gemini-generated content and returns to content revision
until approved, rejected, or the revision limit is reached.

## Run locally

1. Install Python and create/activate a virtual environment.
2. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set `GEMINI_API_KEY` in `.env`.
   Never commit `.env`.
4. Start the app:

   ```powershell
   streamlit run app/ui/streamlit_app.py
   ```

## Deploy to Streamlit Community Cloud

1. Push the project to a GitHub repository without `.env`, `.streamlit/secrets.toml`,
   local databases, uploaded CVs, or virtual environments.
2. In Streamlit Community Cloud, create an app from the repository's `main`
   branch and set the main file to `app/ui/streamlit_app.py`.
3. In the app's **Settings > Secrets**, add the Gemini key in TOML format:

   ```toml
   GEMINI_API_KEY = "paste-a-new-key-here"
   ```

   Use a newly generated key. Do not put it in a source file, README, commit,
   issue, or chat. The app reads Streamlit secrets at runtime; local development
   can use `.env`.

## Data and access warning

The app has no login or per-user data isolation. Saved CVs, including extracted
CV text, are stored in a shared SQLite database. Restrict access to a single
trusted user and do not deploy this app publicly or upload real CVs until
authentication and per-user storage are implemented. Streamlit Community
Cloud's local filesystem is not durable, so saved CVs and workflow state may
disappear after a restart or redeployment.

## Secret exposure response

If a Gemini key has ever been included in a committed file or shared publicly,
revoke it in Google AI Studio and create a replacement. Removing it from the
latest commit does not remove it from Git history.
