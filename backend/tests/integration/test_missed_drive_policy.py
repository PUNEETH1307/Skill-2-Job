"""Integration tests for attendance cutoffs and missed-drive exceptions."""

from datetime import date, datetime, time, timedelta, timezone
import io
import json
import sqlite3

import bcrypt
from sqlalchemy import inspect

from app import create_app, db
from app.models import (
    Company,
    DriveRegistration,
    JobRole,
    MissedDriveWaiver,
    Notification,
    PlacementDrive,
    StudentProfile,
    User,
)
from app.routes.placement_routes import _finalize_missed_drives
from config import config_by_name


def test_existing_placement_drive_schema_gets_drive_end_time_migration(tmp_path, monkeypatch):
    database_path = tmp_path / "legacy.sqlite"
    with sqlite3.connect(database_path) as connection:
        connection.execute("CREATE TABLE placement_drive (id INTEGER PRIMARY KEY)")

    class LegacyDatabaseConfig(config_by_name["testing"]):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{database_path.as_posix()}"

    monkeypatch.setitem(config_by_name, "legacy-test", LegacyDatabaseConfig)
    migration_app = create_app("legacy-test")
    with migration_app.app_context():
        columns = {
            column["name"]
            for column in inspect(db.engine).get_columns("placement_drive")
        }

    assert {
        "drive_end_time",
        "eligible_branches_json",
        "employment_type",
        "monthly_stipend",
        "salary_type",
        "work_mode",
        "vacancies",
        "selection_process_json",
        "company_jd_pdf_filename",
        "company_website",
        "additional_instructions",
    }.issubset(columns)


def _create_user(name, email, role):
    user = User(
        name=name,
        email=email,
        password_hash=bcrypt.hashpw(b"testpass123", bcrypt.gensalt()).decode("utf-8"),
        role=role,
        status="active",
    )
    db.session.add(user)
    db.session.flush()
    return user


def _login(client, email):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "testpass123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


def _create_drive(company, job_role, title, drive_date, status="open"):
    drive = PlacementDrive(
        company_id=company.id,
        job_role_id=job_role.id,
        title=title,
        minimum_cgpa=8.0,
        allowed_graduation_years_json="[2027]",
        no_backlogs_required=True,
        drive_date=drive_date,
        drive_time="09:00",
        drive_end_time=time(17, 0),
        attendance_code="test-attendance",
        status=status,
    )
    db.session.add(drive)
    db.session.flush()
    return drive


def _create_policy_fixture():
    student_user = _create_user("Demo Student", "student-policy@example.com", "student")
    officer_user = _create_user("Placement Officer", "officer-policy@example.com", "placement_officer")
    profile = StudentProfile(
        user_id=student_user.id,
        cgpa=9.0,
        graduation_year=2027,
        backlogs_count=0,
        missed_drive_blocks=0,
    )
    company = Company(name="Policy Test Company")
    db.session.add_all([profile, company])
    db.session.flush()
    role = JobRole(
        company_id=company.id,
        title="Software Engineer",
        required_skills_json="[]",
        cgpa_threshold=8.0,
        is_active=True,
    )
    db.session.add(role)
    db.session.flush()
    return student_user, officer_user, profile, company, role


