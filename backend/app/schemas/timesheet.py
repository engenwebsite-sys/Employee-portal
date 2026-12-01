from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


WorkLocation = Literal["Work From Home", "Work From Office", "Other"]


class TimesheetTask(BaseModel):
    project: str | None = Field(default=None, max_length=150)
    task_description: str = Field(default="", max_length=5000)
    status: str = Field(default="In Progress", max_length=30)
    duration_minutes: int | None = Field(default=None, ge=1, le=1440)


class TimesheetEntryUpsert(BaseModel):
    entry_id: int | None = Field(default=None, ge=1)
    expected_updated_at: datetime | None = None
    tasks: list[TimesheetTask] | None = Field(default=None, max_length=25)
    work_date: date
    login_time: Optional[str] = Field(default=None, max_length=10)
    logout_time: Optional[str] = Field(default=None, max_length=10)
    project: Optional[str] = Field(default=None, max_length=150)
    task_description: str = Field(default="", max_length=5000)
    status: str = Field(default="In Progress", max_length=30)
    remarks: Optional[str] = Field(default=None, max_length=2000)
    day_type: str = Field(default="Working Day", max_length=30)
    work_location: WorkLocation | None = None


class TimesheetEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int
    employee_code: str
    employee_name: str
    department_name: Optional[str] = None
    work_date: date
    login_time: Optional[str] = None
    logout_time: Optional[str] = None
    project: Optional[str] = None
    task_description: str
    tasks: list[TimesheetTask]
    status: str
    remarks: Optional[str] = None
    day_type: str
    work_location: WorkLocation | None = None
    created_at: datetime
    updated_at: datetime

