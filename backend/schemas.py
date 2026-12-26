"""Pydantic schemas for the Predictive Maintenance API."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class PredictRequest(BaseModel):
    product_id: Optional[str] = Field(default=None, max_length=50)
    type: Literal["L", "M", "H"]
    air_temp_k: float = Field(..., gt=0, description="Air temperature [K]")
    process_temp_k: float = Field(..., gt=0, description="Process temperature [K]")
    rotational_speed_rpm: int = Field(..., gt=0, description="Rotational speed [rpm]")
    torque_nm: float = Field(..., gt=0, description="Torque [Nm]")
    tool_wear_min: int = Field(..., ge=0, description="Tool wear [min]")

    @field_validator("product_id", mode="before")
    @classmethod
    def strip_product_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None

    @field_validator("type", mode="before")
    @classmethod
    def upper_type(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class PredictResponse(BaseModel):
    id: int
    product_id: Optional[str]
    type: str
    air_temp_k: float
    process_temp_k: float
    rotational_speed_rpm: int
    torque_nm: float
    tool_wear_min: int
    prediction: int
    label: str
    risk_score: float
    risk_level: Literal["Rendah", "Sedang", "Tinggi"]
    alert: bool
    model_name: str
    out_of_range_warnings: list[str]
    created_at: str


class BatchSummaryResponse(BaseModel):
    batch_id: int
    filename: str
    total_rows: int
    normal_count: int
    medium_count: int
    high_count: int
    failure_count: int
    model_name: str
    out_of_range_count: int
    preview: list[dict]
