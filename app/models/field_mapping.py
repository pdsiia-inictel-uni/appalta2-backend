from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    ForeignKey,
    String,
    func,
    Float,
    Integer
)
from sqlalchemy.dialects.postgresql import UUID

from app.database.connection import Base


class FieldMapping(Base):
    __tablename__ = "field_mappings"

    id = Column(BigInteger, primary_key=True, index=True)

    uuid_local = Column(UUID(as_uuid=True), nullable=False, unique=True)

    storage_id = Column(String(100), nullable=False, unique=True)
    field_mapping_name = Column(String(100), nullable=False)

    flight_date = Column(Date, nullable=False)
    field_id = Column(
        BigInteger,
        ForeignKey("crop_fields.id"),
        nullable=False,
    )

    status = Column(
        String(20),
        nullable=False,
        default="REGISTERED",
        server_default="REGISTERED",
    )

     # Información del procesamiento
    estimated_area = Column(
        Float,
        nullable=True,
    )

    num_images = Column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    num_detected_trees = Column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    # Información del vuelo
    flight_altitude = Column(
        Float,
        nullable=True,
    )

    average_gsd = Column(
        Float,
        nullable=True,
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

    