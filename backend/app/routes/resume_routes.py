"""Resume generation API routes for the Skill2Job Placement System.

Provides endpoints for generating, uploading, and downloading student resumes.
"""

import logging
import os
import hashlib
import base64
from datetime import datetime, timezone

from flask import Blueprint, jsonify, g, Response, current_app, request, send_from_directory, send_file
from werkzeug.utils import secure_filename

from app import db
from app.models import ResumeUpload, User
from app.services.resume_generator import ResumeGenerator
from app.utils.auth_decorator import jwt_required, role_required

resume_bp = Blueprint("resume", __name__, url_prefix="/api/resume")

logger = logging.getLogger(__name__)


def _is_allowed_resume_file(filename: str) -> bool:
    """Check whether the upload filename has an allowed resume extension."""
    allowed = current_app.config.get('ALLOWED_RESUME_EXTENSIONS', set())
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed


def _validation_error(message: str, status_code: int = 400):
    """Return a consistent resume validation error response."""
    fields = {}
    marker = "Profile is missing required fields:"
    if marker in message:
        missing = [
            field.strip()
            for field in message.split(marker, 1)[1].split(",")
            if field.strip()
        ]
        fields["missing_fields"] = missing

    return (
        jsonify(
            {
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": message,
                    "fields": fields,
                }
            }
        ),
        status_code,
    )


def _normalize_template_id(template_id: str | None) -> str:
    """Clamp template ids to the set supported by the resume generator."""
    from app.services.resume_generator import VALID_TEMPLATES

    if template_id in VALID_TEMPLATES:
        return template_id
    return "classic"


def _generated_resume_path(upload_folder: str, user_id: int, template_id: str) -> str:
    """Build the per-template cache path for a generated resume PDF."""
    safe_template = secure_filename(template_id or "classic") or "classic"
    generated_folder = os.path.join(upload_folder, 'generated_resumes')
    os.makedirs(generated_folder, exist_ok=True)
    return os.path.join(generated_folder, f"{user_id}_{safe_template}.pdf")


def _profile_photo_base64(profile):
    if not profile or not profile.photo_filename:
        return None
    photo_path = os.path.join(current_app.config.get("UPLOAD_FOLDER"), profile.photo_filename)
    if not os.path.exists(photo_path):
        return None
    with open(photo_path, "rb") as photo_file:
        encoded = base64.b64encode(photo_file.read()).decode("ascii")
    extension = profile.photo_filename.rsplit(".", 1)[-1].lower()
    mime = "image/jpeg" if extension in {"jpg", "jpeg"} else f"image/{extension}"
    return f"data:{mime};base64,{encoded}"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@resume_bp.route("/parse-for-profile", methods=["POST"])
