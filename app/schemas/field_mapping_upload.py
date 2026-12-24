from typing import Literal

from pydantic import BaseModel, Field


class UploadFileRequest(BaseModel):
    name: Literal[
        "mosaic_rgb_cog.tif",
        "trees_ndvi.geojson",
    ]


class UploadUrlsRequest(BaseModel):
    files: list[UploadFileRequest] = Field(min_length=1, max_length=10)


class UploadUrlResponse(BaseModel):
    name: str
    object_key: str
    upload_url: str
    expires_in: int


class UploadUrlsResponse(BaseModel):
    files: list[UploadUrlResponse]


class UploadCompleteResponse(BaseModel):
    storage_id: str
    status: str
    uploaded_files: list[str]