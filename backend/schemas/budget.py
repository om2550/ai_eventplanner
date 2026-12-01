"""Pydantic schemas for budget calculations, summaries, and persistence."""
from typing import Dict, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class BudgetCalculateRequest(BaseModel):
    total_budget: float = Field(..., gt=0, description="Total budget amount")
    allocations: Optional[Dict[str, float]] = Field(default=None, description="Custom category shares")


class BudgetSummarizeRequest(BaseModel):
    total_budget: float = Field(..., gt=0, description="Total budget amount")
    estimates: Dict[str, float] = Field(..., description="Category estimate mapping")


class BudgetAdvancedRequest(BaseModel):
    total_budget: float = Field(..., gt=0, description="Total budget amount")
    guests: int = Field(default=50, ge=1, description="Number of attendees")
    event_type: str = Field(default="Birthday", description="Event category")
    priorities: Optional[Dict[str, int]] = Field(default=None, description="Category priority weights 1-5")
    custom_allocations: Optional[Dict[str, float]] = Field(default=None, description="Custom allocations")
    currency: str = Field(default="₹", description="Currency symbol")


class BudgetScenariosRequest(BaseModel):
    total_budget: float = Field(..., gt=0, description="Total budget amount")
    guests: int = Field(default=50, ge=1, description="Number of attendees")
    event_type: str = Field(default="Birthday", description="Event category")
    priorities: Optional[Dict[str, int]] = Field(default=None, description="Category priority weights 1-5")
    currency: str = Field(default="₹", description="Currency symbol")


class BudgetCompareRequest(BaseModel):
    initial_budget: float = Field(..., gt=0)
    recommended_categories: Dict[str, float] = Field(...)
    revised_categories: Optional[Dict[str, float]] = Field(default=None)
    actual_quotations: Optional[Dict[str, float]] = Field(default=None)
    currency: str = Field(default="₹")


class BudgetResponse(BaseModel):
    categories: Dict[str, float]
    total_budget: float
    estimated_total: float
    remaining: float
    utilization_percent: float
    over_budget: bool


class BudgetRecordCreate(BaseModel):
    total_budget: float = Field(..., gt=0)
    estimated_total: float
    remaining: float
    utilization_percent: float = 0.0
    over_budget: bool = False
    categories: Dict[str, float] = Field(default_factory=dict)


class BudgetRecordInDB(BudgetRecordCreate):
    id: str
    event_id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
