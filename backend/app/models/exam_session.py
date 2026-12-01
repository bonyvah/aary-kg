import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Table,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.group import Group
from app.models.user import User

exam_session_groups = Table(
    "exam_session_groups",
    Base.metadata,
    Column("session_id", ForeignKey("exam_sessions.id", ondelete="CASCADE"), primary_key=True),
    Column("group_id", ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True),
)


class ExamSession(Base):
    __tablename__ = "exam_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exam_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exams.id"))
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    # Copied from the exam sheet when the session starts.
    title: Mapped[str] = mapped_column(String(200))
    minutes: Mapped[int] = mapped_column(Integer)
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | closed
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    owner: Mapped[User] = relationship(lazy="selectin", foreign_keys=[owner_id])
    # The groups the teacher picked, to show them. Who takes the exam is the student list.
    groups: Mapped[list[Group]] = relationship(secondary=exam_session_groups, lazy="selectin")
    students: Mapped[list["ExamSessionStudent"]] = relationship(
        lazy="selectin", cascade="all, delete-orphan", back_populates="session"
    )
    attempts: Mapped[list["ExamAttempt"]] = relationship(lazy="selectin", cascade="all, delete-orphan")

    def attempts_of(self, student_id: uuid.UUID) -> list["ExamAttempt"]:
        """Every attempt of the student, the first one first, inactive ones too."""
        return sorted((a for a in self.attempts if a.student_id == student_id), key=lambda a: a.started_at)

    def attempt_of(self, student_id: uuid.UUID) -> "ExamAttempt | None":
        """The attempt that counts: the student's latest active one."""
        active = [a for a in self.attempts_of(student_id) if a.active]
        return active[-1] if active else None

    def row_of(self, student_id: uuid.UUID) -> "ExamSessionStudent | None":
        return next((s for s in self.students if s.student_id == student_id), None)

    def can_start(self, student_id: uuid.UUID) -> bool:
        """Open, not absent, nothing running, and an attempt left (one, plus every grant)."""
        row = self.row_of(student_id)
        attempts = self.attempts_of(student_id)
        return (
            self.status == "open"
            and row is not None
            and row.attendance != "absent"
            and all(a.submitted_at is not None for a in attempts)
            and len(attempts) < 1 + row.extra_attempts
        )


class ExamSessionStudent(Base):
    __tablename__ = "exam_session_students"

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exam_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    attendance: Mapped[str] = mapped_column(String(10))  # present | late | absent
    # Late only: how late, recorded and shown. The time limit stays the same.
    late_minutes: Mapped[int | None] = mapped_column(Integer, default=None)
    # Attempts granted by the teacher on top of the first one.
    extra_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    session: Mapped[ExamSession] = relationship(back_populates="students")
    student: Mapped[User] = relationship(lazy="selectin")


class ExamAttempt(Base):
    __tablename__ = "exam_attempts"
    __table_args__ = (Index("ix_exam_attempts_session_student", "session_id", "student_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"))
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    # A second attempt (granted later) makes this one inactive: kept and shown, but not counted.
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Server time. Answers after it are refused; the attempt ends by itself.
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    submit_reason: Mapped[str | None] = mapped_column(String(10), default=None)  # manual | timeout | closed
    # question id -> chosen position 1-4
    answers: Mapped[dict[str, int]] = mapped_column(JSONB, default=dict)
    # Correct answers, counted when the attempt ends. What is shown also follows the ruling below.
    score: Mapped[int | None] = mapped_column(Integer, default=None)
    # The teacher's anti-cheat ruling: None (none yet), mercy, zero or individual (per question).
    decision: Mapped[str | None] = mapped_column(String(12), default=None)
    # Individual ruling: question id -> mercy | skip (skip: the question doesn't count).
    question_decisions: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)


class ExamAttemptEvent(Base):
    """A screen signal during an attempt (left the tab, another window, left full screen, paste)."""

    __tablename__ = "exam_attempt_events"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    attempt_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exam_attempts.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20))
    question_id: Mapped[str | None] = mapped_column(String(64), default=None)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ExamAudit(Base):
    """What a teacher or an admin did to a student's exam: rulings, extra attempts, inactivated attempts."""

    __tablename__ = "exam_audit"
    __table_args__ = (Index("ix_exam_audit_session_student", "session_id", "student_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"))
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("exam_attempts.id", ondelete="CASCADE"), default=None
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(20))  # decision | grant | inactivate
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONB, default=None)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONB, default=None)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    actor: Mapped[User] = relationship(lazy="selectin", foreign_keys=[actor_id])
