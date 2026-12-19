
import os
from typing import ClassVar
from pydantic_settings import BaseSettings


def _listed(name: str, default: str = "") -> list:
    """A comma-separated environment variable, as a list.

    These are read here and kept out of the settings' own fields: as fields,
    a plain `a,b` value would be rejected at startup for not being JSON.
    """
    return [value.strip() for value in os.environ.get(name, default).split(",") if value.strip()]


class Settings(BaseSettings):
    APP_NAME: str = "AttendX Backend"
    VERSION: str = "2.0.0"
    
    # Addresses that are always admins, separated by commas. They must sign in
    # with a verified address (Google, or a confirmed email).
    ADMIN_EMAILS: ClassVar[list] = [e.lower() for e in _listed("ADMIN_EMAILS")]
    # Off (the default, for a demo): anyone who creates an account can use the
    # system at once, as a teacher. On: a new account waits until an admin
    # approves it. Either way only admins can delete or manage accounts.
    REQUIRE_APPROVAL: ClassVar[bool] = os.environ.get("REQUIRE_APPROVAL", "false").strip().lower() in {"1", "true", "yes", "on"}
    ALLOWED_ORIGINS: ClassVar[list] = _listed(
        "ALLOWED_ORIGINS",
        "https://attend-x-gamma.vercel.app,https://attend-x-alpha.vercel.app,http://localhost:3000",
    )
    
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    TEMP_DIR: str = os.path.join(BASE_DIR, "temp_uploads")
    DATA_DIR: str = os.path.join(BASE_DIR, "data")
    EMBEDDINGS_DIR: str = os.path.join(DATA_DIR, "embeddings")
    KNOWN_FACES_DIR: str = os.path.join(DATA_DIR, "known_faces")
    TEACHER_EMBEDDINGS_DIR: str = os.path.join(DATA_DIR, "teacher_embeddings")
    TEACHER_FACES_DIR: str = os.path.join(DATA_DIR, "teacher_faces")
    
    FIREBASE_STORAGE_BUCKET: str = os.environ.get("FIREBASE_STORAGE_BUCKET", "attendx-572c8.firebasestorage.app")

    SCHOOL_LAT: float = float(os.environ.get("SCHOOL_LAT", "22.621798"))
    SCHOOL_LNG: float = float(os.environ.get("SCHOOL_LNG", "88.421795"))
    ALLOWED_RADIUS_METERS: float = float(os.environ.get("ALLOWED_RADIUS_METERS", "200"))

    FACE_MATCH_THRESHOLD: float = float(os.environ.get("FACE_MATCH_THRESHOLD", "0.50"))
    MIN_FACE_SIZE: int = int(os.environ.get("MIN_FACE_SIZE", "24"))
    MIN_FACE_BLUR_SCORE: float = float(os.environ.get("MIN_FACE_BLUR_SCORE", "5"))
    MIN_FACE_BRIGHTNESS: float = float(os.environ.get("MIN_FACE_BRIGHTNESS", "15"))
    MAX_FACE_BRIGHTNESS: float = float(os.environ.get("MAX_FACE_BRIGHTNESS", "245"))
    MAX_FACE_ROLL_DEGREES: float = float(os.environ.get("MAX_FACE_ROLL_DEGREES", "45"))
    MAX_FACE_NOSE_OFFSET: float = float(os.environ.get("MAX_FACE_NOSE_OFFSET", "1.5"))
    ENFORCE_FACE_QUALITY: bool = os.environ.get("ENFORCE_FACE_QUALITY", "false").strip().lower() in {"1", "true", "yes", "on"}
    
    class Config:
        env_file = ".env"

settings = Settings()

for path in [settings.TEMP_DIR, settings.EMBEDDINGS_DIR, settings.KNOWN_FACES_DIR, settings.TEACHER_EMBEDDINGS_DIR, settings.TEACHER_FACES_DIR]:
    os.makedirs(path, exist_ok=True)
