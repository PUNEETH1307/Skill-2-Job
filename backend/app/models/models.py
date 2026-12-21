"""SQLAlchemy models for the Skill2Job Placement System.

Defines all database entities, relationships, indexes, and serialization
helpers used throughout the application.
"""

from datetime import datetime, date, timezone

from app import db


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

class User(db.Model):
    """Application user with role-based access (student, placement_officer, admin)."""

    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True)
    phone = db.Column(db.String(20), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default="student")
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    profile = db.relationship("StudentProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        db.Index("idx_user_email", "email", unique=True),
    )

    def __repr__(self):
        return f"<User id={self.id} email={self.email!r} role={self.role!r}>"

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "role": self.role,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ---------------------------------------------------------------------------
# StudentProfile
# ---------------------------------------------------------------------------

class StudentProfile(db.Model):
    """Academic and skill profile for a student user."""

    __tablename__ = "student_profile"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, unique=True)
    institution = db.Column(db.String(255), nullable=True)
    degree = db.Column(db.String(100), nullable=True)
    branch = db.Column(db.String(100), nullable=True)
    cgpa = db.Column(db.Float, nullable=True)
    graduation_year = db.Column(db.Integer, nullable=True)
    backlogs_count = db.Column(db.Integer, nullable=False, default=0)
    skills_json = db.Column(db.Text, nullable=True)
    skill_vector_json = db.Column(db.Text, nullable=True)
    dream_job = db.Column(db.String(150), nullable=True)
    expected_lpa = db.Column(db.Float, nullable=True)
    missed_drive_blocks = db.Column(db.Integer, nullable=False, default=0)
    photo_filename = db.Column(db.String(255), nullable=True)
    github_url = db.Column(db.String(500), nullable=True)
    linkedin_url = db.Column(db.String(500), nullable=True)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    user = db.relationship("User", back_populates="profile")
    projects = db.relationship("Project", back_populates="profile", cascade="all, delete-orphan")
    certifications = db.relationship("Certification", back_populates="profile", cascade="all, delete-orphan")
    shortlists = db.relationship("Shortlist", back_populates="profile", cascade="all, delete-orphan")
    placement_records = db.relationship("PlacementRecord", back_populates="profile", cascade="all, delete-orphan")
    resume_uploads = db.relationship("ResumeUpload", back_populates="profile", cascade="all, delete-orphan")
    dream_jobs = db.relationship("DreamJob", back_populates="profile", cascade="all, delete-orphan")
    drive_registrations = db.relationship("DriveRegistration", back_populates="profile", cascade="all, delete-orphan")
    drive_shortlists = db.relationship("DriveShortlist", back_populates="profile", cascade="all, delete-orphan")

    __table_args__ = (
        db.Index("idx_profile_user_id", "user_id"),
    )

    def __repr__(self):
        return f"<StudentProfile id={self.id} user_id={self.user_id}>"

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "institution": self.institution,
            "degree": self.degree,
            "branch": self.branch,
            "cgpa": self.cgpa,
            "graduation_year": self.graduation_year,
            "backlogs_count": self.backlogs_count,
            "skills_json": self.skills_json,
            "skill_vector_json": self.skill_vector_json,
            "dream_job": self.dream_job,
            "expected_lpa": self.expected_lpa,
            "photo_filename": self.photo_filename,
            "photo_url": "/api/profile/photo" if self.photo_filename else None,
            "github_url": self.github_url,
            "linkedin_url": self.linkedin_url,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "projects": [p.to_dict() for p in self.projects],
            "certifications": [c.to_dict() for c in self.certifications],
            "missed_drive_blocks": self.missed_drive_blocks,
            "dream_jobs": [d.to_dict() for d in self.dream_jobs],
            "resume_uploads": [r.to_dict() for r in self.resume_uploads],
        }


# ---------------------------------------------------------------------------
# Project
# ---------------------------------------------------------------------------

