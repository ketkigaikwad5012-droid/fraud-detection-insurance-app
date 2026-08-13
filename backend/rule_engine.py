"""
rule_engine.py
Explicit rule-based fraud detection using structured outputs
from Member 1 (image) and Member 2 (text).
"""

SEVERITY_RANK = {"low": 0, "medium": 1, "high": 2, "total": 3}


def apply_fraud_rules(image_output: dict, text_output: dict) -> dict:
    """
    Compares structured image and text outputs and returns
    a list of flag strings and a rule_score 0-100.
    """
    flags = []

    img_severity  = image_output.get("severity", "low")
    txt_severity  = text_output.get("claimed_severity", "low")
    img_location  = image_output.get("location", "front")
    txt_location  = text_output.get("claimed_location", "front")
    img_damage    = image_output.get("damage_type", "none")
    txt_damage    = text_output.get("claimed_damage", "none")

    # Rule 1 — severity mismatch
    img_rank = SEVERITY_RANK.get(img_severity, 0)
    txt_rank = SEVERITY_RANK.get(txt_severity, 0)
    if txt_rank - img_rank >= 2:
        flags.append(
            f"Severity mismatch: image={img_severity}, claimed={txt_severity}"
        )
    elif txt_rank > img_rank:
        flags.append(
            f"Severity exaggeration: image={img_severity}, claimed={txt_severity}"
        )

    # Rule 2 — location mismatch
    if img_location != txt_location:
        flags.append(
            f"Location mismatch: image={img_location}, claimed={txt_location}"
        )

    # Rule 3 — damage type mismatch
    minor_damage = {"scratch", "dent"}
    major_claim  = {"collision", "flood", "fire", "total_loss"}

    if img_damage in minor_damage and txt_damage in major_claim:
        flags.append(
            f"Type mismatch: image shows {img_damage}, "
            f"{txt_damage} claimed"
        )
    elif img_damage == "none":
        flags.append("No damage visible in image but claim filed")

    # Rule 4 — no damage + high severity
    if img_damage == "none" and txt_rank >= 2:
        flags.append(
            "Critical: no visible damage but high severity claimed"
        )

    # rule_score: 0-100 based on number and severity of flags
    if len(flags) == 0:
        rule_score = 0
    elif len(flags) == 1:
        rule_score = 35
    elif len(flags) == 2:
        rule_score = 65
    else:
        rule_score = 90

    return {
        "flags":      flags,
        "rule_score": rule_score,
    }


def rule_verdict(rule_result: dict) -> str:
    score = rule_result["rule_score"]
    if score >= 60:
        return "Fraudulent"
    elif score >= 30:
        return "Suspicious"
    return "Genuine"