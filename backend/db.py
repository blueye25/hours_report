from sqlalchemy import create_engine, Column, Integer, String, DateTime, Float, Text
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import json
import sqlite3

# SQLite DB placed under backend directory
DATABASE_URL = "sqlite:///./backend/voicework.db"

Base = declarative_base()
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Report(Base):
    __tablename__ = "reports"
    id = Column(Integer, primary_key=True, index=True)
    sender = Column(String)
    customer = Column(String)
    description = Column(Text)
    meeting_date = Column(String)  # ISO date string YYYY-MM-DD
    hours = Column(Float)
    status = Column(String, default="ממתין לאישור")
    created_at = Column(DateTime, default=datetime.now)


class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True, index=True)
    sender = Column(String, index=True)
    state = Column(String)  # e.g., ask_customer, ask_date, ask_hours, ask_description, await_approval, await_query
    data_json = Column(Text, default="{}")
    updated_at = Column(DateTime, default=datetime.now)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _run_migrations_if_needed()


def _run_migrations_if_needed() -> None:
    # Ensure new columns exist for reports table if DB created earlier
    with engine.connect() as connection:
        raw_conn = connection.connection
        if isinstance(raw_conn, sqlite3.Connection):
            cursor = raw_conn.cursor()
            cursor.execute("PRAGMA table_info('reports')")
            cols = {row[1] for row in cursor.fetchall()}
            if "meeting_date" not in cols:
                cursor.execute("ALTER TABLE reports ADD COLUMN meeting_date TEXT")
            if "hours" not in cols:
                cursor.execute("ALTER TABLE reports ADD COLUMN hours REAL")
            raw_conn.commit()


# Initialize on import to ensure table exists during first run
init_db()
