"""Reusable CRUD database operations with transaction safety and rollbacks."""
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from database.models import UserModel, EventModel, EventPlanModel, BudgetAllocationModel, ChecklistItemModel


# -----------------------------------------------------------------------------
# User CRUD
# -----------------------------------------------------------------------------

def create_user(db: Session, user_data: Dict[str, Any]) -> UserModel:
    """Create a new user record."""
    clean_data = dict(user_data)
    clean_data["email"] = clean_data["email"].strip().lower()
    clean_data["username"] = clean_data["username"].strip().lower()
    user = UserModel(**clean_data)
    try:
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


def get_user_by_id(db: Session, user_id: str) -> Optional[UserModel]:
    """Retrieve user by UUID."""
    stmt = select(UserModel).where(UserModel.id == user_id)
    return db.scalars(stmt).first()


def get_user_by_email(db: Session, email: str) -> Optional[UserModel]:
    """Retrieve user by lowercase email."""
    stmt = select(UserModel).where(UserModel.email == email.strip().lower())
    return db.scalars(stmt).first()


def get_user_by_username(db: Session, username: str) -> Optional[UserModel]:
    """Retrieve user by lowercase username."""
    stmt = select(UserModel).where(UserModel.username == username.strip().lower())
    return db.scalars(stmt).first()


def get_user_by_email_or_username(db: Session, identifier: str) -> Optional[UserModel]:
    """Retrieve user by email or username."""
    clean = identifier.strip().lower()
    stmt = select(UserModel).where(or_(UserModel.email == clean, UserModel.username == clean))
    return db.scalars(stmt).first()


def set_reset_token(db: Session, user_id: str, token: str, expires_at: datetime) -> Optional[UserModel]:
    """Save password reset token and expiration."""
    user = get_user_by_id(db, user_id)
    if not user:
        return None
    user.reset_token = token
    user.reset_token_expires_at = expires_at
    try:
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


def get_user_by_reset_token(db: Session, token: str) -> Optional[UserModel]:
    """Find user by valid reset token."""
    stmt = select(UserModel).where(UserModel.reset_token == token)
    return db.scalars(stmt).first()


def update_user_password(db: Session, user_id: str, new_hashed_password: str) -> Optional[UserModel]:
    """Update user hashed password and clear reset token."""
    user = get_user_by_id(db, user_id)
    if not user:
        return None
    user.hashed_password = new_hashed_password
    user.reset_token = None
    user.reset_token_expires_at = None
    try:
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


def update_user_profile(db: Session, user_id: str, full_name: Optional[str] = None) -> Optional[UserModel]:
    """Update user profile info."""
    user = get_user_by_id(db, user_id)
    if not user:
        return None
    if full_name:
        user.full_name = full_name.strip()
    try:
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


# -----------------------------------------------------------------------------
# Event CRUD
# -----------------------------------------------------------------------------

def create_event(db: Session, event_data: Dict[str, Any], user_id: Optional[str] = None) -> EventModel:
    """Create a new event record, optionally associated with an authenticated user."""
    clean_data = dict(event_data)
    # Remove any computed / non-column fields
    clean_data.pop("demo", None)
    clean_data.pop("color_preference", None)
    if user_id:
        clean_data["user_id"] = user_id

    event = EventModel(**clean_data)
    try:
        db.add(event)
        db.commit()
        db.refresh(event)
        return event
    except Exception:
        db.rollback()
        raise


def get_event(db: Session, event_id: str, user_id: Optional[str] = None, include_unassigned: bool = False) -> Optional[EventModel]:
    """Retrieve an event by ID with optional ownership filter."""
    stmt = select(EventModel).where(EventModel.id == event_id)
    if user_id is not None:
        if include_unassigned:
            stmt = stmt.where(or_(EventModel.user_id == user_id, EventModel.user_id.is_(None)))
        else:
            stmt = stmt.where(EventModel.user_id == user_id)
    return db.scalars(stmt).first()


def get_events(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    user_id: Optional[str] = None,
    include_unassigned: bool = False,
) -> List[EventModel]:
    """Retrieve events ordered by creation date descending with ownership and privacy enforcement.

    - Authenticated users see strictly their own events (unless include_unassigned=True is explicitly requested).
    - Unauthenticated guest users ONLY see unassigned/demo events, preventing private user data leakage.
    """
    stmt = select(EventModel)
    if user_id is not None:
        if include_unassigned:
            stmt = stmt.where(or_(EventModel.user_id == user_id, EventModel.user_id.is_(None)))
        else:
            stmt = stmt.where(EventModel.user_id == user_id)
    else:
        # Strict guest isolation: never expose private registered user events
        stmt = stmt.where(EventModel.user_id.is_(None))
    stmt = stmt.order_by(EventModel.created_at.desc()).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def count_events(
    db: Session,
    user_id: Optional[str] = None,
    include_unassigned: bool = False,
) -> int:
    """Count total event records with ownership and privacy enforcement."""
    stmt = select(func.count(EventModel.id))
    if user_id is not None:
        if include_unassigned:
            stmt = stmt.where(or_(EventModel.user_id == user_id, EventModel.user_id.is_(None)))
        else:
            stmt = stmt.where(EventModel.user_id == user_id)
    else:
        stmt = stmt.where(EventModel.user_id.is_(None))
    return db.scalar(stmt) or 0


