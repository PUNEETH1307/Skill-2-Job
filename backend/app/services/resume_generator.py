"""PDF resume generation from student profiles and optional resume sections."""

import json, logging, re
from datetime import date
from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether, BaseDocTemplate, Frame, PageTemplate, Image, FrameBreak, Flowable,
)
from reportlab.pdfgen import canvas as rl_canvas

from app import db
from app.models import StudentProfile, User

logger = logging.getLogger(__name__)
W, H = A4

PALETTES = {
    "classic":    {"p": "#1a237e", "a": "#3949ab", "m": "#4b5563", "sb": None},
    "modern":     {"p": "#0d9488", "a": "#0f766e", "m": "#374151", "sb": None},
    "minimal":    {"p": "#111827", "a": "#374151", "m": "#6b7280", "sb": None},
    "sidebar":    {"p": "#1e293b", "a": "#3b82f6", "m": "#64748b", "sb": "#1e293b"},
    "executive":  {"p": "#7c3aed", "a": "#a78bfa", "m": "#6b7280", "sb": "#7c3aed"},
    "photo_card": {"p": "#b91c1c", "a": "#ef4444", "m": "#6b7280", "sb": "#b91c1c"},
}
VALID_TEMPLATES = list(PALETTES.keys())


class _SkillCloud(Flowable):
    def __init__(self, skills, fill_color):
        super().__init__()
        self.skills = skills
        self.fill_color = fill_color
        self.chip_height = 18
        self.horizontal_gap = 5
        self.vertical_gap = 5
        self.spaceAfter = 6
        self._layout = []

    def wrap(self, avail_width, avail_height):
        self.width = avail_width
        self._layout = []
        x = 0
        row = 0
        for skill in self.skills:
            font_size = 8
            text = str(skill)
            text_width = stringWidth(text, "Helvetica", font_size)
            if text_width + 14 > avail_width:
                font_size = max(6, font_size * (avail_width - 14) / max(text_width, 1))
                text_width = stringWidth(text, "Helvetica", font_size)
            chip_width = text_width + 14
            if x and x + chip_width > avail_width:
                row += 1
                x = 0
            self._layout.append((x, row, chip_width, text, font_size))
            x += chip_width + self.horizontal_gap
        self.height = (row + 1) * self.chip_height + row * self.vertical_gap if self._layout else 0
        return self.width, self.height

    def draw(self):
        canvas = self.canv
        for x, row, chip_width, text, font_size in self._layout:
            y = self.height - (row + 1) * self.chip_height - row * self.vertical_gap
            canvas.setFillColor(self.fill_color)
            canvas.roundRect(x, y, chip_width, self.chip_height, self.chip_height / 2, fill=1, stroke=0)
            canvas.setFillColor(colors.white)
            canvas.setFont("Helvetica", font_size)
            canvas.drawCentredString(x + chip_width / 2, y + 5.5, text)


