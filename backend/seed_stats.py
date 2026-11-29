"""Replace the local demo student cohort with a VTU-aligned dataset."""
import argparse
import json
import os
import random
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import bcrypt
from sqlalchemy import func, or_
from sqlalchemy.engine import make_url

from app import create_app, db
from app.models import (
    Certification,
    Company,
    DriveRegistration,
    DriveShortlist,
    DreamJob,
    Interview,
    JobRole,
    Notification,
    PasswordResetToken,
    PlacementRecord,
    Project,
    ResumeUpload,
    Shortlist,
    StudentProfile,
    User,
)

# ── Realistic ATMECE-style data ───────────────────────────────────────────────

BRANCHES = {
    "CSE": {"total": 180, "placement_weight": 1.20},
    "CI":  {"total": 120, "placement_weight": 1.15},
    "DS":  {"total": 60, "placement_weight": 1.10},
    "CG":  {"total": 60, "placement_weight": 1.05},
    "ISE": {"total": 120, "placement_weight": 1.00},
    "ECE": {"total": 120, "placement_weight": 0.90},
    "EEE": {"total": 60, "placement_weight": 0.80},
    "ME":  {"total": 60, "placement_weight": 0.80},
    "CV":  {"total": 60, "placement_weight": 0.75},
}

COMPANIES_DATA = [
    ("Infosys",          "IT Services",       "Bangalore",  12.0,  False),
    ("Wipro",            "IT Services",       "Bangalore",  10.5,  False),
    ("TCS",              "IT Consulting",     "Chennai",    11.0,  False),
    ("Cognizant",        "IT Services",       "Hyderabad",  10.0,  False),
    ("Accenture",        "IT Consulting",     "Bangalore",  13.5,  False),
    ("HCL Technologies", "IT Services",       "Noida",      9.5,   False),
    ("Capgemini",        "IT Services",       "Pune",       10.0,  False),
    ("Tech Mahindra",    "IT Services",       "Hyderabad",  9.0,   False),
    ("Amazon",           "E-Commerce / Cloud","Bangalore",  25.0,  False),
    ("Flipkart",         "E-Commerce",        "Bangalore",  20.0,  False),
    ("Google",           "Technology",        "Hyderabad",  40.0,  False),
    ("Microsoft",        "Technology",        "Hyderabad",  35.0,  False),
    ("Zoho",             "SaaS",              "Chennai",    14.0,  False),
    ("Byju's",           "EdTech",            "Bangalore",  8.5,   True),
    ("Swiggy",           "Food Tech",         "Bangalore",  15.0,  False),
    ("Ola",              "Transport Tech",    "Bangalore",  12.5,  False),
    ("L&T Infotech",     "IT Services",       "Mumbai",     11.0,  False),
    ("Mindtree",         "IT Consulting",     "Bangalore",  12.0,  False),
    ("BOSCH",            "Automotive Tech",   "Bangalore",  18.0,  False),
    ("ABB India",        "Electrical",        "Bangalore",  14.0,  False),
    ("Siemens",          "Engineering",       "Pune",       16.0,  False),
    ("Larsen & Toubro",  "Construction",      "Mumbai",     13.0,  False),
    ("Tata Motors",      "Automotive",        "Pune",       12.0,  False),
    ("BHEL",             "Power",             "Delhi",      11.0,  True),
    ("Samsung R&D",      "Electronics",       "Bangalore",  22.0,  False),
]

ROLES_BY_BRANCH = {
    "CSE": ["Software Engineer","Backend Developer","Data Analyst","Full Stack Developer"],
    "CI":  ["ML Engineer","AI Engineer","Data Analyst","Software Engineer"],
    "DS":  ["Data Scientist","Data Analyst","Business Analyst","ML Engineer"],
    "CG":  ["Frontend Developer","UI/UX Designer","Product Designer","Software Engineer"],
    "ISE": ["Software Engineer","System Analyst","Web Developer","Database Administrator"],
    "ECE": ["Embedded Engineer","VLSI Design Engineer","IoT Engineer","Hardware Engineer"],
    "EEE": ["Electrical Engineer","Power Systems Engineer","Control Engineer","Field Engineer"],
    "ME":  ["Design Engineer","Production Engineer","Quality Analyst","Project Engineer"],
    "CV":  ["Site Engineer","Structural Engineer","Project Coordinator","CAD Engineer"],
}