def test_missed_drive_blocks_are_explained_and_officer_can_clear_them(client):
    with client.application.app_context():
        student_user, officer_user, profile, company, role = _create_policy_fixture()
        missed_drive = _create_drive(
            company,
            role,
            "Previous Drive",
            date.today() - timedelta(days=1),
            status="closed",
        )
        next_drive = _create_drive(
            company,
            role,
            "Next Drive",
            date.today() + timedelta(days=1),
        )
        db.session.add(DriveRegistration(
            profile_id=profile.id,
            job_role_id=role.id,
            drive_id=missed_drive.id,
            status="registered",
            attended=False,
        ))
        db.session.commit()
        student_headers = _login(client, student_user.email)
        officer_headers = _login(client, officer_user.email)
        profile_id = profile.id
        officer_user_id = officer_user.id
        next_drive_id = next_drive.id

    response = client.get("/api/placements/drives", headers=student_headers)
    assert response.status_code == 200
    next_drive_view = next(
        drive for drive in response.get_json()["drives"]
        if drive["id"] == next_drive_id
    )
    assert next_drive_view["eligible"] is False
    assert next_drive_view["missed_drive_blocks"] == 2
    assert any("registered eligible placement drive" in reason for reason in next_drive_view["eligibility_reasons"])

    registration_response = client.post(
        f"/api/placements/drives/{next_drive_id}/register",
        headers=student_headers,
    )
    assert registration_response.status_code == 403
    assert registration_response.get_json()["error"]["code"] == "DRIVE_BLOCKED"

    roster_response = client.get(
        f"/api/placements/drive-management/{next_drive_id}/shortlist",
        headers=officer_headers,
    )
    assert roster_response.status_code == 200
    candidate = next(
        item for item in roster_response.get_json()["eligible_candidates"]
        if item["profile_id"] == profile_id
    )
    assert candidate["eligible"] is False
    assert candidate["missed_drive_blocks"] == 2

    forbidden_response = client.post(
        f"/api/placements/drive-management/{next_drive_id}/missed-drive-waivers",
        json={"profile_id": profile_id, "reason": "Student request approved"},
        headers=student_headers,
    )
    assert forbidden_response.status_code == 403

    waiver_response = client.post(
        f"/api/placements/drive-management/{next_drive_id}/missed-drive-waivers",
        json={"profile_id": profile_id, "reason": "Approved after student request"},
        headers=officer_headers,
    )
    assert waiver_response.status_code == 200
    waiver_data = waiver_response.get_json()["waiver"]
    assert waiver_data["waived_blocks"] == 2
    assert waiver_data["approved_by_user_id"] == officer_user_id

    refreshed_response = client.get("/api/placements/drives", headers=student_headers)
    refreshed_drive = next(
        drive for drive in refreshed_response.get_json()["drives"]
        if drive["id"] == next_drive_id
    )
    assert refreshed_drive["eligible"] is True
    assert refreshed_drive["missed_drive_blocks"] == 0

    with client.application.app_context():
        waiver = db.session.get(MissedDriveWaiver, waiver_data["id"])
        assert waiver.reason == "Approved after student request"
        assert waiver.profile.missed_drive_blocks == 0


def test_missed_drive_is_finalized_at_ist_end_time_once(client):
    with client.application.app_context():
        student_user, _, profile, company, role = _create_policy_fixture()
        drive = _create_drive(company, role, "Timed Drive", date(2025, 1, 1), status="closed")
        registration = DriveRegistration(
            profile_id=profile.id,
            job_role_id=role.id,
            drive_id=drive.id,
            status="registered",
            attended=False,
        )
        db.session.add(registration)
        db.session.commit()

        before_cutoff = datetime(2025, 1, 1, 11, 29, tzinfo=timezone.utc)
        cutoff = datetime(2025, 1, 1, 11, 30, tzinfo=timezone.utc)
        assert _finalize_missed_drives(profile, drive, now=before_cutoff) == 0
        assert registration.status == "registered"
        assert _finalize_missed_drives(profile, drive, now=cutoff) == 1
        assert registration.status == "missed"
        assert profile.missed_drive_blocks == 2
        assert _finalize_missed_drives(profile, drive, now=cutoff + timedelta(minutes=1)) == 0
        assert profile.missed_drive_blocks == 2
        drive_id = drive.id

        student_headers = _login(client, student_user.email)

    attendance_response = client.post(
        f"/api/placements/drives/{drive_id}/attend",
        json={"attendance_code": "test-attendance"},
        headers=student_headers,
    )
    assert attendance_response.status_code == 409
    assert attendance_response.get_json()["error"]["code"] == "ATTENDANCE_CLOSED"


