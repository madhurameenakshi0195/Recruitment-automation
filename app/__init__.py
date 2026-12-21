
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
 
load_dotenv()

db = SQLAlchemy()
migrate = Migrate()
 


def create_app():
    app = Flask(__name__)

    from app.config import Config
    app.config.from_object(Config)

    app.secret_key = os.getenv("SECRET_KEY")
    
    app.config["SESSION_COOKIE_NAME"] = "recruitment_session"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = False

    app.config["LINKEDIN_CLIENT_ID"] = os.getenv("LINKEDIN_CLIENT_ID")
    app.config["LINKEDIN_CLIENT_SECRET"] = os.getenv("LINKEDIN_CLIENT_SECRET")
    app.config["LINKEDIN_REDIRECT_URI"] = os.getenv(
        "LINKEDIN_REDIRECT_URI"
    )

    if not app.config["LINKEDIN_CLIENT_ID"]:
        raise RuntimeError("LINKEDIN_CLIENT_ID missing from .env")

    if not app.config["LINKEDIN_CLIENT_SECRET"]:
        raise RuntimeError("LINKEDIN_CLIENT_SECRET missing from .env")

    if not app.secret_key:
        raise RuntimeError("SECRET_KEY missing from .env")

    Path(app.config["UPLOAD_FOLDER"]).mkdir(
        parents=True, exist_ok=True
    )
    Path(app.instance_path).mkdir(
        parents=True, exist_ok=True
    )

    db.init_app(app)
    migrate.init_app(app, db)
 

    

    import logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    Path(app.config["GENERATED_FOLDER"]).mkdir(parents=True, exist_ok=True)

    from app import models  # noqa: F401  (registers all tables)

    from app.routes.candidate_routes import candidate_bp
    from app.routes.job_routes import job_bp
    from app.routes.linkedin_routes import linkedin_bp
    from app.routes.recruiter_routes import recruiter_bp
    from app.routes.resume_routes import resume_bp
    from app.routes.outreach_routes import outreach_bp
    from app.routes.google_routes import google_bp
    from app.routes.analytics_routes import analytics_bp

    app.register_blueprint(resume_bp)
    app.register_blueprint(outreach_bp)
    app.register_blueprint(google_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(recruiter_bp)
    app.register_blueprint(candidate_bp)
    app.register_blueprint(job_bp)
    app.register_blueprint(linkedin_bp)

    @app.get("/")
    def dashboard():
        return render_template("dashboard.html")

    @app.get("/candidates")
    def candidates_page():
        return render_template("candidates.html")

    @app.get("/jobs")
    def jobs_page():
        return render_template("jobs.html")
        
    @app.get("/recruiters")
    def recruiters_page():
        return render_template("recruiters.html")

    @app.get("/resumes")
    def resumes_page():
        return render_template("resumes.html")

    @app.get("/outreach")
    def outreach_page():
        return render_template("outreach.html")

    @app.get("/analytics")
    def analytics_page():
        return render_template("analytics.html")

    from app.cli import register_cli
    register_cli(app)

    return app