class Project(db.Model):
    """A project entry linked to a student profile."""

    __tablename__ = "project"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    technologies = db.Column(db.String(500), nullable=True)
    project_url = db.Column(db.String(1000), nullable=True)

    # Relationships
    profile = db.relationship("StudentProfile", back_populates="projects")

    def __repr__(self):
        return f"<Project id={self.id} title={self.title!r}>"

    def to_dict(self):
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "title": self.title,
            "description": self.description,
            "technologies": self.technologies,
            "project_url": self.project_url,
        }


# ---------------------------------------------------------------------------
# Certification
# ---------------------------------------------------------------------------

class Certification(db.Model):
    """A certification entry linked to a student profile."""

    __tablename__ = "certification"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    issuer = db.Column(db.String(255), nullable=True)
    issue_date = db.Column(db.Date, nullable=True)
    certificate_original_filename = db.Column(db.String(255), nullable=True)
    certificate_stored_filename = db.Column(db.String(255), nullable=True)
    certificate_content_type = db.Column(db.String(100), nullable=True)
    certificate_uploaded_at = db.Column(db.DateTime, nullable=True)

    # Relationships
    profile = db.relationship("StudentProfile", back_populates="certifications")

    def __repr__(self):
        return f"<Certification id={self.id} name={self.name!r}>"

    def to_dict(self):
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "name": self.name,
            "issuer": self.issuer,
            "issue_date": self.issue_date.isoformat() if self.issue_date else None,
            "certificate_original_filename": self.certificate_original_filename,
            "certificate_content_type": self.certificate_content_type,
            "certificate_uploaded_at": (
                self.certificate_uploaded_at.isoformat()
                if self.certificate_uploaded_at else None
            ),
            "certificate_url": (
                f"/profile/certifications/{self.id}/certificate"
                if self.certificate_stored_filename else None
            ),
        }


# ---------------------------------------------------------------------------
# Company
# ---------------------------------------------------------------------------