def update_event(db: Session, event_id: str, event_data: Dict[str, Any], user_id: Optional[str] = None) -> Optional[EventModel]:
    """Update event fields with optional ownership verification."""
    event = get_event(db, event_id, user_id=user_id)
    if not event:
        return None

    clean_data = dict(event_data)
    clean_data.pop("id", None)
    clean_data.pop("created_at", None)
    clean_data.pop("demo", None)
    clean_data.pop("color_preference", None)
    clean_data.pop("user_id", None)  # Prevent reassignment of owner

    for key, value in clean_data.items():
        if hasattr(event, key) and value is not None:
            setattr(event, key, value)

    try:
        db.commit()
        db.refresh(event)
        return event
    except Exception:
        db.rollback()
        raise


def delete_event(db: Session, event_id: str, user_id: Optional[str] = None) -> bool:
    """Delete an event and its cascaded children with optional ownership verification."""
    event = get_event(db, event_id, user_id=user_id)
    if not event:
        return False
    try:
        db.delete(event)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


# -----------------------------------------------------------------------------
# Event Plan CRUD
# -----------------------------------------------------------------------------

def create_plan(db: Session, event_id: str, plan_data: Dict[str, Any]) -> EventPlanModel:
    """Save an event plan linked to an event."""
    event = get_event(db, event_id)
    if not event:
        raise ValueError(f"Cannot save plan: event '{event_id}' not found.")

    clean_data = dict(plan_data)
    clean_data.pop("id", None)
    clean_data.pop("created_at", None)
    clean_data["event_id"] = event_id

    # Format palette to list of dicts if needed
    palette = clean_data.get("palette", [])
    clean_palette = []
    for c in palette:
        if isinstance(c, dict):
            clean_palette.append({"name": str(c.get("name", "")), "hex": str(c.get("hex", ""))})
        elif hasattr(c, "model_dump"):
            clean_palette.append(c.model_dump())
    clean_data["palette"] = clean_palette

    # Preserve complete raw plan data for lossless output persistence
    if "raw_plan_data" not in clean_data or not clean_data["raw_plan_data"]:
        clean_data["raw_plan_data"] = dict(plan_data)

    valid_cols = set(EventPlanModel.__table__.columns.keys())
    filtered_data = {k: v for k, v in clean_data.items() if k in valid_cols}

    # Prevent duplicate records: update existing plan if one is already associated with this event
    existing_plans = get_plans_by_event(db, event_id)
    if existing_plans:
        plan = existing_plans[0]
        for k, v in filtered_data.items():
            if k not in ("id", "event_id", "created_at"):
                setattr(plan, k, v)
    else:
        plan = EventPlanModel(**filtered_data)
        db.add(plan)

    try:
        db.commit()
        db.refresh(plan)
        return plan
    except Exception:
        db.rollback()
        raise


def get_plan(db: Session, plan_id: str) -> Optional[EventPlanModel]:
    """Retrieve an event plan by ID."""
    stmt = select(EventPlanModel).where(EventPlanModel.id == plan_id)
    return db.scalars(stmt).first()


def get_plans_by_event(db: Session, event_id: str) -> List[EventPlanModel]:
    """Retrieve all plans associated with an event."""
    stmt = select(EventPlanModel).where(EventPlanModel.event_id == event_id).order_by(EventPlanModel.created_at.desc())
    return list(db.scalars(stmt).all())


def update_plan(db: Session, plan_id: str, plan_data: Dict[str, Any]) -> Optional[EventPlanModel]:
    """Update editable fields of an event plan."""
    plan = get_plan(db, plan_id)
    if not plan:
        return None

    clean_data = dict(plan_data)
    clean_data.pop("id", None)
    clean_data.pop("event_id", None)
    clean_data.pop("created_at", None)

    for key, value in clean_data.items():
        if hasattr(plan, key) and value is not None:
            setattr(plan, key, value)

    try:
        db.commit()
        db.refresh(plan)
        return plan
    except Exception:
        db.rollback()
        raise


def delete_plan(db: Session, plan_id: str) -> bool:
    """Delete an event plan."""
    plan = get_plan(db, plan_id)
    if not plan:
        return False
    try:
        db.delete(plan)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


# -----------------------------------------------------------------------------
# Budget Allocation CRUD
# -----------------------------------------------------------------------------

