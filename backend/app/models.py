from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, Boolean, ForeignKey, UniqueConstraint, CheckConstraint, JSON, Index, false
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

class User(Base):
    __tablename__ = 'users'
    __table_args__ = (CheckConstraint("role in ('teacher','student','admin')"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(200))

class Session(Base):
    __tablename__ = 'sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    expires_at: Mapped[str] = mapped_column(String(35))

class Classroom(Base):
    __tablename__ = 'classrooms'
    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    name: Mapped[str] = mapped_column(String(100))
    grade: Mapped[str] = mapped_column(String(30))
    archived: Mapped[bool] = mapped_column(Boolean, default=False)

class Enrollment(Base):
    __tablename__ = 'enrollments'
    classroom_id: Mapped[int] = mapped_column(ForeignKey('classrooms.id'), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey('users.id'), primary_key=True)

class Concept(Base):
    __tablename__ = 'concepts'
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    unit: Mapped[str] = mapped_column(String(100))
    course: Mapped[str] = mapped_column(String(80), default='공통수학Ⅰ')
    grade: Mapped[str] = mapped_column(String(30), default='고등학교 1학년')
    school_level: Mapped[str] = mapped_column(String(30), default='고등학교')
    subunit: Mapped[str] = mapped_column(String(100), default='')

class Prerequisite(Base):
    __tablename__ = 'prerequisites'
    __table_args__ = (CheckConstraint('concept_id != prerequisite_id'),)
    concept_id: Mapped[int] = mapped_column(ForeignKey('concepts.id'), primary_key=True)
    prerequisite_id: Mapped[int] = mapped_column(ForeignKey('concepts.id'), primary_key=True)

class Question(Base):
    __tablename__ = 'questions'
    id: Mapped[int] = mapped_column(primary_key=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[str] = mapped_column(String(35), default=now)

class QuestionVersion(Base):
    __tablename__ = 'question_versions'
    __table_args__ = (UniqueConstraint('question_id','version'), CheckConstraint('difficulty between 1 and 5'), CheckConstraint("kind in ('choice','numeric','boolean')"), Index('ix_question_versions_seed_key','seed_key',unique=True))
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey('questions.id'), index=True)
    version: Mapped[int] = mapped_column(Integer)
    concept_id: Mapped[int] = mapped_column(ForeignKey('concepts.id'))
    kind: Mapped[str] = mapped_column(String(20))
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSON, default=list)
    answer: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(200), default='자체 제작')
    intent: Mapped[str] = mapped_column(Text, default='')
    expected_seconds: Mapped[int] = mapped_column(Integer, default=60)
    review_status: Mapped[str] = mapped_column(String(20), default='approved')
    review_note: Mapped[str] = mapped_column(Text, default='')
    reviewed_at: Mapped[str | None] = mapped_column(String(35), nullable=True)
    seed_key: Mapped[str | None] = mapped_column(String(80), nullable=True)

class Assignment(Base):
    __tablename__ = 'assignments'
    __table_args__ = (CheckConstraint("status in ('draft','published','archived')"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey('classrooms.id'), index=True)
    title: Mapped[str] = mapped_column(String(150))
    due_at: Mapped[str | None] = mapped_column(String(35), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default='draft')
    created_at: Mapped[str] = mapped_column(String(35), default=now)
    published_at: Mapped[str | None] = mapped_column(String(35), nullable=True)

class AssignmentItem(Base):
    __tablename__ = 'assignment_items'
    __table_args__ = (UniqueConstraint('assignment_id','position'), UniqueConstraint('assignment_id','question_version_id'))
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey('assignments.id'), index=True)
    question_version_id: Mapped[int] = mapped_column(ForeignKey('question_versions.id'))
    position: Mapped[int] = mapped_column(Integer)

class Recipient(Base):
    __tablename__ = 'assignment_recipients'
    __table_args__ = (UniqueConstraint('assignment_id','student_id'), CheckConstraint("status in ('assigned','in_progress','submitted')"))
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey('assignments.id'), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    status: Mapped[str] = mapped_column(String(20), default='assigned')
    submitted_at: Mapped[str | None] = mapped_column(String(35), nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revision: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

class Answer(Base):
    __tablename__ = 'answers'
    __table_args__ = (UniqueConstraint('recipient_id','item_id'), CheckConstraint('elapsed_seconds >= 0'))
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey('assignment_recipients.id'), index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey('assignment_items.id'))
    response: Mapped[str] = mapped_column(Text, default='')
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0)
    bookmarked: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

class PracticeAttempt(Base):
    __tablename__ = 'practice_attempts'
    __table_args__ = (CheckConstraint("mode in ('retry','similar')"), CheckConstraint("status in ('in_progress','submitted')"), CheckConstraint('elapsed_seconds >= 0'))
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    source_answer_id: Mapped[int] = mapped_column(ForeignKey('answers.id'), index=True)
    question_version_id: Mapped[int] = mapped_column(ForeignKey('question_versions.id'))
    mode: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default='in_progress')
    response: Mapped[str] = mapped_column(Text, default='')
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(35), default=now)
    submitted_at: Mapped[str | None] = mapped_column(String(35), nullable=True)

class RemediationPlan(Base):
    __tablename__ = 'remediation_plans'
    id: Mapped[int] = mapped_column(primary_key=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey('classrooms.id'), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    concept_id: Mapped[int] = mapped_column(ForeignKey('concepts.id'))
    baseline_recipient_id: Mapped[int] = mapped_column(ForeignKey('assignment_recipients.id'))
    practice_assignment_id: Mapped[int] = mapped_column(ForeignKey('assignments.id'), unique=True)
    reassessment_assignment_id: Mapped[int | None] = mapped_column(ForeignKey('assignments.id'), nullable=True, unique=True)
    snapshot: Mapped[dict] = mapped_column(JSON)
    cancelled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(35), default=now)

class RetiredSeed(Base):
    __tablename__ = 'retired_seeds'
    key: Mapped[str] = mapped_column(String(80), primary_key=True)

class MapLayout(Base):
    __tablename__ = 'map_layouts'
    scope: Mapped[str] = mapped_column(String(100), primary_key=True)
    positions: Mapped[dict] = mapped_column(JSON)

class BoardPost(Base):
    __tablename__ = 'board_posts'
    id: Mapped[int] = mapped_column(primary_key=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey('classrooms.id'), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(Text)
    notice: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(35), default=now)

class BoardComment(Base):
    __tablename__ = 'board_comments'
    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey('board_posts.id'), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(35), default=now)
