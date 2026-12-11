from sqlalchemy import Column, BigInteger, Integer, String, Text
from app.database.connection import Base


class LeafCondition(Base):
    __tablename__ = "leaf_conditions"

    id = Column(BigInteger, primary_key=True, index=True)

    id_class_model = Column(Integer, nullable=False)

    name = Column(Text, nullable=False)

    side_leaf = Column(String(10), nullable=False)

    pest_taxonomy = Column(Text, nullable=True)

    description = Column(Text, nullable=True)