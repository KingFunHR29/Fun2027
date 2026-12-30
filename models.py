
from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class StudentExam(Base):

    __tablename__ = "student_exams"

    # Primary Key
    id = Column(Integer, primary_key=True, index=True)

    # Student Information
    name = Column(String(255), nullable=True)
    username = Column(String(100), nullable=True, index=True)
    contact = Column(String(50), nullable=True)

    # Authentication
    bearer_token = Column(Text, nullable=True)

    # Student IDs
    student_id = Column(String(100), nullable=True, index=True)

    # Exam Information
    exam_id = Column(String(100), nullable=True, index=True)
    question_id = Column(String(100), nullable=True, index=True)

    subject = Column(String(255), nullable=True)
    exam_date = Column(String(50), nullable=True)

    start_time = Column(String(50), nullable=True)
    end_time = Column(String(50), nullable=True)

    exam_type = Column(String(100), nullable=True)

    # API Information
    exam_api = Column(String(500), nullable=True)

    # Student Reference Photo
    reference_photo_url = Column(Text, nullable=True)

    session_id=Column(String(10), nullable=True)