def test_drive_creation_saves_details_and_notifies_only_eligible_students(client):
    with client.application.app_context():
        eligible_user, officer_user, eligible_profile, company, role = _create_policy_fixture()
        eligible_profile.branch = "CSE"
        other_user = _create_user("Other Student", "other-policy@example.com", "student")
        other_profile = StudentProfile(
            user_id=other_user.id,
            cgpa=9.5,
            graduation_year=2027,
            backlogs_count=0,
            branch="ECE",
            missed_drive_blocks=0,
        )
        db.session.add(other_profile)
        db.session.commit()
        eligible_profile_id = eligible_profile.id
        eligible_headers = _login(client, eligible_user.email)
        other_headers = _login(client, other_user.email)
        officer_headers = _login(client, officer_user.email)
        company_id = company.id
        role_id = role.id

    response = client.post(
        "/api/placements/drive-management",
        json={
            "company_id": company_id,
            "job_role_id": role_id,
            "drive_date": (date.today() + timedelta(days=7)).isoformat(),
            "drive_end_time": "17:00",
            "attendance_code": "drive-code",
            "employment_type": "internship_full_time",
            "monthly_stipend": 25000,
            "salary_type": "fixed",
            "package_lpa": 6.5,
            "work_mode": "online",
            "drive_link": "https://meet.example.com/drive",
            "vacancies": 3,
            "minimum_cgpa": 8.5,
            "allowed_graduation_years": [2027],
            "eligible_branches": ["CSE"],
            "selection_process": ["Aptitude Test", "Technical Interview"],
            "notify_students": True,
            "send_to": "eligible",
        },
        headers=officer_headers,
    )
    assert response.status_code == 201
    drive_data = response.get_json()
    assert drive_data["title"] == "Policy Test Company - Software Engineer"
    assert drive_data["employment_type"] == "internship_full_time"
    assert drive_data["eligible_branches"] == ["CSE"]
    assert drive_data["selection_process"] == ["Aptitude Test", "Technical Interview"]

    eligible_drive = next(
        drive for drive in client.get("/api/placements/drives", headers=eligible_headers).get_json()["drives"]
        if drive["id"] == drive_data["id"]
    )
    ineligible_drive = next(
        drive for drive in client.get("/api/placements/drives", headers=other_headers).get_json()["drives"]
        if drive["id"] == drive_data["id"]
    )
    assert eligible_drive["drive_link"] == "https://meet.example.com/drive"
    assert ineligible_drive["drive_link"] is None

    with client.application.app_context():
        notification = Notification.query.filter_by(drive_id=drive_data["id"]).one()
        assert notification.recipient_count == 1
        assert json.loads(notification.target_profile_ids_json) == [eligible_profile_id]

    invalid_response = client.post(
        "/api/placements/drive-management",
        json={
            "company_id": company_id,
            "job_role_id": role_id,
            "drive_date": (date.today() + timedelta(days=7)).isoformat(),
            "drive_end_time": "17:00",
            "attendance_code": "drive-code",
            "minimum_cgpa": 10.1,
        },
        headers=officer_headers,
    )
    assert invalid_response.status_code == 400
    assert invalid_response.get_json()["error"]["fields"]["minimum_cgpa"] == "Enter a value from 0 to 10"


def test_drive_creation_notifies_students_from_general_shortlist(client):
    with client.application.app_context():
        student_user, officer_user, profile, company, role = _create_policy_fixture()
        db.session.commit()
        officer_headers = _login(client, officer_user.email)
        profile_id = profile.id
        company_id = company.id
        role_id = role.id

    shortlist_response = client.post(
        "/api/admin/student-shortlists",
        json={"name": "Drive Notification Students", "profile_ids": [profile_id]},
        headers=officer_headers,
    )
    assert shortlist_response.status_code == 201
    shortlist_id = shortlist_response.get_json()["id"]

    drive_response = client.post(
        "/api/placements/drive-management",
        json={
            "company_id": company_id,
            "job_role_id": role_id,
            "drive_date": (date.today() + timedelta(days=7)).isoformat(),
            "drive_end_time": "17:00",
            "attendance_code": "general-shortlist-code",
            "notify_students": True,
            "send_to": "named_shortlist",
            "shortlist_id": str(shortlist_id),
        },
        headers=officer_headers,
    )
    assert drive_response.status_code == 201

    with client.application.app_context():
        notification = Notification.query.filter_by(drive_id=drive_response.get_json()["id"]).one()
        assert notification.recipient_count == 1
        assert json.loads(notification.target_profile_ids_json) == [profile_id]


def test_company_jd_pdf_is_uploaded_and_downloadable_to_students(client, tmp_path, monkeypatch):
    monkeypatch.setitem(client.application.config, "UPLOAD_FOLDER", str(tmp_path))
    with client.application.app_context():
        student_user, officer_user, _, company, role = _create_policy_fixture()
        db.session.commit()
        student_headers = _login(client, student_user.email)
        officer_headers = _login(client, officer_user.email)
        company_id = company.id
        role_id = role.id

    response = client.post(
        "/api/placements/drive-management",
        data={
            "company_id": str(company_id),
            "job_role_id": str(role_id),
            "drive_date": (date.today() + timedelta(days=7)).isoformat(),
            "drive_end_time": "17:00",
            "attendance_code": "drive-code",
            "notify_students": "false",
            "company_jd_pdf": (io.BytesIO(b"%PDF-1.4\nTest JD"), "company-jd.pdf"),
        },
        headers=officer_headers,
        content_type="multipart/form-data",
    )
    assert response.status_code == 201
    drive_data = response.get_json()
    assert drive_data["company_jd_pdf_url"] == f"/placements/drives/{drive_data['id']}/jd"

    download_response = client.get(
        f"/api{drive_data['company_jd_pdf_url']}",
        headers=student_headers,
    )
    assert download_response.status_code == 200
    assert download_response.mimetype == "application/pdf"
    assert download_response.data.startswith(b"%PDF-")
