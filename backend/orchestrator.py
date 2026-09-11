"""
orchestrator.py

Loads all models once at startup, then processes each insurance
claim through:

1. Image Analysis
2. Text Analysis
3. Fraud Detection
4. Database Storage
"""

import json
import os
import shutil
import uuid
import traceback

from models import Claim

# ============================================================
# MEMBER 1 - IMAGE ANALYSIS
# ============================================================

from image_analyzer import load_ensemble, analyze_image, generate_damage_heatmap


# ============================================================
# MEMBER 2 - TEXT ANALYSIS
# ============================================================

from text_analyzer import load_model as load_text_model, analyze_text


# ============================================================
# MEMBER 3 - FRAUD DETECTION
# ============================================================

from fraud_detector import FraudDetector


# ============================================================
# CONFIGURATION
# ============================================================

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

IMAGE_MODEL_PATHS = [
    "car_damage_v2.pt",
    "car_damage_v3.pt",
]

IMAGE_WEIGHTS = [
    0.4,
    0.6,
]


# ============================================================
# LOAD ALL MODELS ONCE AT STARTUP
# ============================================================

print("=" * 50)

print("Loading Member 1 - Image Model...")

_img_models, _img_weights, _img_projector, _img_device = load_ensemble(
    IMAGE_MODEL_PATHS,
    weights=IMAGE_WEIGHTS,
)

print("Member 1 ready.")


print("Loading Member 2 - Text Model...")

_txt_model, _txt_tokenizer, _txt_device = load_text_model()

print("Member 2 ready.")


print("Loading Member 3 - Fraud Detector...")

_fraud_detector = FraudDetector()

print("Member 3 ready.")

print("=" * 50)


# ============================================================
# SAVE UPLOADED FILE
# ============================================================

def save_uploaded_file(upload_file, folder=UPLOAD_DIR):
    """
    Save an uploaded file into the uploads directory.
    """

    ext = os.path.splitext(upload_file.filename)[1] or ".bin"

    filename = f"{uuid.uuid4().hex}{ext}"

    path = os.path.join(folder, filename)

    with open(path, "wb") as f:
        shutil.copyfileobj(upload_file.file, f)

    return path


# ============================================================
# PROCESS CLAIM
# ============================================================

def process_claim(image_path, db, extracted_text=None, claim=None):

    # ========================================================
    # STEP 1 - VALIDATE CLAIM TEXT
    # ========================================================

    if not extracted_text or not extracted_text.strip():
        raise ValueError("extracted_text is required")

    claim_text = extracted_text.strip()


    # ========================================================
    # STEP 2 - MEMBER 1: IMAGE ANALYSIS
    # ========================================================

    print("\n" + "=" * 50)
    print("STEP 1: Running image analysis...")
    print("=" * 50)

    image_result = analyze_image(
        image_path,
        _img_models,
        _img_projector,
        device=_img_device,
        ensemble_weights=_img_weights,
    )

    print("Image analysis completed.")
    print("Image result:", image_result)

    heatmap_filename = f"{os.path.splitext(os.path.basename(image_path))[0]}_heatmap.png"
    heatmap_path = os.path.join(UPLOAD_DIR, heatmap_filename)
    heatmap_target_label = image_result.get("damage_type")
    if heatmap_target_label == "none":
        heatmap_target_label = None

    generate_damage_heatmap(
        image_path=image_path,
        model_or_models=_img_models,
        output_path=heatmap_path,
        ensemble_weights=_img_weights,
        device=_img_device,
        target_label=heatmap_target_label,
    )
    image_result["heatmap_path"] = heatmap_path


    # ========================================================
    # STEP 3 - MEMBER 2: TEXT ANALYSIS
    # ========================================================

    print("\n" + "=" * 50)
    print("STEP 2: Running text analysis...")
    print("=" * 50)

    text_result = analyze_text(
        claim_text,
        model=_txt_model,
        tokenizer=_txt_tokenizer,
        device=_txt_device,
    )

    print("Text analysis completed.")
    print("Text result:", text_result)


    # ========================================================
    # STEP 4 - MEMBER 3: FRAUD DETECTION
    # ========================================================

    print("\n" + "=" * 50)
    print("STEP 3: Running fraud detection...")
    print("=" * 50)

    try:

        fraud_result = _fraud_detector.validate_claim(
            image_result,
            text_result,
            image_path,
            claim_text,
        )

        print("Fraud detection completed.")
        print("Fraud result:", fraud_result)

    except Exception as e:

        print("\n" + "=" * 70)
        print("FRAUD DETECTOR ERROR")
        print("=" * 70)

        print("Error type:", type(e).__name__)
        print("Error message:", str(e))

        print("\nFull traceback:")

        traceback.print_exc()

        print("=" * 70 + "\n")

        raise


    # ========================================================
    # STEP 5 - SAVE CLAIM TO DATABASE
    # ========================================================

    print("\n" + "=" * 50)
    print("STEP 4: Saving claim to database...")
    print("=" * 50)

    if claim is None:
        claim = Claim(image_path=image_path, claim_text=claim_text)
        db.add(claim)

    claim.image_path = image_path
    claim.claim_text = claim_text
    claim.damage_type = image_result.get("damage_type")
    claim.severity = image_result.get("severity")
    claim.location = image_result.get("location")
    claim.claimed_damage = text_result.get("claimed_damage")
    claim.claimed_severity = text_result.get("claimed_severity")
    claim.claimed_location = text_result.get("claimed_location")
    claim.fraud_label = fraud_result.get("fraud_label")
    claim.risk_score = fraud_result.get("risk_score")
    claim.mismatch_reasons = json.dumps(fraud_result.get("mismatch_reasons", []))
    claim.similarity_score = fraud_result.get("similarity_score")

    db.commit()

    db.refresh(claim)

    print("Claim saved successfully.")
    print("Claim ID:", claim.id)


    # ========================================================
    # STEP 6 - RETURN RESULT TO FASTAPI
    # ========================================================

    return {
        "claim_id": claim.id,
        "stored_image_path": image_path,

        "image_analysis": {
            k: v
            for k, v in image_result.items()
            if k not in (
                "image_embedding",
                "_raw_label_probs",
            )
        },

        "text_analysis": {
            k: v
            for k, v in text_result.items()
            if k != "text_embedding"
        },

        "fraud_result": fraud_result,
    }