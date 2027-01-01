import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.nodes.editor_nodes import _parse_cv_date
from app.schemas.cv_schema import (
    CVAnalysis,
    CVExtraction,
    CVGeneratedContent,
    CVLink,
    CVSection,
    CVSuggestion,
    GeneratedExperience,
    GeneratedProject,
    Project,
    SkillCategory,
    WorkExperience,
)
from app.nodes.maker_nodes import _enrich_legacy_candidate, generate_cv_content
from app.nodes.parser_nodes import (
    _preserve_source_links,
    extract_cv_information,
)
from app.services.cv_document_generator import generate_docx, generate_pdf
from app.services.cv_edit_service import apply_cv_suggestions
from app.services.document_service import extract_text_from_file
from app.workflows.workflow_manager import (
    accept_cv_suggestion,
    revise_cv_suggestion,
)


class EditorFixTests(unittest.TestCase):
    def make_editor_app(self, cv, suggestions, run_id):
        app_path = (
            Path(__file__).resolve().parents[1]
            / "app"
            / "ui"
            / "streamlit_app.py"
        )
        app = AppTest.from_file(str(app_path), default_timeout=20).run()
        app.session_state["cv_data"] = cv
        app.session_state["raw_cv"] = "Synthetic source CV"
        app.session_state["editor_result"] = {
            "analysis": CVAnalysis(overall_score=80),
            "suggestions": suggestions,
        }
        app.session_state["editor_run_id"] = run_id
        app.session_state["editor_suggestion_status"] = {}
        app.session_state["editor_revising_index"] = None
        app.radio[0].set_value("CV Editor").run()
        return app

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

    def test_accept_applies_an_exact_replacement(self):
        cv = CVExtraction(technical_skills=["Python"])
        suggestion = CVSuggestion(
            section="Skills",
            original_text="Python",
            suggested_text="Python programming",
            reason="Clarify skill",
        )

        updated = accept_cv_suggestion(cv, "Python", suggestion)

        assert updated.technical_skills == ["Python programming"]

    def test_accept_manual_change_uses_ai_and_preserves_existing_facts(self):
        cv = CVExtraction(
            full_name="Test User",
            technical_skills=["Python"],
        )
        updated = cv.model_copy(
            update={"technical_skills": ["Python", "JavaScript"]}
        )
        suggestion = CVSuggestion(
            section="Technical Skills",
            suggested_text="Add JavaScript to the skills list.",
            reason="JavaScript appears in project evidence.",
            supporting_evidence="The source CV says JavaScript.",
        )

        with patch(
            "app.workflows.workflow_manager.generate_structured_response",
            return_value=updated,
        ):
            result = accept_cv_suggestion(
                cv,
                "Project used JavaScript.",
                suggestion,
            )

        assert result.technical_skills == ["Python", "JavaScript"]

    def test_accept_rejects_unsupported_ai_additions(self):
        cv = CVExtraction(technical_skills=["Python"])
        updated = cv.model_copy(
            update={"technical_skills": ["Python", "Kubernetes"]}
        )
        suggestion = CVSuggestion(
            section="Skills",
            suggested_text="Add JavaScript.",
            reason="Evidence indicates JavaScript.",
            supporting_evidence="JavaScript is used in the project.",
        )

        with patch(
            "app.workflows.workflow_manager.generate_structured_response",
            return_value=updated,
        ):
            with self.assertRaisesRegex(ValueError, "not supported"):
                accept_cv_suggestion(
                    cv,
                    "The project used JavaScript.",
                    suggestion,
                )

    def test_revision_prompt_includes_user_feedback(self):
        cv = CVExtraction(full_name="Test User")
        original = CVSuggestion(
            section="Summary",
            suggested_text="Use a more specific summary.",
            reason="The current profile is broad.",
        )
        revised = original.model_copy(
            update={"suggested_text": "Focus the summary on Python projects."}
        )

        with patch(
            "app.workflows.workflow_manager.generate_structured_response",
            return_value=revised,
        ) as generate:
            result = revise_cv_suggestion(
                cv,
                "Python project experience.",
                original,
                "Make it focus on Python projects.",
            )

        assert result.suggested_text == revised.suggested_text
        assert "Make it focus on Python projects." in generate.call_args.args[0]

    def test_ui_reject_isolated_and_accept_updates_active_cv(self):
        cv = CVExtraction(full_name="Test User", technical_skills=["Python"])
        suggestions = [
            CVSuggestion(
                section="Skills",
                original_text="Python",
                suggested_text="Python 3",
                reason="Clarify skill",
            ),
            CVSuggestion(
                section="Projects",
                suggested_text="Add supported project evidence",
                reason="Manual recommendation",
            ),
        ]
        updated = cv.model_copy(
            update={"technical_skills": ["Python 3"]}
        )

        with patch(
            "app.services.cv_storage.save_cv",
            return_value="mock-cv-id",
        ), patch(
            "app.workflows.workflow_manager.accept_cv_suggestion",
            return_value=updated,
        ):
            app = self.make_editor_app(cv, suggestions, run_id=20)
            self.assertEqual(len(app.exception), 0)

            app.button[3].click().run()
            self.assertEqual(
                app.session_state["editor_suggestion_status"][0],
                "rejected",
            )
            self.assertEqual(
                app.session_state["editor_suggestion_status"].get(
                    1,
                    "pending",
                ),
                "pending",
            )

            app.button[1].click().run()
            self.assertEqual(
                app.session_state["editor_suggestion_status"][1],
                "accepted",
            )
            self.assertEqual(
                app.session_state["cv_data"].technical_skills,
                ["Python 3"],
            )
            self.assertEqual(len(app.exception), 0)

    def test_ui_revision_submits_feedback_and_returns_pending_proposal(self):
        cv = CVExtraction(full_name="Test User")
        original = CVSuggestion(
            section="Projects",
            suggested_text="Old proposal",
            reason="Old reason",
        )
        revised = original.model_copy(
            update={
                "suggested_text": "Revised proposal",
                "reason": "Incorporates the user's request",
            }
        )

        with patch(
            "app.workflows.workflow_manager.revise_cv_suggestion",
            return_value=revised,
        ) as revise:
            app = self.make_editor_app(cv, [original], run_id=30)
            app.button[2].click().run()
            app.text_area[0].set_value("Focus on supported skills.")
            app.button[1].click().run()

            self.assertTrue(revise.called)
            self.assertEqual(
                app.session_state["editor_result"]["suggestions"][0]
                .suggested_text,
                "Revised proposal",
            )
            self.assertEqual(
                app.session_state["editor_suggestion_status"][0],
                "pending",
            )
            self.assertEqual(len(app.exception), 0)

    def test_maker_keeps_source_entries_and_falls_back_to_source_text(self):
        cv = CVExtraction(
            full_name="Test User",
            work_experience=[
                WorkExperience(
                    job_title="Assistant",
                    company="Example Co",
                    description="Supported daily operations.",
                )
            ],
            projects=[
                Project(
                    name="Portfolio",
                    description="Created a portfolio website.",
                    technologies=["HTML"],
                )
            ],
        )
        generated = CVGeneratedContent(
            work_experience=[
                GeneratedExperience(job_title="Hallucinated", bullets=[])
            ],
            projects=[
                GeneratedProject(name="Hallucinated", bullets=[])
            ],
        )

        with patch(
            "app.nodes.maker_nodes.generate_structured_response",
            return_value=generated,
        ):
            result = generate_cv_content(
                {
                    "cv_data": cv,
                    "generated_content": None,
                    "is_valid": True,
                    "errors": [],
                }
            )["generated_content"]

        assert result.work_experience[0].job_title == "Assistant"
        assert result.work_experience[0].company == "Example Co"
        assert result.work_experience[0].bullets == [
            "Supported daily operations."
        ]
        assert result.projects[0].name == "Portfolio"
        assert result.projects[0].technologies == ["HTML"]
        assert result.projects[0].bullets == ["Created a portfolio website."]

    def test_legacy_cv_enrichment_adds_links_without_losing_existing_fields(self):
        old_cv = CVExtraction(
            full_name="Grace Hopper",
            technical_skills=["Java", "Python"],
        )
        extracted = CVExtraction(
            full_name="Grace Hopper",
            contact_links=[
                CVLink(
                    label="LinkedIn",
                    url="https://www.linkedin.com/in/gracehopper/",
                )
            ],
            honors=["Dean's List"],
            relevant_coursework=["Data Structures and Analysis"],
            extraction_version=2,
        )

        with patch(
            "app.nodes.maker_nodes.extract_cv_information",
            return_value={"extraction_draft": extracted},
        ):
            result = _enrich_legacy_candidate(
                old_cv,
                "Grace Hopper source CV with LinkedIn and academic details.",
            )

        assert result.full_name == "Grace Hopper"
        assert result.technical_skills == ["Java", "Python"]
        assert result.contact_links[0].url.endswith("/gracehopper/")
        assert result.honors == ["Dean's List"]
        assert result.relevant_coursework == ["Data Structures and Analysis"]
        assert result.extraction_version == 2

    def test_parser_recovers_literal_links_from_grace_source_pdf(self):
        source_path = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "input"
            / "Grace Freshman.pdf"
        )
        source = extract_text_from_file(str(source_path))
        model_response = CVExtraction(full_name="Grace Hopper")

        with patch(
            "app.nodes.parser_nodes.generate_structured_response",
            return_value=model_response,
        ) as generate:
            result = extract_cv_information({"raw_cv": source})[
                "extraction_draft"
            ]

        urls = {link.url for link in result.contact_links}
        assert "https://www.linkedin.com/in/gracehopper/" in urls
        assert "https://github.com/gracehopper" in urls
        prompt = generate.call_args.args[0]
        assert "Every heading, category, line, link, date, number" in prompt
        assert "additional_sections" in prompt

    def test_old_saved_cv_json_loads_with_expanded_schema_defaults(self):
        old_json = (
            '{"full_name":"Legacy Candidate",'
            '"technical_skills":["Python"],"education":[]}'
        )
        cv = CVExtraction.model_validate_json(old_json)
        assert cv.extraction_version == 1
        assert cv.contact_links == []
        assert cv.skill_categories == []
        assert cv.additional_sections == []

    def test_maker_prompt_fact_checks_against_original_source(self):
        cv = CVExtraction(
            extraction_version=2,
            full_name="Grace Hopper",
            technical_skills=["JavaScript"],
        )
        source = (
            "Grace Hopper\n"
            "LinkedIn: https://www.linkedin.com/in/gracehopper/\n"
            "JavaScript project details"
        )

        with patch(
            "app.nodes.maker_nodes.generate_structured_response",
            return_value=CVGeneratedContent(),
        ) as generate:
            generate_cv_content(
                {
                    "cv_data": cv,
                    "raw_cv": source,
                    "generated_content": None,
                    "is_valid": True,
                    "errors": [],
                }
            )

        prompt = generate.call_args.args[0]
        assert source in prompt
        assert "Never drop a source category" in prompt
        assert "Do not invent employers" in prompt

    def test_document_exports_preserve_template_style_and_all_categories(self):
        cv = CVExtraction(
            extraction_version=2,
            full_name="Test User",
            email="test@example.com",
            contact_links=[
                CVLink(label="LinkedIn", url="https://linkedin.com/in/test"),
                CVLink(label="GitHub", url="https://github.com/test"),
                CVLink(
                    label="Certification Verification",
                    url="https://coursera.org/verify/example",
                ),
            ],
            location="Chapel Hill, NC",
            education=[
                {
                    "degree": "BS Computer Science",
                    "institution": "Example University",
                    "start_date": "2023",
                    "end_date": "2027",
                    "details": ["Major GPA: 3.8/4.0"],
                }
            ],
            skill_categories=[
                SkillCategory(
                    category="Programming Languages",
                    skills=["JavaScript", "Python"],
                ),
                SkillCategory(
                    category="Operating Systems and Tools",
                    skills=["Git", "Linux"],
                ),
            ],
            work_experience=[
                {
                    "job_title": "Assistant",
                    "company": "Example Co",
                    "start_date": "2024",
                    "end_date": "Present",
                    "location": "Chapel Hill, NC",
                    "description": "Supported daily operations.",
                    "highlights": ["Mentored 600 students."],
                }
            ],
            projects=[
                Project(
                    name="Magnolia Bakery",
                    start_date="Jan 2024",
                    end_date="Present",
                    highlights=["Built a website using HTML, CSS, and JavaScript."],
                    technologies=["HTML", "CSS", "JavaScript"],
                )
            ],
            honors=["Dean's List (4x)"],
            relevant_coursework=["Data Structures and Analysis"],
            certifications=[
                "IBM Generative AI Applications: Get Started",
                (
                    "IBM Generative AI Applications: Get Started "
                    "(https://coursera.org/verify/example)"
                ),
            ],
            activities=["Teaching Assistant"],
            additional_sections=[
                CVSection(
                    title="Community Leadership",
                    entries=["Food distribution volunteer"],
                )
            ],
        )
        generated = CVGeneratedContent(
            professional_summary="Computer science student.",
            work_experience=[
                GeneratedExperience(
                    job_title="Assistant",
                    company="Example Co",
                    bullets=["Mentored 600 students."],
                )
            ],
            projects=[
                GeneratedProject(
                    name="Magnolia Bakery",
                    bullets=[
                        "Built a website using HTML, CSS, and JavaScript."
                    ],
                    technologies=["HTML", "CSS", "JavaScript"],
                )
            ],
        )

        with TemporaryDirectory() as output_dir:
            with patch(
                "app.services.cv_document_generator.get_output_directory",
                return_value=Path(output_dir),
            ):
                docx_path = Path(generate_docx(cv, generated))
                pdf_path = Path(generate_pdf(cv, generated))

            assert docx_path.is_file()
            assert pdf_path.is_file()
            assert pdf_path.stat().st_size > 0
            import pymupdf

            with pymupdf.open(pdf_path) as pdf_document:
                assert pdf_document[0].rect.width == 612
                assert pdf_document[0].rect.height == 792
            pdf_text = extract_text_from_file(str(pdf_path))
            assert "Test User" in pdf_text
            assert "2024 - Present" in pdf_text
            for expected in (
                "linkedin.com/in/test",
                "github.com/test",
                "Programming Languages: JavaScript, Python",
                "Major GPA: 3.8/4.0",
                "Dean's List (4x)",
                "Data Structures and Analysis",
                "IBM Generative AI Applications: Get Started",
                "https://coursera.org/verify/example",
                "Mentored 600 students.",
                "Magnolia Bakery",
                "Food distribution volunteer",
            ):
                assert expected in pdf_text, expected

            from docx import Document

            document = Document(docx_path)
            assert not document.tables
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
            assert "2023 - 2027" in text
            assert "2024 - Present" in text
            assert "https://linkedin.com/in/test" in text
            assert "COMMUNITY LEADERSHIP" in text
            assert "Computer science student." in pdf_text
            assert "PROFESSIONAL SUMMARY" not in pdf_text

            assert pdf_text.count("IBM Generative AI Applications: Get Started") == 1
            assert pdf_text.count("https://coursera.org/verify/example") == 1
            section_order = [
                "TECHNICAL SKILLS",
                "EDUCATION",
                "EXPERIENCE",
                "PROJECTS",
                "CERTIFICATIONS",
            ]
            section_positions = [pdf_text.index(section) for section in section_order]
            assert section_positions == sorted(section_positions)

    def test_certification_variants_collapse_without_losing_distinct_credentials(self):
        cv = CVExtraction(
            certifications=[
                " Generative AI Applications: Get Started — IBM, Coursera ",
                (
                    "generative AI applications: get started — IBM, Coursera "
                    "(https://coursera.org/verify/example)"
                ),
                "Python Essentials — Cisco",
                "Cloud Fundamentals — Example Provider",
            ]
        )

        assert len(cv.certifications) == 3
        assert cv.certifications[0].endswith(
            "(https://coursera.org/verify/example)"
        )
        assert "Python Essentials — Cisco" in cv.certifications
        assert "Cloud Fundamentals — Example Provider" in cv.certifications
        url_only = CVExtraction(
            certifications=["https://coursera.org/verify/orphan"]
        )
        assert url_only.certifications == [
            "https://coursera.org/verify/orphan"
        ]

    def test_grace_freshman_facts_and_profile_links_survive_pdf_export(self):
        source_path = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "input"
            / "Grace Freshman.pdf"
        )
        source_text = extract_text_from_file(str(source_path))
        cv = CVExtraction(
            extraction_version=2,
            full_name="Grace Hopper",
            email="gracehopper@gmail.com",
            phone="(123) 456-7890",
            education=[
                {
                    "institution": "University of North Carolina at Chapel Hill",
                    "degree": "B.A. Computer Science & B.A. Economics | GPA: 3.8/4.0",
                    "start_date": "Aug 2023",
                    "end_date": "May 2027",
                    "details": [
                        "Honors: Dean's List (Fall '23, Spring '24), Honors Carolina (Top 10% of class admitted)"
                    ],
                }
            ],
            skill_categories=[
                SkillCategory(
                    category="Programming Languages",
                    skills=["Java", "Python", "HTML", "CSS"],
                ),
                SkillCategory(
                    category="Operating Systems and Tools",
                    skills=["Git", "Linux", "Windows", "Docker"],
                ),
            ],
            work_experience=[
                WorkExperience(
                    job_title="Teaching Assistant",
                    company="UNC-Chapel Hill",
                    location="Chapel Hill, NC",
                    start_date="Jan 2024",
                    end_date="Present",
                    highlights=[
                        "Mentoring and assisting over 600 Introduction to Programming students."
                    ],
                ),
                WorkExperience(
                    job_title="Lifeguard",
                    company="Cary Swim Club",
                    location="Cary, NC",
                    start_date="May 2023",
                    end_date="Aug 2023",
                    highlights=[
                        "Maintained a safe swimming environment by monitoring pool activities and enforcing safety regulations."
                    ],
                ),
            ],
            projects=[
                Project(
                    name="Magnolia Bakery",
                    location="Cary, NC",
                    start_date="Jan 2024",
                    end_date="Present",
                    technologies=["HTML", "CSS", "JavaScript"],
                    highlights=[
                        "Designed and developed a responsive bakery website using HTML, CSS, and JavaScript."
                    ],
                ),
                Project(
                    name="Data Structures Project",
                    start_date="Mar 2024",
                    end_date="Apr 2024",
                    technologies=["Java"],
                    highlights=[
                        "Implemented linked lists, binary trees, priority queues, and max heaps in Java."
                    ],
                ),
                Project(
                    name="Pokémon Mini Game",
                    start_date="May 2023",
                    technologies=["Python", "Pygame"],
                    highlights=[
                        "Created a short Pokémon storyline in Python using Pygame, with music, sound effects, and simple animations."
                    ],
                ),
            ],
            relevant_coursework=[
                "Data Structures and Analysis",
                "Introduction to Programming and Data Science",
            ],
        )
        _preserve_source_links(cv, source_text)
        generated = CVGeneratedContent(
            professional_summary=(
                "Computer science and economics student with programming "
                "project and teaching experience."
            ),
            work_experience=[
                GeneratedExperience(
                    job_title=item.job_title,
                    company=item.company,
                    bullets=item.highlights,
                )
                for item in cv.work_experience
            ],
            projects=[
                GeneratedProject(
                    name=item.name,
                    technologies=item.technologies,
                    bullets=item.highlights,
                )
                for item in cv.projects
            ],
        )

        with TemporaryDirectory() as output_dir:
            with patch(
                "app.services.cv_document_generator.get_output_directory",
                return_value=Path(output_dir),
            ):
                pdf_path = generate_pdf(cv, generated)
            output_text = extract_text_from_file(pdf_path)

        for expected in (
            "gracehopper@gmail.com",
            "https://www.linkedin.com/in/gracehopper/",
            "https://github.com/gracehopper",
            "B.A. Computer Science & B.A. Economics",
            "GPA: 3.8/4.0",
            "Honors Carolina",
            "Operating Systems and Tools",
            "600 Introduction to Programming students",
            "Magnolia Bakery",
            "JavaScript",
            "Data Structures Project",
            "Pokémon Mini Game",
            "Cary Swim Club",
            "Data Structures and Analysis",
        ):
            self.assertIn(expected, output_text)


if __name__ == "__main__":
    unittest.main()
