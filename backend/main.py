import json
import os
import uuid

from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException, Request, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import engine, Base, get_db, ensure_schema
from models import Claim, User
from schemas import RegisterRequest, RegisterResponse, LoginRequest, LoginResponse
from orchestrator import process_claim, save_uploaded_file
from auth import hash_password, verify_password, create_access_token, decode_access_token
from pdf_ocr import extract_pdf_text
from datetime import datetime, timezone


Base.metadata.create_all(bind=engine)
ensure_schema()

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

def _current_identity(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        return decode_access_token(authorization.split(" ", 1)[1])
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

def _require_role(identity: dict, role: str):
    if identity.get("role") != role:
        raise HTTPException(status_code=403, detail="This action is restricted to insurance companies.")


# =========================================================
# AUTHENTICATION
# =========================================================

@app.post("/register", response_model=RegisterResponse)
def register_user(user_data: RegisterRequest, db: Session = Depends(get_db)):
    if user_data.role == "user" and not user_data.number_plate:
        raise HTTPException(status_code=422, detail="A vehicle number plate is required.")

    # Keep the legacy non-null/unique database column compatible for companies;
    # company users authenticate by name or email and never see this value.
    number_plate = (
        user_data.number_plate.upper().replace(" ", "")
        if user_data.number_plate
        else f"COMPANY-{uuid.uuid4().hex[:12].upper()}"
    )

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
        password_hash=hashed_password,
        email=user_data.email.strip().lower() if user_data.email else None,
        role=user_data.role,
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
        ,"email": new_user.email,
        "role": new_user.role,
        "access_token": create_access_token(new_user.id, new_user.role),
    }


@app.post("/login", response_model=LoginResponse)
def login_user(login_data: LoginRequest, db: Session = Depends(get_db)):
    login_name = login_data.name.strip() if login_data.name else None
    login_plate = login_data.number_plate.upper().replace(" ", "") if login_data.number_plate else None

    user = None
    if login_name:
        user = (
            db.query(User)
            .filter(User.name.ilike(login_name), User.role == login_data.role)
            .first()
        )
    if not user and login_plate:
        user = (
            db.query(User)
            .filter(User.number_plate == login_plate, User.role == login_data.role)
            .first()
        )
    if not user and login_data.email:
        user = db.query(User).filter(
            User.email.ilike(login_data.email.strip()),
            User.role == login_data.role,
        ).first()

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
        ,"email": user.email,
        "role": user.role,
        "access_token": create_access_token(user.id, user.role),
    }


# =========================================================
# CLAIM ENDPOINTS
# =========================================================

@app.post("/submit-claim")
async def submit_claim(
    request: Request,
    image: UploadFile = File(...),
    extracted_text: str = Form(default=""),
    document: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    identity: dict = Depends(_current_identity),
):
    if identity["role"] != "user":
        raise HTTPException(status_code=403, detail="Only insurance customers can submit claims.")
    try:
        image_path = save_uploaded_file(image)
        document_path = None
        if document is not None:
            os.makedirs("uploads", exist_ok=True)
            document_path = os.path.join("uploads", os.path.basename(document.filename or "document.pdf"))
            with open(document_path, "wb") as target:
                target.write(await document.read())
            extracted_text = extract_pdf_text(document_path)
        if not extracted_text.strip():
            raise HTTPException(
                status_code=422,
                detail="The uploaded PDF did not contain readable claim text.",
            )
        claim = Claim(
            image_path=image_path,
            claim_text=extracted_text.strip(),
            user_id=identity["user_id"],
            document_path=document_path,
            status="PENDING",
        )
        db.add(claim)
        db.commit()
        db.refresh(claim)
        return {"claim_id": claim.id, "status": claim.status}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")


@app.get("/claims")
def list_claims(db: Session = Depends(get_db), identity: dict = Depends(_current_identity)):
    query = db.query(Claim)
    if identity["role"] == "user":
        query = query.filter(Claim.user_id == identity["user_id"])
    claims = query.order_by(Claim.submitted_at.desc()).all()
    return [
        {
            "id": claim.id,
            "submitted_at": claim.submitted_at,
            "fraud_label": claim.fraud_label or "Pending",
            "risk_score": claim.risk_score or 0,
            "damage_type": claim.damage_type,
            "severity": claim.severity,
            "claimed_damage": claim.claimed_damage,
            "claimed_severity": claim.claimed_severity,
            "status": claim.status,
            "rejection_reason": claim.rejection_reason,
        }
        for claim in claims
    ]


@app.get("/claims/{claim_id}")
def get_claim(claim_id: int, request: Request, db: Session = Depends(get_db), identity: dict = Depends(_current_identity)):
    claim = db.query(Claim).filter(Claim.id == claim_id).first()

    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if identity["role"] == "user" and claim.user_id != identity["user_id"]:
        raise HTTPException(status_code=403, detail="You can only access your own claims.")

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
        "status": claim.status,
        "rejection_reason": claim.rejection_reason,
        "reviewed_at": claim.reviewed_at,
        "document_url": str(request.url_for("uploads-static", path=os.path.basename(claim.document_path))) if claim.document_path else None,
        "user_name": db.query(User.name).filter(User.id == claim.user_id).scalar(),
    }


@app.post("/claims/{claim_id}/analyze")
def analyze_claim(
    claim_id: int,
    request: Request,
    db: Session = Depends(get_db),
    identity: dict = Depends(_current_identity),
):
    _require_role(identity, "company")
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if not claim.image_path or not claim.claim_text:
        raise HTTPException(status_code=422, detail="Claim files are incomplete.")

    try:
        result = process_claim(claim.image_path, db, claim.claim_text, claim=claim)
        claim.status = "PENDING"
        db.commit()
        stored_image_path = result.pop("stored_image_path", claim.image_path)
        result["image_analysis"].update(
            _build_upload_urls(request, stored_image_path)
        )
        return result
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc


@app.delete("/claims/{claim_id}")
def delete_claim(claim_id: int, db: Session = Depends(get_db), identity: dict = Depends(_current_identity)):
    claim = db.query(Claim).filter(Claim.id == claim_id).first()

    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if identity["role"] == "user" and claim.user_id != identity["user_id"]:
        raise HTTPException(status_code=403, detail="You can only delete your own claims.")

    db.delete(claim)
    db.commit()
    return {"detail": f"Claim {claim_id} deleted"}

@app.post("/claims/{claim_id}/approve")
def approve_claim(claim_id: int, db: Session = Depends(get_db), identity: dict = Depends(_current_identity)):
    _require_role(identity, "company")
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if not claim.fraud_label:
        raise HTTPException(status_code=409, detail="Analyze the claim before approving it.")
    claim.status = "APPROVED"
    claim.rejection_reason = None
    claim.reviewed_at = datetime.now(timezone.utc)
    claim.reviewed_by = identity["user_id"]
    db.commit()
    return {"status": claim.status, "claim_id": claim.id}

@app.post("/claims/{claim_id}/reject")
def reject_claim(claim_id: int, reason: str = Form(...), db: Session = Depends(get_db), identity: dict = Depends(_current_identity)):
    _require_role(identity, "company")
    if not reason.strip():
        raise HTTPException(status_code=400, detail="A rejection reason is required.")
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if not claim.fraud_label:
        raise HTTPException(status_code=409, detail="Analyze the claim before rejecting it.")
    claim.status = "REJECTED"
    claim.rejection_reason = reason.strip()
    claim.reviewed_at = datetime.now(timezone.utc)
    claim.reviewed_by = identity["user_id"]
    db.commit()
    return {"status": claim.status, "claim_id": claim.id}