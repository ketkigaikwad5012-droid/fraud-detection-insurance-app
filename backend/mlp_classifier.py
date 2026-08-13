"""
mlp_classifier.py
Architecture reconstructed from mlp_model.pt saved weights:
  net.0: Linear(39, 64)
  net.3: Linear(64, 32)
  net.6: Linear(32, 3)

39 input features = 14 image + 15 text + 3 match + 6 scores + 1 severity_diff
"""

import torch
import torch.nn as nn


class FraudMLP(nn.Module):

    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(39, 64),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(32, 3),   # Genuine / Fraudulent / Suspicious
        )

    def forward(self, x):
        return self.net(x)


# Label orders must match what Member 3 used during training
_DAMAGE_TYPES      = ['broken', 'dent', 'scratch', 'shattered', 'none']      # 5
_SEVERITIES        = ['low', 'medium', 'high']                                 # 3
_LOCATIONS         = ['front', 'rear', 'left_side', 'right_side', 'roof']     # 5
_CLAIMED_DAMAGES   = ['scratch', 'dent', 'collision', 'fire', 'flood', 'total_loss']  # 6
_CLAIMED_SEVERITIES = ['low', 'medium', 'high', 'total']                      # 4
_CLAIMED_LOCATIONS = ['front', 'rear', 'left_side', 'right_side', 'multiple'] # 5
_SEVERITY_RANK     = {'low': 0, 'medium': 1, 'high': 2, 'total': 3}


def build_features(image_output, text_output,
                   clip_score, blip_genuine_prob,
                   rule_score) -> torch.Tensor:
    """
    Builds a 39-dimensional feature tensor matching the trained model.

    Feature breakdown (total = 39):
      image one-hot : damage(5) + severity(3) + location(5) + confidence(1) = 14
      text  one-hot : claimed_damage(6) + claimed_severity(4) + claimed_location(5) = 15
      match flags   : damage_match(1) + severity_match(1) + location_match(1) = 3
      scores        : clip(1) + blip_genuine(1) + blip_fraud(1) + blip_susp(1)
                      + rule_norm(1) + num_flags(1) = 6
      severity_diff : 1
                                                                        TOTAL = 39
    """
    img_damage    = image_output.get("damage_type", "none")
    img_severity  = image_output.get("severity",    "low")
    img_location  = image_output.get("location",    "front")
    img_confidence = float(image_output.get("confidence", 0.5))

    txt_damage    = text_output.get("claimed_damage",   "dent")
    txt_severity  = text_output.get("claimed_severity", "low")
    txt_location  = text_output.get("claimed_location", "front")

    # One-hot encodings
    img_dmg_oh  = [1.0 if img_damage   == d else 0.0 for d in _DAMAGE_TYPES]
    img_sev_oh  = [1.0 if img_severity == s else 0.0 for s in _SEVERITIES]
    img_loc_oh  = [1.0 if img_location == l else 0.0 for l in _LOCATIONS]

    txt_dmg_oh  = [1.0 if txt_damage   == d else 0.0 for d in _CLAIMED_DAMAGES]
    txt_sev_oh  = [1.0 if txt_severity == s else 0.0 for s in _CLAIMED_SEVERITIES]
    txt_loc_oh  = [1.0 if txt_location == l else 0.0 for l in _CLAIMED_LOCATIONS]

    # Match flags
    damage_match   = 1.0 if img_damage   == txt_damage   else 0.0
    severity_match = 1.0 if img_severity == txt_severity else 0.0
    location_match = 1.0 if img_location == txt_location else 0.0

    # Score features
    rule_norm      = min(float(rule_score), 100.0) / 100.0
    num_flags      = rule_norm * 3.0
    blip_fraud     = max(0.0, 1.0 - blip_genuine_prob - 0.1)
    blip_susp      = max(0.0, min(0.1, 1.0 - blip_genuine_prob - blip_fraud))

    # Severity difference
    img_rank  = _SEVERITY_RANK.get(img_severity, 0)
    txt_rank  = _SEVERITY_RANK.get(txt_severity, 0)
    sev_diff  = (txt_rank - img_rank) / 3.0

    features = (
        img_dmg_oh +                          # 5
        img_sev_oh +                          # 3
        img_loc_oh +                          # 5
        [img_confidence] +                    # 1  → 14 image features
        txt_dmg_oh +                          # 6
        txt_sev_oh +                          # 4
        txt_loc_oh +                          # 5  → 15 text features
        [damage_match, severity_match, location_match] +  # 3
        [float(clip_score), float(blip_genuine_prob),
         blip_fraud, blip_susp,
         rule_norm, num_flags] +              # 6
        [sev_diff]                            # 1
    )                                         # TOTAL = 39 ✓

    return torch.tensor([features], dtype=torch.float32)