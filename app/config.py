import os
from pathlib import Path

from dotenv import load_dotenv

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base application configuration."""

    # Flask security
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")

    # Database
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'instance' / 'recruitment.db'}"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # File uploads
    UPLOAD_FOLDER = BASE_DIR / "instance" / "uploads"
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB

    # AI configuration
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # Generated (customized) resumes
    GENERATED_FOLDER = BASE_DIR / "instance" / "generated"
    ALLOWED_RESUME_EXTENSIONS = {"pdf", "docx"}

    # Google / Gmail OAuth (send-only scope)
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
    GOOGLE_REDIRECT_URI = os.getenv(
        "GOOGLE_REDIRECT_URI",
        "http://127.0.0.1:5000/auth/google/callback"
    )

    # Fernet key used to encrypt OAuth tokens at rest.
    # Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    TOKEN_ENCRYPTION_KEY = os.getenv("TOKEN_ENCRYPTION_KEY")

    # Sending safety limits
    DAILY_SEND_LIMIT = int(os.getenv("DAILY_SEND_LIMIT", "25"))
    MIN_SECONDS_BETWEEN_SENDS = int(os.getenv("MIN_SECONDS_BETWEEN_SENDS", "20"))
    RECRUITER_COOLDOWN_DAYS = int(os.getenv("RECRUITER_COOLDOWN_DAYS", "30"))

    # Permitted job feeds (comma separated JSON feed URLs you are authorized to read)
    DISCOVERY_FEED_URLS = [
        u.strip() for u in os.getenv("DISCOVERY_FEED_URLS", "").split(",") if u.strip()
    ]

    # Application settings
    DEBUG = os.getenv("FLASK_DEBUG", "False").lower() == "true"