@jwt_required
@role_required("student")
def parse_resume_for_profile():
    """Upload a resume and extract profile data from it using NLP.

    Returns extracted profile fields (skills, education, projects, etc.)
    that can be used to auto-populate the student profile form.
    Also saves the uploaded file and creates the profile if one doesn't exist.
    """
    if 'resume' not in request.files:
        return (
            jsonify(
                {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "No resume file was provided",
                    }
                }
            ),
            400,
        )

    file = request.files['resume']
    if file.filename == '':
        return (
            jsonify(
                {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "No resume file was provided",
                    }
                }
            ),
            400,
        )

    if not _is_allowed_resume_file(file.filename):
        return (
            jsonify(
                {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "Only PDF and DOCX files are allowed",
                    }
                }
            ),
            400,
        )

    user_id = g.current_user["user_id"]
    user = db.session.get(User, user_id)

    # Save the file
    filename = secure_filename(file.filename)
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    stored_filename = f"{user_id}_{timestamp}_{filename}"
    upload_folder = current_app.config.get('UPLOAD_FOLDER')
    os.makedirs(upload_folder, exist_ok=True)
    file_path = os.path.join(upload_folder, stored_filename)
    file.save(file_path)

    # Ensure profile exists for the resume upload record
    from app.models import StudentProfile
    profile = StudentProfile.query.filter_by(user_id=user_id).first()
    if profile is None:
        profile = StudentProfile(user_id=user_id)
        db.session.add(profile)
        db.session.commit()

    # Save upload record
    previous_uploads = ResumeUpload.query.filter_by(
        profile_id=profile.id, resume_variant=request.form.get("variant", "no_photo"),
        source="uploaded",
    ).all()
    upload_folder = current_app.config.get('UPLOAD_FOLDER')
    for previous in previous_uploads:
        previous_path = os.path.join(upload_folder, previous.stored_filename)
        if os.path.exists(previous_path):
            os.remove(previous_path)
        db.session.delete(previous)

    resume_record = ResumeUpload(
        profile_id=profile.id,
        original_filename=filename,
        stored_filename=stored_filename,
        content_type=file.content_type or 'application/octet-stream',
        resume_variant=request.form.get("variant", "no_photo"),
        source="uploaded",
    )
    db.session.add(resume_record)
    db.session.commit()

    # Parse the resume to extract profile data
    from app.services.resume_parser import ResumeParser
    parser = ResumeParser()
    extracted_data = parser.parse_resume(file_path)

    return jsonify({
        "message": "Resume parsed successfully",
        "extracted_profile": extracted_data,
        "upload": resume_record.to_dict(),
    }), 200


@resume_bp.route("/upload", methods=["POST"])
@jwt_required
@role_required("student")
def upload_resume():
    """Upload a student resume file to the server."""
    if 'resume' not in request.files:
        return (
            jsonify(
                {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "No resume file was provided",
                    }
                }
            ),
            400,
        )

    file = request.files['resume']
    if file.filename == '':
        return (
            jsonify(
                {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "No resume file was provided",
                    }
                }
            ),
            400,
        )

    if not _is_allowed_resume_file(file.filename):
        return (
            jsonify(
                {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "Only PDF and DOCX files are allowed",
                    }
                }
            ),
            400,
        )

    user_id = g.current_user["user_id"]
    user = db.session.get(User, user_id)
    profile = user.profile if user else None
    if profile is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": "NOT_FOUND",
                        "message": "Student profile not found",
                    }
                }
            ),
            404,
        )

    filename = secure_filename(file.filename)
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    stored_filename = f"{user_id}_{timestamp}_{filename}"
    upload_folder = current_app.config.get('UPLOAD_FOLDER')
    os.makedirs(upload_folder, exist_ok=True)
    file_path = os.path.join(upload_folder, stored_filename)
    file.save(file_path)

    variant = request.form.get("variant", "no_photo")
    if variant not in {"photo", "no_photo"}:
        os.remove(file_path)
        return jsonify({
            "error": {"code": "VALIDATION_ERROR", "message": "variant must be photo or no_photo"}
        }), 400

    previous_uploads = ResumeUpload.query.filter_by(
        profile_id=profile.id, resume_variant=variant, source="uploaded"
    ).all()
    for previous in previous_uploads:
        previous_path = os.path.join(upload_folder, previous.stored_filename)
        if os.path.exists(previous_path):
            os.remove(previous_path)
        db.session.delete(previous)

    resume_record = ResumeUpload(
        profile_id=profile.id,
        original_filename=filename,
        stored_filename=stored_filename,
        content_type=file.content_type or 'application/octet-stream',
        resume_variant=variant,
        source="uploaded",
    )
    db.session.add(resume_record)
    db.session.commit()

    return jsonify({
        "message": "Resume uploaded successfully",
        "upload": resume_record.to_dict(),
    }), 201


