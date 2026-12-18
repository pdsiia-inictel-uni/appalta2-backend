from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime
from typing import Optional, Literal


class TreeSyncItem(BaseModel):
    client_uuid: UUID
    code: str = Field(min_length=1, max_length=100)

    field_code: str = Field(min_length=1, max_length=100)
    local_number: int = Field(gt=0)

    description: Optional[str] = Field(default=None, max_length=100)

    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_accuracy: Optional[float] = None

    created_at: datetime


class TreesSyncRequest(BaseModel):
    trees: list[TreeSyncItem] = Field(min_length=1, max_length=50)


class TreeSyncItemResult(BaseModel):
    client_uuid: UUID
    id_tree: Optional[int] = None

    sync_status: Literal["DATA_SYNCED", "ERROR"]

    message: str


class TreesSyncResponse(BaseModel):
    total_received: int
    total_registered: int
    total_failed: int

    results: list[TreeSyncItemResult]