from pydantic import BaseModel, ConfigDict
from datetime import datetime


class APIKeyCreate(BaseModel):
    name: str


class APIKeyCreated(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    raw_key: str          
    prefix: str
    created_at: datetime


class APIKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    prefix: str
    active: bool
    created_at: datetime
    revoked_at: datetime | None