from sqlalchemy import (
    Column, Integer, Text, Enum, ForeignKey, TIMESTAMP, Boolean,
    func, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship, Mapped, mapped_column
import enum
from .db import Base

class AnswerKey(str, enum.Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"

class Section(Base):
    __tablename__ = "sections"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)

    questions = relationship("Question", back_populates="section", cascade="all, delete-orphan")

class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id", ondelete="CASCADE"), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    option_a: Mapped[str] = mapped_column(Text, nullable=False)
    option_b: Mapped[str] = mapped_column(Text, nullable=False)
    option_c: Mapped[str] = mapped_column(Text, nullable=False)
    option_d: Mapped[str] = mapped_column(Text, nullable=False)
    correct_option = mapped_column(Enum(AnswerKey, name="answer_key"), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)

    section = relationship("Section", back_populates="questions")

    __table_args__ = (
        UniqueConstraint("section_id", "question_text", name="uq_section_question_text"),
        Index("idx_questions_section_id", "section_id"),
    )

class Student(Base):
    __tablename__ = "students"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Jednoduchý identifikátor – např. jméno nebo e-mail; musí být unikátní
    identifier: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    created_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)

    attempts = relationship("Attempt", back_populates="student", cascade="all, delete-orphan")

class Attempt(Base):
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    selected = mapped_column(Enum(AnswerKey, name="answer_key"), nullable=False)
    correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)

    student = relationship("Student", back_populates="attempts")
    question = relationship("Question")

    __table_args__ = (
        Index("idx_attempts_student_id", "student_id"),
        Index("idx_attempts_question_id", "question_id"),
    )