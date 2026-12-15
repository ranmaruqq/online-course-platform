from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginData(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str
    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CourseCreate(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    category: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=10, max_length=5000)
    instructor: str = Field(min_length=2, max_length=120)
    duration_hours: int = Field(gt=0, le=1000)
    level: str = Field(default="Бастапқы", max_length=40)
    image_url: str | None = Field(default=None, max_length=500)
    is_published: bool = True


class CourseOut(CourseCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class EnrollmentOut(BaseModel):
    id: int
    status: str
    course: CourseOut
    model_config = ConfigDict(from_attributes=True)


class CourseApplicationCreate(BaseModel):
    course_id: int = Field(gt=0)
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=40)
    preferred_time: str = Field(min_length=2, max_length=120)
    message: str | None = Field(default=None, max_length=1000)


class CourseApplicationOut(BaseModel):
    id: int
    course_id: int
    full_name: str
    email: EmailStr
    phone: str
    preferred_time: str
    message: str | None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CourseApplicationReceipt(BaseModel):
    id: int
    email_notifications_configured: bool


class ApplicationStatusUpdate(BaseModel):
    status: str = Field(pattern="^(new|contacted|confirmed|cancelled)$")
