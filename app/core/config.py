from pathlib import Path
import os
ROOT_DIR=Path(__file__).resolve().parents[2]
DATA_DIR=Path(os.getenv('YEMEN_AI_DATA_DIR', str(ROOT_DIR/'data'))).resolve()
UPLOAD_DIR=DATA_DIR/'uploads'; EXPORT_DIR=DATA_DIR/'exports'
DB_PATH=DATA_DIR/'yemen_ai.db'
from app.core.version import APP_VERSION
ENVIRONMENT=os.getenv('YEMEN_AI_ENV','development').lower()
MAX_UPLOAD_MB=int(os.getenv('YEMEN_AI_MAX_UPLOAD_MB','25'))
MAX_MESSAGE_CHARS=int(os.getenv('YEMEN_AI_MAX_MESSAGE_CHARS','4000'))
DEV_KEY_PLACEHOLDER='development-only-change-me'
SECRET_KEY=os.getenv('YEMEN_AI_SECRET_KEY',DEV_KEY_PLACEHOLDER)
TOKEN_TTL_MINUTES=int(os.getenv('YEMEN_AI_TOKEN_TTL_MINUTES','120'))
PERSISTENT_SESSION_MINUTES=max(TOKEN_TTL_MINUTES,int(os.getenv('YEMEN_AI_PERSISTENT_TTL_MINUTES',str(60*24*365))))
COOKIE_SECURE=os.getenv('YEMEN_AI_COOKIE_SECURE','true' if ENVIRONMENT=='production' else 'false').lower()=='true'
ALLOWED_UPLOAD_EXTENSIONS={'.txt','.md','.json','.csv','.pdf','.docx'}
for p in (DATA_DIR,UPLOAD_DIR,EXPORT_DIR): p.mkdir(parents=True,exist_ok=True)
def validate_runtime_secret(environment: str, secret: str) -> None:
    """Fail closed when production is configured with a missing or weak signing key."""
    if str(environment or "").lower() != "production":
        return
    if secret == DEV_KEY_PLACEHOLDER:
        raise RuntimeError("YEMEN_AI_SECRET_KEY must be set in production")
    if len(secret) < 32:
        raise RuntimeError(
            "YEMEN_AI_SECRET_KEY must contain at least 32 characters in production"
        )
    if len(set(secret)) < 10:
        raise RuntimeError(
            "YEMEN_AI_SECRET_KEY must contain at least 10 distinct characters in production"
        )


validate_runtime_secret(ENVIRONMENT, SECRET_KEY)

CORS_ORIGINS=[x.strip() for x in os.getenv('YEMEN_AI_CORS_ORIGINS','').split(',') if x.strip()]
