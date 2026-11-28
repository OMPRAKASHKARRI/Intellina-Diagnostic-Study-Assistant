from typing import Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=72)


class LoginIn(BaseModel):
    email: str
    password: str


class ProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    current_password: Optional[str] = None
    new_password: Optional[str] = Field(default=None, min_length=6, max_length=72)


class ExtractIn(BaseModel):
    document_id: Optional[int] = None


class SearchIn(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    k: int = Field(default=4, ge=1, le=5)


class QuizGenerateIn(BaseModel):
    topic_id: int
    num_mcq: int = Field(default=4, ge=0, le=10)
    num_short: int = Field(default=1, ge=0, le=5)

    @field_validator("num_short")
    @classmethod
    def at_least_one(cls, v, info):
        if v + info.data.get("num_mcq", 0) < 1:
            raise ValueError("Request at least one question")
        return v


class QuizSubmitIn(BaseModel):
    quiz_id: int
    answers: Dict[str, str] = Field(default_factory=dict)  # question_id -> answer


class RevisionGenerateIn(BaseModel):
    days: int = Field(ge=1, le=365)
    hours_per_day: float = Field(ge=0.5, le=16)


class TaskUpdate(BaseModel):
    completed: bool


class TutorChatIn(BaseModel):
    message: str = Field(min_length=2, max_length=1000)
    topic_id: Optional[int] = None
