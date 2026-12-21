import os

from flask import Flask, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from sqlalchemy import inspect, text

from config import config_by_name

db = SQLAlchemy()
migrate = Migrate()

# Path to the React production build output (Vite uses ``dist/``)
_FRONTEND_DIST = os.path.join(
    os.path.abspath(os.path.dirname(__file__)), "..", "..", "frontend", "dist"
)


def create_app(config_name='default'):
    """Flask application factory.

    Args:
        config_name: Configuration to use ('development', 'testing', 'production', or 'default').

    Returns:
        Configured Flask application instance.
    """
    # Resolve the frontend dist directory (may not exist in testing)
    frontend_dist = os.path.normpath(_FRONTEND_DIST)
    has_frontend = os.path.isdir(frontend_dist)

    app = Flask(
        __name__,
        static_folder=frontend_dist if has_frontend else None,
        static_url_path="/" if has_frontend else None,
    )
    app.config.from_object(config_by_name[config_name])

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)

    # Ensure upload folder exists when the application starts
    upload_folder = app.config.get('UPLOAD_FOLDER')
    if upload_folder:
        os.makedirs(upload_folder, exist_ok=True)

    # CORS — allow Vercel frontend in production, all origins in dev
    allowed_origins = os.environ.get(
        'CORS_ORIGINS',
        '*'  # dev default; set CORS_ORIGINS=https://your-app.vercel.app in production
    )
    CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

    # Import models so SQLAlchemy registers them for migrations and create_all
    from app import models  # noqa: F401

    # Keep existing development databases usable after adding shortlist names.
    # Fresh databases get the column from the model via create_all().
    with app.app_context():
        if "shortlist" in inspect(db.engine).get_table_names():
            columns = {
                column["name"]
                for column in inspect(db.engine).get_columns("shortlist")
            }
            if "shortlist_name" not in columns:
                with db.engine.begin() as connection:
                    connection.execute(
                        text("ALTER TABLE shortlist ADD COLUMN shortlist_name VARCHAR(150)")
                    )

        table_alters = {
            "student_profile": (
                ("github_url", "VARCHAR(500)"),
                ("linkedin_url", "VARCHAR(500)"),
            ),
            "placement_drive": (
                ("drive_link", "VARCHAR(500)"),
                ("drive_end_time", "TIME NULL"),
                ("eligible_branches_json", "TEXT NULL"),
                ("employment_type", "VARCHAR(30) NOT NULL DEFAULT 'full_time'"),
                ("monthly_stipend", "FLOAT NULL"),
                ("salary_type", "VARCHAR(20) NULL"),
                ("work_mode", "VARCHAR(20) NOT NULL DEFAULT 'on_campus'"),
                ("vacancies", "INTEGER NOT NULL DEFAULT 1"),
                ("selection_process_json", "TEXT NULL"),
                ("company_jd_pdf_filename", "VARCHAR(255) NULL"),
                ("company_website", "VARCHAR(500) NULL"),
                ("additional_instructions", "TEXT NULL"),
            ),
        }
        table_names = inspect(db.engine).get_table_names()
        for table_name, columns_to_add in table_alters.items():
            if table_name not in table_names:
                continue
            columns = {column["name"] for column in inspect(db.engine).get_columns(table_name)}
            with db.engine.begin() as connection:
                for column_name, column_type in columns_to_add:
                    if column_name not in columns:
                        connection.execute(text(
                            f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}"
                        ))

        if "notification" in table_names:
            notification_columns = {
                column["name"] for column in inspect(db.engine).get_columns("notification")
            }
            with db.engine.begin() as connection:
                if "drive_id" not in notification_columns:
                    connection.execute(text(
                        "ALTER TABLE notification ADD COLUMN drive_id INTEGER NULL"
                    ))
                if "target_profile_ids_json" not in notification_columns:
                    connection.execute(text(
                        "ALTER TABLE notification ADD COLUMN target_profile_ids_json TEXT NULL"
                    ))

        db.metadata.create_all(bind=db.engine, tables=[
            models.StudentShortlist.__table__,
            models.StudentShortlistMember.__table__,
        ])

    # Register blueprints
    from app.routes.auth_routes import auth_bp
    app.register_blueprint(auth_bp)

    from app.routes.profile_routes import profile_bp
    app.register_blueprint(profile_bp)

    from app.routes.skill_routes import skill_bp
    app.register_blueprint(skill_bp)

    from app.routes.job_routes import job_bp
    app.register_blueprint(job_bp)

    from app.routes.resume_routes import resume_bp
    app.register_blueprint(resume_bp)

    from app.routes.admin_routes import admin_bp
    app.register_blueprint(admin_bp)

    from app.routes.dashboard_routes import dashboard_bp
    app.register_blueprint(dashboard_bp)

    from app.routes.interview_routes import interview_bp
    app.register_blueprint(interview_bp)

    from app.routes.notification_routes import notification_bp
    app.register_blueprint(notification_bp)

    from app.routes.placement_routes import placement_bp
    app.register_blueprint(placement_bp)

    from app.routes.stats_routes import stats_bp
    app.register_blueprint(stats_bp)

    # Register input sanitization before_request hook
    from app.utils.sanitizer import register_sanitizer
    register_sanitizer(app)

    # Register global error handlers
    from app.utils.error_handlers import register_error_handlers
    register_error_handlers(app)

    # ------------------------------------------------------------------
    # Dev mode: redirect root and non-API paths to Vite dev server
    # Production: serve the built React SPA from frontend/dist
    # ------------------------------------------------------------------
    if has_frontend:
        @app.route("/", defaults={"path": ""})
        @app.route("/<path:path>")
        def serve_react(path):
            full_path = os.path.join(frontend_dist, path)
            if path and os.path.isfile(full_path):
                return send_from_directory(frontend_dist, path)
            return send_from_directory(frontend_dist, "index.html")
    else:
        # Development: no built frontend — redirect browser to Vite dev server
        from flask import redirect as flask_redirect, request as flask_request

        @app.route("/", defaults={"path": ""})
        @app.route("/<path:path>")
        def dev_redirect(path):
            # Don't intercept API calls
            if flask_request.path.startswith("/api/"):
                from flask import abort
                abort(404)
            frontend_url = os.environ.get("FRONTEND_URL", "http://localhost:3000")
            return flask_redirect(frontend_url + "/" + path, code=302)

    return app
