import logging
import socket
from urllib.parse import urlparse
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.config import settings

logger = logging.getLogger("clinical_discharge.database")
Base = declarative_base()

def is_tcp_port_open(host: str, port: int, timeout: float = 0.5) -> bool:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect((host, port))
        s.close()
        return True
    except Exception:
        return False

class DatabaseManager:
    def __init__(self):
        self.engine = None
        self.session_factory = None
        self.active_db_type = "unknown"
        self.active_db_url = ""

    def initialize(self):
        pg_available = False
        if "postgres" in settings.DATABASE_URL:
            try:
                cleaned_url = settings.DATABASE_URL.replace("postgresql+psycopg2://", "http://").replace("postgresql://", "http://")
                parsed = urlparse(cleaned_url)
                host = parsed.hostname or "localhost"
                port = parsed.port or 5432
                pg_available = is_tcp_port_open(host, port, timeout=0.3)
            except Exception:
                pg_available = False

        if pg_available:
            try:
                logger.info(f"Connecting to primary PostgreSQL DB: {settings.DATABASE_URL}")
                probe_engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
                with probe_engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                self.engine = probe_engine
                self.active_db_type = "PostgreSQL"
                self.active_db_url = settings.DATABASE_URL
                logger.info("Successfully connected to PostgreSQL database!")
            except Exception as pg_err:
                logger.warning(f"PostgreSQL connection error ({pg_err}). Switching to SQLite.")
                pg_available = False

        if not pg_available:
            self.engine = create_engine(
                settings.SQLITE_FALLBACK_URL,
                connect_args={"check_same_thread": False}
            )
            self.active_db_type = "SQLite (Fallback/Local)"
            self.active_db_url = settings.SQLITE_FALLBACK_URL
            logger.info("Initialized local SQLite database engine successfully.")

        self.session_factory = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False
        )

        # Create all tables synchronously
        Base.metadata.create_all(bind=self.engine)
        
        # Check and migrate columns if needed (e.g. override_reason in doctor_signoffs)
        try:
            with self.engine.connect() as conn:
                res = conn.execute(text("PRAGMA table_info(doctor_signoffs)")).fetchall()
                col_names = [r[1] for r in res]
                if col_names and "override_reason" not in col_names:
                    conn.execute(text("ALTER TABLE doctor_signoffs ADD COLUMN override_reason TEXT;"))
                    conn.commit()
                    logger.info("Migrated doctor_signoffs table: added override_reason column.")
        except Exception as mig_err:
            logger.debug(f"Migration check: {mig_err}")

        logger.info(f"Database schema synchronized successfully ({self.active_db_type}).")

    def get_session(self) -> Session:
        if not self.session_factory:
            self.initialize()
        session = self.session_factory()
        try:
            return session
        except Exception:
            session.close()
            raise

db_manager = DatabaseManager()

def get_db():
    if not db_manager.session_factory:
        db_manager.initialize()
    session = db_manager.session_factory()
    try:
        yield session
    finally:
        session.close()
