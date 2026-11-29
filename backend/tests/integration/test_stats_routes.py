"""Integration tests for database-backed placement statistics."""

import bcrypt
from datetime import date

from app import db
from app.models import Company, JobRole, PlacementRecord, StudentProfile, User


def _create_user(email, role="student"):
    user = User(
        name=email.split("@", 1)[0],
        email=email,
        password_hash=bcrypt.hashpw(
            b"stats-test-password",
            bcrypt.gensalt(),
        ).decode("utf-8"),
        role=role,
        status="active",
    )
    db.session.add(user)
    return user


def _create_profile(email, branch, graduation_year):
    user = _create_user(email)
    profile = StudentProfile(
        institution="ATMECE, Mysore",
        degree="B.E.",
        branch=branch,
        cgpa=8.0,
        graduation_year=graduation_year,
        skills_json='["Python"]',
    )
    user.profile = profile
    return profile


def test_stats_count_distinct_students_by_graduation_year(client):
    viewer = _create_user("stats-viewer@example.com", role="student")
    cse_2025 = _create_profile("cse-2025@example.com", "CSE", 2025)
    _create_profile("cse-unplaced@example.com", "CSE", 2025)
    ece_2024 = _create_profile("ece-2024@example.com", "ECE", 2024)

    company = Company(
        name="Stats Test Company",
        industry="Technology",
        location="Mysore",
    )
    db.session.add(company)
    db.session.flush()
    role = JobRole(
        company_id=company.id,
        title="Engineer",
        description="Test role",
    )
    db.session.add(role)
    db.session.flush()
    db.session.add_all([
        PlacementRecord(
            profile=cse_2025,
            job_role=role,
            company=company,
            placement_date=date(2024, 12, 1),
            department="CSE",
            package_lpa=8.0,
            notes="on-campus",
        ),
        PlacementRecord(
            profile=cse_2025,
            job_role=role,
            company=company,
            placement_date=date(2026, 1, 1),
            department="CSE",
            package_lpa=10.0,
            notes="off-campus",
        ),
        PlacementRecord(
            profile=ece_2024,
            job_role=role,
            company=company,
            placement_date=date(2025, 1, 1),
            department="ECE",
            package_lpa=9.0,
            notes="on-campus",
        ),
    ])
    db.session.commit()

    login = client.post(
        "/api/auth/login",
        json={"email": viewer.email, "password": "stats-test-password"},
    )
    token = login.get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/api/stats", headers=headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["overview"]["total_students"] == 3
    assert data["overview"]["placed_students"] == 2

    trend = {row["year"]: row for row in data["yearly_trend"]}
    assert trend[2025]["total"] == 2
    assert trend[2025]["placed"] == 1
    assert trend[2025]["rate"] == 50.0
    assert trend[2024]["total"] == 1
    assert trend[2024]["placed"] == 1

    branches = {row["branch"]: row for row in data["branch_breakdown"]}
    assert branches["CSE"] == {
        "branch": "CSE",
        "placed": 1,
        "total": 2,
        "rate": 50.0,
    }

    selected_year = client.get("/api/stats?year=2025", headers=headers).get_json()
    assert selected_year["overview"]["total_students"] == 2
    assert selected_year["overview"]["placed_students"] == 1
    assert {
        row["branch"]: row["total"]
        for row in selected_year["branch_breakdown"]
    }["CSE"] == 2
