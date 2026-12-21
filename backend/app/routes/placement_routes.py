"""Placement Records API routes for the Skill2Job Placement System.

Provides endpoints for recording confirmed placements, listing them,
and updating placement details. Accessible by placement officers and admins.
"""

import json
import math
import os
from datetime import date as date_type, datetime, time as time_type, timezone
from urllib.parse import urlparse
from uuid import uuid4
from zoneinfo import ZoneInfo

from flask import Blueprint, current_app, g, jsonify, request, send_from_directory
from sqlalchemy.orm import joinedload
from werkzeug.utils import secure_filename

from app import db
from app.models import (
    PlacementRecord, StudentProfile, JobRole, Company, User, DriveRegistration,
    PlacementDrive, DriveShortlist, MissedDriveWaiver, Notification, Shortlist,
    StudentShortlist,
)
from app.utils.auth_decorator import jwt_required, role_required

placement_bp = Blueprint("placements", __name__, url_prefix="/api/placements")
INSTITUTION_TIMEZONE = ZoneInfo("Asia/Kolkata")
DRIVE_EMPLOYMENT_TYPES = {"full_time", "internship", "internship_full_time", "contract"}
DRIVE_WORK_MODES = {"on_campus", "online", "hybrid"}
DRIVE_SELECTION_ROUNDS = {
    "Aptitude Test",
    "Technical Assessment",
    "Technical Interview",
    "HR Interview",
}
DRIVE_BRANCH_CODES = {"CSE", "CI", "DS", "CG", "ISE", "ECE", "EEE", "ME", "CV"}


