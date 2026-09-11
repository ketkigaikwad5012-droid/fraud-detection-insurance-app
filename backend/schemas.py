from typing import Optional

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    number_plate: Optional[str] = Field(default=None, min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    email: Optional[str] = None
    role: str = Field(default="user", pattern="^(user|company)$")


class RegisterResponse(BaseModel):
    message: str
    user_id: int
    name: str
    number_plate: Optional[str] = None
    email: Optional[str] = None
    role: str = "user"
    access_token: Optional[str] = None


class LoginRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    number_plate: Optional[str] = Field(default=None, min_length=3, max_length=20)
    password: str = Field(min_length=1, max_length=128)
    email: Optional[str] = None
    role: str = Field(default="user", pattern="^(user|company)$")


class LoginResponse(BaseModel):
    message: str
    user_id: int
    name: str
    number_plate: str
    email: Optional[str] = None
    role: str = "user"
    access_token: Optional[str] = None