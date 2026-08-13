from database import SessionLocal
from models import Claim


db = SessionLocal()

claim = Claim(
    claim_text="Test accident claim",
    damage_type="dent",
    severity="low",
    location="rear",
    claimed_damage="dent",
    claimed_severity="low",
    claimed_location="rear",
    fraud_label="Genuine",
    risk_score=10,
    mismatch_reasons='["No contradictions detected"]',
    similarity_score=1.0,
    image_path="uploads/test.jpg"
)

db.add(claim)
db.commit()
db.refresh(claim)

print("TEST CLAIM CREATED - ID:", claim.id)

db.close()