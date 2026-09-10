# rule_engine.py  —  Member 3
# Pure rule-based fraud detection using structured labels
# Called by fraud_detector.py

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3, "total": 4}

TYPE_RANK = {
    "none": 0, "scratch": 1, "dent": 2,
    "broken": 3, "shattered": 4,
    "collision": 4, "total_loss": 5, "fire": 5, "flood": 5,
}


def apply_fraud_rules(image_output, text_output):
    """
    INPUT:
        image_output — dict from Member 1 analyze_image()
        text_output  — dict from Member 2 analyze_text()

    OUTPUT:
        {
          "flags"     : list of plain-English reason strings,
          "rule_score": int 0-100,
          "num_flags" : int
        }
    """
    flags      = []
    rule_score = 0

    img_sev = SEVERITY_RANK.get(image_output["severity"], 0)
    txt_sev = SEVERITY_RANK.get(text_output["claimed_severity"], 0)
    gap     = txt_sev - img_sev

    # Rule 1 — severity mismatch
    if gap == 1:
        flags.append(
            f"Minor severity exaggeration: image shows {image_output['severity']} "
            f"but {text_output['claimed_severity']} severity claimed"
        )
        rule_score += 20

    elif gap == 2:
        flags.append(
            f"Significant severity mismatch: image shows {image_output['severity']} "
            f"damage but {text_output['claimed_severity']} severity claimed"
        )
        rule_score += 45

    elif gap >= 3:
        flags.append(
            f"Extreme severity mismatch: image shows {image_output['severity']} "
            f"damage but total loss claimed"
        )
        rule_score += 65

    # Rule 2 — location mismatch
    if image_output["location"] != text_output["claimed_location"]:
        flags.append(
            f"Location mismatch: damage visible on {image_output['location']} "
            f"but {text_output['claimed_location']} damage claimed"
        )
        rule_score += 25

    # Rule 3 — damage type mismatch
    img_type_rank = TYPE_RANK.get(image_output["damage_type"], 0)
    txt_type_rank = TYPE_RANK.get(text_output["claimed_damage"], 0)

    if txt_type_rank > img_type_rank + 1:
        flags.append(
            f"Damage type mismatch: image shows {image_output['damage_type']} "
            f"but {text_output['claimed_damage']} claimed"
        )
        rule_score += 30

    # Rule 4 — no damage visible
    if image_output["damage_type"] == "none":
        flags.append(
            "No visible damage detected in submitted image but a claim was filed"
        )
        rule_score += 55

    # Rule 5 — low image model confidence
    if image_output["confidence"] < 0.50:
        flags.append(
            f"Low image analysis confidence ({image_output['confidence']:.2f}) "
            f"— image may be unclear, blurry, or misleading"
        )
        rule_score += 10

    rule_score = min(rule_score, 100)

    return {
        "flags"     : flags,
        "rule_score": rule_score,
        "num_flags" : len(flags),
    }


def rule_verdict(rule_score):
    if rule_score >= 60:
        return "Fraudulent"
    elif rule_score >= 25:
        return "Suspicious"
    return "Genuine"