class Company(db.Model):
    """A company that offers job roles for placement."""

    __tablename__ = "company"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    industry = db.Column(db.String(150), nullable=True)
    location = db.Column(db.String(255), nullable=True)
    contact_email = db.Column(db.String(255), nullable=True)
    contact_phone = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    # Relationships
    job_roles = db.relationship("JobRole", back_populates="company", cascade="all, delete-orphan")
    placement_records = db.relationship("PlacementRecord", back_populates="company", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Company id={self.id} name={self.name!r}>"

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "industry": self.industry,
            "location": self.location,
            "contact_email": self.contact_email,
            "contact_phone": self.contact_phone,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# JobRole
# ---------------------------------------------------------------------------

class JobRole(db.Model):
    """A job role offered by a company with skill requirements and eligibility criteria."""

    __tablename__ = "job_role"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    required_skills_json = db.Column(db.Text, nullable=True)
    job_vector_json = db.Column(db.Text, nullable=True)
    cgpa_threshold = db.Column(db.Float, nullable=True, default=0.0)
    minimum_graduation_year = db.Column(db.Integer, nullable=True)
    academic_status = db.Column(db.String(50), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    # Relationships
    company = db.relationship("Company", back_populates="job_roles")
    shortlists = db.relationship("Shortlist", back_populates="job_role", cascade="all, delete-orphan")
    placement_records = db.relationship("PlacementRecord", back_populates="job_role", cascade="all, delete-orphan")

    __table_args__ = (
        db.Index("idx_job_company_id", "company_id"),
        db.Index("idx_job_active", "is_active"),
    )

    def __repr__(self):
        return f"<JobRole id={self.id} title={self.title!r} active={self.is_active}>"

    def to_dict(self):
        return {
            "id": self.id,
            "company_id": self.company_id,
            "title": self.title,
            "description": self.description,
            "required_skills_json": self.required_skills_json,
            "job_vector_json": self.job_vector_json,
            "cgpa_threshold": self.cgpa_threshold,
            "minimum_graduation_year": self.minimum_graduation_year,
            "academic_status": self.academic_status,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# DreamJob
# ---------------------------------------------------------------------------

class DreamJob(db.Model):
    """One of a student's saved company-specific target roles."""

    __tablename__ = "dream_job"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_role.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    profile = db.relationship("StudentProfile", back_populates="dream_jobs")
    job_role = db.relationship("JobRole")

    __table_args__ = (
        db.UniqueConstraint("profile_id", "job_role_id", name="uq_dream_job_profile_role"),
    )

    def to_dict(self):
        required_skills = []
        if self.job_role.required_skills_json:
            import json
            try:
                required_skills = json.loads(self.job_role.required_skills_json)
            except (TypeError, ValueError):
                pass
        return {
            "id": self.id,
            "job_role_id": self.job_role_id,
            "company_id": self.job_role.company_id,
            "company_name": self.job_role.company.name if self.job_role.company else None,
            "title": self.job_role.title,
            "required_skills": required_skills,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# DriveRegistration
# ---------------------------------------------------------------------------

class DriveRegistration(db.Model):
    """A student's registration outcome for a company job drive."""

    __tablename__ = "drive_registration"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_role.id"), nullable=False)
    drive_id = db.Column(db.Integer, db.ForeignKey("placement_drive.id"), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="registered")
    attended = db.Column(db.Boolean, nullable=False, default=False)
    registered_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    marked_at = db.Column(db.DateTime, nullable=True)

    profile = db.relationship("StudentProfile", back_populates="drive_registrations")
    job_role = db.relationship("JobRole")
    drive = db.relationship("PlacementDrive", back_populates="registrations")

    __table_args__ = (
        db.UniqueConstraint("profile_id", "drive_id", name="uq_drive_registration_profile_drive"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "job_role_id": self.job_role_id,
            "drive_id": self.drive_id,
            "company_name": self.job_role.company.name if self.job_role.company else None,
            "job_title": self.job_role.title,
            "status": self.status,
            "attended": self.attended,
            "registered_at": self.registered_at.isoformat() if self.registered_at else None,
            "marked_at": self.marked_at.isoformat() if self.marked_at else None,
        }


# ---------------------------------------------------------------------------
# PlacementDrive
# ---------------------------------------------------------------------------

class PlacementDrive(db.Model):
    """A scheduled placement drive with eligibility and attendance rules."""

    __tablename__ = "placement_drive"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company.id"), nullable=False)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_role.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    job_description = db.Column(db.Text, nullable=True)
    package_lpa = db.Column(db.Float, nullable=True)
    location = db.Column(db.String(255), nullable=True)
    eligibility_criteria = db.Column(db.Text, nullable=True)
    minimum_cgpa = db.Column(db.Float, nullable=False, default=0.0)
    allowed_graduation_years_json = db.Column(db.Text, nullable=True)
    eligible_branches_json = db.Column(db.Text, nullable=True)
    no_backlogs_required = db.Column(db.Boolean, nullable=False, default=False)
    employment_type = db.Column(db.String(30), nullable=False, default="full_time")
    monthly_stipend = db.Column(db.Float, nullable=True)
    salary_type = db.Column(db.String(20), nullable=True)
    work_mode = db.Column(db.String(20), nullable=False, default="on_campus")
    vacancies = db.Column(db.Integer, nullable=False, default=1)
    selection_process_json = db.Column(db.Text, nullable=True)
    company_jd_pdf_filename = db.Column(db.String(255), nullable=True)
    company_website = db.Column(db.String(500), nullable=True)
    additional_instructions = db.Column(db.Text, nullable=True)
    registration_deadline = db.Column(db.DateTime, nullable=True)
    drive_date = db.Column(db.Date, nullable=False)
    drive_time = db.Column(db.String(30), nullable=True)
    drive_end_time = db.Column(db.Time, nullable=True)
    attendance_code = db.Column(db.String(50), nullable=False)
    drive_link = db.Column(db.String(500), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    company = db.relationship("Company")
    job_role = db.relationship("JobRole")
    registrations = db.relationship("DriveRegistration", back_populates="drive", cascade="all, delete-orphan")
    shortlists = db.relationship("DriveShortlist", back_populates="drive", cascade="all, delete-orphan")

    def to_dict(self):
        import json
        try:
            years = json.loads(self.allowed_graduation_years_json) if self.allowed_graduation_years_json else []
        except (TypeError, ValueError):
            years = []
        try:
            branches = json.loads(self.eligible_branches_json) if self.eligible_branches_json else []
        except (TypeError, ValueError):
            branches = []
        try:
            selection_process = json.loads(self.selection_process_json) if self.selection_process_json else []
        except (TypeError, ValueError):
            selection_process = []
        return {
            "id": self.id,
            "company_id": self.company_id,
            "company_name": self.company.name if self.company else None,
            "job_role_id": self.job_role_id,
            "job_title": self.job_role.title if self.job_role else None,
            "title": self.title,
            "description": self.description,
            "job_description": self.job_description,
            "package_lpa": self.package_lpa,
            "location": self.location,
            "eligibility_criteria": self.eligibility_criteria,
            "minimum_cgpa": self.minimum_cgpa,
            "allowed_graduation_years": years,
            "eligible_branches": branches,
            "no_backlogs_required": self.no_backlogs_required,
            "employment_type": self.employment_type,
            "monthly_stipend": self.monthly_stipend,
            "salary_type": self.salary_type,
            "work_mode": self.work_mode,
            "vacancies": self.vacancies,
            "selection_process": selection_process,
            "company_jd_pdf_url": f"/placements/drives/{self.id}/jd" if self.company_jd_pdf_filename else None,
            "company_website": self.company_website,
            "additional_instructions": self.additional_instructions,
            "registration_deadline": self.registration_deadline.isoformat() if self.registration_deadline else None,
            "drive_date": self.drive_date.isoformat() if self.drive_date else None,
            "drive_time": self.drive_time,
            "drive_end_time": self.drive_end_time.isoformat(timespec="minutes") if self.drive_end_time else None,
            "drive_link": self.drive_link,
            "status": self.status,
        }


class DriveShortlist(db.Model):
    """Officer-managed shortlist entry for one placement drive."""

    __tablename__ = "drive_shortlist"

    id = db.Column(db.Integer, primary_key=True)
    drive_id = db.Column(db.Integer, db.ForeignKey("placement_drive.id"), nullable=False)
    profile_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    compatibility_score = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(30), nullable=False, default="shortlisted")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    drive = db.relationship("PlacementDrive", back_populates="shortlists")
    profile = db.relationship("StudentProfile", back_populates="drive_shortlists")

    __table_args__ = (db.UniqueConstraint("drive_id", "profile_id", name="uq_drive_shortlist_profile"),)

    def to_dict(self):
        return {
            "id": self.id,
            "drive_id": self.drive_id,
            "profile_id": self.profile_id,
            "student_name": self.profile.user.name if self.profile and self.profile.user else None,
            "email": self.profile.user.email if self.profile and self.profile.user else None,
            "cgpa": self.profile.cgpa if self.profile else None,
            "graduation_year": self.profile.graduation_year if self.profile else None,
            "compatibility_score": self.compatibility_score,
            "status": self.status,
        }


class MissedDriveWaiver(db.Model):
    """Audit record for an officer clearing a student's missed-drive blocks."""

    __tablename__ = "missed_drive_waiver"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profile.id", ondelete="CASCADE"),
        nullable=False,
    )
    drive_id = db.Column(
        db.Integer,
        db.ForeignKey("placement_drive.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason = db.Column(db.String(500), nullable=False)
    waived_blocks = db.Column(db.Integer, nullable=False)
    approved_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    profile = db.relationship("StudentProfile")
    drive = db.relationship("PlacementDrive")
    approver = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "drive_id": self.drive_id,
            "approved_by_user_id": self.approved_by_user_id,
            "approved_by_name": self.approver.name if self.approver else None,
            "reason": self.reason,
            "waived_blocks": self.waived_blocks,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
        }


# ---------------------------------------------------------------------------
# Shortlist
# ---------------------------------------------------------------------------

class Shortlist(db.Model):
    """A shortlisting record linking a student profile to a job role."""

    __tablename__ = "shortlist"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_role.id"), nullable=False)
    shortlist_name = db.Column(db.String(150), nullable=True)
    compatibility_score = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(30), nullable=False, default="pending")
    shortlisted_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    # Relationships
    profile = db.relationship("StudentProfile", back_populates="shortlists")
    job_role = db.relationship("JobRole", back_populates="shortlists")

    __table_args__ = (
        db.Index("idx_shortlist_job", "job_role_id"),
    )

    def __repr__(self):
        return f"<Shortlist id={self.id} profile_id={self.profile_id} job_role_id={self.job_role_id}>"

    def to_dict(self):
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "job_role_id": self.job_role_id,
            "shortlist_name": self.shortlist_name,
            "compatibility_score": self.compatibility_score,
            "status": self.status,
            "shortlisted_at": self.shortlisted_at.isoformat() if self.shortlisted_at else None,
        }


class StudentShortlist(db.Model):
    """A reusable, role-independent list of student profiles."""

    __tablename__ = "student_shortlist"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, unique=True)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    members = db.relationship(
        "StudentShortlistMember",
        back_populates="shortlist",
        cascade="all, delete-orphan",
        order_by="StudentShortlistMember.id",
    )


class StudentShortlistMember(db.Model):
    """A student profile included in a reusable student shortlist."""

    __tablename__ = "student_shortlist_member"

    id = db.Column(db.Integer, primary_key=True)
    shortlist_id = db.Column(
        db.Integer,
        db.ForeignKey("student_shortlist.id", ondelete="CASCADE"),
        nullable=False,
    )
    profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profile.id", ondelete="CASCADE"),
        nullable=False,
    )

    shortlist = db.relationship("StudentShortlist", back_populates="members")
    profile = db.relationship("StudentProfile")

    __table_args__ = (
        db.UniqueConstraint("shortlist_id", "profile_id", name="uq_student_shortlist_member"),
        db.Index("idx_student_shortlist_member_profile", "profile_id"),
    )


# ---------------------------------------------------------------------------
# SkillTaxonomy
# ---------------------------------------------------------------------------

class SkillTaxonomy(db.Model):
    """Canonical skill entry with category and synonym mappings."""

    __tablename__ = "skill_taxonomy"

    id = db.Column(db.Integer, primary_key=True)
    canonical_name = db.Column(db.String(150), nullable=False, unique=True)
    category = db.Column(db.String(100), nullable=True)
    synonyms_json = db.Column(db.Text, nullable=True)
    is_deprecated = db.Column(db.Boolean, nullable=False, default=False)

    __table_args__ = (
        db.Index("idx_skill_canonical", "canonical_name", unique=True),
    )

    def __repr__(self):
        return f"<SkillTaxonomy id={self.id} canonical_name={self.canonical_name!r}>"

    def to_dict(self):
        return {
            "id": self.id,
            "canonical_name": self.canonical_name,
            "category": self.category,
            "synonyms_json": self.synonyms_json,
            "is_deprecated": self.is_deprecated,
        }


# ---------------------------------------------------------------------------
# UncategorizedSkill
# ---------------------------------------------------------------------------

class UncategorizedSkill(db.Model):
    """A skill term flagged by the Skill Analyzer for admin review."""

    __tablename__ = "uncategorized_skill"

    id = db.Column(db.Integer, primary_key=True)
    term = db.Column(db.String(255), nullable=False)
    occurrence_count = db.Column(db.Integer, nullable=False, default=1)
    reviewed = db.Column(db.Boolean, nullable=False, default=False)
    flagged_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f"<UncategorizedSkill id={self.id} term={self.term!r}>"

    def to_dict(self):
        return {
            "id": self.id,
            "term": self.term,
            "occurrence_count": self.occurrence_count,
            "reviewed": self.reviewed,
            "flagged_at": self.flagged_at.isoformat() if self.flagged_at else None,
        }


# ---------------------------------------------------------------------------
# CourseRecommendation
# ---------------------------------------------------------------------------

class CourseRecommendation(db.Model):
    """A course recommendation mapped to a specific skill."""

    __tablename__ = "course_recommendation"

    id = db.Column(db.Integer, primary_key=True)
    skill_name = db.Column(db.String(150), nullable=False)
    course_name = db.Column(db.String(255), nullable=False)
    provider = db.Column(db.String(150), nullable=True)
    url = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f"<CourseRecommendation id={self.id} skill={self.skill_name!r}>"

    def to_dict(self):
        return {
            "id": self.id,
            "skill_name": self.skill_name,
            "course_name": self.course_name,
            "provider": self.provider,
            "url": self.url,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# PlacementRecord
# ---------------------------------------------------------------------------

class PlacementRecord(db.Model):
    """Records a student's placement at a company for a specific job role."""

    __tablename__ = "placement_record"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_role.id"), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey("company.id"), nullable=False)
    placement_date = db.Column(db.Date, nullable=True)
    department = db.Column(db.String(150), nullable=True)
    package_lpa = db.Column(db.Float, nullable=True)
    offer_letter_url = db.Column(db.String(500), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    # Relationships
    profile = db.relationship("StudentProfile", back_populates="placement_records")
    job_role = db.relationship("JobRole", back_populates="placement_records")
    company = db.relationship("Company", back_populates="placement_records")

    __table_args__ = (
        db.Index("idx_placement_date", "placement_date"),
        db.Index("idx_placement_dept", "department"),
    )

    def __repr__(self):
        return f"<PlacementRecord id={self.id} profile_id={self.profile_id} company_id={self.company_id}>"

    def to_dict(self):
        # Enrich with student name, job title, company name for convenience
        student_name = None
        job_title = None
        company_name = None
        try:
            if self.profile and self.profile.user:
                student_name = self.profile.user.name
            if self.job_role:
                job_title = self.job_role.title
            if self.company:
                company_name = self.company.name
        except Exception:
            pass
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "job_role_id": self.job_role_id,
            "company_id": self.company_id,
            "placement_date": self.placement_date.isoformat() if self.placement_date else None,
            "department": self.department or (self.profile.branch if self.profile else None),
            "package_lpa": self.package_lpa,
            "offer_letter_url": self.offer_letter_url,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "graduation_year": self.profile.graduation_year if self.profile else None,
            "student_name": student_name,
            "job_title": job_title,
            "company_name": company_name,
        }


# ---------------------------------------------------------------------------
# ResumeUpload
# ---------------------------------------------------------------------------

class ResumeUpload(db.Model):
    """Metadata for a resume file uploaded by a student."""

    __tablename__ = "resume_upload"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    content_type = db.Column(db.String(100), nullable=False)
    uploaded_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    resume_variant = db.Column(db.String(20), nullable=False, default="no_photo")
    source = db.Column(db.String(20), nullable=False, default="uploaded")

    profile = db.relationship("StudentProfile", back_populates="resume_uploads")

    def __repr__(self):
        return f"<ResumeUpload id={self.id} filename={self.original_filename!r}>"

    def to_dict(self):
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "original_filename": self.original_filename,
            "stored_filename": self.stored_filename,
            "content_type": self.content_type,
            "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
            "resume_variant": self.resume_variant,
            "source": self.source,
            "download_url": f"/resume/uploads/{self.id}/download",
        }


# ---------------------------------------------------------------------------
# PasswordResetToken
# ---------------------------------------------------------------------------

class PasswordResetToken(db.Model):
    """Temporary password reset tokens for users."""

    __tablename__ = "password_reset_token"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    token_hash = db.Column(db.String(128), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, nullable=False, default=False)

    user = db.relationship("User")

    __table_args__ = (
        db.Index("idx_password_reset_token_hash", "token_hash", unique=True),
    )

    def __repr__(self):
        return f"<PasswordResetToken id={self.id} user_id={self.user_id} used={self.used}>"

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "used": self.used,
        }


