from datetime import datetime
from typing import Optional, Literal
from uuid import UUID

from pydantic import BaseModel, Field

class ImageMetadataSyncItem(BaseModel):
    image_client_uuid: UUID
    captured_at: datetime

    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_accuracy: Optional[float] = None

    location_source: Optional[
        Literal["device_gps", "image_exif", "manual"]
    ] = None


class DetectedLeafConditionSyncItem(BaseModel):
    id_class_model: int

    probability: float = Field(
        ge=0,
        le=1
    )


class DiagnosisSyncItem(BaseModel):
    diagnosis_client_uuid: UUID
    created_date: datetime
    tree_client_uuid: Optional[UUID] = None
    side_leaf: Literal["haz", "enves"]
    detected_leaf_conditions: list[DetectedLeafConditionSyncItem] = Field(
        default_factory=list,
        max_length=100
    )

    image_metadata: ImageMetadataSyncItem


class DiagnosesSyncRequest(BaseModel):
    diagnoses: list[DiagnosisSyncItem] = Field(
        min_length=1,
        max_length=5
    )


class DiagnosisDataSyncItemResult(BaseModel):
    diagnosis_client_uuid: UUID
    image_client_uuid: UUID

    sync_status: Literal["DATA_SYNCED", "SYNCED", "ERROR"]
    image_status: Literal["PENDING", "UPLOADED", "UNKNOWN"] = "UNKNOWN"

    id_diagnosis: int | None = None
    id_image: int | None = None

    message: str

class DiagnosesSyncResponse(BaseModel):
    total_received: int
    total_registered: int
    total_failed: int
    results: list[DiagnosisDataSyncItemResult]


class OptimizedImageUploadResponse(BaseModel):
    image_client_uuid: UUID
    image_status: Literal["UPLOADED"]
    diagnosis_status: Literal["SYNCED"]
    id_image: int
    id_diagnosis: int
    storage_path: str
    message: str


class DiagnosisSyncStatusResponse(BaseModel):
    diagnosis_client_uuid: UUID
    image_client_uuid: UUID
    sync_status: Literal["DATA_SYNCED", "SYNCED", "ERROR"]
    metadata_status: Literal["REGISTERED"]
    optimized_image_status: Literal["PENDING", "UPLOADED"]
    original_image_status: Literal["NOT_UPLOADED", "PENDING", "UPLOADED"]
    is_fully_synced: bool
    pending_items: list[str]


class OptimizedImageBatchItemResult(BaseModel):
    image_client_uuid: UUID
    status: Literal["UPLOADED", "ERROR"]
    diagnosis_status: Literal["SYNCED", "METADATA_SYNCED", "UNKNOWN"]
    id_image: int | None = None
    id_diagnosis: int | None = None
    storage_path: str | None = None
    message: str


class OptimizedImageBatchResponse(BaseModel):
    total_received: int
    total_uploaded: int
    total_failed: int
    results: list[OptimizedImageBatchItemResult]

