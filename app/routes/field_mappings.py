from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.crop_field import CropField
from app.models.field_mapping import FieldMapping
from app.schemas.field_mapping import (
    FieldMappingCreate,
    FieldMappingResponse,
)

from app.services import auth

router = APIRouter(
    prefix="/field-mappings",
    tags=["Field Mappings"],
)


@router.post(
    "/create",
    response_model=FieldMappingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_field_mapping(
    payload: FieldMappingCreate,
    email: str = Depends(auth.verify_token),
    db: Session = Depends(get_db),
):
    # Si el escritorio reintenta con el mismo UUID,
    # devuelve el registro existente y evita duplicarlo.
    existing = db.scalar(
        select(FieldMapping).where(
            FieldMapping.uuid_local == payload.uuid_local
        )
    )

    if existing is not None:
        if existing.field_id != payload.field_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "El uuid_local ya está asociado a otra parcela."
                ),
            )

        return existing

    # Verifica que la parcela exista.
    crop_field = db.get(CropField, payload.field_id)

    if crop_field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró la parcela indicada en field_id.",
        )

    # Evita reutilizar el identificador de almacenamiento.
    existing_mapping_id = db.scalar(
        select(FieldMapping.id).where(
            FieldMapping.storage_id == payload.storage_id
        )
    )

    if existing_mapping_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un mapeo con ese storage_id.",
        )

    field_mapping = FieldMapping(
        uuid_local=payload.uuid_local,
        storage_id=payload.storage_id,
        field_mapping_name=payload.field_mapping_name,
        flight_date=payload.flight_date,
        field_id=payload.field_id,
        status="REGISTERED",
        estimated_area =  payload.estimated_area,
        num_images = payload.num_images,
        num_detected_trees = payload.num_detected_trees,
        flight_altitude = payload.flight_altitude,
        average_gsd = payload.average_gsd
    )

    db.add(field_mapping)
    db.commit()
    db.refresh(field_mapping)

    return field_mapping


@router.get(
    "/crop-field/{field_id}",
    response_model=list[FieldMappingResponse],
)
def get_field_mappings_by_crop_field(
    field_id: int,
    db: Session = Depends(get_db),
):
    crop_field = db.query(CropField).filter(
        CropField.id == field_id
    ).first()

    if not crop_field:
        raise HTTPException(
            status_code=404,
            detail="Crop field not found",
        )

    mappings = (
        db.query(FieldMapping)
        .filter(FieldMapping.field_id == field_id)
        .order_by(
            FieldMapping.flight_date.desc(),
            FieldMapping.id.desc(),
        )
        .all()
    )

    return mappings