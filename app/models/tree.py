from sqlalchemy import (
    Column,
    BigInteger,
    Integer,
    Numeric,
    String,
    Text,
    Float,
    DateTime,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID

from app.database.connection import Base


class Tree(Base):
    __tablename__ = "trees"

    __table_args__ = (
        UniqueConstraint(
            "crop_field_id",
            "local_number",
            name="uq_tree_crop_field_local_number",
        ),
    )

    id = Column(BigInteger, primary_key=True, index=True)

    client_uuid = Column(UUID(as_uuid=True),nullable=False, unique=True, index=True)

    code = Column(String(100), nullable=False)

    crop_field_id = Column(
        BigInteger,
        ForeignKey("crop_fields.id"),
        nullable=False,
        index=True,
    )

    local_number = Column(Integer, nullable=False)

    description = Column(String(100), nullable=True)

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    location_accuracy = Column(
        Numeric(10, 3),
        nullable=True,
    )

    reference_image_id = Column(
        BigInteger,
        ForeignKey("images_metadata.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_by_user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )