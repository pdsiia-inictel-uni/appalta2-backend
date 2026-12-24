
import logging

from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from sqlalchemy.orm import Session

from app.database.connection import get_db



from app.models.user import User
from app.schemas.diagnosis_sync import (
    DiagnosesSyncRequest,
    DiagnosesSyncResponse,
    DiagnosisSyncStatusResponse,
)

from app.schemas.tree_sync import TreeSyncItemResult, TreesSyncRequest, TreesSyncResponse
from app.services.auth import get_current_user

from app.services.diagnosis_sync import (
    register_diagnosis_metadata,
    SyncConflictError,
    UnknownModelClassError,
)



from app.models.image_metadata import ImageMetadata
from app.models.diagnosis import Diagnosis
from app.services.tree_sync_service import TreeSyncConflictError, UnknownCropFieldError, register_tree_metadata

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/diagnoses",
    tags=["Diagnoses"]
)


def _error_result(item, message: str):
    return {
        "diagnosis_client_uuid": item.diagnosis_client_uuid,
        "image_client_uuid": item.image_metadata.image_client_uuid,
        "sync_status": "ERROR",
        "image_status": "UNKNOWN",
        "id_diagnosis": None,
        "id_image": None,
        "message": message,
    }

@router.post(
    "/sync/metadata",
    response_model=DiagnosesSyncResponse,
    status_code=status.HTTP_200_OK,
    summary="Registrar metadatos de diagnósticos",
)
def sync_diagnoses_metadata(
    request: DiagnosesSyncRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = []
    for item in request.diagnoses:
        try:
            result = register_diagnosis_metadata(
                db=db,
                item=item,
                user_id=current_user.id,
            )
        except (SyncConflictError, UnknownModelClassError) as exc:
            result = _error_result(item, str(exc))

        except Exception:
            db.rollback()

            logger.exception(
                "ERROR AL REGISTRAR METADATOS - diagnosis_uuid=%s",
                item.diagnosis_client_uuid
            )

            # No enviar detalles internos de PostgreSQL al cliente.
            result = _error_result(
                item,
                "Error interno al registrar los metadatos. Intenta nuevamente.",
            )
        results.append(result)

    registered = sum(1 for r in results if r["sync_status"] in ("DATA_SYNCED", "SYNCED"))
    return {
        "total_received": len(request.diagnoses),
        "total_registered": registered,
        "total_failed": len(results) - registered,
        "results": results,
    }


@router.get(
    "/{diagnosis_client_uuid}/sync-status",
    response_model=DiagnosisSyncStatusResponse,
    summary="Consultar el estado de sincronización de un diagnóstico",
)
def get_diagnosis_sync_status(
    diagnosis_client_uuid: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    diagnosis = (
        db.query(Diagnosis)
        .filter(
            Diagnosis.client_uuid == diagnosis_client_uuid,
            Diagnosis.id_user == current_user.id,
        )
        .first()
    )
    if diagnosis is None:
        raise HTTPException(status_code=404, detail="No se encontró el diagnóstico.")

    image = db.query(ImageMetadata).filter(ImageMetadata.id == diagnosis.id_image).first()
    if image is None:
        raise HTTPException(status_code=500, detail="El diagnóstico no tiene una imagen asociada válida.")

    pending_items = []
    if image.optimized_status != "UPLOADED":
        pending_items.append("optimized_image")
    return {
        "diagnosis_client_uuid": diagnosis.client_uuid,
        "image_client_uuid": image.client_uuid,
        "sync_status": diagnosis.sync_status,
        "metadata_status": "REGISTERED",
        "optimized_image_status": image.optimized_status,
        "original_image_status": image.original_status,
        "is_fully_synced": diagnosis.sync_status == "SYNCED",
        "pending_items": pending_items,
    }


@router.post(
    "/sync/trees/metadata",
    response_model=TreesSyncResponse,
    status_code=status.HTTP_200_OK,
    summary="Registrar metadatos de árboles",
)
def sync_trees_metadata(
    request: TreesSyncRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = []

    for item in request.trees:
        try:
            result = register_tree_metadata(
                db=db,
                item=item,
                user_id=current_user.id,
            )

            results.append(
                TreeSyncItemResult(
                    client_uuid=item.client_uuid,
                    id_tree=result["id_tree"],
                    sync_status=result["sync_status"],
                    message=result["message"],
                )
            )

        except (UnknownCropFieldError, TreeSyncConflictError) as exc:
            results.append(
                TreeSyncItemResult(
                    client_uuid=item.client_uuid,
                    sync_status="ERROR",
                    message=str(exc),
                )
            )

        except Exception:
            db.rollback()

            logger.exception(
                "Error registrando árbol client_uuid=%s",
                item.client_uuid,
            )

            results.append(
                TreeSyncItemResult(
                    client_uuid=item.client_uuid,
                    sync_status="ERROR",
                    message="Error interno al registrar el árbol.",
                )
            )

    registered = sum(
        1 for result in results
        if result.sync_status == "DATA_SYNCED"
    )

    return TreesSyncResponse(
        total_received=len(request.trees),
        total_registered=registered,
        total_failed=len(results) - registered,
        results=results,
    )