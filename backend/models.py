from sqlalchemy import Column, Integer, String, Float, DateTime
from sqlalchemy.sql import func
from database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime

class Claim(Base):
    __tablename__ = "claims"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=True, index=True)
    status = Column(String(30), nullable=False, default="PENDING")
    rejection_reason = Column(String(5000))
    reviewed_at = Column(DateTime(timezone=True))
    reviewed_by = Column(Integer, nullable=True)
    document_path = Column(String(500))

    submitted_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    image_path = Column(String(500))
    claim_text = Column(String(5000))

    # AI detected information
    damage_type = Column(String(100))
    severity = Column(String(50))
    location = Column(String(100))

    # Information extracted from claim text
    claimed_damage = Column(String(100))
    claimed_severity = Column(String(50))
    claimed_location = Column(String(100))

    # Fraud analysis
    fraud_label = Column(String(50))
    risk_score = Column(Integer)
    mismatch_reasons = Column(String(5000))
    similarity_score = Column(Float)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)

    name = Column(
        String(150),
        nullable=False
    )
    email = Column(String(255), unique=True, nullable=True, index=True)
    role = Column(String(30), nullable=False, default="user")

    number_plate = Column(
        String(20),
        unique=True,
        nullable=False,
        index=True
    )

    password_hash = Column(
        String(255),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )