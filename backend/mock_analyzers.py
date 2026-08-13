"""
TEMPORARY mock versions of the three analyzer functions.

These return data in the EXACT format Members 1, 2, and 3 agreed on
in the data contract. Once they hand you their real
image_analyzer.py / text_analyzer.py / fraud_detector.py files,
you delete this file and import their real functions instead.
Nothing else in the backend needs to change because the output
shape stays identical.
"""

import random


def analyze_image(image_path: str) -> dict:
    """Stand-in for Member 1's analyze_image(). Returns a random but
    contract-shaped result so you can test the pipeline end to end."""
    options = [
        {
            "damage_type": "dent",
            "severity": "low",
            "location": "rear",
            "confidence": 0.91,
            "image_embedding": [round(random.uniform(-1, 1), 3) for _ in range(512)],
        },
        {
            "damage_type": "broken",
            "severity": "high",
            "location": "front",
            "confidence": 0.85,
            "image_embedding": [round(random.uniform(-1, 1), 3) for _ in range(512)],
        },
    ]
    return random.choice(options)


def analyze_text(claim_text: str) -> dict:
    """Stand-in for Member 2's analyze_text()."""
    options = [
        {
            "claimed_damage": "collision",
            "claimed_severity": "high",
            "claimed_location": "front",
            "key_phrases": ["severe impact", "front collision", "total damage"],
            "text_embedding": [round(random.uniform(-1, 1), 3) for _ in range(768)],
        },
        {
            "claimed_damage": "dent",
            "claimed_severity": "low",
            "claimed_location": "rear",
            "key_phrases": ["minor dent", "rear bumper"],
            "text_embedding": [round(random.uniform(-1, 1), 3) for _ in range(768)],
        },
    ]
    return random.choice(options)


def extract_text_from_file(file_path: str) -> str:
    """Stand-in for Member 2's PDF/OCR extractor. Not needed until
    file uploads for claim text are wired up."""
    return "Mock extracted text from file."


def validate_claim(image_output: dict, text_output: dict) -> dict:
    """Stand-in for Member 3's validate_claim(). Does a simple real
    comparison of the mock outputs so the verdict actually reacts to
    the inputs, instead of being totally random."""
    reasons = []

    if image_output["severity"] != text_output["claimed_severity"]:
        reasons.append(
            f"Severity mismatch: image={image_output['severity']}, "
            f"claimed={text_output['claimed_severity']}"
        )
    if image_output["location"] != text_output["claimed_location"]:
        reasons.append(
            f"Location mismatch: image={image_output['location']}, "
            f"claimed={text_output['claimed_location']}"
        )
    if image_output["damage_type"] != text_output["claimed_damage"]:
        reasons.append(
            f"Type mismatch: image shows {image_output['damage_type']}, "
            f"{text_output['claimed_damage']} claimed"
        )

    if len(reasons) >= 2:
        fraud_label = "Fraudulent"
        risk_score = 80 + len(reasons) * 3
    elif len(reasons) == 1:
        fraud_label = "Suspicious"
        risk_score = 45 + len(reasons) * 10
    else:
        fraud_label = "Genuine"
        risk_score = 10

    return {
        "fraud_label": fraud_label,
        "risk_score": min(risk_score, 100),
        "similarity_score": round(1 - (len(reasons) * 0.25), 2),
        "mismatch_reasons": reasons if reasons else ["No contradictions detected"],
    }