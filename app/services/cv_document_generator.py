from pathlib import Path
import re
from xml.sax.saxutils import escape
from docx import Document
from docx.shared import Inches, Pt

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle
)
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    HRFlowable
)

from app.schemas.cv_schema import (
    CVExtraction,
    CVGeneratedContent
)


def safe_filename(name: str) -> str:

    name = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        name
    )

    return name.strip("_") or "candidate"


def get_output_directory() -> Path:

    output_dir = Path("data/output")

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    return output_dir


def generate_docx(
    cv_data: CVExtraction,
    generated: CVGeneratedContent
) -> str:
    """
    Generate a professionally formatted Word CV.
    """

    document = Document()

    section = document.sections[0]

    section.top_margin = Inches(0.6)
    section.bottom_margin = Inches(0.6)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)

    # Default font
    styles = document.styles

    styles["Normal"].font.name = "Arial"
    styles["Normal"].font.size = Pt(10)

    # Candidate name
    name = document.add_heading(
        cv_data.full_name or "Candidate",
        level=0
    )

    name.alignment = 1

    # Contact information
    contact = []

    if cv_data.email:
        contact.append(cv_data.email)

    if cv_data.phone:
        contact.append(cv_data.phone)

    if contact:
        paragraph = document.add_paragraph(
            escape(" | ".join(contact))
        )

        paragraph.alignment = 1

    # Professional summary
    if generated.professional_summary:

        document.add_heading(
            "Professional Summary",
            level=1
        )

        document.add_paragraph(
            escape(generated.professional_summary)
        )

    # Skills
    if cv_data.technical_skills:

        document.add_heading(
            "Technical Skills",
            level=1
        )

        document.add_paragraph(
            escape(", ".join(cv_data.technical_skills))
        )

    # Education
    if cv_data.education:

        document.add_heading(
            escape("Education"),
            level=1
        )

        for education in cv_data.education:

            parts = [
                education.degree,
                education.institution
            ]

            title = " | ".join(
                part for part in parts if part
            )

            if title:
                document.add_paragraph(
                    title,
                    style="List Bullet"
                )

            dates = " - ".join(
                part for part in [
                    education.start_date,
                    education.end_date
                ] if part
            )

            if dates:
                document.add_paragraph(dates)

    # Work experience
    if generated.work_experience:

        document.add_heading(
            "Work Experience",
            level=1
        )

        for experience in generated.work_experience:

            title = " | ".join(
                part for part in [
                    experience.job_title,
                    experience.company
                ] if part
            )

            if title:
                document.add_paragraph(
                    title,
                    style="Heading 2"
                )

            for bullet in experience.bullets:

                document.add_paragraph(
                    bullet,
                    style="List Bullet"
                )

    # Projects
    if generated.projects:

        document.add_heading(
            "Projects",
            level=1
        )

        for project in generated.projects:

            if project.name:
                document.add_paragraph(
                    escape(project.name),
                    style="Heading 2"
                )

            for bullet in project.bullets:

                document.add_paragraph(
                    bullet,
                    style="List Bullet"
                )

            if project.technologies:

                document.add_paragraph(
                    escape("Technologies: "
                    + ", ".join(project.technologies))
                )

    # Certifications
    if cv_data.certifications:

        document.add_heading(
            escape("Certifications"),
            level=1
        )

        for certification in cv_data.certifications:

            document.add_paragraph(
                escape(certification),
                style="List Bullet"
            )

    output_dir = get_output_directory()

    filename = (
        safe_filename(cv_data.full_name or "candidate")
        + "_CV.docx"
    )

    output_path = output_dir / filename

    document.save(output_path)

    return str(output_path)


def generate_pdf(
    cv_data: CVExtraction,
    generated: CVGeneratedContent
) -> str:
    """
    Generate a professionally formatted PDF CV, ensure IVY league level of CV formatting and layout is used.
    """

    output_dir = get_output_directory()

    filename = (
        safe_filename(cv_data.full_name or "candidate")
        + "_CV.pdf"
    )

    output_path = output_dir / filename

    pdf = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch
    )

    styles = getSampleStyleSheet()

    name_style = ParagraphStyle(
        "CandidateName",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1F3A5F"),
        spaceAfter=6
    )

    section_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#1F3A5F"),
        spaceBefore=12,
        spaceAfter=5
    )

    body_style = styles["BodyText"]

    bullet_style = ParagraphStyle(
        "BulletText",
        parent=body_style,
        leftIndent=14,
        firstLineIndent=-8,
        spaceAfter=3
    )

    story = []

    # Name
    story.append(
        Paragraph(
            escape(cv_data.full_name or "Candidate"),
            name_style
        )
    )

    # Contact details
    contact = []

    if cv_data.email:
        contact.append(cv_data.email)

    if cv_data.phone:
        contact.append(cv_data.phone)

    if contact:

        story.append(
            Paragraph(
                escape(" | ".join(contact)),
                ParagraphStyle(
                    "Contact",
                    parent=body_style,
                    alignment=TA_CENTER
                )
            )
        )

    story.append(Spacer(1, 10))

    # Summary
    if generated.professional_summary:

        story.append(
            Paragraph(
                escape("Professional Summary"),
                section_style
            )
        )

        story.append(
            Paragraph(
                escape(generated.professional_summary),
                body_style
            )
        )

    # Skills
    if cv_data.technical_skills:

        story.append(
            Paragraph(
                escape("Technical Skills"),
                section_style
            )
        )

        story.append(
            Paragraph(
                escape(", ".join(cv_data.technical_skills)),
                body_style
            )
        )

    # Education
    if cv_data.education:

        story.append(
            Paragraph(
                escape("Education"),
                section_style
            )
        )

        for education in cv_data.education:

            parts = [
                education.degree,
                education.institution
            ]

            title = " | ".join(
                part for part in parts if part
            )

            if title:
                story.append(
                    Paragraph(
                        escape("• " + title),
                        bullet_style
                    )
                )

    # Experience
    if generated.work_experience:

        story.append(
            Paragraph(
                escape("Work Experience"),
                section_style
            )
        )

        for experience in generated.work_experience:

            title = " | ".join(
                part for part in [
                    experience.job_title,
                    experience.company
                ] if part
            )

            if title:
                story.append(
                    Paragraph(
                        escape(title),
                        styles["Heading3"]
                    )
                )

            for bullet in experience.bullets:

                story.append(
                    Paragraph(
                        escape("• " + bullet),
                        bullet_style
                    )
                )

    # Projects
    if generated.projects:

        story.append(
            Paragraph(
                escape("Projects"),
                section_style
            )
        )

        for project in generated.projects:

            if project.name:
                story.append(
                    Paragraph(
                        escape(project.name),
                        styles["Heading3"]
                    )
                )

            for bullet in project.bullets:

                story.append(
                    Paragraph(
                        escape("• " + bullet),
                        bullet_style
                    )
                )

            if project.technologies:

                story.append(
                    Paragraph(
                        escape("Technologies: "
                        + ", ".join(project.technologies)),
                        body_style
                    )
                )

    # Certifications
    if cv_data.certifications:

        story.append(
            Paragraph(
                escape("Certifications"),
                section_style
            )
        )

        for certification in cv_data.certifications:

            story.append(
                Paragraph(
                    escape("• " + certification),
                    bullet_style
                )
            )

    pdf.build(story)

    return str(output_path)