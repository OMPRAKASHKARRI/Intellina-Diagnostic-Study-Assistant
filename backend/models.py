from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, Column, DateTime, Float, ForeignKey, Index,
                        Integer, String, Text)
from sqlalchemy.orm import relationship

from database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=utcnow)
    documents = relationship("Document", back_populates="user", cascade="all, delete-orphan")
    topics = relationship("Topic", back_populates="user", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    stored_path = Column(String(500), nullable=False)
    doc_type = Column(String(30), nullable=False, index=True)  # syllabus|study_material|past_paper
    size_bytes = Column(Integer, default=0)
    page_count = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    status = Column(String(30), default="ready")
    created_at = Column(DateTime, default=utcnow)
    user = relationship("User", back_populates="documents")


class Topic(Base):
    __tablename__ = "topics"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=True, index=True)
    subject = Column(String(200), default="")
    name = Column(String(255), nullable=False)
    paper_occurrences = Column(Integer, default=0)       # mapped past-paper questions (certain + uncertain)
    uncertain_occurrences = Column(Integer, default=0)   # subset mapped by weak similarity
    weightage = Column(Float, default=0.0)               # % of all past-paper questions
    extraction_method = Column(String(30), default="groq")
    created_at = Column(DateTime, default=utcnow)
    user = relationship("User", back_populates="topics")
    subtopics = relationship("Subtopic", back_populates="topic", cascade="all, delete-orphan",
                             order_by="Subtopic.id")
    __table_args__ = (Index("ix_topic_user_name", "user_id", "name"),)


class Subtopic(Base):
    __tablename__ = "subtopics"
    id = Column(Integer, primary_key=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    topic = relationship("Topic", back_populates="subtopics")


class PaperQuestion(Base):
    __tablename__ = "paper_questions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)
    text = Column(Text, nullable=False)
    match_score = Column(Float, default=0.0)
    uncertain = Column(Boolean, default=False)


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    total = Column(Integer, default=0)
    correct = Column(Integer, default=0)
    score_pct = Column(Float, default=0.0)
    submitted = Column(Boolean, default=False, index=True)
    generated_by = Column(String(30), default="groq")
    created_at = Column(DateTime, default=utcnow)
    submitted_at = Column(DateTime, nullable=True)
    topic = relationship("Topic")
    questions = relationship("QuizQuestion", back_populates="attempt", cascade="all, delete-orphan",
                             order_by="QuizQuestion.id")


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"
    id = Column(Integer, primary_key=True)
    attempt_id = Column(Integer, ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    subtopic = Column(String(255), nullable=True)
    qtype = Column(String(10), nullable=False)  # mcq | short
    question = Column(Text, nullable=False)
    options = Column(JSON, nullable=True)
    correct_answer = Column(Text, nullable=False)
    explanation = Column(Text, default="")
    citation = Column(String(400), default="")
    source_context = Column(JSON, nullable=True)  # retrieved passages used to build/evaluate
    user_answer = Column(Text, nullable=True)
    is_correct = Column(Boolean, nullable=True)
    feedback = Column(Text, nullable=True)
    attempt = relationship("QuizAttempt", back_populates="questions")


class RevisionPlan(Base):
    __tablename__ = "revision_plans"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    days = Column(Integer, nullable=False)
    hours_per_day = Column(Float, nullable=False)
    is_active = Column(Boolean, default=True, index=True)
    reason = Column(String(200), default="Generated on request")
    created_at = Column(DateTime, default=utcnow)
    tasks = relationship("RevisionTask", back_populates="plan", cascade="all, delete-orphan",
                         order_by="RevisionTask.day_number, RevisionTask.position")


class RevisionTask(Base):
    __tablename__ = "revision_tasks"
    id = Column(Integer, primary_key=True)
    plan_id = Column(Integer, ForeignKey("revision_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True)
    day_number = Column(Integer, nullable=False)
    position = Column(Integer, default=0)
    title = Column(String(300), nullable=False)
    task_type = Column(String(20), default="study")  # study | quiz
    minutes = Column(Integer, nullable=False)
    focus = Column(String(400), default="")
    completed = Column(Boolean, default=False)
    plan = relationship("RevisionPlan", back_populates="tasks")


class TutorMessage(Base):
    __tablename__ = "tutor_messages"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)
    role = Column(String(10), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    citations = Column(JSON, nullable=True)
    grounded = Column(Boolean, default=True)
    generated_by = Column(String(30), nullable=True)
    created_at = Column(DateTime, default=utcnow)
