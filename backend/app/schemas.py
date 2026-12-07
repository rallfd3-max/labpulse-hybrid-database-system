from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field, AwareDatetime, model_validator, ConfigDict


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(Input):
    username: str = Field(max_length=200)
    password: str = Field(max_length=128)


class UserCreate(Input):
    username: str = Field(min_length=3, max_length=80)
    email: str = Field(pattern=r"^\S+@\S+\.\S+$", max_length=200)
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=10, max_length=128)
    role: Literal["ADMIN", "TECHNICIAN", "STUDENT"] = "STUDENT"


class ProfileEdit(Input):
    display_name: str = Field(min_length=1, max_length=120)


class UserEdit(ProfileEdit):
    email: str | None = Field(default=None, pattern=r"^\S+@\S+\.\S+$", max_length=200)
    role: Literal["ADMIN", "TECHNICIAN", "STUDENT"] | None = None
    is_active: bool | None = None


class LabInput(Input):
    name: str = Field(min_length=1, max_length=120)
    building: str = Field(default="", max_length=120)
    room: str = Field(default="", max_length=80)
    description: str = ""
    opening_hours: dict = Field(
        default_factory=lambda: {
            "start": "08:00",
            "end": "22:00",
            "timezone": "Asia/Shanghai",
        }
    )
    is_active: bool = True

    @model_validator(mode="after")
    def hours(self):
        from zoneinfo import ZoneInfo
        import re

        try:
            h = self.opening_hours
            if not all(
                re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", h[k])
                for k in ["start", "end"]
            ):
                raise ValueError()
            if h["start"] >= h["end"]:
                raise ValueError()
            ZoneInfo(h.get("timezone", "Asia/Shanghai"))
        except Exception:
            raise ValueError("Invalid laboratory opening hours or timezone")
        return self


class EquipmentInput(Input):
    lab_id: str
    asset_code: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    category: str = Field(default="Industrial", max_length=80)
    manufacturer: str = Field(default="", max_length=120)
    model: str = Field(default="", max_length=120)
    serial_number: str = Field(default="", max_length=120)
    student_access: bool = True
    usage_notes: str = Field(default="", max_length=2000)
    status: Literal["AVAILABLE", "IN_USE", "MAINTENANCE", "OFFLINE", "DISABLED"] = (
        "AVAILABLE"
    )
    rated_power: float = Field(default=1000, gt=0, allow_inf_nan=False)


class Booking(Input):
    equipment_id: str
    start_at: AwareDatetime
    end_at: AwareDatetime
    purpose: str = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def dates(self):
        self.start_at = self.start_at.astimezone(timezone.utc)
        self.end_at = self.end_at.astimezone(timezone.utc)
        if self.start_at >= self.end_at:
            raise ValueError("start_at must precede end_at")
        if (self.end_at - self.start_at).total_seconds() > 86400:
            raise ValueError("maximum booking is 24h")
        return self


class BookingMove(Booking):
    expected_version: int = Field(ge=1)


class TicketCreate(Input):
    equipment_id: str
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    severity: Literal["WARNING", "CRITICAL"] = "WARNING"


class Transition(Input):
    target_status: Literal[
        "NEW", "ASSIGNED", "IN_PROGRESS", "VERIFY", "RESOLVED", "CLOSED"
    ]
    expected_version: int = Field(ge=1)
    assignee_id: str | None = None
    note: str = Field(default="", max_length=4000)
    fault_cause: str = Field(default="", max_length=4000)


class Presence(Input):
    availability_status: Literal["ON_SITE", "AVAILABLE", "BUSY", "OFF_SHIFT"]


class TechnicianEdit(Input):
    specialties: list[str] = Field(max_length=20)
    certifications: list[str] = Field(default_factory=list, max_length=20)
    site_label: str = Field(min_length=1, max_length=120)


class PartInput(Input):
    sku: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    category: str = Field(default="General", max_length=80)
    unit: str = Field(default="pcs", max_length=30)
    minimum_stock: int = Field(default=5, ge=0)
    reorder_quantity: int = Field(default=20, gt=0)
    active: bool = True


class StockInput(Input):
    spare_part_id: str
    ticket_id: str | None = None
    kind: Literal["RECEIPT", "ISSUE", "RETURN", "ADJUSTMENT", "RESERVE", "RELEASE"]
    quantity: int
    note: str = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def quantity_check(self):
        if self.quantity == 0 or (self.kind != "ADJUSTMENT" and self.quantity < 0):
            raise ValueError("invalid quantity")
        if (
            self.kind in ("ISSUE", "RETURN", "RESERVE", "RELEASE")
            and not self.ticket_id
        ):
            raise ValueError("ticket required")
        return self


class PurchaseInput(Input):
    spare_part_id: str
    quantity: int = Field(gt=0, le=1000000)


class Reading(Input):
    sensor_code: str = Field(min_length=1, max_length=64)
    component: str = Field(max_length=120)
    metric: str = Field(max_length=64)
    value: float = Field(allow_inf_nan=False)
    unit: str = Field(max_length=30)


class Telemetry(Input):
    event_id: str = Field(min_length=1, max_length=120)
    equipment_id: str
    timestamp: AwareDatetime
    temperature: float = Field(ge=-100, le=1000, allow_inf_nan=False)
    power: float = Field(ge=0, allow_inf_nan=False)
    vibration: float = Field(ge=0, allow_inf_nan=False)
    runtime_hours: float = Field(ge=0, allow_inf_nan=False)
    source: Literal["SIMULATED"] = "SIMULATED"
    sensor_readings: list[Reading] = Field(default_factory=list, max_length=50)


class SensorConfig(Input):
    sensor_code: str = Field(min_length=1, max_length=64)
    component: str = Field(max_length=120)
    metric: str = Field(max_length=64)
    unit: str = Field(max_length=30)
    direction: Literal["high", "low"] = "high"
    baseline: float = Field(allow_inf_nan=False)
    warning_threshold: float = Field(allow_inf_nan=False)
    critical_threshold: float = Field(allow_inf_nan=False)
    weight: float = Field(ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def thresholds(self):
        a, b, c = self.baseline, self.warning_threshold, self.critical_threshold
        if not (a <= b < c if self.direction == "high" else a >= b > c):
            raise ValueError("threshold ordering invalid")
        return self


class RuleConfig(Input):
    sensors: list[SensorConfig] = Field(min_length=1, max_length=50)
    temperature_critical: float = Field(default=80, allow_inf_nan=False)
    vibration_critical: float = Field(default=8, ge=0, allow_inf_nan=False)
