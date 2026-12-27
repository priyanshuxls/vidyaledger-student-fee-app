from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

RoleType = Literal["admin", "owner", "accountant", "viewer"]
StudentStatus = Literal["ACTIVE", "GRADUATED", "SUSPENDED", "WITHDRAWN"]
EnrollmentStatus = Literal["ENROLLED", "COMPLETED", "DROPPED", "WAITLISTED"]
InvoiceStatus = Literal["PENDING", "PARTIAL", "PAID", "OVERDUE", "CANCELLED"]
PaymentMethod = Literal["UPI", "CARD", "BANK_TRANSFER", "CASH", "CHEQUE"]
PaymentStatus = Literal["SUCCESS", "FAILED", "REFUNDED"]
SchoolBoard = Literal["CBSE", "ICSE", "STATE_BOARD", "IB", "UNIVERSITY", "OTHER"]


class StaffInviteCreate(BaseModel):
    email: EmailStr
    role: Literal["accountant", "viewer"] = "accountant"
    schoolIds: List[str] = Field(min_length=1)


class SchoolCreate(BaseModel):
    schoolCode: str = Field(min_length=3, max_length=24, pattern=r"^[A-Z0-9-]+$")
    name: str = Field(min_length=2, max_length=160)
    board: SchoolBoard = "CBSE"
    affiliationNo: str = Field(default="", max_length=40)
    principalName: str = Field(default="", max_length=120)
    email: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=24)
    address: str = Field(default="", max_length=240)
    city: str = Field(default="", max_length=80)
    state: str = Field(default="", max_length=80)
    academicYear: str = Field(default="2026-27", max_length=16)
    seedSampleData: bool = True

    @field_validator("schoolCode", mode="before")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return str(v).strip().upper()


class SchoolUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    board: Optional[SchoolBoard] = None
    affiliationNo: Optional[str] = Field(default=None, max_length=40)
    principalName: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=24)
    address: Optional[str] = Field(default=None, max_length=240)
    city: Optional[str] = Field(default=None, max_length=80)
    state: Optional[str] = Field(default=None, max_length=80)
    academicYear: Optional[str] = Field(default=None, max_length=16)
    isActive: Optional[bool] = None


class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=16, pattern=r"^[A-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=120)
    headName: str = Field(default="", max_length=120)

    @field_validator("code", mode="before")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return str(v).strip().upper()


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    headName: Optional[str] = Field(default=None, max_length=120)
    isActive: Optional[bool] = None


class TermCreate(BaseModel):
    code: str = Field(min_length=2, max_length=24, pattern=r"^[A-Z0-9-]+$")
    name: str = Field(min_length=2, max_length=120)
    startDate: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    endDate: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    feeDueDate: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    isActive: bool = True

    @field_validator("code", mode="before")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return str(v).strip().upper()

    @field_validator("endDate")
    @classmethod
    def valid_range(cls, v: str, info) -> str:
        start = info.data.get("startDate")
        if start and v <= start:
            raise ValueError("endDate must be after startDate")
        return v


class TermUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    feeDueDate: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    isActive: Optional[bool] = None


class CourseCreate(BaseModel):
    courseCode: str = Field(min_length=2, max_length=24, pattern=r"^[A-Z0-9-]+$")
    title: str = Field(min_length=2, max_length=150)
    departmentId: str = Field(min_length=1, max_length=64)
    credits: int = Field(ge=1, le=12)
    tuitionFee: float = Field(ge=0, le=5000000)
    maxCapacity: int = Field(ge=1, le=500)

    @field_validator("courseCode", mode="before")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return str(v).strip().upper()


class CourseUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=150)
    credits: Optional[int] = Field(default=None, ge=1, le=12)
    tuitionFee: Optional[float] = Field(default=None, ge=0, le=5000000)
    maxCapacity: Optional[int] = Field(default=None, ge=1, le=500)
    isActive: Optional[bool] = None


class StudentCreate(BaseModel):
    studentCode: str = Field(min_length=3, max_length=24, pattern=r"^[A-Z0-9-]+$")
    fullName: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(default="", max_length=24)
    city: str = Field(default="", max_length=80)
    dob: str = Field(default="", max_length=10)
    departmentId: str = Field(min_length=1, max_length=64)
    status: StudentStatus = "ACTIVE"

    @field_validator("studentCode", mode="before")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return str(v).strip().upper()

    @field_validator("dob")
    @classmethod
    def validate_dob(cls, v: str) -> str:
        if v and len(v) != 10:
            raise ValueError("dob must be YYYY-MM-DD")
        return v


class StudentUpdate(BaseModel):
    fullName: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=24)
    city: Optional[str] = Field(default=None, max_length=80)
    departmentId: Optional[str] = Field(default=None, min_length=1, max_length=64)
    status: Optional[StudentStatus] = None


class EnrollmentCreate(BaseModel):
    studentId: str = Field(min_length=1, max_length=64)
    courseId: str = Field(min_length=1, max_length=64)
    termId: str = Field(min_length=1, max_length=64)
    discountAmount: float = Field(default=0.0, ge=0, le=5000000)
    taxRate: float = Field(default=0.0, ge=0, le=28)
    dueDate: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class EnrollmentUpdate(BaseModel):
    status: EnrollmentStatus


class InvoiceUpdate(BaseModel):
    discountAmount: Optional[float] = Field(default=None, ge=0, le=5000000)
    dueDate: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: Optional[Literal["CANCELLED", "PENDING"]] = None


class PaymentCreate(BaseModel):
    invoiceId: str = Field(min_length=1, max_length=64)
    amount: float = Field(gt=0, le=5000000)
    paymentMethod: PaymentMethod
    transactionRef: str = Field(default="", max_length=80)
    notes: str = Field(default="", max_length=300)


class PaymentRefund(BaseModel):
    notes: str = Field(default="Refund processed by staff", max_length=300)


class RoleUpdate(BaseModel):
    role: RoleType
    schoolIds: Optional[List[str]] = None