class ResumeGenerator:
    REQUIRED_FIELDS = {"name": "name", "institution": "institution",
                       "degree": "degree", "branch": "branch", "skills_json": "skills"}

    def validate_profile(self, profile: dict) -> tuple:
        missing = []
        for fk, dn in self.REQUIRED_FIELDS.items():
            v = profile.get(fk)
            if fk == "skills_json":
                if not self._has_valid_skills(v):
                    missing.append(dn)
            else:
                if v is None or (isinstance(v, str) and not v.strip()):
                    missing.append(dn)
        return (len(missing) == 0, missing)

    def generate_resume(self, student_id: int, template_id: str = "classic",
                        profile_override: dict = None,
                        extra_sections: dict = None,
                        photo_base64: str = None) -> bytes:
        """Generate a PDF resume.

        Args:
            student_id: User ID of the student.
            template_id: One of VALID_TEMPLATES.
            profile_override: Dict of field overrides for missing profile data.
            extra_sections: Dict with optional sections:
                {
                  "work_experience": [{"title","company","duration","description"}],
                  "languages": ["English","Kannada"],
                  "hobbies": ["Reading","Coding"],
                  "courses": [{"name","provider","year"}],
                  "objective": "Custom objective text",
                  "linkedin": "url", "github": "url", "website": "url",
                  "address": "City, Country",
                  "communication_skills": ["Teamwork"],
                  "non_profit": "Volunteer experience"
                }
            photo_base64: Base64-encoded JPEG/PNG/WEBP image for photo templates.
        """
        profile = StudentProfile.query.filter_by(user_id=student_id).first()
        if profile is None:
            raise ValueError("Student profile not found")
        user = db.session.get(User, student_id)
        if user is None:
            raise ValueError("User not found")

        pd = profile.to_dict()
        pd["name"] = user.name
        pd["email"] = user.email
        pd["phone"] = user.phone

        if profile_override:
            for k, v in profile_override.items():
                if v:
                    pd[k] = v

        valid, missing = self.validate_profile(pd)
        if not valid:
            raise ValueError(f"Profile is missing required fields: {', '.join(missing)}")

        tid = template_id if template_id in VALID_TEMPLATES else "classic"
        if tid in {"sidebar", "executive", "photo_card"} and not photo_base64:
            raise ValueError("Upload a profile photo to use this photo template")
        if extra_sections is not None and not isinstance(extra_sections, dict):
            raise ValueError("Additional resume sections must be an object")
        ex = dict(extra_sections or {})
        if not ex.get("linkedin"):
            ex["linkedin"] = profile.linkedin_url
        if not ex.get("github"):
            ex["github"] = profile.github_url

        ai_content = None
        if profile.dream_job and profile.dream_job.strip():
            try:
                from app.services.ai_resume_service import AIResumeService
                ai_content = AIResumeService().generate_ai_content(profile, user)
            except Exception:
                pass

        # Use custom objective if provided
        if ex.get("objective"):
            if ai_content:
                ai_content.career_objective = ex["objective"]
            else:
                pd["_objective"] = ex["objective"]

        pal = PALETTES[tid]
        kwargs = dict(pd=pd, profile=profile, pal=pal, ai=ai_content,
                      ex=ex, photo_b64=photo_base64)

        if tid == "sidebar":      return self._build_sidebar(**kwargs)
        elif tid == "executive":  return self._build_executive(**kwargs)
        elif tid == "photo_card": return self._build_photo_card(**kwargs)
        elif tid == "modern":     return self._build_modern(**kwargs)
        elif tid == "minimal":    return self._build_minimal(**kwargs)
        else:                     return self._build_classic(**kwargs)

    def get_download_filename(self, name: str) -> str:
        safe = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_") or "Student"
        return f"Resume_{safe}_{date.today().isoformat()}.pdf"

    def _build_pdf_with_ai_content(self, profile_dict: dict, profile, ai_content, template_id: str = "classic") -> bytes:
        """Build a PDF resume from a validated profile and AI-generated content.

        This is a compatibility helper used by the resume tests and by routes that
        need a PDF buffer without requiring a full database round-trip.
        """
        if ai_content is None:
            ai_content = None

        pd = dict(profile_dict or {})
        ex = {}
        tid = template_id if template_id in VALID_TEMPLATES else "classic"
        pal = PALETTES[tid]
        kwargs = dict(pd=pd, profile=profile, pal=pal, ai=ai_content, ex=ex, photo_b64=None)

        if tid == "sidebar":
            return self._build_sidebar(**kwargs)
        if tid == "executive":
            return self._build_executive(**kwargs)
        if tid == "photo_card":
            return self._build_photo_card(**kwargs)
        if tid == "modern":
            return self._build_modern(**kwargs)
        if tid == "minimal":
            return self._build_minimal(**kwargs)
        return self._build_classic(**kwargs)

    # ------------------------------------------------------------------
    # Template 1: single-column, black-and-white reference layout
    # ------------------------------------------------------------------
    def _build_classic(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        ex = ex or {}
        buf = BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4, topMargin=0.48 * inch, bottomMargin=0.55 * inch,
            leftMargin=0.7 * inch, rightMargin=0.7 * inch,
        )
        black = colors.HexColor("#111111")
        st = getSampleStyleSheet()
        title_s = ParagraphStyle(
            "ClassicName", parent=st["Normal"], fontName="Helvetica-Bold",
            fontSize=19, leading=23, textColor=black, alignment=1, spaceAfter=8,
        )
        contact_s = ParagraphStyle(
            "ClassicContact", parent=st["Normal"], fontName="Helvetica",
            fontSize=9, leading=12, textColor=black, alignment=1,
        )
        sec_s = ParagraphStyle(
            "ClassicSection", parent=st["Heading2"], fontName="Helvetica-Bold",
            fontSize=11.5, leading=14, textColor=black, spaceBefore=9, spaceAfter=2,
        )
        body_s = ParagraphStyle(
            "ClassicBody", parent=st["Normal"], fontName="Helvetica",
            fontSize=9.5, leading=13, textColor=black, spaceAfter=3,
        )
        bul_s = ParagraphStyle(
            "ClassicBullet", parent=body_s, leftIndent=12, firstLineIndent=-8,
        )

        skills = self._parse_skills(pd.get("skills_json"))
        contact_rows = [
            [pd.get("email"), pd.get("phone"), ex.get("linkedin")],
            [ex.get("github"), ex.get("website"), ""],
        ]
        contact_table = Table(
            [[Paragraph(self._t(value), contact_s) if value else "" for value in row]
             for row in contact_rows],
            colWidths=[doc.width / 3 - 6] * 3,
        )
        contact_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        el = [
            Paragraph(self._t(pd.get("name", "")), title_s),
            contact_table,
            Spacer(1, 10),
        ]

        obj = self._about_me_text(pd, skills, ex)
        rule = black
        if obj:
            el.append(Paragraph("Profile", sec_s))
            el.append(HRFlowable(width="100%", thickness=1.5, color=rule))
            el.append(Spacer(1, 3))
            el.append(Paragraph(self._t(obj), body_s))
        el += self._skills_section(skills, ai, sec_s, body_s, hr_color=rule)
        el += self._projects_section(profile, ai, sec_s, body_s, bul_s, hr_color=rule)
        el += self._education_section(pd, sec_s, body_s, hr_color=rule)
        el += self._certs_section(profile, sec_s, body_s, hr_color=rule)
        el += self._courses_section(ex, sec_s, body_s, hr_color=rule)
        el += self._custom_section(ex, "publications", "Publications", sec_s, body_s, hr_color=rule)
        el += self._languages_section(ex, sec_s, body_s, hr_color=rule)

        doc.build(el)
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Template 2: MODERN (teal, bold headers)
    # ------------------------------------------------------------------
    def _build_modern_canvas_legacy(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        ex = ex or {}
        buf = BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4,
            topMargin=0.5*inch, bottomMargin=0.5*inch,
            leftMargin=0.75*inch, rightMargin=0.75*inch)
        P = colors.HexColor(pal["p"]); M = colors.HexColor(pal["m"])
        st = getSampleStyleSheet()
        title_s = ParagraphStyle("T", parent=st["Title"], fontSize=24, textColor=P, spaceAfter=2)
        sub_s   = ParagraphStyle("S", parent=st["Normal"], fontSize=10, textColor=M)
        sec_s   = ParagraphStyle("H", parent=st["Heading2"], fontSize=11, textColor=colors.white,
                                  spaceBefore=10, spaceAfter=4, backColor=P,
                                  borderPadding=(4,6,4,6))
        body_s  = ParagraphStyle("B", parent=st["Normal"], fontSize=10, leading=14, spaceAfter=3)
        bul_s   = ParagraphStyle("BL", parent=body_s, leftIndent=12, firstLineIndent=-8)

        skills = self._parse_skills(pd.get("skills_json"))
        el = []
        header_data = [[
            Paragraph(self._t(pd.get("name","")), title_s),
            Paragraph(self._t(" | ".join(filter(None,[pd.get("email"),pd.get("phone")]))), sub_s)
        ]]
        ht = Table(header_data, colWidths=[3.5*inch, 3*inch])
        ht.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LINEBELOW",(0,0),(-1,0),2,P)]))
        el.append(ht); el.append(Spacer(1,8))

        obj = pd.get("_objective") or (ai.career_objective if ai else self._summary(pd, skills))
        el.append(Paragraph("  CAREER OBJECTIVE", sec_s))
        el.append(Spacer(1,4)); el.append(Paragraph(self._t(obj), body_s))
        el += self._education_section(pd, sec_s, body_s, header="  EDUCATION")
        el += self._work_exp_section(ex, sec_s, body_s, bul_s, header="  WORK EXPERIENCE")
        el += self._skills_section(skills, ai, sec_s, body_s, header="  TECHNICAL SKILLS")
        el += self._projects_section(profile, ai, sec_s, body_s, bul_s, header="  PROJECTS")
        el += self._certs_section(profile, sec_s, body_s, header="  CERTIFICATIONS")
        el += self._courses_section(ex, sec_s, body_s, header="  COURSES")
        el += self._languages_section(ex, sec_s, body_s, header="  LANGUAGES")
        el += self._hobbies_section(ex, sec_s, body_s, header="  HOBBIES & INTERESTS")

        doc.build(el)
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Template 3: MINIMAL (black/white)
    # ------------------------------------------------------------------
    def _build_minimal_canvas_legacy(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        ex = ex or {}
        buf = BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4,
            topMargin=0.6*inch, bottomMargin=0.6*inch,
            leftMargin=0.85*inch, rightMargin=0.85*inch)
        BLACK = colors.HexColor("#111827"); GREY = colors.HexColor("#6b7280")
        st = getSampleStyleSheet()
        title_s = ParagraphStyle("T", parent=st["Title"], fontSize=26, textColor=BLACK,
                                  spaceAfter=1, fontName="Helvetica-Bold")
        sub_s   = ParagraphStyle("S", parent=st["Normal"], fontSize=9, textColor=GREY,
                                  spaceAfter=8, fontName="Helvetica")
        sec_s   = ParagraphStyle("H", parent=st["Heading2"], fontSize=10, textColor=BLACK,
                                  spaceBefore=12, spaceAfter=2, fontName="Helvetica-Bold",
                                  textTransform="uppercase")
        body_s  = ParagraphStyle("B", parent=st["Normal"], fontSize=9.5, leading=14,
                                  spaceAfter=3, fontName="Helvetica", textColor=BLACK)
        bul_s   = ParagraphStyle("BL", parent=body_s, leftIndent=10, firstLineIndent=-8)

        skills = self._parse_skills(pd.get("skills_json"))
        el = []
        el.append(Paragraph(self._t(pd.get("name","")), title_s))
        el.append(Paragraph(self._t(" · ".join(filter(None,[pd.get("email"),pd.get("phone")]))), sub_s))
        el.append(HRFlowable(width="100%", thickness=0.5, color=BLACK)); el.append(Spacer(1,6))

        obj = pd.get("_objective") or (ai.career_objective if ai else self._summary(pd, skills))
        el.append(Paragraph("Summary", sec_s))
        el.append(HRFlowable(width="100%", thickness=0.5, color=GREY)); el.append(Spacer(1,3))
        el.append(Paragraph(self._t(obj), body_s))
        el += self._education_section(pd, sec_s, body_s, hr_color=GREY)
        el += self._work_exp_section(ex, sec_s, body_s, bul_s, hr_color=GREY)
        el += self._skills_section(skills, ai, sec_s, body_s, hr_color=GREY)
        el += self._projects_section(profile, ai, sec_s, body_s, bul_s, hr_color=GREY)
        el += self._certs_section(profile, sec_s, body_s, hr_color=GREY)
        el += self._courses_section(ex, sec_s, body_s, hr_color=GREY)
        el += self._languages_section(ex, sec_s, body_s, hr_color=GREY)
        el += self._hobbies_section(ex, sec_s, body_s, hr_color=GREY)

        doc.build(el)
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Template 4: SIDEBAR (dark left panel + photo circle)
    # ------------------------------------------------------------------
    def _build_sidebar(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        from reportlab.platypus import FrameBreak
        ex = ex or {}
        buf = BytesIO()
        P = colors.HexColor(pal["p"]); A = colors.HexColor(pal["a"])
        WHITE = colors.white
        st = getSampleStyleSheet()

        SB_W = 2.0 * inch
        MARGIN = 0.3 * inch
        CONT_X = SB_W + MARGIN + 8
        CONT_W = W - CONT_X - MARGIN

        def on_page(canvas, doc):
            canvas.setFillColor(P)
            canvas.rect(0, 0, SB_W + MARGIN, H, fill=1, stroke=0)

        name_s  = ParagraphStyle("SBN", parent=st["Normal"], fontSize=13, textColor=WHITE,
                                  fontName="Helvetica-Bold", spaceAfter=2, leading=15)
        role_s  = ParagraphStyle("SBR", parent=st["Normal"], fontSize=8.5, textColor=A,
                                  fontName="Helvetica", spaceAfter=6)
        sbsec_s = ParagraphStyle("SBS", parent=st["Normal"], fontSize=8, textColor=A,
                                  fontName="Helvetica-Bold", spaceBefore=8, spaceAfter=2,
                                  textTransform="uppercase")
        sbody_s = ParagraphStyle("SBB", parent=st["Normal"], fontSize=8, textColor=WHITE,
                                  fontName="Helvetica", leading=12, spaceAfter=2)
        sec_s   = ParagraphStyle("H",  parent=st["Heading2"], fontSize=12,
                                  textColor=P, spaceBefore=10, spaceAfter=3)
        body_s  = ParagraphStyle("B",  parent=st["Normal"], fontSize=10, leading=14, spaceAfter=3)
        bul_s   = ParagraphStyle("BL", parent=body_s, leftIndent=12, firstLineIndent=-8)

        skills = self._parse_skills(pd.get("skills_json"))
        objective = self._about_me_text(pd, skills, ex)

        left = [
            self._profile_photo_image(photo_b64, 0.95 * inch, 0.95 * inch, circular=True),
            Spacer(1, 5),
        ]
        left.append(Paragraph(self._t(pd.get("name", "")), name_s))
        designation = ex.get("designation") or pd.get("dream_job")
        if designation:
            left.append(Paragraph(self._t(designation), role_s))
        left.append(Paragraph("CONTACT", sbsec_s))
        for label, value in [
            ("Email", pd.get("email")),
            ("Phone", pd.get("phone")),
            ("Address", ex.get("address")),
            ("LinkedIn", ex.get("linkedin")),
            ("GitHub", ex.get("github")),
            ("Portfolio", ex.get("website")),
        ]:
            if value:
                left.append(Paragraph(f"<b>{label}:</b> {self._t(str(value))}", sbody_s))
        if objective:
            left.append(Paragraph("PROFILE", sbsec_s))
            left.append(Paragraph(self._t(objective), sbody_s))
        left += self._skills_section(skills, ai, sbsec_s, sbody_s, header="SKILLS")
        if ex.get("languages"):
            left.append(Paragraph("Languages", sbsec_s))
            for lang in ex["languages"]:
                left.append(Paragraph(f"• {self._t(lang)}", sbody_s))
        if ex.get("hobbies"):
            left.append(Paragraph("Hobbies", sbsec_s))
            left.append(Paragraph(self._t(", ".join(ex["hobbies"])), sbody_s))

        right = self._education_section(pd, sec_s, body_s)
        right += self._projects_section(profile, ai, sec_s, body_s, bul_s)
        right += self._certs_section(profile, sec_s, body_s)
        right += self._courses_section(ex, sec_s, body_s)
        right += self._languages_section(ex, sec_s, body_s)

        left_frame  = Frame(MARGIN/2, MARGIN, SB_W, H-2*MARGIN,
                            leftPadding=6, rightPadding=6, topPadding=4, bottomPadding=4, id="sidebar")
        right_frame = Frame(CONT_X, MARGIN, CONT_W, H-2*MARGIN,
                            leftPadding=4, rightPadding=4, topPadding=4, bottomPadding=4, id="content")
        tpl = PageTemplate(id="sidebar_tpl", frames=[left_frame, right_frame], onPage=on_page)
        doc = BaseDocTemplate(buf, pagesize=A4, pageTemplates=[tpl])
        doc.build(left + [FrameBreak()] + right)
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Template 5: EXECUTIVE (purple banner + photo)
    # ------------------------------------------------------------------
    def _build_executive_canvas_legacy(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        from reportlab.platypus import FrameBreak
        ex = ex or {}
        buf = BytesIO()
        P = colors.HexColor(pal["p"]); A = colors.HexColor(pal["a"])
        WHITE = colors.white
        BANNER_H = 1.3 * inch
        MARGIN = 0.65 * inch

        def on_page(canvas, doc):
            canvas.setFillColor(P)
            canvas.rect(0, H - BANNER_H, W, BANNER_H, fill=1, stroke=0)
            cx = W - 0.75 * inch; cy = H - BANNER_H / 2
            if photo_b64:
                try:
                    import base64, tempfile, os as _os
                    raw = base64.b64decode(photo_b64.split(",")[-1])
                    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
                    tmp.write(raw); tmp.close()
                    canvas.saveState()
                    p = canvas.beginPath(); p.circle(cx, cy, 0.42*inch)
                    canvas.clipPath(p, stroke=0)
                    canvas.drawImage(tmp.name, cx-0.42*inch, cy-0.42*inch,
                                     0.84*inch, 0.84*inch, preserveAspectRatio=True)
                    canvas.restoreState(); _os.unlink(tmp.name)
                except Exception:
                    canvas.setFillColor(A); canvas.circle(cx, cy, 0.42*inch, fill=1, stroke=0)
            else:
                canvas.setFillColor(A); canvas.circle(cx, cy, 0.42*inch, fill=1, stroke=0)
                canvas.setFillColor(WHITE); canvas.setFont("Helvetica-Bold", 15)
                initials = "".join(w[0].upper() for w in pd.get("name","?").split()[:2])
                canvas.drawCentredString(cx, cy - 6, initials)
            canvas.setFillColor(WHITE); canvas.setFont("Helvetica-Bold", 18)
            canvas.drawString(MARGIN, H - BANNER_H * 0.42, pd.get("name", ""))
            canvas.setFont("Helvetica", 9); canvas.setFillColor(A)
            contact = " | ".join(filter(None, [pd.get("email"), pd.get("phone")]))
            canvas.drawString(MARGIN, H - BANNER_H * 0.65, contact)

        st = getSampleStyleSheet()
        sec_s  = ParagraphStyle("H",  parent=st["Heading2"], fontSize=12,
                                 textColor=P, spaceBefore=10, spaceAfter=3)
        body_s = ParagraphStyle("B",  parent=st["Normal"],  fontSize=10, leading=14, spaceAfter=3)
        bul_s  = ParagraphStyle("BL", parent=body_s, leftIndent=12, firstLineIndent=-8)

        skills = self._parse_skills(pd.get("skills_json"))
        obj = pd.get("_objective") or (ai.career_objective if ai else self._summary(pd, skills))
        el = [Spacer(1,8), HRFlowable(width="100%", thickness=2, color=P), Spacer(1,6)]
        el.append(Paragraph("Career Objective", sec_s))
        el.append(Paragraph(self._t(obj), body_s))
        el += self._education_section(pd, sec_s, body_s)
        el += self._work_exp_section(ex, sec_s, body_s, bul_s)
        el += self._skills_section(skills, ai, sec_s, body_s)
        el += self._projects_section(profile, ai, sec_s, body_s, bul_s)
        el += self._certs_section(profile, sec_s, body_s)
        el += self._courses_section(ex, sec_s, body_s)
        el += self._languages_section(ex, sec_s, body_s)
        el += self._hobbies_section(ex, sec_s, body_s)

        content_frame = Frame(MARGIN, 0.5*inch, W-2*MARGIN, H-BANNER_H-0.7*inch,
                              leftPadding=0, rightPadding=0, topPadding=4, bottomPadding=4, id="main")
        tpl = PageTemplate(id="exec_tpl", frames=[content_frame], onPage=on_page)
        doc = BaseDocTemplate(buf, pagesize=A4, pageTemplates=[tpl])
        doc.build(el)
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Template 6: PHOTO_CARD (red card header + photo)
    # ------------------------------------------------------------------
    def _build_photo_card_canvas_legacy(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        ex = ex or {}
        buf = BytesIO()
        P = colors.HexColor(pal["p"]); A = colors.HexColor(pal["a"])
        WHITE = colors.white
        CARD_H = 1.5 * inch
        MARGIN = 0.65 * inch

        def on_page(canvas, doc):
            canvas.setFillColor(P)
            canvas.rect(0, H - CARD_H, W, CARD_H, fill=1, stroke=0)
            canvas.setFillColor(A)
            canvas.rect(0, H - CARD_H - 4, W, 4, fill=1, stroke=0)
            cx = W - 1.0*inch; cy = H - CARD_H/2
            if photo_b64:
                try:
                    import base64, tempfile, os as _os
                    raw = base64.b64decode(photo_b64.split(",")[-1])
                    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
                    tmp.write(raw); tmp.close()
                    canvas.saveState()
                    p = canvas.beginPath(); p.circle(cx, cy, 0.48*inch)
                    canvas.clipPath(p, stroke=0)
                    canvas.drawImage(tmp.name, cx-0.48*inch, cy-0.48*inch,
                                     0.96*inch, 0.96*inch, preserveAspectRatio=True)
                    canvas.restoreState(); _os.unlink(tmp.name)
                except Exception:
                    canvas.setFillColor(WHITE); canvas.circle(cx, cy, 0.48*inch, fill=1, stroke=0)
            else:
                canvas.setFillColor(WHITE); canvas.circle(cx, cy, 0.48*inch, fill=1, stroke=0)
                canvas.setFillColor(P); canvas.setFont("Helvetica-Bold", 17)
                initials = "".join(w[0].upper() for w in pd.get("name","?").split()[:2])
                canvas.drawCentredString(cx, cy - 7, initials)
            canvas.setFillColor(WHITE); canvas.setFont("Helvetica-Bold", 17)
            canvas.drawString(MARGIN, H - CARD_H*0.38, pd.get("name",""))
            canvas.setFont("Helvetica", 9); canvas.setFillColor(colors.HexColor("#fecaca"))
            canvas.drawString(MARGIN, H - CARD_H*0.60, f"{pd.get('degree','')} | {pd.get('branch','')}")
            canvas.setFont("Helvetica", 8)
            contact = " | ".join(filter(None,[pd.get("email"),pd.get("phone")]))
            canvas.drawString(MARGIN, H - CARD_H*0.78, contact)

        st = getSampleStyleSheet()
        sec_s  = ParagraphStyle("H",  parent=st["Heading2"], fontSize=12,
                                 textColor=P, spaceBefore=10, spaceAfter=3)
        body_s = ParagraphStyle("B",  parent=st["Normal"],  fontSize=10, leading=14, spaceAfter=3)
        bul_s  = ParagraphStyle("BL", parent=body_s, leftIndent=12, firstLineIndent=-8)

        skills = self._parse_skills(pd.get("skills_json"))
        obj = pd.get("_objective") or (ai.career_objective if ai else self._summary(pd, skills))
        el = [Spacer(1,8), HRFlowable(width="100%", thickness=2, color=P), Spacer(1,6)]
        el.append(Paragraph("Career Objective", sec_s))
        el.append(Paragraph(self._t(obj), body_s))
        el += self._education_section(pd, sec_s, body_s)
        el += self._work_exp_section(ex, sec_s, body_s, bul_s)
        el += self._skills_section(skills, ai, sec_s, body_s)
        el += self._projects_section(profile, ai, sec_s, body_s, bul_s)
        el += self._certs_section(profile, sec_s, body_s)
        el += self._courses_section(ex, sec_s, body_s)
        el += self._languages_section(ex, sec_s, body_s)
        el += self._hobbies_section(ex, sec_s, body_s)

        content_frame = Frame(MARGIN, 0.5*inch, W-2*MARGIN, H-CARD_H-0.7*inch,
                              leftPadding=0, rightPadding=0, topPadding=4, bottomPadding=4, id="main")
        tpl = PageTemplate(id="card_tpl", frames=[content_frame], onPage=on_page)
        doc = BaseDocTemplate(buf, pagesize=A4, pageTemplates=[tpl])
        doc.build(el)
        return buf.getvalue()
        from reportlab.platypus import FrameBreak
        buf = BytesIO()
        P = colors.HexColor(pal["p"]); A = colors.HexColor(pal["a"])
        WHITE = colors.white
        st = getSampleStyleSheet()

        SB_W = 2.0 * inch
        MARGIN = 0.3 * inch
        CONT_X = SB_W + MARGIN + 8
        CONT_W = W - CONT_X - MARGIN

        def on_page(canvas, doc):
            canvas.setFillColor(P)
            canvas.rect(0, 0, SB_W + MARGIN, H, fill=1, stroke=0)
            cx = (SB_W + MARGIN) / 2
            cy = H - 0.85 * inch
            canvas.setFillColor(A)
            canvas.circle(cx, cy, 0.42 * inch, fill=1, stroke=0)
            canvas.setFillColor(WHITE)
            canvas.setFont("Helvetica-Bold", 15)
            initials = "".join(w[0].upper() for w in pd.get("name", "?").split()[:2])
            canvas.drawCentredString(cx, cy - 6, initials)

        name_s  = ParagraphStyle("SBN", parent=st["Normal"], fontSize=13, textColor=WHITE,
                                  fontName="Helvetica-Bold", spaceAfter=2, leading=15)
        role_s  = ParagraphStyle("SBR", parent=st["Normal"], fontSize=8.5, textColor=A,
                                  fontName="Helvetica", spaceAfter=6)
        sbsec_s = ParagraphStyle("SBS", parent=st["Normal"], fontSize=8, textColor=A,
                                  fontName="Helvetica-Bold", spaceBefore=8, spaceAfter=2,
                                  textTransform="uppercase")
        sbody_s = ParagraphStyle("SBB", parent=st["Normal"], fontSize=8, textColor=WHITE,
                                  fontName="Helvetica", leading=12, spaceAfter=2)
        sec_s   = ParagraphStyle("H",  parent=st["Heading2"], fontSize=12,
                                  textColor=P, spaceBefore=10, spaceAfter=3)
        body_s  = ParagraphStyle("B",  parent=st["Normal"], fontSize=10, leading=14, spaceAfter=3)
        bul_s   = ParagraphStyle("BL", parent=body_s, leftIndent=12, firstLineIndent=-8)

        skills = self._parse_skills(pd.get("skills_json"))

        # ── Sidebar (left frame) flowables ──
        left = [Spacer(1, 1.05 * inch)]
        left.append(Paragraph(self._t(pd.get("name", "")), name_s))
        left.append(Paragraph(self._t(pd.get("branch", "") or "Student"), role_s))
        left.append(Paragraph("Contact", sbsec_s))
        if pd.get("email"): left.append(Paragraph(self._t(pd["email"]), sbody_s))
        if pd.get("phone"): left.append(Paragraph(self._t(pd["phone"]), sbody_s))
        left.append(Paragraph("Education", sbsec_s))
        for k in ["degree", "institution", "cgpa", "graduation_year"]:
            v = pd.get(k)
            if v: left.append(Paragraph(self._t(str(v)), sbody_s))
        left.append(Paragraph("Skills", sbsec_s))
        for sk in skills[:14]:
            left.append(Paragraph(f"• {self._t(sk)}", sbody_s))
        left.append(FrameBreak())   # signals end of left frame → move to right

        # ── Main content (right frame) flowables ──
        right = []
        obj = ai.career_objective if ai else self._summary(pd, skills)
        right.append(Paragraph("Career Objective", sec_s))
        right.append(HRFlowable(width="100%", thickness=1, color=P))
        right.append(Spacer(1, 4))
        right.append(Paragraph(self._t(obj), body_s))
        right += self._education_section(pd, sec_s, body_s)
        right += self._projects_section(profile, ai, sec_s, body_s, bul_s)
        right += self._certs_section(profile, sec_s, body_s)

        # Two frames: left sidebar, right content
        left_frame  = Frame(MARGIN / 2, MARGIN, SB_W, H - 2 * MARGIN,
                            leftPadding=6, rightPadding=6, topPadding=4, bottomPadding=4,
                            id="sidebar")
        right_frame = Frame(CONT_X, MARGIN, CONT_W, H - 2 * MARGIN,
                            leftPadding=4, rightPadding=4, topPadding=4, bottomPadding=4,
                            id="content")

        tpl = PageTemplate(id="sidebar_tpl", frames=[left_frame, right_frame],
                           onPage=on_page)
        doc = BaseDocTemplate(buf, pagesize=A4, pageTemplates=[tpl])
        doc.build(left + right)
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Template 5: EXECUTIVE (purple banner + photo)
    # ------------------------------------------------------------------
    def _build_executive_legacy(self, pd, profile, pal, ai):
        from reportlab.platypus import FrameBreak
        buf = BytesIO()
        P = colors.HexColor(pal["p"]); A = colors.HexColor(pal["a"])
        WHITE = colors.white
        BANNER_H = 1.3 * inch
        MARGIN = 0.65 * inch

        def on_page(canvas, doc):
            canvas.setFillColor(P)
            canvas.rect(0, H - BANNER_H, W, BANNER_H, fill=1, stroke=0)
            canvas.setFillColor(A)
            cx = W - 0.75 * inch; cy = H - BANNER_H / 2
            canvas.circle(cx, cy, 0.42 * inch, fill=1, stroke=0)
            canvas.setFillColor(WHITE)
            canvas.setFont("Helvetica-Bold", 15)
            initials = "".join(w[0].upper() for w in pd.get("name", "?").split()[:2])
            canvas.drawCentredString(cx, cy - 6, initials)
            # Name + contact drawn directly on canvas in banner
            canvas.setFillColor(WHITE)
            canvas.setFont("Helvetica-Bold", 18)
            canvas.drawString(MARGIN, H - BANNER_H * 0.42, pd.get("name", ""))
            canvas.setFont("Helvetica", 9)
            canvas.setFillColor(A)
            contact = " | ".join(filter(None, [pd.get("email"), pd.get("phone")]))
            canvas.drawString(MARGIN, H - BANNER_H * 0.65, contact)

        st = getSampleStyleSheet()
        sec_s  = ParagraphStyle("H",  parent=st["Heading2"], fontSize=12,
                                 textColor=P, spaceBefore=10, spaceAfter=3)
        body_s = ParagraphStyle("B",  parent=st["Normal"],  fontSize=10, leading=14, spaceAfter=3)
        bul_s  = ParagraphStyle("BL", parent=body_s, leftIndent=12, firstLineIndent=-8)

        skills = self._parse_skills(pd.get("skills_json"))
        obj = ai.career_objective if ai else self._summary(pd, skills)

        el = []
        el.append(Spacer(1, 8))
        el.append(HRFlowable(width="100%", thickness=2, color=P))
        el.append(Spacer(1, 6))
        el.append(Paragraph("Career Objective", sec_s))
        el.append(Paragraph(self._t(obj), body_s))
        el += self._education_section(pd, sec_s, body_s)
        el += self._skills_section(skills, ai, sec_s, body_s)
        el += self._projects_section(profile, ai, sec_s, body_s, bul_s)
        el += self._certs_section(profile, sec_s, body_s)

        content_frame = Frame(MARGIN, 0.5 * inch,
                              W - 2 * MARGIN, H - BANNER_H - 0.7 * inch,
                              leftPadding=0, rightPadding=0,
                              topPadding=4, bottomPadding=4, id="main")
        tpl = PageTemplate(id="exec_tpl", frames=[content_frame], onPage=on_page)
        doc = BaseDocTemplate(buf, pagesize=A4, pageTemplates=[tpl])
        doc.build(el)
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Template 6: PHOTO_CARD (red card header + photo)
    # ------------------------------------------------------------------
    def _build_photo_card_legacy(self, pd, profile, pal, ai):
        buf = BytesIO()
        P = colors.HexColor(pal["p"]); A = colors.HexColor(pal["a"])
        WHITE = colors.white
        CARD_H = 1.5 * inch
        MARGIN = 0.65 * inch

        def on_page(canvas, doc):
            canvas.setFillColor(P)
            canvas.rect(0, H - CARD_H, W, CARD_H, fill=1, stroke=0)
            canvas.setFillColor(A)
            canvas.rect(0, H - CARD_H - 4, W, 4, fill=1, stroke=0)
            # Photo circle
            cx = W - 1.0 * inch; cy = H - CARD_H / 2
            canvas.setFillColor(WHITE)
            canvas.circle(cx, cy, 0.48 * inch, fill=1, stroke=0)
            canvas.setFillColor(P)
            canvas.setFont("Helvetica-Bold", 17)
            initials = "".join(w[0].upper() for w in pd.get("name", "?").split()[:2])
            canvas.drawCentredString(cx, cy - 7, initials)
            # Name + dept on card
            canvas.setFillColor(WHITE)
            canvas.setFont("Helvetica-Bold", 17)
            canvas.drawString(MARGIN, H - CARD_H * 0.38, pd.get("name", ""))
            canvas.setFont("Helvetica", 9)
            canvas.setFillColor(colors.HexColor("#fecaca"))
            dept = f"{pd.get('degree','')} | {pd.get('branch','')}"
            canvas.drawString(MARGIN, H - CARD_H * 0.60, dept)
            canvas.setFont("Helvetica", 8)
            contact = " | ".join(filter(None, [pd.get("email"), pd.get("phone")]))
            canvas.drawString(MARGIN, H - CARD_H * 0.78, contact)

        st = getSampleStyleSheet()
        sec_s  = ParagraphStyle("H",  parent=st["Heading2"], fontSize=12,
                                 textColor=P, spaceBefore=10, spaceAfter=3)
        body_s = ParagraphStyle("B",  parent=st["Normal"],  fontSize=10, leading=14, spaceAfter=3)
        bul_s  = ParagraphStyle("BL", parent=body_s, leftIndent=12, firstLineIndent=-8)

        skills = self._parse_skills(pd.get("skills_json"))
        obj = ai.career_objective if ai else self._summary(pd, skills)

        el = []
        el.append(Spacer(1, 8))
        el.append(HRFlowable(width="100%", thickness=2, color=P))
        el.append(Spacer(1, 6))
        el.append(Paragraph("Career Objective", sec_s))
        el.append(Paragraph(self._t(obj), body_s))
        el += self._education_section(pd, sec_s, body_s)
        el += self._skills_section(skills, ai, sec_s, body_s)
        el += self._projects_section(profile, ai, sec_s, body_s, bul_s)
        el += self._certs_section(profile, sec_s, body_s)

        content_frame = Frame(MARGIN, 0.5 * inch,
                              W - 2 * MARGIN, H - CARD_H - 0.7 * inch,
                              leftPadding=0, rightPadding=0,
                              topPadding=4, bottomPadding=4, id="main")
        tpl = PageTemplate(id="card_tpl", frames=[content_frame], onPage=on_page)
        doc = BaseDocTemplate(buf, pagesize=A4, pageTemplates=[tpl])
        doc.build(el)
        return buf.getvalue()

    def _profile_photo_image(self, photo_b64, width, height, circular=False):
        if not photo_b64:
            raise ValueError("Upload a profile photo to use this photo template")
        import base64
        raw = base64.b64decode(photo_b64.split(",")[-1], validate=True)
        from PIL import Image as PILImage, ImageDraw
        try:
            with PILImage.open(BytesIO(raw)) as source:
                image = source.convert("RGBA" if circular else "RGB")
        except OSError as exc:
            raise ValueError("Profile photo must be a valid JPEG, PNG, or WEBP image") from exc
        if circular:
            side = min(image.size)
            left = (image.width - side) // 2
            top = (image.height - side) // 2
            image = image.crop((left, top, left + side, top + side))
            mask = PILImage.new("L", (side, side), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, side - 1, side - 1), fill=255)
            image.putalpha(mask)
        converted = BytesIO()
        image.save(converted, format="PNG" if circular else "JPEG")
        raw = converted.getvalue()
        return Image(BytesIO(raw), width=width, height=height, kind="proportional")

    def _photo_header(self, pd, photo_b64, pal, detail_lines, available_width):
        st = getSampleStyleSheet()
        name_style = ParagraphStyle(
            "ResumePhotoName", parent=st["Normal"], fontName="Helvetica-Bold",
            fontSize=19, leading=23, textColor=colors.white, spaceAfter=5,
        )
        detail_style = ParagraphStyle(
            "ResumePhotoDetails", parent=st["Normal"], fontSize=9,
            leading=12, textColor=colors.HexColor("#f8fafc"), spaceAfter=2,
        )
        left = [Paragraph(self._t(pd.get("name", "")), name_style)]
        left.extend(Paragraph(self._t(line), detail_style) for line in detail_lines if line)
        header = Table(
            [[left, self._profile_photo_image(photo_b64, 1.25 * inch, 1.25 * inch)]],
            colWidths=[available_width - 1.25 * inch - 32, 1.25 * inch],
        )
        header.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(pal["p"])),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ]))
        return header

    def _build_column_pdf(
        self, left_story, right_story, left_ratio, sidebar_side, sidebar_color
    ):
        buf = BytesIO()
        margin = 0.48 * inch
        gap = 0.24 * inch
        content_width = W - 2 * margin
        left_width = (content_width - gap) * left_ratio
        right_width = content_width - gap - left_width
        left_x = margin
        right_x = left_x + left_width + gap
        def on_page(canvas, doc):
            canvas.setFillColor(colors.HexColor(sidebar_color))
            if sidebar_side == "left":
                x = 0
                width = left_x + left_width + gap / 2
            else:
                x = right_x - gap / 2
                width = W - x
            canvas.rect(x, 0, width, H, fill=1, stroke=0)

        left_frame = Frame(
            left_x, margin, left_width, H - 2 * margin,
            leftPadding=8, rightPadding=8, topPadding=10, bottomPadding=8,
            id="left",
        )
        right_frame = Frame(
            right_x, margin, right_width, H - 2 * margin,
            leftPadding=8, rightPadding=8, topPadding=10, bottomPadding=8,
            id="right",
        )
        template = PageTemplate(
            id="resume_columns",
            frames=[left_frame, right_frame],
            onPage=on_page,
        )
        doc = BaseDocTemplate(buf, pagesize=A4, pageTemplates=[template])
        doc.build(left_story + [FrameBreak()] + right_story)
        return buf.getvalue()

    def _education_column_section(self, pd, sec_s, body_s, header="Education"):
        labels = [
            ("Degree", "degree"),
            ("Branch", "branch"),
            ("Institution", "institution"),
            ("CGPA", "cgpa"),
            ("Graduation", "graduation_year"),
        ]
        story = [Paragraph(header, sec_s)]
        for label, key in labels:
            if pd.get(key):
                story.append(Paragraph(f"<b>{label}:</b> {self._t(pd[key])}", body_s))
        return story

    def _build_modern(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        ex = ex or {}
        buf = BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4, topMargin=0.55 * inch, bottomMargin=0.55 * inch,
            leftMargin=0.62 * inch, rightMargin=0.62 * inch,
        )
        st = getSampleStyleSheet()
        name_style = ParagraphStyle(
            "ModernName", parent=st["Normal"], fontName="Helvetica",
            fontSize=27, leading=32, textColor=colors.HexColor("#273746"),
            alignment=1, spaceAfter=15,
        )
        body_style = ParagraphStyle(
            "ModernBody", parent=st["Normal"], fontName="Helvetica",
            fontSize=9.5, leading=13, textColor=colors.HexColor("#536878"), spaceAfter=2,
        )
        section_style = ParagraphStyle(
            "ModernSection", parent=st["Normal"], fontName="Helvetica-Bold",
            fontSize=9, leading=11, textColor=colors.HexColor("#374151"),
        )
        rows = []

        def add_section(label, entries):
            entries = [entry for entry in entries if entry]
            if not entries:
                return
            for index, entry in enumerate(entries):
                rows.append([
                    Paragraph(self._t(label), section_style) if index == 0 else "",
                    entry,
                ])

        name = self._t(pd.get("name", ""))
        header = Table(
            [[Paragraph(name, name_style)]],
            colWidths=[doc.width],
            style=TableStyle([
                ("LINEBEFORE", (0, 0), (0, 0), 1.2, colors.HexColor("#64748b")),
                ("LINEAFTER", (0, 0), (0, 0), 1.2, colors.HexColor("#64748b")),
                ("LEFTPADDING", (0, 0), (-1, -1), 18),
                ("RIGHTPADDING", (0, 0), (-1, -1), 18),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]),
        )
        contact_rows = []
        for label, value in [
            ("E-mail", pd.get("email")),
            ("Phone Nr", pd.get("phone")),
            ("Address", ex.get("address")),
            ("LinkedIn", ex.get("linkedin")),
            ("GitHub", ex.get("github")),
            ("Portfolio", ex.get("website")),
        ]:
            if value:
                contact_rows.append(Paragraph(f"<b>{label}:</b> {self._t(value)}", body_style))
        add_section("Contact Info", contact_rows)

        skills = self._parse_skills(pd.get("skills_json"))
        groups = ai.skill_categories if ai and ai.skill_categories else self._group_skills(skills)
        objective = self._about_me_text(pd, skills, ex)
        if objective:
            add_section("About Me", [Paragraph(self._t(objective), body_style)])

        experience_rows = []
        for item in ex.get("work_experience", []):
            title = " — ".join(filter(None, [item.get("title"), item.get("company")]))
            if item.get("duration"):
                title += f"  {item['duration']}"
            if title:
                experience_rows.append(Paragraph(f"<b>{self._t(title)}</b>", body_style))
            if item.get("description"):
                experience_rows.extend(
                    Paragraph(f"• {self._t(point)}", body_style)
                    for point in self._split_points(item["description"])
                )
        add_section("Experience", experience_rows)

        education_rows = []
        degree_line = " — ".join(filter(None, [pd.get("degree"), pd.get("branch")]))
        if degree_line:
            education_rows.append(Paragraph(f"<b>{self._t(degree_line)}</b>", body_style))
        for label, value in [
            ("Institution", pd.get("institution")),
            ("Graduation", pd.get("graduation_year")),
            ("CGPA", pd.get("cgpa")),
        ]:
            if value:
                education_rows.append(Paragraph(f"<b>{label}:</b> {self._t(value)}", body_style))
        add_section("Education", education_rows)

        skill_rows = [
            Paragraph(f"<b>{self._t(label)}:</b> {self._t(', '.join(values))}", body_style)
            for label, values in groups.items()
        ]
        add_section("Skills", skill_rows)
        language_items = self._as_text_list(ex.get("languages"))
        add_section("Languages", [
            Paragraph(self._t(" | ".join(language_items)), body_style)
            if language_items else None
        ])
        for key, label in [
            ("achievements", "Achievements"),
            ("publications", "Publications"),
            ("conferences", "Conferences"),
            ("references", "References"),
        ]:
            rows_for_section = self._custom_section(ex, key, label, section_style, body_style)
            if rows_for_section:
                add_section(label, rows_for_section[1:])

        table = Table(
            rows,
            colWidths=[1.35 * inch, doc.width - 1.35 * inch - 12],
            repeatRows=0,
            splitByRow=1,
        )
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LINEBELOW", (1, 0), (-1, -1), 0.65, colors.HexColor("#aeb8bf")),
        ]))
        doc.build([header, Spacer(1, 20), table])
        return buf.getvalue()

    def _build_minimal(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        ex = ex or {}
        buf = BytesIO()
        doc = BaseDocTemplate(buf, pagesize=A4)
        margin = 0.45 * inch
        banner_h = 1.75 * inch
        gold_h = 4
        top_gap = 14
        gap = 0.18 * inch
        content_width = W - 2 * margin
        left_width = (content_width - gap) * 0.68
        right_width = content_width - gap - left_width
        left_x = margin
        right_x = left_x + left_width + gap
        sidebar_color = colors.HexColor("#f4f2f6")
        primary_color = colors.HexColor("#54266f")
        accent_color = colors.HexColor("#75418d")
        gold_color = colors.HexColor("#d6ad3e")
        st = getSampleStyleSheet()
        section_style = ParagraphStyle(
            "MinimalSection", parent=st["Heading2"], fontSize=10,
            textColor=primary_color, spaceBefore=9, spaceAfter=3,
            fontName="Helvetica-Bold",
        )
        body_style = ParagraphStyle(
            "MinimalBody", parent=st["Normal"], fontSize=9, leading=12.5, spaceAfter=3,
        )
        bullet_style = ParagraphStyle(
            "MinimalBullet", parent=body_style, leftIndent=11, firstLineIndent=-8,
        )
        skills = self._parse_skills(pd.get("skills_json"))
        objective = self._about_me_text(pd, skills, ex)
        name_style = ParagraphStyle(
            "MinimalBannerName", parent=st["Normal"], fontName="Helvetica-Bold",
            fontSize=22, leading=25, textColor=colors.white, spaceAfter=1,
        )
        role_style = ParagraphStyle(
            "MinimalBannerRole", parent=st["Normal"], fontName="Helvetica-Bold",
            fontSize=10, leading=13, textColor=gold_color, spaceAfter=1,
        )
        contact_style = ParagraphStyle(
            "MinimalBannerContact", parent=st["Normal"], fontName="Helvetica",
            fontSize=8.5, leading=11, textColor=colors.white, spaceAfter=1,
        )
        header_rows = [Paragraph(self._t(pd.get("name", "")).upper(), name_style)]
        designation = ex.get("designation") or pd.get("dream_job")
        if designation:
            header_rows.append(Paragraph(self._t(designation).upper(), role_style))
        contact_line = "   |   ".join(
            self._t(str(value)) for value in [pd.get("phone"), pd.get("email"), ex.get("address")]
            if value
        )
        social_line = "   |   ".join(
            self._t(str(value)) for value in [
                ex.get("linkedin"), ex.get("github"), ex.get("website"),
            ] if value
        )
        if contact_line:
            header_rows.append(Paragraph(contact_line, contact_style))
        if social_line:
            header_rows.append(Paragraph(social_line, contact_style))

        def on_page(canvas, current_doc):
            canvas.saveState()
            if current_doc.page == 1:
                canvas.setFillColor(primary_color)
                canvas.rect(0, H - banner_h, W, banner_h, fill=1, stroke=0)
                canvas.setFillColor(accent_color)
                canvas.circle(W + 2, H + 3, 74, fill=1, stroke=0)
                canvas.setFillColor(gold_color)
                canvas.rect(0, H - banner_h - gold_h, W, gold_h, fill=1, stroke=0)
                y = H - 16
                for header_row in header_rows:
                    _, row_height = header_row.wrapOn(canvas, content_width, banner_h)
                    y -= row_height
                    header_row.drawOn(canvas, margin, y)
                    y -= 3
            canvas.setFillColor(sidebar_color)
            content_height = H - banner_h - gold_h - top_gap - margin
            canvas.rect(right_x, margin, right_width + margin, content_height, fill=1, stroke=0)
            canvas.restoreState()

        content_height = H - banner_h - gold_h - top_gap - margin
        left_frame = Frame(
            left_x, margin, left_width, content_height,
            leftPadding=9, rightPadding=9, topPadding=10, bottomPadding=8, id="minimal_main",
        )
        right_frame = Frame(
            right_x, margin, right_width, content_height,
            leftPadding=9, rightPadding=9, topPadding=10, bottomPadding=8, id="minimal_sidebar",
        )
        doc.addPageTemplates([
            PageTemplate(id="minimal_columns", frames=[left_frame, right_frame], onPage=on_page)
        ])

        def with_gold_rule(section):
            if not section:
                return []
            return [
                section[0],
                HRFlowable(width="20%", thickness=2, color=gold_color, hAlign="LEFT"),
                Spacer(1, 2),
                *section[1:],
            ]

        left = []
        if objective:
            left.extend([
                Paragraph("ABOUT ME", section_style),
                HRFlowable(width="20%", thickness=2, color=gold_color, hAlign="LEFT"),
                Spacer(1, 2),
                Paragraph(self._t(objective), body_style),
            ])
        left += with_gold_rule(self._work_exp_section(
            ex, section_style, body_style, bullet_style, header="EXPERIENCE",
        ))
        left += with_gold_rule(self._projects_section(
            profile, ai, section_style, body_style, bullet_style, header="PROJECTS",
        ))

        right = [
            Paragraph("SKILLS", section_style),
            HRFlowable(width="20%", thickness=2, color=gold_color, hAlign="LEFT"),
            Spacer(1, 2),
        ]
        if skills:
            right.append(_SkillCloud(skills, primary_color))
        right += with_gold_rule(self._education_column_section(
            pd, section_style, body_style, header="EDUCATION",
        ))
        right += with_gold_rule(self._certs_section(
            profile, section_style, body_style, header="CERTIFICATIONS",
        ))
        right += with_gold_rule(self._languages_section(
            ex, section_style, body_style, header="LANGUAGES",
        ))
        doc.build(left + [FrameBreak()] + right)
        return buf.getvalue()

    # Flowables keep the photo-template header in document layout so long names
    # and contact details wrap instead of colliding with fixed canvas text.
    def _build_executive(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        ex = ex or {}
        buf = BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4, topMargin=0.45 * inch, bottomMargin=0.55 * inch,
            leftMargin=0.6 * inch, rightMargin=0.6 * inch,
        )
        st = getSampleStyleSheet()
        sec_s = ParagraphStyle(
            "ExecutiveSection", parent=st["Normal"], fontName="Helvetica-Bold",
            fontSize=10, leading=13, textColor=colors.HexColor("#374151"),
            backColor=colors.HexColor("#e5e7eb"), borderPadding=(4, 6, 4, 6),
            spaceBefore=9, spaceAfter=5,
        )
        body_s = ParagraphStyle(
            "ExecutiveBody", parent=st["Normal"], fontSize=10,
            leading=14, spaceAfter=3,
        )
        bul_s = ParagraphStyle("ExecutiveBullet", parent=body_s, leftIndent=12, firstLineIndent=-8)
        skills = self._parse_skills(pd.get("skills_json"))
        objective = self._about_me_text(pd, skills, ex)
        name_s = ParagraphStyle(
            "ExecutiveName", parent=st["Normal"], fontName="Times-Bold",
            fontSize=20, leading=24, textColor=colors.HexColor("#1f2937"), spaceAfter=6,
        )
        details_s = ParagraphStyle(
            "ExecutiveDetails", parent=st["Normal"], fontName="Times-Roman",
            fontSize=9.5, leading=13, textColor=colors.HexColor("#374151"),
        )
        photo = self._profile_photo_image(photo_b64, 1.25 * inch, 1.5 * inch)
        header_details = [Paragraph(self._t(pd.get("name", "")), name_s)]
        for label, value in [
            ("Family details", ex.get("family_details")),
            ("Gender", ex.get("gender")),
            ("Marital status", ex.get("marital_status")),
            ("Email", pd.get("email")),
            ("Phone", pd.get("phone")),
            ("LinkedIn", ex.get("linkedin")),
            ("GitHub", ex.get("github")),
            ("Portfolio", ex.get("website")),
            ("Nationality", ex.get("nationality")),
            ("Date of birth", ex.get("date_of_birth")),
            ("Passport details", ex.get("passport_details")),
        ]:
            if value:
                header_details.append(Paragraph(f"{label}: {self._t(value)}", details_s))
        header = Table(
            [[header_details, photo]],
            colWidths=[doc.width - 1.45 * inch, 1.45 * inch],
        )
        header.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LINEBELOW", (0, 0), (-1, -1), 0.7, colors.HexColor("#9ca3af")),
        ]))
        story = [header, Spacer(1, 8)]
        if objective:
            story.extend([
                Paragraph("Career Objective", sec_s),
                Paragraph(self._t(objective), body_s),
            ])
        communication_items = self._as_text_list(ex.get("communication_skills"))
        language_items = self._as_text_list(ex.get("languages"))
        if language_items:
            communication_items.append("Languages: " + ", ".join(language_items))
        if communication_items:
            story.append(Paragraph("Communication Skills", sec_s))
            story.append(Paragraph(
                self._t(" | ".join(communication_items)), body_s,
            ))
        story += self._skills_section(skills, ai, sec_s, body_s, header="Technical Skills")
        story += self._education_section(pd, sec_s, body_s, header="Academic Details")
        story += self._projects_section(
            profile, ai, sec_s, body_s, bul_s, header="Technical Projects",
        )
        story += self._custom_section(ex, "fields_of_interest", "Fields of Interest", sec_s, body_s)
        story += self._custom_section(ex, "achievements", "Achievements & Awards", sec_s, body_s)
        story += self._custom_section(ex, "strengths", "Strengths", sec_s, body_s)
        story += self._hobbies_section(ex, sec_s, body_s, header="Interests / Hobbies")
        story += self._custom_section(ex, "publications", "Publications", sec_s, body_s)
        doc.build(story)
        return buf.getvalue()

    def _build_photo_card(self, pd, profile, pal, ai, ex=None, photo_b64=None):
        ex = ex or {}
        st = getSampleStyleSheet()
        sec_s = ParagraphStyle(
            "PhotoCardSection", parent=st["Heading2"], fontSize=12,
            textColor=colors.HexColor("#374151"), spaceBefore=10, spaceAfter=3,
        )
        body_s = ParagraphStyle(
            "PhotoCardBody", parent=st["Normal"], fontSize=10,
            leading=14, spaceAfter=3,
        )
        bul_s = ParagraphStyle("PhotoCardBullet", parent=body_s, leftIndent=12, firstLineIndent=-8)
        side_heading = ParagraphStyle(
            "PhotoCardSideHeading", parent=st["Normal"], fontSize=9, leading=12,
            textColor=colors.HexColor("#374151"), fontName="Helvetica-Bold",
            spaceBefore=10, spaceAfter=3,
        )
        side_body = ParagraphStyle(
            "PhotoCardSideBody", parent=st["Normal"], fontSize=8.5, leading=11,
            textColor=colors.HexColor("#374151"), spaceAfter=3,
        )
        skills = self._parse_skills(pd.get("skills_json"))
        objective = self._about_me_text(pd, skills, ex)
        left = self._education_section(pd, sec_s, body_s)
        left += self._work_exp_section(
            ex, sec_s, body_s, bul_s, header="Professional Experience",
        )
        left += self._custom_section(ex, "honors", "Honors", sec_s, body_s)

        right = [self._profile_photo_image(photo_b64, 1.25 * inch, 1.35 * inch)]
        right.append(Paragraph(self._t(pd.get("name", "")), side_heading))
        designation = ex.get("designation") or pd.get("dream_job")
        if designation:
            right.append(Paragraph(self._t(designation), side_body))
        right.append(Paragraph("CONTACT", side_heading))
        for label, value in [
            ("Email", pd.get("email")),
            ("Phone", pd.get("phone")),
            ("Address", ex.get("address")),
            ("LinkedIn", ex.get("linkedin")),
            ("GitHub", ex.get("github")),
            ("Portfolio", ex.get("website")),
        ]:
            if value:
                detail = f"<b>{label}:</b> {self._t(value)}" if label in {"LinkedIn", "GitHub", "Portfolio"} else self._t(value)
                right.append(Paragraph(detail, side_body))
        if objective:
            right.append(Paragraph("ABOUT ME", side_heading))
            right.append(Paragraph(self._t(objective), side_body))
        right.append(Paragraph("SKILLS", side_heading))
        for skill in skills:
            right.append(Paragraph(self._t(skill), side_body))
        right += self._languages_section(ex, side_heading, side_body)
        right += self._hobbies_section(ex, side_heading, side_body)
        if ex.get("non_profit"):
            right.append(Paragraph("Non Profit", side_heading))
            right.append(Paragraph(self._t(ex["non_profit"]), side_body))
        return self._build_column_pdf(
            left, right, 0.68, "right", "#e5e7eb"
        )

    # ------------------------------------------------------------------
    # Shared section builders
    # ------------------------------------------------------------------
    def _links_section(self, ex, sec_s, body_s):
        links = [
            ("LinkedIn", ex.get("linkedin")),
            ("GitHub", ex.get("github")),
            ("Portfolio", ex.get("website")),
        ]
        links = [(label, value) for label, value in links if value]
        if not links:
            return []
        section = [Paragraph("Links", sec_s)]
        section.extend(
            Paragraph(f"<b>{label}:</b> {self._t(value)}", body_s)
            for label, value in links
        )
        return section

    def _custom_section(self, ex, key, header, sec_s, body_s, hr_color=None):
        value = ex.get(key)
        if isinstance(value, str):
            items = value.splitlines()
        elif isinstance(value, list):
            items = value
        else:
            items = []
        items = [item.strip() if isinstance(item, str) else item for item in items]
        items = [item for item in items if item]
        if not items:
            return []
        section = [Paragraph(header, sec_s)]
        if hr_color:
            section.extend([
                HRFlowable(width="100%", thickness=0.5, color=hr_color),
                Spacer(1, 3),
            ])
        for item in items:
            if isinstance(item, dict):
                text = " — ".join(
                    f"{self._t(label)}: {self._t(value)}"
                    for label, value in item.items() if value
                )
            else:
                text = self._t(str(item))
            if text:
                section.append(Paragraph(f"• {text}", body_s))
        return section

    @staticmethod
    def _as_text_list(value):
        if isinstance(value, str):
            return [item.strip() for item in value.replace(",", "\n").splitlines() if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return []

    def _work_exp_section(self, ex, sec_s, body_s, bul_s,
                          header="Work Experience", hr_color=None):
        items = ex.get("work_experience", [])
        items = [
            item for item in items
            if isinstance(item, dict) and any(str(value or "").strip() for value in item.values())
        ]
        if not items: return []
        el = [Paragraph(header, sec_s)]
        if hr_color:
            el.append(HRFlowable(width="100%", thickness=0.5, color=hr_color))
            el.append(Spacer(1,3))
        for w in items:
            block = []
            title_line = f"<b>{self._t(w.get('title',''))}</b>"
            if w.get("company"): title_line += f" — {self._t(w['company'])}"
            if w.get("duration"): title_line += f" <i>({self._t(w['duration'])})</i>"
            block.append(Paragraph(title_line, body_s))
            if w.get("description"):
                for pt in self._split_points(w["description"]):
                    block.append(Paragraph(f"- {self._t(pt)}", bul_s))
            block.append(Spacer(1,4))
            el.append(KeepTogether(block))
        return el

    def _courses_section(self, ex, sec_s, body_s,
                         header="Courses & Training", hr_color=None):
        items = ex.get("courses", [])
        if isinstance(items, str):
            items = [line.strip() for line in items.splitlines() if line.strip()]
        normalized = []
        for c in items:
            if isinstance(c, str):
                name, separator, details = c.partition("|")
                provider, year = (details.split("|", 1) + [""])[:2] if separator else ("", "")
                c = {"name": name.strip(), "provider": provider.strip(), "year": year.strip()}
            if not isinstance(c, dict):
                continue
            if any(str(value or "").strip() for value in c.values()):
                normalized.append(c)
        if not normalized: return []
        el = [Paragraph(header, sec_s)]
        if hr_color:
            el.append(HRFlowable(width="100%", thickness=0.5, color=hr_color))
            el.append(Spacer(1,3))
        for c in normalized:
            txt = f"<b>{self._t(c.get('name', ''))}</b>"
            if c.get("provider"): txt += f" — {self._t(c['provider'])}"
            if c.get("year"): txt += f" ({self._t(str(c['year']))})"
            el.append(Paragraph(txt, body_s))
            el.append(Spacer(1,2))
        return el

    def _languages_section(self, ex, sec_s, body_s,
                            header="Languages", hr_color=None):
        langs = self._as_text_list(ex.get("languages"))
        if not langs: return []
        el = [Paragraph(header, sec_s)]
        if hr_color:
            el.append(HRFlowable(width="100%", thickness=0.5, color=hr_color))
            el.append(Spacer(1,3))
        el.append(Paragraph(self._t(" | ".join(langs)), body_s))
        return el

    def _hobbies_section(self, ex, sec_s, body_s,
                         header="Hobbies & Interests", hr_color=None):
        hobbies = self._as_text_list(ex.get("hobbies"))
        if not hobbies: return []
        el = [Paragraph(header, sec_s)]
        if hr_color:
            el.append(HRFlowable(width="100%", thickness=0.5, color=hr_color))
            el.append(Spacer(1,3))
        el.append(Paragraph(self._t(" • ".join(hobbies)), body_s))
        return el

    def _education_section(self, pd, sec_s, body_s, header="Education", hr_color=None):
        el = [Paragraph(header, sec_s)]
        if hr_color:
            el.append(HRFlowable(width="100%", thickness=0.5, color=hr_color))
            el.append(Spacer(1,3))
        for label, key in [("Institution","institution"),("Degree","degree"),
                            ("Branch","branch"),("CGPA","cgpa"),
                            ("Graduation Year","graduation_year")]:
            v = pd.get(key)
            if v:
                el.append(Paragraph(f"<b>{label}:</b> {self._t(str(v))}", body_s))
        return el

    def _skills_section(self, skills, ai, sec_s, body_s, header="Technical Skills", hr_color=None):
        el = [Paragraph(header, sec_s)]
        if hr_color:
            el.append(HRFlowable(width="100%", thickness=0.5, color=hr_color))
            el.append(Spacer(1,3))
        cats = ai.skill_categories if ai and ai.skill_categories else self._group_skills(skills)
        for label, lst in cats.items():
            el.append(Paragraph(
                f"<b>{self._t(label)}:</b> {self._t(', '.join(lst))}", body_s))
        return el

    def _projects_section(self, profile, ai, sec_s, body_s, bul_s,
                          header="Projects", hr_color=None):
        projs = profile.projects or []
        if not projs: return []
        el = [Paragraph(header, sec_s)]
        if hr_color:
            el.append(HRFlowable(width="100%", thickness=0.5, color=hr_color))
            el.append(Spacer(1,3))
        for proj in projs:
            title = f"<b>{self._t(proj.title)}</b>"
            if proj.technologies: title += f" <i>({self._t(proj.technologies)})</i>"
            el.append(Paragraph(title, body_s))
            description = (proj.description or "").strip()
            if description:
                el.append(Paragraph(self._t(description), body_s))
            el.append(Spacer(1, 4))
        return el

    def _certs_section(self, profile, sec_s, body_s, header="Certifications", hr_color=None):
        certs = profile.certifications or []
        if not certs: return []
        el = [Paragraph(header, sec_s)]
        if hr_color:
            el.append(HRFlowable(width="100%", thickness=0.5, color=hr_color))
            el.append(Spacer(1,3))
        for c in certs:
            txt = f"<b>{self._t(c.name)}</b>"
            if c.issuer: txt += f" — {self._t(c.issuer)}"
            if c.issue_date: txt += f" ({c.issue_date.isoformat()})"
            el.append(Paragraph(txt, body_s))
            el.append(Spacer(1,2))
        return el

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _has_valid_skills(v):
        if v is None: return False
        if isinstance(v, list): return len(v) > 0
        if isinstance(v, str):
            try: return isinstance(json.loads(v), list) and len(json.loads(v)) > 0
            except: return False
        return False

    @staticmethod
    def _parse_skills(v):
        if v is None: return []
        if isinstance(v, list): return [str(s).strip() for s in v if str(s).strip()]
        try:
            p = json.loads(v)
            if isinstance(p, list): return [str(s).strip() for s in p if str(s).strip()]
        except: pass
        return []

    @staticmethod
    def _t(v): return escape(str(v or ""), quote=True)

    @staticmethod
    def _split_points(text):
        parts = re.split(r"(?:\r?\n|[.;]\s+)", str(text).strip())
        return [p.strip(" -") for p in parts if p.strip(" -")]

    def _about_me_text(self, pd, skills, ex):
        for value in (ex.get("objective"), pd.get("_objective")):
            if isinstance(value, str) and value.strip():
                return value.strip()
        return self._summary(pd, skills)

    @staticmethod
    def _summary(pd, skills):
        parts = []
        degree = str(pd.get("degree") or "").strip()
        branch = str(pd.get("branch") or "").strip()
        if degree and branch:
            parts.append(f"{degree} student specializing in {branch}")
        elif degree:
            parts.append(f"{degree} student")
        elif branch:
            parts.append(f"Student specializing in {branch}")
        if parts:
            parts[0] = f"A {parts[0]}"

        skill_names = [str(skill).strip() for skill in skills if str(skill).strip()][:8]
        if skill_names:
            if len(skill_names) == 1:
                skill_text = skill_names[0]
            else:
                skill_text = ", ".join(skill_names[:-1]) + f", and {skill_names[-1]}"
            parts.append(f"with a strong foundation in {skill_text}")

        education_and_skills = " ".join(parts).strip()
        sentences = [f"{education_and_skills}." if education_and_skills else ""]

        project_titles = []
        for project in pd.get("projects") or []:
            title = project.get("title") if isinstance(project, dict) else getattr(project, "title", None)
            if title and str(title).strip():
                project_titles.append(str(title).strip())
        if project_titles:
            project_text = ", ".join(project_titles[:3])
            sentences.append(f"Applied these skills through projects including {project_text}.")

        dream_job = str(pd.get("dream_job") or "").strip()
        if dream_job:
            sentences.append(f"Career focus: {dream_job}.")
        else:
            sentences.append(
                "Focused on applying technical skills to practical problems and continuing to grow professionally."
            )
        return " ".join(sentence for sentence in sentences if sentence)

    @staticmethod
    def _group_skills(skills):
        cats = {
            "Programming":   {"python","java","javascript","typescript","c","c++","c#","php","kotlin","r","go"},
            "Web & Backend": {"react","flask","django","node","express","html","css","fastapi","vue","angular"},
            "Database":      {"mysql","postgresql","mongodb","sqlite","redis","oracle","sql"},
            "AI & Data":     {"machine learning","ml","ai","nlp","pandas","numpy","tensorflow","scikit-learn","deep learning"},
            "DevOps & Cloud":{"git","github","docker","linux","aws","azure","gcp","kubernetes","ci/cd"},
        }
        grouped = {}; others = []
        for sk in skills:
            n = sk.lower(); matched = None
            for label, kws in cats.items():
                if n in kws or any(k in n for k in kws):
                    matched = label; break
            (grouped.setdefault(matched, []) if matched else others).append(sk)
        if others: grouped["Other"] = others
        return grouped