SKILLS_BY_BRANCH = {
    "CSE": ["Python","Java","React","MySQL","Machine Learning","Git","Django","AWS"],
    "CI":  ["Python","Machine Learning","TensorFlow","PyTorch","Pandas","NumPy","Scikit-learn"],
    "DS":  ["Python","Data Science","Pandas","NumPy","MySQL","Scikit-learn","Machine Learning"],
    "CG":  ["React","JavaScript","TypeScript","Figma","UI/UX Design","HTML","CSS"],
    "ISE": ["Java","Python","MySQL","PHP","JavaScript","Linux","Networking"],
    "ECE": ["C","C++","Embedded C","MATLAB","VHDL","IoT","Arduino","PCB Design"],
    "EEE": ["MATLAB","PLC","SCADA","AutoCAD Electrical","Power Systems","HV Testing"],
    "ME":  ["AutoCAD","CATIA","SolidWorks","ANSYS","Manufacturing","CNC"],
    "CV":  ["AutoCAD","STAAD Pro","Revit","MS Project","Surveying","GIS"],
}

YEARS = [2021, 2022, 2023, 2024, 2025, 2026]
YEAR_PLACEMENT_RATES = {
    2021: 70,
    2022: 65,
    2023: 60,
    2024: 55,
    2025: 50,
    2026: 45,
}
PRESERVED_STUDENT_EMAIL = "demostudent123@gmail.com"
SEED_BCRYPT_ROUNDS = 10

FIRST_NAMES = [
    "Aarav", "Aditi", "Akash", "Ananya", "Arjun", "Diya", "Ishaan",
    "Kavya", "Meera", "Neha", "Nikhil", "Rohan", "Sanjana", "Vikram",
]
LAST_NAMES = [
    "Bhat", "Desai", "Gowda", "Iyer", "Joshi", "Kulkarni", "Rao",
    "Sharma", "Shetty", "Verma", "Nair", "Patil",
]
PROJECT_SUFFIXES = [
    "Capstone", "Smart Analytics", "Campus Innovation", "Applied Systems",
]
CERTIFICATION_ISSUERS = ["NPTEL", "Infosys Springboard", "Coursera", "Microsoft Learn"]


def make_hash(password):
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(rounds=SEED_BCRYPT_ROUNDS),
    ).decode("utf-8")


def student_credentials(branch, year, index):
    branch_code = branch.lower()
    return (
        f"{branch_code}{year}std{index:03d}@gmail.com",
        f"{year}{branch_code}{index:03d}",
    )


def allocate_placements(year, rng):
    """Allocate an exact year target while retaining branch-level variation."""
    total_students = sum(info["total"] for info in BRANCHES.values())
    target = round(total_students * YEAR_PLACEMENT_RATES[year] / 100)
    weighted_capacity = {
        branch: info["total"] * info["placement_weight"]
        for branch, info in BRANCHES.items()
    }
    weight_total = sum(weighted_capacity.values())
    exact_counts = {
        branch: target * weight / weight_total
        for branch, weight in weighted_capacity.items()
    }
    counts = {branch: int(value) for branch, value in exact_counts.items()}
    remaining = target - sum(counts.values())
    remainders = sorted(
        BRANCHES,
        key=lambda branch: (-(exact_counts[branch] - counts[branch]), rng.random()),
    )
    for branch in remainders[:remaining]:
        counts[branch] += 1
    return counts

def rand_date(year):
    start = date(year, 6, 1)
    return start + timedelta(days=random.randint(0, 180))


