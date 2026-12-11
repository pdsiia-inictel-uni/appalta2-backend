from sqlalchemy import Column, BigInteger, Text, ForeignKey
from app.database.connection import Base

class GeneralRecommendation(Base):
    __tablename__ = "general_recomendations"

    id = Column(BigInteger, primary_key=True, index=True)

    id_condition = Column(
        BigInteger,
        ForeignKey("leaf_conditions.id", ondelete="CASCADE"),
        nullable=False
    )

    title_recommendation = Column(Text, nullable=True)

    recommendation = Column(Text, nullable=True)