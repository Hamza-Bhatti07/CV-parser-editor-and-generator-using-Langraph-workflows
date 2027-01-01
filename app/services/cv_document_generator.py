from dataclasses import dataclass
from pathlib import Path
import re
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from app.schemas.cv_schema import (
    CVExtraction,
    CVGeneratedContent,
    normalize_certifications,
)


_FONT_DIR = Path(reportlab.__file__).resolve().parent / "fonts"


def _register_font(name: str, filename: str) -> None:
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, str(_FONT_DIR / filename)))


_register_font("Resume", "Vera.ttf")
_register_font("Resume-Bold", "VeraBd.ttf")
_register_font("Resume-Italic", "VeraIt.ttf")
pdfmetrics.registerFontFamily(
    "Resume",
    normal="Resume",
    bold="Resume-Bold",
    italic="Resume-Italic",
    boldItalic="Resume-Bold",
)


@dataclass(frozen=True)
class ResumeLine:
    text: str
    kind: str = "body"


def safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", name)
    return cleaned.strip("_") or "candidate"


def get_output_directory() -> Path:
    output_dir = Path("data/output")
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def _unique(values: list[str]) -> list[str]:
    result = []
    seen = set()
    for value in values:
        cleaned = value.strip()
        key = cleaned.casefold()
        if cleaned and key not in seen:
            result.append(cleaned)
            seen.add(key)
    return result


def _dates(start: str | None, end: str | None) -> str:
    return " - ".join(value for value in (start, end) if value)


def _join(*parts: str | None) -> str:
    return " | ".join(part.strip() for part in parts if part and part.strip())


def _source_bullets(
    source: list[str],
    description: str | None,
    generated: list[str],
) -> list[str]:
    source = _unique(source)
    if description and description.casefold() not in {
        item.casefold() for item in source
    }:
        source.append(description)
    generated = _unique(generated)
    if source:
        return generated if len(generated) == len(source) else source
    if description:
        return generated if len(generated) == 1 else [description]
    return generated


def _resume_sections(
    cv_data: CVExtraction,
    generated: CVGeneratedContent,
) -> list[tuple[str, list[ResumeLine]]]:
    sections: list[tuple[str, list[ResumeLine]]] = []

    summary = generated.professional_summary or cv_data.professional_summary
    if summary:
        sections.append(("", [ResumeLine(summary)]))

    skills: list[ResumeLine] = []
    grouped = set()
    for group in cv_data.skill_categories:
        values = _unique(group.skills)
        grouped.update(value.casefold() for value in values)
        if values:
            skills.append(ResumeLine(f"{group.category}: {', '.join(values)}"))
    ungrouped = _unique(
        [skill for skill in cv_data.technical_skills if skill.casefold() not in grouped]
    )
    if ungrouped:
        skills.append(ResumeLine(f"Additional: {', '.join(ungrouped)}"))
    if skills:
        sections.append(("Technical Skills", skills))

    education: list[ResumeLine] = []
    for item in cv_data.education:
        institution = _join(
            item.institution,
            item.location,
            _dates(item.start_date, item.end_date),
        )
        if institution:
            education.append(ResumeLine(institution, "entry"))
        if item.degree:
            education.append(ResumeLine(item.degree))
        education.extend(ResumeLine(detail, "bullet") for detail in item.details)
    if education:
        sections.append(("Education", education))

    experience: list[ResumeLine] = []
    for index, item in enumerate(cv_data.work_experience):
        ai_item = (
            generated.work_experience[index]
            if index < len(generated.work_experience)
            else None
        )
        role = _join(item.job_title, item.company)
        if role:
            experience.append(ResumeLine(role, "entry"))
        meta = _join(item.location, _dates(item.start_date, item.end_date))
        if meta:
            experience.append(ResumeLine(meta, "meta"))
        bullets = _source_bullets(
            item.highlights,
            item.description,
            ai_item.bullets if ai_item else [],
        )
        experience.extend(ResumeLine(value, "bullet") for value in bullets)

    if experience:
        sections.append(("Experience", experience))

    projects: list[ResumeLine] = []
    for index, item in enumerate(cv_data.projects):
        ai_item = generated.projects[index] if index < len(generated.projects) else None
        title = _join(item.name, item.location, _dates(item.start_date, item.end_date))
        if title:
            projects.append(ResumeLine(title, "entry"))
        bullets = _source_bullets(
            item.highlights,
            item.description,
            ai_item.bullets if ai_item else [],
        )
        projects.extend(ResumeLine(value, "bullet") for value in bullets)
        technologies = _unique(
            item.technologies + (ai_item.technologies if ai_item else [])
        )
        if technologies:
            projects.append(
                ResumeLine(f"Technologies: {', '.join(technologies)}", "meta")
            )
    if projects:
        sections.append(("Projects", projects))

    certifications = normalize_certifications(cv_data.certifications)
    embedded_urls = {
        url.rstrip(".,;:").casefold()
        for certification in certifications
        for url in re.findall(
            r"https?://[^\s<>()]+",
            certification,
            re.IGNORECASE,
        )
    }
    certifications.extend(
        link.url
        for link in cv_data.contact_links
        if "verification" in link.label.casefold()
        and link.url.casefold() not in embedded_urls
    )
    certification_lines = [
        ResumeLine(value) for value in _unique(certifications)
    ]
    if certification_lines:
        sections.append(("Certifications", certification_lines))

    for title, values in (
        ("Honors & Awards", cv_data.honors),
        ("Relevant Coursework", cv_data.relevant_coursework),
        ("Activities & Leadership", cv_data.activities),
        ("Languages", cv_data.languages),
    ):
        lines = [ResumeLine(value, "bullet") for value in _unique(values)]
        if lines:
            sections.append((title, lines))

    for section in cv_data.additional_sections:
        lines = [ResumeLine(value, "bullet") for value in _unique(section.entries)]
        if lines:
            sections.append((section.title, lines))
    return sections


