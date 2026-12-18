import logging

from sqlalchemy.orm import Session

from app.models.tree import Tree
from app.models.crop_field import CropField
from app.schemas.tree_sync import TreeSyncItem

logger = logging.getLogger(__name__)


class TreeSyncConflictError(Exception):
    pass


class UnknownCropFieldError(Exception):
    pass


def register_tree_metadata(
    db: Session,
    item: TreeSyncItem,
    user_id: int,
):
    # 1. Buscar si el árbol ya existe
    existing_tree = (
        db.query(Tree)
        .filter(Tree.client_uuid == item.client_uuid)
        .first()
    )

    if existing_tree:
        return {
            "id_tree": existing_tree.id,
            "sync_status": "DATA_SYNCED",
            "message": "El árbol ya estaba registrado.",
        }

    # 2. Buscar la parcela correspondiente
    crop_field = (
        db.query(CropField)
        .filter(CropField.field_code == item.field_code)
        .first()
    )

    if not crop_field:
        raise UnknownCropFieldError(
            f"No existe una parcela con código {item.field_code}."
        )

    # 3. Verificar número local dentro de la parcela
    existing_number = (
        db.query(Tree)
        .filter(
            Tree.crop_field_id == crop_field.id,
            Tree.local_number == item.local_number,
        )
        .first()
    )

    if existing_number:
        raise TreeSyncConflictError(
            "Ya existe un árbol con ese número en la parcela."
        )

    # 4. Registrar árbol
    tree = Tree(
        client_uuid=item.client_uuid,
        code=item.code,
        crop_field_id=crop_field.id,
        local_number=item.local_number,
        description=item.description,
        latitude=item.latitude,
        longitude=item.longitude,
        location_accuracy=item.location_accuracy,
        reference_image_id=None,
        created_by_user_id=user_id,
        created_at=item.created_at,
    )

    db.add(tree)
    db.commit()
    db.refresh(tree)

    return {
        "id_tree": tree.id,
        "sync_status": "DATA_SYNCED",
        "message": "Árbol registrado correctamente.",
    }