@resume_bp.route("/uploads", methods=["GET"])
@jwt_required
@role_required("student")
def list_uploaded_resumes():
    """List resumes uploaded by the authenticated student."""
    user_id = g.current_user["user_id"]
    user = db.session.get(User, user_id)
    profile = user.profile if user else None
    if profile is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": "NOT_FOUND",
                        "message": "Student profile not found",
                    }
                }
            ),
            404,
        )

    uploads = [upload.to_dict() for upload in profile.resume_uploads]
    return jsonify({"uploads": uploads}), 200


@resume_bp.route("/uploads/<int:upload_id>/download", methods=["GET"])
@jwt_required
def download_upload(upload_id: int):
    """Download an uploaded resume as its owner or as placement staff."""
    upload = db.session.get(ResumeUpload, upload_id)
    if upload is None:
        return (
            jsonify(
                {
                    "error": {
                        "code": "NOT_FOUND",
                        "message": "Resume upload not found",
                    }
                }
            ),
            404,
        )

    current_user = g.current_user
    if current_user["role"] == "student" and upload.profile.user_id != current_user["user_id"]:
        return jsonify({"error": {"code": "FORBIDDEN", "message": "Access denied"}}), 403
    if current_user["role"] not in {"student", "placement_officer", "admin"}:
        return jsonify({"error": {"code": "FORBIDDEN", "message": "Access denied"}}), 403

    upload_folder = os.path.abspath(current_app.config.get('UPLOAD_FOLDER'))
    stored_filename = upload.stored_filename.replace("/", os.sep).replace("\\", os.sep)
    file_path = os.path.abspath(os.path.join(upload_folder, stored_filename))
    if os.path.commonpath([upload_folder, file_path]) != upload_folder or not os.path.isfile(file_path):
        return jsonify({
            "error": {
                "code": "NOT_FOUND",
                "message": "Resume file not found",
            }
        }), 404

    return send_file(
        file_path,
        as_attachment=False,
        download_name=upload.original_filename,
        mimetype=upload.content_type,
    )


@resume_bp.route("/generate", methods=["POST"])
@jwt_required
@role_required("student")
def generate_resume():
    """Generate a resume for the authenticated student.

    Accepts optional JSON body:
        template (str): Template ID — classic, modern, minimal,
                        sidebar, executive, photo_card. Default: classic.
        profile_override (dict): Optional field overrides to fill
                                 missing profile data inline.
        extra_sections (dict): Optional details absent from the student profile.

    Templates sidebar, executive, and photo_card require a profile photo.
    """
    user_id = g.current_user["user_id"]

    json_data = request.get_json(silent=True) or {}
    template_id = _normalize_template_id(json_data.get("template", "classic"))
    profile_override = json_data.get("profile_override", {})
    extra_sections = json_data.get("extra_sections", {})
    if not isinstance(extra_sections, dict):
        return _validation_error("extra_sections must be an object")

    try:
        generator = ResumeGenerator()
        from app.models import StudentProfile
        profile = StudentProfile.query.filter_by(user_id=user_id).first()
        pdf_bytes = generator.generate_resume(
            user_id,
            template_id=template_id,
            profile_override=profile_override,
            extra_sections=extra_sections,
            photo_base64=_profile_photo_base64(profile),
        )
        user = db.session.get(User, user_id)
        filename = generator.get_download_filename(user.name if user else "Student")

        generated_path = _generated_resume_path(current_app.config.get('UPLOAD_FOLDER'), user_id, template_id)
        with open(generated_path, 'wb') as pdf_file:
            pdf_file.write(pdf_bytes)

        if profile is not None:
            from app.models import ResumeUpload
            upload_folder = current_app.config.get("UPLOAD_FOLDER")
            variant = "photo" if template_id in {"sidebar", "executive", "photo_card"} else "no_photo"
            generated_record = ResumeUpload.query.filter_by(
                profile_id=profile.id, resume_variant=variant, source="generated"
            ).first()
            relative_path = os.path.relpath(generated_path, upload_folder)
            if generated_record is None:
                db.session.add(ResumeUpload(
                    profile_id=profile.id,
                    original_filename=filename,
                    stored_filename=relative_path,
                    content_type="application/pdf",
                    resume_variant=variant,
                    source="generated",
                ))
            else:
                generated_record.original_filename = filename
                generated_record.stored_filename = relative_path
            db.session.commit()

        return jsonify({
            "message": "Resume generated successfully",
            "filename": filename,
            "size_bytes": len(pdf_bytes),
        }), 200
    except ValueError as exc:
        return _validation_error(str(exc))
    except Exception as exc:
        logger.exception(
            "ResumeGenerator failed for user_id=%s: %s", user_id, exc
        )
        return (
            jsonify(
                {
                    "error": {
                        "code": "PROCESSING_ERROR",
                        "message": "Resume generation failed. Please try again.",
                        "retry": True,
                    }
                }
            ),
            500,
        )