def _contact_lines(cv_data: CVExtraction) -> list[str]:
    lines = _unique(
        [cv_data.location or "", cv_data.email or "", cv_data.phone or ""]
        + [
            link.url
            for link in cv_data.contact_links
            if "verification" not in link.label.casefold()
        ]
    )
    return lines


def _output_path(cv_data: CVExtraction, extension: str) -> Path:
    filename = f"{safe_filename(cv_data.full_name or 'candidate')}_CV.{extension}"
    return get_output_directory() / filename


def generate_docx(
    cv_data: CVExtraction,
    generated: CVGeneratedContent,
) -> str:
    """Render a single-column, text-first CV following the supplied templates."""

    document = Document()
    page = document.sections[0]
    page.top_margin = Inches(0.55)
    page.bottom_margin = Inches(0.55)
    page.left_margin = Inches(0.7)
    page.right_margin = Inches(0.7)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(9.5)
    normal.paragraph_format.space_after = Pt(2)
    for style_name in ("Heading 1", "Heading 2"):
        styles[style_name].font.name = "Arial"
        styles[style_name].font.color.rgb = RGBColor(31, 58, 95)
    heading = styles["Heading 1"]
    heading.font.size = Pt(10.5)
    heading.font.bold = True
    heading.paragraph_format.space_before = Pt(8)
    heading.paragraph_format.space_after = Pt(2)
    entry_style = styles["Heading 2"]
    entry_style.font.size = Pt(9.5)
    entry_style.font.bold = True
    entry_style.paragraph_format.space_before = Pt(4)
    entry_style.paragraph_format.space_after = Pt(0)

    name = document.add_paragraph()
    name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = name.add_run(cv_data.full_name or "Candidate")
    run.bold = True
    run.font.name = "Arial"
    run.font.size = Pt(18)
    run.font.color.rgb = RGBColor(31, 58, 95)

    contact = document.add_paragraph(" | ".join(_contact_lines(cv_data)))
    contact.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in contact.runs:
        run.font.size = Pt(8.5)

    for section_title, lines in _resume_sections(cv_data, generated):
        if section_title:
            document.add_heading(section_title.upper(), level=1)
        for line in lines:
            if line.kind == "bullet":
                document.add_paragraph(line.text, style="List Bullet")
            else:
                paragraph = document.add_paragraph()
                run = paragraph.add_run(line.text)
                if line.kind == "entry":
                    run.bold = True
                elif line.kind == "meta":
                    run.italic = True
                    run.font.size = Pt(9)

    path = _output_path(cv_data, "docx")
    document.save(path)
    return str(path)


def generate_pdf(
    cv_data: CVExtraction,
    generated: CVGeneratedContent,
) -> str:
    """Render a matching single-column PDF with conventional ATS headings."""

    path = _output_path(cv_data, "pdf")
    pdf = SimpleDocTemplate(
        str(path),
        pagesize=LETTER,
        rightMargin=0.62 * inch,
        leftMargin=0.62 * inch,
        topMargin=0.48 * inch,
        bottomMargin=0.48 * inch,
    )
    defaults = getSampleStyleSheet()
    navy = colors.HexColor("#1F3A5F")
    name_style = ParagraphStyle(
        "ResumeName", parent=defaults["Title"], fontName="Resume-Bold",
        fontSize=18, leading=21, alignment=TA_CENTER, textColor=navy,
        spaceAfter=3,
    )
    contact_style = ParagraphStyle(
        "ResumeContact", parent=defaults["BodyText"], fontName="Resume",
        fontSize=8, leading=10, alignment=TA_CENTER, spaceAfter=5,
    )
    heading_style = ParagraphStyle(
        "ResumeHeading", parent=defaults["Heading2"], fontName="Resume-Bold",
        fontSize=10.5, leading=12, textColor=navy, spaceBefore=8, spaceAfter=2,
    )
    body_style = ParagraphStyle(
        "ResumeBody", parent=defaults["BodyText"], fontName="Resume",
        fontSize=9, leading=11, spaceAfter=2,
    )
    bullet_style = ParagraphStyle(
        "ResumeBullet", parent=body_style, leftIndent=12, firstLineIndent=-8,
    )
    entry_style = ParagraphStyle(
        "ResumeEntry", parent=body_style, fontName="Resume-Bold",
        spaceBefore=3, spaceAfter=0,
    )
    meta_style = ParagraphStyle(
        "ResumeMeta", parent=body_style, fontName="Resume-Italic",
        fontSize=8.5, textColor=colors.HexColor("#444444"),
    )

    story = [
        Paragraph(escape(cv_data.full_name or "Candidate"), name_style),
    ]
    contact = " | ".join(_contact_lines(cv_data))
    if contact:
        story.append(Paragraph(escape(contact), contact_style))
    story.append(HRFlowable(
        width="100%", thickness=0.7, color=navy, spaceBefore=2, spaceAfter=2
    ))

    for section_title, lines in _resume_sections(cv_data, generated):
        if section_title:
            story.append(Paragraph(escape(section_title.upper()), heading_style))
        for line in lines:
            style = {
                "bullet": bullet_style,
                "entry": entry_style,
                "meta": meta_style,
            }.get(line.kind, body_style)
            text = f"&bull; {escape(line.text)}" if line.kind == "bullet" else escape(line.text)
            story.append(Paragraph(text, style))
    story.append(Spacer(1, 2))
    pdf.build(story)
    return str(path)