def create_budget_record(db: Session, event_id: str, budget_data: Dict[str, Any]) -> BudgetAllocationModel:
    """Save budget allocation record linked to an event."""
    event = get_event(db, event_id)
    if not event:
        raise ValueError(f"Cannot save budget: event '{event_id}' not found.")

    clean_data = dict(budget_data)
    clean_data.pop("id", None)
    clean_data.pop("created_at", None)
    clean_data.pop("updated_at", None)
    clean_data["event_id"] = event_id

    if "planned_budget" in clean_data and "total_budget" not in clean_data:
        clean_data["total_budget"] = clean_data.pop("planned_budget")

    valid_cols = set(BudgetAllocationModel.__table__.columns.keys())
    filtered_data = {k: v for k, v in clean_data.items() if k in valid_cols}

    # Prevent duplicate records: update existing budget if one is already associated with this event
    existing_budgets = get_budgets_by_event(db, event_id)
    if existing_budgets:
        budget_record = existing_budgets[0]
        for k, v in filtered_data.items():
            if k not in ("id", "event_id", "created_at"):
                setattr(budget_record, k, v)
    else:
        budget_record = BudgetAllocationModel(**filtered_data)
        db.add(budget_record)

    try:
        db.commit()
        db.refresh(budget_record)
        return budget_record
    except Exception:
        db.rollback()
        raise


def get_budget_record(db: Session, budget_id: str) -> Optional[BudgetAllocationModel]:
    """Retrieve a budget record by ID."""
    stmt = select(BudgetAllocationModel).where(BudgetAllocationModel.id == budget_id)
    return db.scalars(stmt).first()


def get_budgets_by_event(db: Session, event_id: str) -> List[BudgetAllocationModel]:
    """Retrieve budget records for an event."""
    stmt = select(BudgetAllocationModel).where(BudgetAllocationModel.event_id == event_id).order_by(BudgetAllocationModel.created_at.desc())
    return list(db.scalars(stmt).all())


def delete_budget_record(db: Session, budget_id: str) -> bool:
    """Delete a budget record."""
    record = get_budget_record(db, budget_id)
    if not record:
        return False
    try:
        db.delete(record)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


# -----------------------------------------------------------------------------
# Checklist CRUD (Phase 10)
# -----------------------------------------------------------------------------

def create_checklist_item(db: Session, event_id: str, item_data: Dict[str, Any]) -> ChecklistItemModel:
    """Create a persistent checklist item for an event."""
    clean = dict(item_data)
    clean.pop("id", None)
    clean.pop("created_at", None)
    clean.pop("updated_at", None)
    clean["event_id"] = event_id

    item = ChecklistItemModel(**clean)
    try:
        db.add(item)
        db.commit()
        db.refresh(item)
        return item
    except Exception:
        db.rollback()
        raise


def get_checklist_items(db: Session, event_id: str) -> List[ChecklistItemModel]:
    """Retrieve all checklist items for an event ordered by priority/creation."""
    stmt = select(ChecklistItemModel).where(ChecklistItemModel.event_id == event_id).order_by(ChecklistItemModel.created_at.asc())
    return list(db.scalars(stmt).all())


def update_checklist_item(db: Session, item_id: str, updates: Dict[str, Any], event_id: Optional[str] = None) -> Optional[ChecklistItemModel]:
    """Update checklist item fields such as status or deadline."""
    stmt = select(ChecklistItemModel).where(ChecklistItemModel.id == item_id)
    if event_id is not None:
        stmt = stmt.where(ChecklistItemModel.event_id == event_id)
    item = db.scalars(stmt).first()
    if not item:
        return None

    clean = dict(updates)
    clean.pop("id", None)
    clean.pop("event_id", None)
    clean.pop("created_at", None)

    for k, v in clean.items():
        if hasattr(item, k) and v is not None:
            setattr(item, k, v)

    item.updated_at = datetime.now(timezone.utc)
    try:
        db.commit()
        db.refresh(item)
        return item
    except Exception:
        db.rollback()
        raise


def delete_checklist_item(db: Session, item_id: str, event_id: Optional[str] = None) -> bool:
    """Delete a checklist item."""
    stmt = select(ChecklistItemModel).where(ChecklistItemModel.id == item_id)
    if event_id is not None:
        stmt = stmt.where(ChecklistItemModel.event_id == event_id)
    item = db.scalars(stmt).first()
    if not item:
        return False
    try:
        db.delete(item)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


def bulk_create_checklist_items(db: Session, event_id: str, items: List[Dict[str, Any]]) -> List[ChecklistItemModel]:
    """Bulk create checklist items for an event (e.g. initial plan synthesis)."""
    created = []
    for it in items:
        clean = dict(it)
        clean["event_id"] = event_id
        clean.pop("id", None)
        item = ChecklistItemModel(**clean)
        db.add(item)
        created.append(item)
    try:
        db.commit()
        for it in created:
            db.refresh(it)
        return created
    except Exception:
        db.rollback()
        raise