def _json_list(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            return None
    return value if isinstance(value, list) else None


def _normalize_branch_code(branch):
    normalized = " ".join((branch or "").strip().lower().split())
    aliases = {
        "computer science": "CSE",
        "computer science engineering": "CSE",
        "computer science and engineering": "CSE",
        "computer science & engineering": "CSE",
        "information science": "ISE",
        "information science engineering": "ISE",
        "information science and engineering": "ISE",
        "electronics": "ECE",
        "electronics and communication": "ECE",
        "electronics and communication engineering": "ECE",
        "electrical": "EEE",
        "electrical and electronics": "EEE",
        "electrical and electronics engineering": "EEE",
        "mechanical": "ME",
        "mechanical engineering": "ME",
        "civil": "CV",
        "civil engineering": "CV",
        "data science": "DS",
        "cse data science": "DS",
        "cse (data science)": "DS",
        "computer science and design": "CG",
        "csd": "CG",
        "cse aiml": "CI",
        "cse ai/ml": "CI",
        "cse artificial intelligence and machine learning": "CI",
        "cse (artificial intelligence and machine learning)": "CI",
    }
    return aliases.get(normalized, normalized.upper())


def _validation_error(message, fields):
    return jsonify({
        "error": {
            "code": "VALIDATION_ERROR",
            "message": message,
            "fields": fields,
        }
    }), 400


@placement_bp.route("/drives", methods=["GET"])
@jwt_required
@role_required("student")
def list_student_drives():
    """List active placement drives and the student's registration status."""
    profile = StudentProfile.query.filter_by(user_id=g.current_user["user_id"]).first()
    if profile is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Student profile not found", "fields": {}}}), 404
    _finalize_missed_drives(profile)
    registrations = {item.drive_id: item for item in DriveRegistration.query.filter_by(profile_id=profile.id).all()}
    drives = []
    for drive in PlacementDrive.query.filter(
        PlacementDrive.status == "open"
    ).order_by(PlacementDrive.drive_date.desc()).all():
        now = datetime.now(timezone.utc)
        item = drive.to_dict()
        item["registration"] = registrations.get(drive.id).to_dict() if registrations.get(drive.id) else None
        item["blocked"] = profile.missed_drive_blocks > 0
        item["missed_drive_blocks"] = profile.missed_drive_blocks
        item["eligible"], item["eligibility_reasons"] = _drive_eligibility(profile, drive)
        if not item["eligible"]:
            item["drive_link"] = None
        item["drive_ended"] = _drive_end_datetime(drive) <= now
        item["deadline_passed"] = bool(
            drive.registration_deadline
            and drive.registration_deadline < now.replace(tzinfo=None)
        )
        drives.append(item)
    return jsonify({"missed_drive_blocks": profile.missed_drive_blocks, "drives": drives}), 200


@placement_bp.route("/drives/<int:drive_id>/jd", methods=["GET"])
@jwt_required
@role_required("student")
def download_drive_jd(drive_id):
    drive = db.session.get(PlacementDrive, drive_id)
    if not drive or not drive.company_jd_pdf_filename:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Company job description not found", "fields": {}}}), 404
    upload_folder = os.path.join(current_app.config["UPLOAD_FOLDER"], "placement_drive_docs")
    return send_from_directory(
        upload_folder,
        drive.company_jd_pdf_filename,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{secure_filename(drive.title) or 'placement-drive'}-JD.pdf",
    )


@placement_bp.route("/drives/<int:job_role_id>/register", methods=["POST"])
@jwt_required
@role_required("student")
def register_for_drive(job_role_id):
    """Register for a drive, rejecting students serving a missed-drive block."""
    profile = StudentProfile.query.filter_by(user_id=g.current_user["user_id"]).first()
    drive = db.session.get(PlacementDrive, job_role_id)
    if profile is None or drive is None or drive.status != "open":
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Active drive not found", "fields": {}}}), 404
    _finalize_missed_drives(profile)
    if _drive_end_datetime(drive) <= datetime.now(timezone.utc):
        return jsonify({"error": {"code": "DRIVE_ENDED", "message": "Registration is closed because this drive has ended.", "fields": {}}}), 403
    eligible, eligibility_reasons = _drive_eligibility(profile, drive)
    if profile.missed_drive_blocks > 0:
        return jsonify({"error": {
            "code": "DRIVE_BLOCKED",
            "message": f"Registration is unavailable. You have {profile.missed_drive_blocks} missed-drive block(s) remaining.",
            "fields": {"eligibility_reasons": eligibility_reasons},
        }}), 403
    if not eligible:
        return jsonify({"error": {"code": "NOT_ELIGIBLE", "message": "You do not meet this drive's eligibility criteria.", "fields": {"eligibility_reasons": eligibility_reasons}}}), 403
    if drive.registration_deadline and drive.registration_deadline < datetime.now(timezone.utc).replace(tzinfo=None):
        return jsonify({"error": {"code": "DEADLINE_PASSED", "message": "The registration deadline for this drive has passed.", "fields": {}}}), 403
    registration = DriveRegistration.query.filter_by(profile_id=profile.id, drive_id=drive.id).first()
    if registration is None:
        registration = DriveRegistration(profile_id=profile.id, job_role_id=drive.job_role_id, drive_id=drive.id)
        db.session.add(registration)
        db.session.commit()
    return jsonify(registration.to_dict()), 201


@placement_bp.route("/drives/<int:drive_id>/attend", methods=["POST"])
@jwt_required
@role_required("student")
def attend_drive(drive_id):
    profile = StudentProfile.query.filter_by(user_id=g.current_user["user_id"]).first()
    drive = db.session.get(PlacementDrive, drive_id)
    registration = DriveRegistration.query.filter_by(profile_id=profile.id if profile else None, drive_id=drive_id).first()
    if not profile or not drive or not registration:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Drive registration not found", "fields": {}}}), 404
    _finalize_missed_drives(profile, drive=drive)
    if registration.attended:
        return jsonify(registration.to_dict()), 200
    if registration.status != "registered":
        return jsonify({"error": {
            "code": "ATTENDANCE_CLOSED",
            "message": "Attendance can no longer be marked because the drive has ended.",
            "fields": {"registration_status": registration.status},
        }}), 409
    code = (request.get_json(silent=True) or {}).get("attendance_code", "").strip()
    if code != drive.attendance_code:
        return jsonify({"error": {"code": "INVALID_CODE", "message": "Attendance code is incorrect.", "fields": {}}}), 400
    registration.attended = True
    registration.status = "attended"
    db.session.commit()
    return jsonify(registration.to_dict()), 200


def _drive_eligible(profile, drive):
    eligible, _ = _drive_eligibility(profile, drive)
    return eligible


def _drive_eligibility(profile, drive):
    reasons = []
    if (profile.cgpa or 0.0) < drive.minimum_cgpa:
        reasons.append(f"Your CGPA is {profile.cgpa if profile.cgpa is not None else 'not provided'}; minimum required is {drive.minimum_cgpa}.")
    if drive.no_backlogs_required and (profile.backlogs_count or 0) > 0:
        reasons.append(f"The drive requires no backlogs; your profile has {profile.backlogs_count}.")
    try:
        years = json.loads(drive.allowed_graduation_years_json) if drive.allowed_graduation_years_json else []
    except (TypeError, ValueError):
        years = []
    if years and profile.graduation_year not in years:
        reasons.append(f"This drive accepts graduation years {', '.join(str(year) for year in years)}; your year is {profile.graduation_year or 'not provided'}.")
    try:
        branches = json.loads(drive.eligible_branches_json) if drive.eligible_branches_json else []
    except (TypeError, ValueError):
        branches = []
    eligible_branches = {_normalize_branch_code(branch) for branch in branches}
    if eligible_branches and _normalize_branch_code(profile.branch) not in eligible_branches:
        reasons.append(
            f"This drive accepts branches {', '.join(sorted(eligible_branches))}; "
            f"your branch is {_normalize_branch_code(profile.branch) or 'not provided'}."
        )
    previous_placement = (
        PlacementRecord.query
        .filter(
            PlacementRecord.profile_id == profile.id,
            PlacementRecord.package_lpa.isnot(None),
        )
        .order_by(PlacementRecord.package_lpa.desc())
        .first()
    )
    if previous_placement and drive.package_lpa is not None:
        minimum_package = previous_placement.package_lpa * 2
        if drive.package_lpa < minimum_package:
            reasons.append(
                f"Since you are previously placed for {_format_lpa(previous_placement.package_lpa)}, "
                f"you are not allowed to attend this drive offering {_format_lpa(drive.package_lpa)}. "
                f"You are only allowed to attend drives offering {_format_lpa(minimum_package)} and above."
            )
    if profile.missed_drive_blocks > 0:
        reasons.append(
            "You did not verify attendance for a registered eligible placement drive. "
            f"Your missed-drive restriction covers the next {profile.missed_drive_blocks} drive(s). "
            "Contact a placement officer to request an exception."
        )
    return not reasons, reasons


def _format_lpa(package_lpa):
    """Format a placement package consistently in policy messages."""
    return f"₹{package_lpa:g} LPA"


def _drive_end_datetime(drive):
    """Return a drive's end time in UTC, using end-of-day for legacy drives."""
    end_time = drive.drive_end_time or time_type.max
    return datetime.combine(
        drive.drive_date,
        end_time,
        tzinfo=INSTITUTION_TIMEZONE,
    ).astimezone(timezone.utc)


def _finalize_missed_drives(profile=None, drive=None, now=None):
    """Apply missed-drive blocks once registered attendance windows have ended."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)

    registrations_query = DriveRegistration.query.filter(
        DriveRegistration.status == "registered",
        DriveRegistration.attended.is_(False),
    )
    if profile is not None:
        registrations_query = registrations_query.filter_by(profile_id=profile.id)
    if drive is not None:
        registrations_query = registrations_query.filter_by(drive_id=drive.id)

    registrations = registrations_query.with_for_update().all()
    missed_count = 0

    for registration in registrations:
        if (
            registration.drive is not None
            and _drive_end_datetime(registration.drive) <= now
        ):
            registration.status = "missed"
            registration.marked_at = now
            registration.profile.missed_drive_blocks = (
                registration.profile.missed_drive_blocks or 0
            ) + 2
            missed_count += 1

    if missed_count:
        db.session.commit()
    return missed_count


@placement_bp.route("/drive-management", methods=["GET", "POST"])
@jwt_required
@role_required("placement_officer")
def manage_drives():
    if request.method == "GET":
        return jsonify([drive.to_dict() for drive in PlacementDrive.query.order_by(PlacementDrive.drive_date.desc()).all()]), 200
    data = request.form.to_dict() if request.mimetype == "multipart/form-data" else request.get_json(silent=True) or {}
    required = ("company_id", "job_role_id", "drive_date", "attendance_code")
    missing = [field for field in required if not data.get(field)]
    if missing:
        return _validation_error("Required drive details are missing.", {field: "Required" for field in missing})

    try:
        company_id = int(data["company_id"])
        job_role_id = int(data["job_role_id"])
    except (TypeError, ValueError):
        return _validation_error("Company and job role must be valid selections.", {
            "company_id": "Select a company",
            "job_role_id": "Select a job role",
        })
    company = db.session.get(Company, company_id)
    job_role = db.session.get(JobRole, job_role_id)
    if not company or not job_role or job_role.company_id != company.id:
        return _validation_error("Select a job role belonging to the selected company.", {
            "job_role_id": "Invalid company and job role combination",
        })

    try:
        drive_date = date_type.fromisoformat(data["drive_date"])
    except (TypeError, ValueError):
        return _validation_error("drive_date must use YYYY-MM-DD.", {"drive_date": "Enter a valid date"})
    try:
        drive_end_time = time_type.fromisoformat(data["drive_end_time"])
    except (KeyError, TypeError, ValueError):
        return _validation_error("A valid drive_end_time in HH:MM format is required (IST).", {
            "drive_end_time": "Required; use HH:MM",
        })

    try:
        minimum_cgpa = float(data.get("minimum_cgpa", 0))
        if not math.isfinite(minimum_cgpa) or not 0 <= minimum_cgpa <= 10:
            raise ValueError
    except (TypeError, ValueError):
        return _validation_error("Minimum CGPA must be between 0 and 10.", {
            "minimum_cgpa": "Enter a value from 0 to 10",
        })

    try:
        vacancies = int(data.get("vacancies", 1))
        if vacancies < 1:
            raise ValueError
    except (TypeError, ValueError):
        return _validation_error("Vacancies must be a positive whole number.", {
            "vacancies": "Enter at least 1 vacancy",
        })

    def optional_amount(field):
        value = data.get(field)
        if value in (None, ""):
            return None
        amount = float(value)
        if not math.isfinite(amount) or amount < 0:
            raise ValueError
        return amount

    try:
        package_lpa = optional_amount("package_lpa")
        monthly_stipend = optional_amount("monthly_stipend")
    except (TypeError, ValueError):
        return _validation_error("CTC and stipend must be non-negative numbers.", {
            "package_lpa": "Enter a non-negative amount",
            "monthly_stipend": "Enter a non-negative amount",
        })

    employment_type = data.get("employment_type", "full_time")
    if not isinstance(employment_type, str) or employment_type not in DRIVE_EMPLOYMENT_TYPES:
        return _validation_error("Select a valid employment type.", {
            "employment_type": "Invalid employment type",
        })
    work_mode = data.get("work_mode", "on_campus")
    if not isinstance(work_mode, str) or work_mode not in DRIVE_WORK_MODES:
        return _validation_error("Select a valid drive mode.", {"work_mode": "Invalid drive mode"})
    salary_type = data.get("salary_type") or None
    if salary_type not in (None, "fixed", "variable"):
        return _validation_error("Salary type must be fixed or variable.", {
            "salary_type": "Select fixed or variable",
        })
    if employment_type not in {"full_time", "internship_full_time", "contract"}:
        package_lpa = None
        salary_type = None
    elif package_lpa is None:
        salary_type = None
    if employment_type not in {"internship", "internship_full_time"}:
        monthly_stipend = None

    years = _json_list(data.get("allowed_graduation_years", []))
    if years is None:
        return _validation_error("Eligible graduation years must be a list.", {
            "allowed_graduation_years": "Select one or more valid years",
        })
    try:
        years = sorted({int(year) for year in years})
        if any(year < 1900 or year > 2200 for year in years):
            raise ValueError
    except (TypeError, ValueError):
        return _validation_error("Eligible graduation years must be valid years.", {
            "allowed_graduation_years": "Select valid graduation years",
        })

    branches = _json_list(data.get("eligible_branches", []))
    if branches is None or any(not isinstance(branch, str) for branch in branches):
        return _validation_error("Eligible branches must be a list.", {
            "eligible_branches": "Select valid branches",
        })
    branches = sorted({_normalize_branch_code(branch) for branch in branches if branch.strip()})
    if any(branch not in DRIVE_BRANCH_CODES for branch in branches):
        return _validation_error("One or more selected branches are invalid.", {
            "eligible_branches": "Select branches from the list",
        })

    selection_process = _json_list(data.get("selection_process", []))
    if selection_process is None or any(
        not isinstance(round_name, str) or round_name not in DRIVE_SELECTION_ROUNDS
        for round_name in selection_process
    ):
        return _validation_error("Select valid selection rounds.", {
            "selection_process": "Select rounds from the list",
        })

    drive_link = (data.get("drive_link") or "").strip() or None
    if work_mode in {"online", "hybrid"} and not drive_link:
        return _validation_error("An online or hybrid drive requires a meeting link.", {
            "drive_link": "Required for online or hybrid drives",
        })
    company_website = (data.get("company_website") or "").strip() or None
    for field, url in (("drive_link", drive_link), ("company_website", company_website)):
        if url:
            parsed_url = urlparse(url)
            if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
                return _validation_error("Links must be valid HTTP or HTTPS URLs.", {
                    field: "Enter a valid URL",
                })

    registration_deadline = None
    if data.get("registration_deadline"):
        try:
            registration_deadline = datetime.fromisoformat(data["registration_deadline"])
        except (TypeError, ValueError):
            return _validation_error("Registration deadline must be a valid date and time.", {
                "registration_deadline": "Enter a valid date and time",
            })

    attendance_code = data["attendance_code"].strip()
    if not attendance_code:
        return _validation_error("Attendance code is required.", {
            "attendance_code": "Enter an attendance code",
        })

    notify_value = data.get("notify_students", bool(drive_link))
    notify_students = notify_value is True or str(notify_value).lower() in {"true", "1", "yes"}
    send_to = data.get("send_to", "eligible")
    if notify_students and send_to not in {"eligible", "named_shortlist", "individual"}:
        return _validation_error("Select a valid notification audience.", {
            "send_to": "Select an audience",
        })

    target_profile_ids = []
    if notify_students and send_to == "named_shortlist":
        shortlist_id_value = (data.get("shortlist_id") or "").strip()
        if shortlist_id_value:
            try:
                shortlist_id = int(shortlist_id_value)
            except (TypeError, ValueError):
                return _validation_error("Select a valid saved shortlist.", {
                    "shortlist_id": "Select a valid shortlist",
                })
            student_shortlist = db.session.get(StudentShortlist, shortlist_id)
            if student_shortlist:
                target_profile_ids = [
                    member.profile_id for member in student_shortlist.members
                ]
        else:
            shortlist_name = (data.get("shortlist_name") or "").strip()
            if not shortlist_name:
                return _validation_error("Select a saved shortlist.", {
                    "shortlist_name": "Select a shortlist",
                })
            target_profile_ids = [
                record.profile_id
                for record in Shortlist.query.filter_by(shortlist_name=shortlist_name).all()
            ]
        if not target_profile_ids:
            return _validation_error("The selected saved shortlist is empty.", {
                "shortlist_name": "Select a shortlist with students",
            })
    elif notify_students and send_to == "individual":
        raw_profile_ids = _json_list(data.get("target_profile_ids", []))
        if not raw_profile_ids:
            return _validation_error("Select at least one student to notify.", {
                "target_profile_ids": "Select one or more students",
            })
        try:
            target_profile_ids = sorted({int(profile_id) for profile_id in raw_profile_ids})
        except (TypeError, ValueError):
            return _validation_error("Selected student IDs are invalid.", {
                "target_profile_ids": "Select valid students",
            })
        existing_profile_ids = {
            profile.id for profile in StudentProfile.query.filter(
                StudentProfile.id.in_(target_profile_ids)
            ).all()
        }
        if existing_profile_ids != set(target_profile_ids):
            return _validation_error("One or more selected students no longer exist.", {
                "target_profile_ids": "Refresh the student list and try again",
            })

    jd_pdf = request.files.get("company_jd_pdf")
    jd_pdf_filename = None
    if jd_pdf and jd_pdf.filename:
        safe_name = secure_filename(jd_pdf.filename)
        if not safe_name.lower().endswith(".pdf") or jd_pdf.stream.read(5) != b"%PDF-":
            return _validation_error("Company job description must be a valid PDF.", {
                "company_jd_pdf": "Upload a PDF document",
            })
        jd_pdf.stream.seek(0)
        jd_pdf_filename = f"{uuid4().hex}_{safe_name}"

    title = (data.get("title") or "").strip() or f"{company.name} - {job_role.title}"
    drive = PlacementDrive(
        company_id=company.id, job_role_id=job_role.id, title=title,
        description=data.get("description"), job_description=data.get("job_description"),
        package_lpa=package_lpa, location=data.get("location"),
        eligibility_criteria=data.get("eligibility_criteria"), minimum_cgpa=minimum_cgpa,
        allowed_graduation_years_json=json.dumps(years),
        eligible_branches_json=json.dumps(branches),
        no_backlogs_required=str(data.get("no_backlogs_required", "false")).lower() in {"true", "1", "yes"},
        employment_type=employment_type,
        monthly_stipend=monthly_stipend,
        salary_type=salary_type,
        work_mode=work_mode,
        vacancies=vacancies,
        selection_process_json=json.dumps(selection_process),
        company_jd_pdf_filename=jd_pdf_filename,
        company_website=company_website,
        additional_instructions=data.get("additional_instructions"),
        drive_date=drive_date,
        registration_deadline=registration_deadline,
        drive_time=data.get("drive_time"), drive_end_time=drive_end_time,
        attendance_code=attendance_code,
        drive_link=drive_link,
        status="open",
    )
    db.session.add(drive)
    db.session.flush()

    if jd_pdf_filename:
        jd_folder = os.path.join(current_app.config["UPLOAD_FOLDER"], "placement_drive_docs")
        os.makedirs(jd_folder, exist_ok=True)
        jd_pdf.save(os.path.join(jd_folder, jd_pdf_filename))

    if notify_students:
        if send_to == "eligible":
            target_profile_ids = [
                profile.id
                for profile in StudentProfile.query.all()
                if profile.user and profile.user.status == "active" and _drive_eligibility(profile, drive)[0]
            ]
        profiles = StudentProfile.query.filter(
            StudentProfile.id.in_(target_profile_ids)
        ).all() if target_profile_ids else []
        user_ids = [profile.user_id for profile in profiles]
        recipients = User.query.filter(
            User.id.in_(user_ids),
            User.status == "active",
        ).all() if user_ids else []
        target_profile_ids = [profile.id for profile in profiles if profile.user_id in {user.id for user in recipients}]
        message_parts = [
            f"{drive.title} is scheduled for {drive.drive_date.isoformat()}.",
            f"Employment type: {drive.employment_type.replace('_', ' ').title()}.",
            f"Minimum CGPA: {drive.minimum_cgpa}.",
        ]
        if drive.registration_deadline:
            message_parts.append(f"Registration closes: {drive.registration_deadline.isoformat()}.")
        if drive.location:
            message_parts.append(f"Location: {drive.location}.")
        if drive.package_lpa is not None:
            message_parts.append(f"CTC: ₹{drive.package_lpa:g} LPA.")
        if drive.monthly_stipend is not None:
            message_parts.append(f"Monthly stipend: ₹{drive.monthly_stipend:g}.")
        if drive.drive_link:
            message_parts.append(f"Meeting link: {drive.drive_link}")
        if drive.company_website:
            message_parts.append(f"Company website: {drive.company_website}")
        if drive.company_jd_pdf_filename:
            message_parts.append(f"Company JD: {drive.to_dict()['company_jd_pdf_url']}")
        if drive.additional_instructions:
            message_parts.append(f"Instructions: {drive.additional_instructions}")
        notification = Notification(
            sent_by=g.current_user["user_id"],
            title=f"Placement drive: {drive.title}",
            message="\n".join(message_parts),
            target_audience="individual",
            target_profile_ids_json=json.dumps(target_profile_ids),
            drive_id=drive.id,
            is_email=False,
            recipient_count=len(recipients),
        )
        db.session.add(notification)

    db.session.commit()
    return jsonify(drive.to_dict()), 201


@placement_bp.route("/drive-management/<int:drive_id>", methods=["PUT", "DELETE"])
@jwt_required
@role_required("placement_officer")
def update_drive(drive_id):
    drive = db.session.get(PlacementDrive, drive_id)
    if not drive:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Drive not found", "fields": {}}}), 404
    if request.method == "DELETE":
        jd_pdf_filename = drive.company_jd_pdf_filename
        db.session.delete(drive)
        db.session.commit()
        if jd_pdf_filename:
            jd_pdf_path = os.path.join(
                current_app.config["UPLOAD_FOLDER"],
                "placement_drive_docs",
                jd_pdf_filename,
            )
            try:
                os.remove(jd_pdf_path)
            except FileNotFoundError:
                pass
        return jsonify({"message": "Drive deleted"}), 200
    data = request.get_json(silent=True) or {}
    for field in ("title", "description", "job_description", "package_lpa", "location", "eligibility_criteria", "minimum_cgpa", "no_backlogs_required", "drive_time", "attendance_code", "drive_link", "status"):
        if field in data:
            setattr(drive, field, data[field])
    if "drive_end_time" in data:
        try:
            drive.drive_end_time = (
                time_type.fromisoformat(data["drive_end_time"])
                if data["drive_end_time"]
                else None
            )
        except (TypeError, ValueError):
            return jsonify({"error": {
                "code": "VALIDATION_ERROR",
                "message": "drive_end_time must use HH:MM format (IST).",
                "fields": {"drive_end_time": "Use HH:MM"},
            }}), 400
    if "allowed_graduation_years" in data:
        drive.allowed_graduation_years_json = __import__("json").dumps(data["allowed_graduation_years"])
    if "drive_date" in data:
        drive.drive_date = date_type.fromisoformat(data["drive_date"])
    db.session.commit()
    return jsonify(drive.to_dict()), 200


@placement_bp.route("/drive-management/<int:drive_id>/shortlist", methods=["GET", "POST", "DELETE"])
@jwt_required
@role_required("placement_officer")
def manage_drive_shortlist(drive_id):
    drive = db.session.get(PlacementDrive, drive_id)
    if not drive:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Drive not found", "fields": {}}}), 404
    if request.method == "GET":
        _finalize_missed_drives()
        eligible = StudentProfile.query.all()
        current = {item.profile_id: item for item in drive.shortlists}
        registrations = {
            item.profile_id: item
            for item in DriveRegistration.query.filter_by(drive_id=drive_id).all()
        }
        return jsonify({
            "eligible_candidates": [
                {
                    "profile_id": p.id,
                    "student_name": p.user.name,
                    "cgpa": p.cgpa,
                    "graduation_year": p.graduation_year,
                    "branch": p.branch,
                    "backlogs_count": p.backlogs_count,
                    "missed_drive_blocks": p.missed_drive_blocks,
                    "eligible": _drive_eligibility(p, drive)[0],
                    "eligibility_reasons": _drive_eligibility(p, drive)[1],
                    "registered": p.id in registrations,
                    "registration_status": (
                        registrations[p.id].status if p.id in registrations else None
                    ),
                    "attended": (
                        registrations[p.id].attended if p.id in registrations else False
                    ),
                    "shortlisted": p.id in current,
                }
                for p in eligible
            ],
            "shortlisted": [item.to_dict() for item in drive.shortlists],
            "registered": [
                item.to_dict()
                for item in registrations.values()
            ],
        }), 200
    data = request.get_json(silent=True) or {}
    profile_id = data.get("profile_id")
    item = DriveShortlist.query.filter_by(drive_id=drive_id, profile_id=profile_id).first()
    if request.method == "DELETE":
        if item:
            db.session.delete(item); db.session.commit()
        return jsonify({"message": "Student removed from shortlist"}), 200
    profile = db.session.get(StudentProfile, profile_id)
    if not profile or not _drive_eligible(profile, drive):
        return jsonify({"error": {"code": "NOT_ELIGIBLE", "message": "Student does not meet drive criteria.", "fields": {}}}), 400
    if not item:
        item = DriveShortlist(drive_id=drive_id, profile_id=profile_id, status="shortlisted")
        db.session.add(item); db.session.commit()
    return jsonify(item.to_dict()), 201


@placement_bp.route(
    "/drive-management/<int:drive_id>/missed-drive-waivers",
    methods=["POST"],
)
@jwt_required
@role_required("placement_officer")
def waive_missed_drive_blocks(drive_id):
    """Clear all remaining missed-drive blocks and retain an approval audit."""
    drive = db.session.get(PlacementDrive, drive_id)
    if drive is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Drive not found", "fields": {}}}), 404
    _finalize_missed_drives()

    data = request.get_json(silent=True) or {}
    profile_id = data.get("profile_id")
    reason = data.get("reason")
    if not isinstance(reason, str):
        reason = ""
    reason = reason.strip()
    if not reason or len(reason) > 500:
        return jsonify({"error": {
            "code": "VALIDATION_ERROR",
            "message": "A waiver reason of 1 to 500 characters is required.",
            "fields": {"reason": "Required; maximum 500 characters"},
        }}), 400

    profile = db.session.get(StudentProfile, profile_id)
    if profile is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Student profile not found", "fields": {}}}), 404
    if profile.missed_drive_blocks <= 0:
        return jsonify({"error": {
            "code": "CONFLICT",
            "message": "This student has no missed-drive blocks to clear.",
            "fields": {},
        }}), 409

    waived_blocks = profile.missed_drive_blocks
    profile.missed_drive_blocks = 0
    waiver = MissedDriveWaiver(
        profile_id=profile.id,
        drive_id=drive.id,
        approved_by_user_id=g.current_user["user_id"],
        reason=reason,
        waived_blocks=waived_blocks,
    )
    db.session.add(waiver)
    db.session.commit()
    return jsonify({
        "message": "All remaining missed-drive blocks were cleared.",
        "missed_drive_blocks": profile.missed_drive_blocks,
        "waiver": waiver.to_dict(),
    }), 200


@placement_bp.route(
    "/drive-management/<int:drive_id>/registrations/<int:profile_id>",
    methods=["DELETE"],
)
@jwt_required
@role_required("placement_officer")
def remove_drive_registration(drive_id, profile_id):
    """Remove a student's registration and related shortlist entry."""
    registration = DriveRegistration.query.filter_by(
        drive_id=drive_id,
        profile_id=profile_id,
    ).first()
    if registration is None:
        return jsonify({
            "error": {
                "code": "NOT_FOUND",
                "message": "Student registration not found.",
                "fields": {},
            }
        }), 404

    shortlist_item = DriveShortlist.query.filter_by(
        drive_id=drive_id,
        profile_id=profile_id,
    ).first()
    if shortlist_item:
        db.session.delete(shortlist_item)
    db.session.delete(registration)
    db.session.commit()
    return jsonify({"message": "Student registration removed"}), 200


@placement_bp.route("/drives/<int:job_role_id>/missed/<int:profile_id>", methods=["POST"])
@jwt_required
@role_required("placement_officer")
def mark_drive_missed(job_role_id, profile_id):
    """Mark an eligible non-registrant as missed and apply the two-drive block."""
    profile = db.session.get(StudentProfile, profile_id)
    role = db.session.get(JobRole, job_role_id)
    if profile is None or role is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Student or drive not found", "fields": {}}}), 404
    if (profile.cgpa or 0.0) < (role.cgpa_threshold or 0.0):
        return jsonify({"error": {"code": "NOT_ELIGIBLE", "message": "This student is below the drive's eligibility threshold.", "fields": {}}}), 400
    registration = DriveRegistration.query.filter_by(profile_id=profile_id, job_role_id=job_role_id).first()
    if registration and registration.status == "registered":
        return jsonify({"error": {"code": "CONFLICT", "message": "A registered student cannot be marked as a missed registration.", "fields": {}}}), 409
    if registration and registration.status == "missed":
        return jsonify({"error": {"code": "CONFLICT", "message": "This missed registration has already been recorded.", "fields": {}}}), 409
    if registration is None:
        registration = DriveRegistration(profile_id=profile_id, job_role_id=job_role_id)
        db.session.add(registration)
    registration.status = "missed"
    registration.marked_at = datetime.now(timezone.utc)
    profile.missed_drive_blocks = max(profile.missed_drive_blocks, 0) + 2
    db.session.commit()
    return jsonify({"registration": registration.to_dict(), "missed_drive_blocks": profile.missed_drive_blocks}), 200


@placement_bp.route("/drives/<int:job_role_id>/close", methods=["POST"])
@jwt_required
@role_required("placement_officer")
def close_drive(job_role_id):
    """Close a drive and consume one missed-drive block for affected students."""
    role = db.session.get(JobRole, job_role_id)
    if role is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Drive not found", "fields": {}}}), 404
    role.is_active = False
    blocked_profiles = StudentProfile.query.filter(StudentProfile.missed_drive_blocks > 0).all()
    for profile in blocked_profiles:
        profile.missed_drive_blocks -= 1
    db.session.commit()
    return jsonify({"message": "Drive closed", "students_unblocked_for_next_drive": len(blocked_profiles)}), 200


# ---------------------------------------------------------------------------
# List all placement records
# ---------------------------------------------------------------------------

@placement_bp.route("", methods=["GET"])
@jwt_required
@role_required("placement_officer")
def list_placements():
    """List all placement records with optional filters.

    Query params:
        department: Filter by department/branch
        company_id: Filter by company
        year: Filter by placement year

    Returns:
        200: JSON list of placement records.
    """
    department = request.args.get("department")
    company_id = request.args.get("company_id", type=int)
    year = request.args.get("year", type=int)

    query = PlacementRecord.query

    if department:
        query = query.filter(db.func.lower(PlacementRecord.department) == department.lower())
    if company_id:
        query = query.filter(PlacementRecord.company_id == company_id)
    if year:
        query = query.filter(
            db.extract("year", PlacementRecord.placement_date) == year
        )

    records = query.options(
        joinedload(PlacementRecord.profile).joinedload(StudentProfile.user),
        joinedload(PlacementRecord.job_role),
        joinedload(PlacementRecord.company),
    ).order_by(PlacementRecord.placement_date.desc()).all()
    return jsonify([r.to_dict() for r in records]), 200


# ---------------------------------------------------------------------------
# Create placement record (mark student as placed)
# ---------------------------------------------------------------------------

@placement_bp.route("", methods=["POST"])
@jwt_required
@role_required("placement_officer")
def create_placement():
    """Record a confirmed student placement.

    Accepts JSON body with:
        profile_id (required): Student profile ID
        job_role_id (required): Job role ID
        company_id (required): Company ID
        placement_date (optional): YYYY-MM-DD
        department (optional): Department/branch
        package_lpa (optional): Salary package in LPA
        notes (optional): Additional notes

    Returns:
        201: Created placement record.
        400: Validation error.
        404: Profile, job role, or company not found.
        409: Placement already recorded for this student + job role.
    """
    json_data = request.get_json(silent=True)
    if not json_data:
        return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "Request body must be valid JSON", "fields": {}}}), 400

    errors = {}
    profile_id = json_data.get("profile_id")
    job_role_id = json_data.get("job_role_id")
    company_id = json_data.get("company_id")

    if not profile_id:
        errors["profile_id"] = "Profile ID is required"
    if not job_role_id:
        errors["job_role_id"] = "Job role ID is required"
    if not company_id:
        errors["company_id"] = "Company ID is required"

    if errors:
        return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "Invalid input data", "fields": errors}}), 400

    # Verify entities exist
    profile = db.session.get(StudentProfile, profile_id)
    if profile is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Student profile not found", "fields": {}}}), 404

    job_role = db.session.get(JobRole, job_role_id)
    if job_role is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Job role not found", "fields": {}}}), 404

    company = db.session.get(Company, company_id)
    if company is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Company not found", "fields": {}}}), 404

    # Check for duplicate
    existing = PlacementRecord.query.filter_by(
        profile_id=profile_id,
        job_role_id=job_role_id,
    ).first()
    if existing:
        return jsonify({"error": {"code": "CONFLICT", "message": "Placement already recorded for this student and job role", "fields": {}}}), 409

    # Parse placement date
    placement_date = None
    placement_date_str = json_data.get("placement_date")
    if placement_date_str:
        try:
            placement_date = date_type.fromisoformat(placement_date_str)
        except ValueError:
            return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "Invalid placement_date format. Use YYYY-MM-DD.", "fields": {}}}), 400

    # Get department from profile if not provided
    department = json_data.get("department") or profile.branch

    record = PlacementRecord(
        profile_id=profile_id,
        job_role_id=job_role_id,
        company_id=company_id,
        placement_date=placement_date,
        department=department,
        package_lpa=json_data.get("package_lpa"),
        notes=json_data.get("notes"),
    )
    db.session.add(record)
    db.session.commit()

    # Send placement confirmation email
    try:
        from app.services.email_service import get_email_service
        email_svc = get_email_service()
        user = db.session.get(User, profile.user_id)
        if user and user.email:
            email_svc.send_placement_confirmation(
                to_email=user.email,
                user_name=user.name,
                job_title=job_role.title,
                company_name=company.name,
                package_lpa=json_data.get("package_lpa"),
            )
    except Exception:
        pass

    return jsonify(record.to_dict()), 201


