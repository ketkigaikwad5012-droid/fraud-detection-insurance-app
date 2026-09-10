from typing import Optional

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    number_plate: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=128)


class RegisterResponse(BaseModel):
    message: str
    user_id: int
    name: str
    number_plate: str


class LoginRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    number_plate: Optional[str] = Field(default=None, min_length=3, max_length=20)
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    message: str
    user_id: int
    name: str
    number_plate: str