from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MatchHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    resume_id: int
    job_description: str
    match_result: dict
    created_at: datetime