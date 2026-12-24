from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

STORAGE_ID_PATTERN = r"^[A-Za-z0-9_-][A-Za-z0-9._-]*$"


class FieldMappingCreate(BaseModel):
    uuid_local: UUID

    # Forma parte de la ruta en RustFS: sin "/" ni punto inicial
    storage_id: str = Field(min_length=1, max_length=100, pattern=STORAGE_ID_PATTERN)
    field_mapping_name: str = Field(min_length=1, max_length=100)
    flight_date: date
    field_id: int
    estimated_area: float
    num_images: int 
    num_detected_trees: int
    flight_altitude: float
    average_gsd: float


class FieldMappingResponse(BaseModel):
    id: int
    uuid_local: UUID
    storage_id: str
    field_mapping_name: str
    flight_date: date
    field_id: int
    status: str
    created_at: datetime
    updated_at: datetime
    estimated_area: float
    num_images: int 
    num_detected_trees: int
    flight_altitude: float
    average_gsd: float
    model_config = ConfigDict(from_attributes=True)
