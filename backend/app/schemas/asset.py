from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class HardwareAssetFields(BaseModel):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1, max_length=150)
    category: str = Field(min_length=1, max_length=30)
    brand_model: str | None = Field(default=None, max_length=150)
    serial_or_tag: str | None = Field(default=None, max_length=100)
    acquisition: Literal["Purchased", "Rented"]
    vendor: str | None = Field(default=None, max_length=150)
    assigned_to: str | None = Field(default=None, max_length=150)
    purchase_date: date | None = None
    rental_start_date: date | None = None
    rental_return_date: date | None = None

    @field_validator("assigned_to")
    @classmethod
    def normalize_assignee(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def validate_acquisition_dates(self):
        if self.acquisition == "Purchased" and (self.rental_start_date or self.rental_return_date):
            raise ValueError("Use the purchase date for purchased assets.")
        if self.acquisition == "Rented" and self.purchase_date:
            raise ValueError("Use rental dates for rented assets.")
        if self.rental_start_date and self.rental_return_date and self.rental_return_date < self.rental_start_date:
            raise ValueError("Rental return date cannot be earlier than the start date.")
        return self


class HardwareAssetOut(HardwareAssetFields):
    id: int


class AssetAccessUpdate(BaseModel):
    can_view_assets: bool
    can_edit_assets: bool = False

    @model_validator(mode="after")
    def validate_edit_access(self):
        if self.can_edit_assets and not self.can_view_assets:
            raise ValueError("Edit access also requires view access.")
        return self


class AssetAccessEmployee(BaseModel):
    employee_id: int
    employee_code: str
    name: str
    email: str
    is_active: bool
    can_view_assets: bool
    can_edit_assets: bool
