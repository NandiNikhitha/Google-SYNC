# app/services/database.py
import os
from sqlalchemy import create_engine, Column, String, Numeric, DateTime, Text, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
import datetime

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("No DATABASE_URL set for the application")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Define the User model for storing credentials
class User(Base):
    __tablename__ = "users"
    google_id = Column(String, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    encrypted_refresh_token = Column(Text, nullable=False)

# Define the Invoice model for the synced data
class Invoice(Base):
    __tablename__ = "invoices"
    # A composite primary key to uniquely identify an invoice within a specific sheet
    invoice_id = Column(String, primary_key=True)
    spreadsheet_id = Column(String, primary_key=True)
    sheet_name = Column(String, primary_key=True)

    customer_name = Column(String, nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    status = Column(String)
    synced_at = Column(DateTime, default=datetime.datetime.utcnow)

def get_db():
    """Dependency to get a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def create_db_and_tables():
    """Creates all database tables."""
    Base.metadata.create_all(bind=engine)
    print("Database tables created.")
