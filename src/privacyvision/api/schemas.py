from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class EventIn(BaseModel):
    """Contrat strict : aucun champ libre, donc aucune donnée personnelle possible."""

    model_config = ConfigDict(extra="forbid")
    type: str = Field(pattern=r"^[a-z_]{3,32}$")
    camera_id: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")
    ts: float
    track_id: Optional[int] = None
    zone: Optional[str] = Field(default=None, max_length=64)
    line: Optional[str] = Field(default=None, max_length=64)
    duration_s: Optional[float] = None
    clip: Optional[str] = Field(default=None, max_length=128, pattern=r"^[A-Za-z0-9_.-]+$")


class UserIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,64}$")
    password: str = Field(min_length=12)
    role: str = Field(pattern=r"^(operator|security|dpo|admin)$")


class ExceptionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    camera_id: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")
    reason: str = Field(min_length=20, max_length=1000)
