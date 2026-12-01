"""SQLAlchemy 2.x models for Events, Event Plans, and Budget Records."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, Text, DateTime, ForeignKey, JSON
)
from sqlalchemy.orm import relationship

from database.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class UserModel(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    # Password reset flow
    reset_token = Column(String(255), nullable=True, index=True)
    reset_token_expires_at = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=now_utc, nullable=False)
    updated_at = Column(DateTime, default=now_utc, onupdate=now_utc, nullable=False)

    events = relationship(
        "EventModel",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="desc(EventModel.created_at)",
    )


class EventModel(Base):
    __tablename__ = "events"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    name = Column(String(255), nullable=False)
    type = Column(String(100), nullable=False, default="Birthday")
    location = Column(String(255), nullable=False)
    date = Column(String(50), nullable=False)  # ISO string YYYY-MM-DD
    guests = Column(Integer, nullable=False, default=50)
    budget = Column(Float, nullable=False)
    currency = Column(String(10), nullable=False, default="₹")

    # User preferences
    theme = Column(String(255), default="")
    palette_preference = Column(String(255), default="")
    venue_type = Column(String(50), default="Indoor")
    cuisine = Column(String(255), default="")
    dietary = Column(String(255), default="")
    decoration_preferences = Column(Text, default="")
    entertainment_preferences = Column(Text, default="")
    additional_instructions = Column(Text, default="")
    selected_venue = Column(JSON, nullable=True)

    # Advanced specifications (Phase 10)
    duration_hours = Column(Float, default=4.0, nullable=True)
    budget_tier = Column(String(50), default="balanced", nullable=True)
    accessibility_requirements = Column(JSON, default=list, nullable=True)
    category_data = Column(JSON, default=dict, nullable=True)
    budget_priorities = Column(JSON, default=dict, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=now_utc, nullable=False)
    updated_at = Column(DateTime, default=now_utc, onupdate=now_utc, nullable=False)

    # Relationships with cascade deletion
    user = relationship("UserModel", back_populates="events")
    plans = relationship(
        "EventPlanModel",
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="desc(EventPlanModel.created_at)",
    )
    budgets = relationship(
        "BudgetAllocationModel",
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="desc(BudgetAllocationModel.created_at)",
    )
    checklist_items = relationship(
        "ChecklistItemModel",
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="ChecklistItemModel.created_at",
    )


class EventPlanModel(Base):
    __tablename__ = "event_plans"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    event_id = Column(String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    source = Column(String(50), default="live", nullable=False)

    overview = Column(JSON, default=list, nullable=False)
    theme = Column(String(255), default="", nullable=False)
    concept = Column(JSON, default=list, nullable=False)
    palette = Column(JSON, default=list, nullable=False)  # list of {name, hex}
    decoration = Column(JSON, default=list, nullable=False)
    venue_guidance = Column(JSON, default=list, nullable=False)
    catering = Column(JSON, default=list, nullable=False)
    entertainment = Column(JSON, default=list, nullable=False)
    schedule = Column(JSON, default=list, nullable=False)
    checklist = Column(JSON, default=list, nullable=False)
    invitation = Column(Text, default="", nullable=False)
    cost_estimates = Column(JSON, default=dict, nullable=False)
    saving_tips = Column(JSON, default=list, nullable=False)

    # Advanced structured components (Phase 10)
    detailed_schedule = Column(JSON, default=list, nullable=True)
    detailed_catering = Column(JSON, default=dict, nullable=True)
    detailed_decoration = Column(JSON, default=list, nullable=True)
    scenarios = Column(JSON, default=dict, nullable=True)

    # RAG provenance & complete raw plan output persistence
    rag_sources = Column(JSON, default=list, nullable=True)
    retrieved_chunks = Column(JSON, default=list, nullable=True)
    grounded_with_rag = Column(Boolean, default=False, nullable=True)
    raw_plan_data = Column(JSON, default=dict, nullable=True)

    created_at = Column(DateTime, default=now_utc, nullable=False)

    event = relationship("EventModel", back_populates="plans")


class BudgetAllocationModel(Base):
    __tablename__ = "budget_records"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    event_id = Column(String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)

    total_budget = Column(Float, nullable=False)
    estimated_total = Column(Float, nullable=False)
    remaining = Column(Float, nullable=False)
    utilization_percent = Column(Float, default=0.0, nullable=False)
    over_budget = Column(Boolean, default=False, nullable=False)
    categories = Column(JSON, default=dict, nullable=False)

    created_at = Column(DateTime, default=now_utc, nullable=False)
    updated_at = Column(DateTime, default=now_utc, onupdate=now_utc, nullable=False)

    event = relationship("EventModel", back_populates="budgets")


class ChecklistItemModel(Base):
    __tablename__ = "event_checklists"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    event_id = Column(String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    task_name = Column(String(255), nullable=False)
    description = Column(Text, default="", nullable=True)
    priority = Column(String(50), default="Medium", nullable=False)  # High, Medium, Low
    deadline = Column(String(100), default="", nullable=True)
    status = Column(String(50), default="Pending", nullable=False)  # Pending, In Progress, Completed
    responsible_person = Column(String(255), default="Event Lead", nullable=True)
    budget_category = Column(String(100), default="Miscellaneous", nullable=True)

    created_at = Column(DateTime, default=now_utc, nullable=False)
    updated_at = Column(DateTime, default=now_utc, onupdate=now_utc, nullable=False)

    event = relationship("EventModel", back_populates="checklist_items")
