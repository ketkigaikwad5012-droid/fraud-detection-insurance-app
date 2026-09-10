import json
import os

from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import engine, Base, get_db
from models import Claim, User
from schemas import RegisterRequest, RegisterResponse, LoginRequest, LoginResponse
from orchestrator import process_claim, save_uploaded_file
from auth import hash_password, verify_password


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Insurance Claim Fraud Detection API",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads-static")


def _build_upload_urls(request: Request, image_path: str) -> dict:
    if not image_path:
        return {}

    image_name = os.path.basename(image_path)
    image_url = str(request.url_for("uploads-static", path=image_name))

    heatmap_name = f"{os.path.splitext(image_name)[0]}_heatmap.png"
    heatmap_path = os.path.join("uploads", heatmap_name)
    heatmap_url = (
        str(request.url_for("uploads-static", path=heatmap_name))
        if os.path.exists(heatmap_path)
        else None
    )

    return {
        "image_url": image_url,
        "heatmap_url": heatmap_url,
    }


# =========================================================
# AUTHENTICATION
# =========================================================

@app.post("/register", response_model=RegisterResponse)
def register_user(user_data: RegisterRequest, db: Session = Depends(get_db)):
    number_plate = user_data.number_plate.upper().replace(" ", "")

    existing_user = (
        db.query(User)
        .filter(User.number_plate == number_plate)
        .first()
    )
    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="This number plate is already registered."
        )

    hashed_password = hash_password(user_data.password)

    new_user = User(
        name=user_data.name.strip(),
        number_plate=number_plate,
        password_hash=hashed_password
    )
    db.add(new_user)

    try:
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This number plate is already registered."
        )

    return {
        "message": "Registration successful",
        "user_id": new_user.id,
        "name": new_user.name,
        "number_plate": new_user.number_plate
    }


@app.post("/login", response_model=LoginResponse)
def login_user(login_data: LoginRequest, db: Session = Depends(get_db)):
    login_name = login_data.name.strip() if login_data.name else None
    login_plate = login_data.number_plate.upper().replace(" ", "") if login_data.number_plate else None

    user = None
    if login_name:
        user = (
            db.query(User)
            .filter(User.name.ilike(login_name))
            .first()
        )
    if not user and login_plate:
        user = (
            db.query(User)
            .filter(User.number_plate == login_plate)
            .first()
        )

    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid name or password."
        )

    return {
        "message": "Login successful",
        "user_id": user.id,
        "name": user.name,
        "number_plate": user.number_plate
    }


# =========================================================
# CLAIM ENDPOINTS
# =========================================================

@app.post("/submit-claim")
async def submit_claim(
    request: Request,
    image: UploadFile = File(...),
    extracted_text: str = Form(...),
    db: Session = Depends(get_db),
):
    try:
        image_path = save_uploaded_file(image)
        result     = process_claim(image_path, db, extracted_text=extracted_text)
        stored_image_path = result.pop("stored_image_path", None)
        if stored_image_path and "image_analysis" in result:
            result["image_analysis"].update(
                _build_upload_urls(request, stored_image_path)
            )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")


@app.get("/claims")
def list_claims(db: Session = Depends(get_db)):
    claims = db.query(Claim).order_by(Claim.submitted_at.desc()).all()
    return [
        {
            "id": claim.id,
            "submitted_at": claim.submitted_at,
            "fraud_label": claim.fraud_label,
            "risk_score": claim.risk_score,
            "damage_type": claim.damage_type,
            "severity": claim.severity,
            "claimed_damage": claim.claimed_damage,
            "claimed_severity": claim.claimed_severity,
        }
        for claim in claims
    ]


@app.get("/claims/{claim_id}")
def get_claim(claim_id: int, request: Request, db: Session = Depends(get_db)):
    claim = db.query(Claim).filter(Claim.id == claim_id).first()

    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    try:
        mismatch_reasons = json.loads(claim.mismatch_reasons) if claim.mismatch_reasons else []
    except (json.JSONDecodeError, TypeError):
        mismatch_reasons = []

    upload_urls = _build_upload_urls(request, claim.image_path)

    return {
        "id": claim.id,
        "submitted_at": claim.submitted_at,
        "image_path": claim.image_path,
        "image_url": upload_urls.get("image_url"),
        "heatmap_url": upload_urls.get("heatmap_url"),
        "claim_text": claim.claim_text,
        "damage_type": claim.damage_type,
        "severity": claim.severity,
        "location": claim.location,
        "claimed_damage": claim.claimed_damage,
        "claimed_severity": claim.claimed_severity,
        "claimed_location": claim.claimed_location,
        "fraud_label": claim.fraud_label,
        "risk_score": claim.risk_score,
        "mismatch_reasons": mismatch_reasons,
        "similarity_score": claim.similarity_score,
    }


@app.delete("/claims/{claim_id}")
def delete_claim(claim_id: int, db: Session = Depends(get_db)):
    claim = db.query(Claim).filter(Claim.id == claim_id).first()

    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    db.delete(claim)
    db.commit()
    return {"detail": f"Claim {claim_id} deleted"}