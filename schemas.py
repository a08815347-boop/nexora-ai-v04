from pydantic import BaseModel, Field
from typing import Literal
class CreateProject(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=1000)
class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=5, max_length=12000)
    target: Literal["web", "game", "android", "system"] = "web"
class SaveFileRequest(BaseModel):
    path: str = Field(min_length=1, max_length=240)
    content: str = Field(max_length=300000)
class CheckRequest(BaseModel):
    use_docker: bool = False

class PlanRequest(BaseModel):
    prompt: str = Field(min_length=5, max_length=12000)
    target: Literal["web", "game", "android", "system"] = "web"

class AutoFixRequest(BaseModel):
    max_attempts: int = Field(default=2, ge=1, le=3)
