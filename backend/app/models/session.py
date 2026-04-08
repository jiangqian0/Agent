from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class Session(BaseModel):
    id: str
    user_id: Optional[str] = None
    start_time: int
    end_time: Optional[int] = None
    summary: Optional[str] = None
    task_count: int = 0
    success_count: int = 0
    is_processed: bool = False


class SessionCreate(BaseModel):
    user_id: Optional[str] = None


class SessionResponse(BaseModel):
    id: str
    user_id: Optional[str] = None
    start_time: int
    messages: List[dict] = []


class SessionListResponse(BaseModel):
    sessions: List[Session]
    total: int
