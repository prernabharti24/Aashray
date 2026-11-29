import os
import urllib.parse
from dotenv import load_dotenv

# Disable SQLAlchemy Cython C-extension to avoid Windows DLL control blocking
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

# Load environment variables from possible locations
env_paths = [
    os.path.join(os.path.dirname(__file__), ".env"),
    os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"),
]
for ep in env_paths:
    if os.path.exists(ep):
        load_dotenv(ep, override=True)

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base

# Read DB connection details from environment variables
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "aashray_db")

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    encoded_user = urllib.parse.quote_plus(DB_USER)
    encoded_pwd = urllib.parse.quote_plus(DB_PASSWORD)
    DATABASE_URL = f"mysql+pymysql://{encoded_user}:{encoded_pwd}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"

# Create SQLAlchemy engine with connection pool
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    """
    FastAPI dependency that yields a database session and safely closes it.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """
    Creates all database tables defined in SQLAlchemy models if they do not exist.
    Also ensures necessary schema migrations (like password_hash column in users,
    and user_id/status/floorplan_id/redesigned_config in shelters) are applied.
    """
    from . import db_models  # noqa: F401
    Base.metadata.create_all(bind=engine)

    # Ensure schema migrations are applied
    try:
        with engine.connect() as conn:
            # 1. users.password_hash
            result = conn.execute(text("SHOW COLUMNS FROM users LIKE 'password_hash'")).fetchone()
            if not result:
                conn.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255) NULL"))
                conn.commit()

            # 2. shelters.user_id
            res_uid = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'user_id'")).fetchone()
            if not res_uid:
                conn.execute(text("ALTER TABLE shelters ADD COLUMN user_id VARCHAR(100) NULL"))
                try:
                    conn.execute(text("CREATE INDEX idx_shelters_user_id ON shelters (user_id)"))
                except Exception:
                    pass
                conn.commit()

            # 3. shelters.status
            res_status = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'status'")).fetchone()
            if not res_status:
                conn.execute(text("ALTER TABLE shelters ADD COLUMN status VARCHAR(50) NOT NULL DEFAULT 'in_progress'"))
                conn.commit()

            # 4. shelters.floorplan_id
            res_fp = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'floorplan_id'")).fetchone()
            if not res_fp:
                conn.execute(text("ALTER TABLE shelters ADD COLUMN floorplan_id VARCHAR(100) NULL"))
                conn.commit()

            # 5. shelters.redesigned_config
            res_redesign = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'redesigned_config'")).fetchone()
            if not res_redesign:
                conn.execute(text("ALTER TABLE shelters ADD COLUMN redesigned_config JSON NULL"))
                conn.commit()

            # 6. shelters.last_active_step
            res_step = conn.execute(text("SHOW COLUMNS FROM shelters LIKE 'last_active_step'")).fetchone()
            if not res_step:
                conn.execute(text("ALTER TABLE shelters ADD COLUMN last_active_step VARCHAR(50) DEFAULT 'design'"))
                conn.commit()
    except Exception as e:
        # Table might not exist yet or alter failed; non-fatal
        pass
