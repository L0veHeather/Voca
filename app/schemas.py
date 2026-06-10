from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class CodeUpsert(BaseModel):
    repository: str = Field(min_length=1, max_length=191)
    path: str = Field(min_length=1, max_length=512)
    language: str = Field(default="text", max_length=64)
    content: str = Field(min_length=1)