def get_replacement_scope():
    student_users = User.query.with_entities(User.id).filter(
        User.role == "student",
        User.email != PRESERVED_STUDENT_EMAIL,
    ).all()
    user_ids = [user_id for (user_id,) in student_users]
    profile_ids = [
        profile_id
        for (profile_id,) in db.session.query(StudentProfile.id)
        .filter(StudentProfile.user_id.in_(user_ids))
        .all()
    ] if user_ids else []

    counts = {
        "student_users": len(user_ids),
        "student_profiles": len(profile_ids),
    }
    profile_models = (
        ("projects", Project),
        ("certifications", Certification),
        ("dream_jobs", DreamJob),
        ("drive_registrations", DriveRegistration),
        ("drive_shortlists", DriveShortlist),
        ("interviews", Interview),
        ("placement_records", PlacementRecord),
        ("resume_uploads", ResumeUpload),
        ("shortlists", Shortlist),
    )
    for name, model in profile_models:
        counts[name] = model.query.filter(model.profile_id.in_(profile_ids)).count() if profile_ids else 0
    counts["password_reset_tokens"] = (
        PasswordResetToken.query.filter(PasswordResetToken.user_id.in_(user_ids)).count()
        if user_ids else 0
    )
    counts["notifications_sent_by_students"] = (
        Notification.query.filter(Notification.sent_by.in_(user_ids)).count()
        if user_ids else 0
    )
    return counts


def print_replacement_scope(counts):
    print("Local database replacement preview:")
    for name, count in counts.items():
        print(f"  {name.replace('_', ' ')}: {count}")
    print(f"  new student cohort: {sum(info['total'] for info in BRANCHES.values()) * len(YEARS)}")
    print(f"  years: {YEARS[0]}-{YEARS[-1]}")
    print(f"  placement rates: {YEAR_PLACEMENT_RATES}")
    print(f"  preserved student account: {PRESERVED_STUDENT_EMAIL}")


def validate_preserved_accounts():
    protected_accounts = {
        "demostudent123@gmail.com": "student",
        "admin123@gmail.com": "admin",
        "atmece123@gmail.com": "placement_officer",
    }
    for email, role in protected_accounts.items():
        account = User.query.filter_by(email=email, role=role).first()
        if not account:
            raise RuntimeError(
                f"Expected preserved account {email} with role {role!r} was not found."
            )


def ensure_local_development_database(app):
    database_url = make_url(app.config["SQLALCHEMY_DATABASE_URI"])
    if database_url.host not in ("localhost", "127.0.0.1") or database_url.database != "skillbridge":
        raise RuntimeError(
            "Student replacement is restricted to the local skillbridge development database."
        )


def eligible_companies(branch, company_map):
    if branch in ("ME", "CV"):
        industries = ("Engineering", "Construction", "Automotive", "Power")
    elif branch == "EEE":
        industries = ("Electrical", "Power", "Engineering")
    elif branch == "ECE":
        industries = ("Electronics", "Automotive", "Technology", "IT")
    else:
        industries = (
            "IT", "Technology", "SaaS", "EdTech", "Food", "Transport",
            "E-Commerce",
        )
    matches = [
        (name, company_data)
        for name, company_data in company_map.items()
        if any(
            industry in (company_data[0].industry or "")
            for industry in industries
        )
    ]
    return matches or list(company_map.items())[:5]