@resume_bp.route("/download", methods=["GET"])
@jwt_required
@role_required("student")
def download_resume():
    """Download the student's resume as PDF. Accepts ?template= query param."""
    user_id = g.current_user["user_id"]
    template_id = _normalize_template_id(request.args.get("template", "classic"))

    try:
        generator = ResumeGenerator()
        from app.models import StudentProfile
        profile = StudentProfile.query.filter_by(user_id=user_id).first()
        if profile is None:
            raise ValueError("Student profile not found")

        pd = profile.to_dict()
        user = db.session.get(User, user_id)
        pd["name"] = user.name if user else "Student"
        pd["email"] = user.email if user else ""
        pd["phone"] = user.phone if user else ""

        valid, missing = generator.validate_profile(pd)
        if not valid:
            raise ValueError(f"Profile is missing required fields: {', '.join(missing)}")

        upload_folder = current_app.config.get('UPLOAD_FOLDER')
        generated_path = _generated_resume_path(upload_folder, user_id, template_id)

        if os.path.exists(generated_path):
            filename = generator.get_download_filename(pd["name"]) if pd.get("name") else generator.get_download_filename("Student")
            return send_from_directory(
                os.path.dirname(generated_path),
                os.path.basename(generated_path),
                as_attachment=True,
                download_name=filename,
                mimetype="application/pdf",
            )

        pdf_bytes = generator.generate_resume(
            user_id,
            template_id=template_id,
            photo_base64=_profile_photo_base64(profile),
        )

        filename = generator.get_download_filename(pd["name"]) if pd.get("name") else generator.get_download_filename("Student")

        return Response(
            pdf_bytes,
            content_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
            },
        )
    except ValueError as exc:
        return _validation_error(str(exc))
    except Exception as exc:
        logger.exception("ResumeGenerator download failed for user_id=%s: %s", user_id, exc)
        return jsonify({"error": {"code": "PROCESSING_ERROR", "message": "Resume download failed. Please try again.", "retry": True}}), 500


@resume_bp.route("/preview", methods=["GET"])
@jwt_required
@role_required("student")
def preview_resume():
    """Return the generated resume inline for browser preview."""
    user_id = g.current_user["user_id"]
    template_id = _normalize_template_id(request.args.get("template", "classic"))
    upload_folder = current_app.config.get("UPLOAD_FOLDER")
    generated_path = _generated_resume_path(upload_folder, user_id, template_id)
    if not os.path.exists(generated_path):
        generator = ResumeGenerator()
        from app.models import StudentProfile
        profile = StudentProfile.query.filter_by(user_id=user_id).first()
        try:
            pdf_bytes = generator.generate_resume(
                user_id, template_id=template_id,
                photo_base64=_profile_photo_base64(profile),
            )
        except ValueError as exc:
            return _validation_error(str(exc))
    else:
        with open(generated_path, "rb") as pdf_file:
            pdf_bytes = pdf_file.read()
    return Response(pdf_bytes, content_type="application/pdf", headers={"Content-Disposition": "inline"})
