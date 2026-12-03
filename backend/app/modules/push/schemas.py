from typing import Literal

from pydantic import BaseModel, Field


class EnregistrerAppareilRequest(BaseModel):
    token: str = Field(..., min_length=20, max_length=512)
    plateforme: Literal["android", "ios", "web"]


class RetirerAppareilRequest(BaseModel):
    token: str = Field(..., min_length=20, max_length=512)
