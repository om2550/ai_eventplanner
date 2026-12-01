"""Pydantic schemas for event checklist items and task management."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


class ChecklistItemBase(BaseModel):
    task_name: str = Field(..., min_length=1, description="Task title")
    description: Optional[str] = Field(default="", description="Detailed task requirements")
    priority: str = Field(default="Medium", description="High, Medium, or Low")
    deadline: Optional[str] = Field(default="", description="Target completion date or timeline milestone")
    status: str = Field(default="Pending", description="Pending, In Progress, or Completed")
    responsible_person: Optional[str] = Field(default="Event Lead", description="Assigned owner or team")
    budget_category: Optional[str] = Field(default="Miscellaneous", description="Associated budget category")


class ChecklistItemCreate(ChecklistItemBase):
    pass


class ChecklistItemUpdate(BaseModel):
    task_name: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[str] = None
    deadline: Optional[str] = None
    status: Optional[str] = None
    responsible_person: Optional[str] = None
    budget_category: Optional[str] = None


class ChecklistItemResponse(ChecklistItemBase):
    id: str
    event_id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChecklistSummaryResponse(BaseModel):
    total_tasks: int
    completed_tasks: int
    in_progress_tasks: int
    pending_tasks: int
    completion_percentage: float
    items: List[ChecklistItemResponse]