# ---------------------------------------------------------------------------
# Update placement record
# ---------------------------------------------------------------------------

@placement_bp.route("/<int:id>", methods=["PUT"])
@jwt_required
@role_required("placement_officer")
def update_placement(id):
    """Update a placement record (package, date, notes, etc.).

    Returns:
        200: Updated placement record.
        404: Placement record not found.
    """
    record = db.session.get(PlacementRecord, id)
    if record is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Placement record not found", "fields": {}}}), 404

    json_data = request.get_json(silent=True)
    if not json_data:
        return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "Request body must be valid JSON", "fields": {}}}), 400

    if "placement_date" in json_data and json_data["placement_date"]:
        try:
            record.placement_date = date_type.fromisoformat(json_data["placement_date"])
        except ValueError:
            return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "Invalid placement_date format. Use YYYY-MM-DD.", "fields": {}}}), 400

    if "department" in json_data:
        record.department = json_data["department"]
    if "package_lpa" in json_data:
        record.package_lpa = json_data["package_lpa"]
    if "notes" in json_data:
        record.notes = json_data["notes"]
    if "offer_letter_url" in json_data:
        record.offer_letter_url = json_data["offer_letter_url"]

    db.session.commit()
    return jsonify(record.to_dict()), 200


# ---------------------------------------------------------------------------
# Delete placement record
# ---------------------------------------------------------------------------

@placement_bp.route("/<int:id>", methods=["DELETE"])
@jwt_required
@role_required("placement_officer")
def delete_placement(id):
    """Delete a placement record.

    Returns:
        200: Confirmation message.
        404: Placement record not found.
    """
    record = db.session.get(PlacementRecord, id)
    if record is None:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "Placement record not found", "fields": {}}}), 404

    db.session.delete(record)
    db.session.commit()
    return jsonify({"message": "Placement record deleted successfully"}), 200


# ---------------------------------------------------------------------------
# Student: view own placement status
# ---------------------------------------------------------------------------

@placement_bp.route("/my", methods=["GET"])
@jwt_required
@role_required("student")
def get_my_placement():
    """Get placement record for the authenticated student.

    Returns:
        200: Placement record or null if not placed.
    """
    user_id = g.current_user["user_id"]
    profile = StudentProfile.query.filter_by(user_id=user_id).first()
    if profile is None:
        return jsonify({"placed": False, "record": None}), 200

    record = PlacementRecord.query.filter_by(profile_id=profile.id).first()
    if record is None:
        return jsonify({"placed": False, "record": None}), 200

    return jsonify({"placed": True, "record": record.to_dict()}), 200