def build_student_specs():
    rng = random.Random(2026)
    random.seed(2026)
    specs = []

    for year in YEARS:
        placement_counts = allocate_placements(year, rng)
        for branch, info in BRANCHES.items():
            placed_indexes = set(
                rng.sample(range(1, info["total"] + 1), placement_counts[branch])
            )
            roles = ROLES_BY_BRANCH[branch]
            skills = SKILLS_BY_BRANCH[branch]
            for index in range(1, info["total"] + 1):
                email, password = student_credentials(branch, year, index)
                chosen_skills = random.sample(
                    skills, random.randint(min(4, len(skills)), len(skills))
                )
                role = random.choice(roles)
                projects = []
                for project_number in range(2):
                    suffix = random.choice(PROJECT_SUFFIXES)
                    title = f"{role} {suffix} {project_number + 1}"
                    technologies = random.sample(
                        chosen_skills, min(3, len(chosen_skills))
                    )
                    projects.append({
                        "title": title,
                        "description": (
                            f"Designed and implemented {title.lower()} using "
                            f"{', '.join(technologies)}."
                        ),
                        "technologies": ", ".join(technologies),
                    })
                certification_name = f"{random.choice(chosen_skills)} Foundations"
                is_placed = index in placed_indexes
                specs.append({
                    "name": (
                        f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)} "
                        f"{branch} {year}-{index:03d}"
                    ),
                    "email": email,
                    "password_hash": make_hash(password),
                    "phone": f"+919{year % 100:02d}{list(BRANCHES).index(branch):01d}{index:05d}",
                    "branch": branch,
                    "year": year,
                    "index": index,
                    "cgpa": round(random.uniform(6.0, 10.0), 2),
                    "backlogs_count": random.choices([0, 1, 2], weights=[82, 15, 3])[0],
                    "skills": chosen_skills,
                    "dream_job": role,
                    "expected_lpa": round(random.uniform(4.0, 18.0), 1),
                    "projects": projects,
                    "certification": {
                        "name": certification_name,
                        "issuer": random.choice(CERTIFICATION_ISSUERS),
                        "issue_date": date(year - 1, random.randint(1, 12), 1),
                    },
                    "placement": (
                        (branch, random.choice(roles))
                        if is_placed else None
                    ),
                })
    return specs


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--replace-students",
        action="store_true",
        help="replace all student accounts except the preserved Demo Student",
    )
    args = parser.parse_args(argv)
    app = create_app("development")
    with app.app_context():
        ensure_local_development_database(app)
        validate_preserved_accounts()
        counts = get_replacement_scope()
        print_replacement_scope(counts)
        if not args.replace_students:
            print("Dry run only. Re-run with --replace-students to apply this replacement.")
            return

        print("Preparing the generated student profiles and login credentials...")
        specs = build_student_specs()
        db.session.rollback()

        try:
            with db.session.begin():
                current_counts = get_replacement_scope()
                if current_counts != counts:
                    raise RuntimeError(
                        "The student replacement scope changed after the preview; "
                        "nothing was deleted. Run the dry-run again."
                    )
                user_ids = [
                    user_id for (user_id,) in db.session.query(User.id)
                    .filter(
                        User.role == "student",
                        User.email != PRESERVED_STUDENT_EMAIL,
                    )
                    .all()
                ]
                profile_ids = [
                    profile_id for (profile_id,) in db.session.query(StudentProfile.id)
                    .filter(StudentProfile.user_id.in_(user_ids))
                    .all()
                ] if user_ids else []
                if profile_ids:
                    for model in (
                        Project,
                        Certification,
                        DreamJob,
                        DriveRegistration,
                        DriveShortlist,
                        Interview,
                        PlacementRecord,
                        ResumeUpload,
                        Shortlist,
                    ):
                        model.query.filter(model.profile_id.in_(profile_ids)).delete(
                            synchronize_session=False
                        )
                    StudentProfile.query.filter(
                        StudentProfile.id.in_(profile_ids)
                    ).delete(synchronize_session=False)
                if user_ids:
                    PasswordResetToken.query.filter(
                        PasswordResetToken.user_id.in_(user_ids)
                    ).delete(synchronize_session=False)
                    Interview.query.filter(
                        Interview.scheduled_by.in_(user_ids)
                    ).update({Interview.scheduled_by: None}, synchronize_session=False)
                    Notification.query.filter(
                        Notification.sent_by.in_(user_ids)
                    ).update({Notification.sent_by: None}, synchronize_session=False)
                    User.query.filter(User.id.in_(user_ids)).delete(
                        synchronize_session=False
                    )

                company_map = {}
                for name, industry, location, package, off_campus in COMPANIES_DATA:
                    company = Company.query.filter_by(name=name).first()
                    if not company:
                        company = Company(
                            name=name,
                            industry=industry,
                            location=location,
                            contact_email=f"hr@{name.lower().replace(' ', '')}.com",
                        )
                        db.session.add(company)
                        db.session.flush()
                    company_map[name] = (company, package, off_campus)

                job_role_map = {}
                for spec in specs:
                    if not spec["placement"]:
                        continue
                    branch, role_title = spec["placement"]
                    eligible = eligible_companies(branch, company_map)
                    company_name, (company, _, _) = random.choice(eligible)
                    spec["placement"] = (branch, role_title, company_name)
                    key = (company.id, role_title)
                    if key not in job_role_map:
                        job_role = JobRole.query.filter_by(
                            company_id=company.id,
                            title=role_title,
                        ).first()
                        if not job_role:
                            job_role = JobRole(
                                company_id=company.id,
                                title=role_title,
                                description=f"{role_title} at {company_name}",
                                required_skills_json=json.dumps(
                                    spec["skills"][:4]
                                ),
                                cgpa_threshold=6.0,
                                is_active=True,
                            )
                            db.session.add(job_role)
                            db.session.flush()
                        job_role_map[key] = job_role

                for spec in specs:
                    profile = StudentProfile(
                        institution="ATMECE, Mysore",
                        degree="B.E.",
                        branch=spec["branch"],
                        cgpa=spec["cgpa"],
                        graduation_year=spec["year"],
                        backlogs_count=spec["backlogs_count"],
                        skills_json=json.dumps(spec["skills"]),
                        dream_job=spec["dream_job"],
                        expected_lpa=spec["expected_lpa"],
                    )
                    profile.projects = [
                        Project(**project) for project in spec["projects"]
                    ]
                    profile.certifications = [
                        Certification(**spec["certification"])
                    ]
                    user = User(
                        name=spec["name"],
                        email=spec["email"],
                        phone=spec["phone"],
                        password_hash=spec["password_hash"],
                        role="student",
                        status="active",
                        profile=profile,
                    )
                    if spec["placement"]:
                        branch, role_title, company_name = spec["placement"]
                        company, base_package, _ = company_map[company_name]
                        role_key = (company.id, role_title)
                        package = round(
                            base_package * random.uniform(0.85, 1.15), 1
                        )
                        profile.placement_records = [
                            PlacementRecord(
                                job_role=job_role_map[role_key],
                                company=company,
                                placement_date=rand_date(spec["year"]),
                                department=branch,
                                package_lpa=package,
                                notes=(
                                    "off-campus"
                                    if random.random() < 0.2
                                    else "on-campus"
                                ),
                            )
                        ]
                    db.session.add(user)

                db.session.flush()
                generated_email_filters = [
                    User.email.like(f"{branch.lower()}{year}std%@gmail.com")
                    for year in YEARS
                    for branch in BRANCHES
                ]
                generated_user_count = User.query.filter(
                    User.role == "student",
                    or_(*generated_email_filters),
                ).count()
                generated_profile_count = (
                    db.session.query(StudentProfile.id)
                    .join(User, StudentProfile.user_id == User.id)
                    .filter(or_(*generated_email_filters))
                    .count()
                )
                generated_placed_count = (
                    db.session.query(
                        func.count(func.distinct(PlacementRecord.profile_id))
                    )
                    .join(
                        StudentProfile,
                        PlacementRecord.profile_id == StudentProfile.id,
                    )
                    .join(User, StudentProfile.user_id == User.id)
                    .filter(or_(*generated_email_filters))
                    .scalar()
                    or 0
                )
                expected_placed_count = sum(
                    round(
                        sum(info["total"] for info in BRANCHES.values())
                        * rate / 100
                    )
                    for rate in YEAR_PLACEMENT_RATES.values()
                )
                expected_student_count = sum(
                    info["total"] for info in BRANCHES.values()
                ) * len(YEARS)
                if (
                    generated_user_count != expected_student_count
                    or generated_profile_count != expected_student_count
                    or generated_placed_count != expected_placed_count
                ):
                    raise RuntimeError(
                        "The generated cohort failed count verification; "
                        "the replacement transaction was rolled back."
                    )

            print(
                f"Replacement complete: {generated_user_count} students across "
                f"{len(YEARS)} years; "
                f"{generated_placed_count} placed."
            )
            print(
                "Login format: <branch><year>std<index>@gmail.com / "
                "<year><branch><index> (branch and index lowercase/zero-padded)."
            )
        except Exception:
            db.session.rollback()
            raise

if __name__ == "__main__":
    main()
