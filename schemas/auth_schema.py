from typing import Literal

from pydantic import BaseModel, Field


class SignupRequest(BaseModel):
    login_id: str
    password: str


class LoginRequest(BaseModel):
    login_id: str
    password: str


class LoginResponse(BaseModel):
    login_id: str
    token: str = Field(description="JWT")


Condition = Literal[
    "고혈압", "당뇨", "간질환", "신장질환", "위장질환", "천식", "심장질환", "갑상선질환"
]


class Profile(BaseModel):
    pregnant: bool = False
    conditions: list[Condition] = Field(default_factory=list)
    birth_year: int | None = Field(None, description="출생연도 예: 1958")
