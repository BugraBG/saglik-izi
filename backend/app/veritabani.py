"""Veritabanı bağlantısı.

Bağlantı adresi (şifre dahil) backend/.env dosyasındaki DATABASE_URL'den okunur;
.env GitHub'a gönderilmez. Benzetme: engine = veritabanına giden telefon hattı,
Session = o hat üzerinden yapılan tek bir görüşme.
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("backend/.env içinde DATABASE_URL tanımlı değil")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def oturum_al():
    """FastAPI her istek için bir oturum açar, istek bitince kapatır."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