# ---------------------------------------------------------------------------
# Interview
# ---------------------------------------------------------------------------

class Interview(db.Model):
    """An interview slot scheduled for a shortlisted student."""

    __tablename__ = "interview"

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    job_role_id = db.Column(db.Integer, db.ForeignKey("job_role.id"), nullable=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company.id"), nullable=True)
    scheduled_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    interview_date = db.Column(db.Date, nullable=False)
    interview_time = db.Column(db.String(20), nullable=True)
    mode = db.Column(db.String(30), nullable=True, default="in-person")  # in-person, online, phone
    venue_or_link = db.Column(db.String(500), nullable=True)
    status = db.Column(db.String(30), nullable=False, default="scheduled")  # scheduled, completed, cancelled, no-show
    feedback = db.Column(db.Text, nullable=True)
    result = db.Column(db.String(30), nullable=True)  # selected, rejected, on-hold
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    profile = db.relationship("StudentProfile")
    job_role = db.relationship("JobRole")
    company = db.relationship("Company")
    scheduler = db.relationship("User", foreign_keys=[scheduled_by])

    __table_args__ = (
        db.Index("idx_interview_profile", "profile_id"),
        db.Index("idx_interview_date", "interview_date"),
        db.Index("idx_interview_status", "status"),
    )

    def __repr__(self):
        return f"<Interview id={self.id} profile_id={self.profile_id} date={self.interview_date}>"

    def to_dict(self):
        student_name = None
        job_title = None
        company_name = None
        try:
            if self.profile and self.profile.user:
                student_name = self.profile.user.name
            if self.job_role:
                job_title = self.job_role.title
            if self.company:
                company_name = self.company.name
        except Exception:
            pass
        return {
            "id": self.id,
            "profile_id": self.profile_id,
            "job_role_id": self.job_role_id,
            "company_id": self.company_id,
            "scheduled_by": self.scheduled_by,
            "interview_date": self.interview_date.isoformat() if self.interview_date else None,
            "interview_time": self.interview_time,
            "mode": self.mode,
            "venue_or_link": self.venue_or_link,
            "status": self.status,
            "feedback": self.feedback,
            "result": self.result,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "student_name": student_name,
            "job_title": job_title,
            "company_name": company_name,
        }


# ---------------------------------------------------------------------------
# Notification
# ---------------------------------------------------------------------------

class Notification(db.Model):
    """A notification/announcement sent by admin or placement officer."""

    __tablename__ = "notification"

    id = db.Column(db.Integer, primary_key=True)
    sent_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    title = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    target_audience = db.Column(db.String(50), nullable=False, default="all_students")
    # all_students | shortlisted | specific_department
    target_department = db.Column(db.String(150), nullable=True)
    drive_id = db.Column(db.Integer, db.ForeignKey("placement_drive.id"), nullable=True)
    target_profile_ids_json = db.Column(db.Text, nullable=True)
    is_email = db.Column(db.Boolean, nullable=False, default=False)
    recipient_count = db.Column(db.Integer, nullable=True, default=0)
    sent_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    sender = db.relationship("User", foreign_keys=[sent_by])

    __table_args__ = (
        db.Index("idx_notification_sent_at", "sent_at"),
    )

    def __repr__(self):
        return f"<Notification id={self.id} title={self.title!r}>"

    def to_dict(self):
        sender_name = None
        try:
            if self.sender:
                sender_name = self.sender.name
        except Exception:
            pass
        return {
            "id": self.id,
            "sent_by": self.sent_by,
            "sender_name": sender_name,
            "title": self.title,
            "message": self.message,
            "target_audience": self.target_audience,
            "target_department": self.target_department,
            "drive_id": self.drive_id,
            "is_email": self.is_email,
            "recipient_count": self.recipient_count,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
        }
