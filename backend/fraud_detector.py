# fraud_detector.py  —  Member 3
# THE MAIN FILE — Member 4 calls validate_claim() from here
#
# IMPORTS needed from other members:
#   from image_analyzer import analyze_image   ← Member 1
#   from text_analyzer  import analyze_text    ← Member 2
#
# Until those are ready, swap in mock values for testing

import os
import torch
import torch.nn as nn
from transformers import BlipProcessor, BlipForImageTextRetrieval
from PIL import Image
from safetensors.torch import load_file as load_safetensors

from rule_engine    import apply_fraud_rules, rule_verdict
from clip_scorer    import CLIPScorer
from mlp_classifier import FraudMLP, build_features

DEVICE      = "cuda" if torch.cuda.is_available() else "cpu"
BLIP_DIR    = "blip_finetuned"   # created by blip_trainer.py
MLP_PATH    = "mlp_model.pt"     # created by mlp_classifier.py

LABEL_MAP   = {0: "Genuine", 1: "Fraudulent", 2: "Suspicious"}


class FraudDetector:

    def __init__(self):
        print(f"Loading models on {DEVICE}...")

        # CLIP — always available, no training needed
        self.clip = CLIPScorer()

        # BLIP — load fine-tuned 3-class checkpoint if available, else base
        if os.path.exists(BLIP_DIR):
            print(f"Loading fine-tuned BLIP from: {BLIP_DIR}")
            self.blip_processor = BlipProcessor.from_pretrained(BLIP_DIR)
            # NOTE: uses from_pretrained() for the model body, not a raw
            # load_state_dict() — some transformers versions internally name
            # BERT-style LayerNorm params ".gamma"/".beta" and only translate
            # them to the standard ".weight"/".bias" naming inside from_pretrained()'s
            # own loading logic. ignore_mismatched_sizes=True lets it load
            # everything except itm_head (2-class default vs our saved 3-class
            # shape), which we then patch in manually below. The 6 auxiliary
            # heads in the checkpoint (img_damage_head, txt_severity_head, etc.)
            # are simply skipped — from_pretrained ignores checkpoint keys that
            # don't match any layer in the model, and inference never needs them.
            self.blip_model = BlipForImageTextRetrieval.from_pretrained(
                                  BLIP_DIR, ignore_mismatched_sizes=True
                              )
            in_features = self.blip_model.itm_head.in_features
            self.blip_model.itm_head = nn.Linear(in_features, 3)  # Genuine/Fraudulent/Suspicious

            safetensors_path = os.path.join(BLIP_DIR, "model.safetensors")
            bin_path = os.path.join(BLIP_DIR, "pytorch_model.bin")
            raw_sd = load_safetensors(safetensors_path) if os.path.exists(safetensors_path) \
                     else torch.load(bin_path, map_location="cpu")
            self.blip_model.itm_head.weight.data.copy_(raw_sd["itm_head.weight"])
            self.blip_model.itm_head.bias.data.copy_(raw_sd["itm_head.bias"])

            self.blip_model = self.blip_model.to(DEVICE)
        else:
            print("WARNING: no fine-tuned BLIP found — using untrained base model "
                  "(2-class, not 3-class — results will be poor until you fine-tune)")
            blip_source = "Salesforce/blip-itm-base-coco"
            self.blip_processor = BlipProcessor.from_pretrained(blip_source)
            self.blip_model = BlipForImageTextRetrieval.from_pretrained(blip_source).to(DEVICE)
        self.blip_model.eval()

        # MLP — load trained weights if available
        self.mlp = FraudMLP().to(DEVICE)
        if os.path.exists(MLP_PATH):
            self.mlp.load_state_dict(torch.load(MLP_PATH, map_location=DEVICE))
            print("MLP loaded from saved weights")
        else:
            print("WARNING: mlp_model.pt not found — MLP is untrained")
        self.mlp.eval()

        print("All models ready.\n")

    # ------------------------------------------------------------------
    def _blip_probs(self, image_path: str, claim_text: str) -> dict:
        """
        Returns BLIP's 3-class probabilities directly — same class order
        as LABEL_MAP (0=Genuine, 1=Fraudulent, 2=Suspicious), since the
        fine-tuned itm_head now outputs 3 logits instead of 2.
        {"Genuine": 0.81, "Fraudulent": 0.05, "Suspicious": 0.14}
        """
        image  = Image.open(image_path).convert("RGB")
        inputs = self.blip_processor(
            images=image,
            text=claim_text,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=128,
        )
        inputs = {k: v.to(DEVICE) for k, v in inputs.items()}

        with torch.no_grad():
            out   = self.blip_model(**inputs)
            probs = torch.softmax(out.itm_score, dim=1)[0].cpu().tolist()

        return {
            "Genuine":    round(probs[0], 4),
            "Fraudulent": round(probs[1], 4),
            "Suspicious": round(probs[2], 4),
        }

    # ------------------------------------------------------------------
    def _final_label_and_score(self, blip_probs, clip_score,
                                rule_score, mlp_probs):
        """
        Combines all signals into one risk score and label.
        Weights: BLIP 40%  |  Rules 35%  |  MLP 25%   (unchanged)

        blip_fraud is now built from BLIP's own Fraudulent/Suspicious
        probabilities (Suspicious counts as half-risk) instead of a
        binary "not matched" score — same weight split as before, just
        a better-grounded input since BLIP was trained on the real
        3-class labels instead of a collapsed matched/not-matched target.
        """
        blip_fraud  = (blip_probs["Fraudulent"] + 0.5 * blip_probs["Suspicious"]) * 100
        mlp_risk    = (1 - mlp_probs[0]) * 100   # 1 - genuine prob

        risk_score = int(
            blip_fraud  * 0.40 +
            rule_score  * 0.35 +
            mlp_risk    * 0.25
        )
        risk_score = min(max(risk_score, 0), 100)

        if risk_score >= 60:
            label = "Fraudulent"
        elif risk_score >= 25:
            label = "Suspicious"
        else:
            label = "Genuine"

        return label, risk_score

    # ------------------------------------------------------------------
    def validate_claim(self, image_output: dict,
                              text_output:  dict,
                              image_path:   str,
                              claim_text:   str) -> dict:
        """
        MAIN FUNCTION called by Member 4.

        Args:
            image_output : exact dict from Member 1  analyze_image()
            text_output  : exact dict from Member 2  analyze_text()
            image_path   : path to the uploaded image file
            claim_text   : raw claim description string

        Returns  (exact data contract):
        {
            "fraud_label"      : "Genuine" | "Suspicious" | "Fraudulent",
            "risk_score"       : int 0-100,
            "similarity_score" : float 0-1,
            "mismatch_reasons" : [str, ...]
        }
        """

        # Step 1 — rule engine (pure logic, instant)
        rule_result  = apply_fraud_rules(image_output, text_output)

        # Step 2 — CLIP similarity
        clip_score   = self.clip.score(image_path, claim_text)

        # Step 3 — BLIP 3-class probabilities (Genuine/Fraudulent/Suspicious)
        blip_probs   = self._blip_probs(image_path, claim_text)

        # Step 4 — MLP features and prediction
        features     = build_features(
                           image_output, text_output,
                           clip_score, blip_probs["Genuine"],
                           rule_result["rule_score"]
                       ).to(DEVICE)

        with torch.no_grad():
            logits    = self.mlp(features)
            probs     = torch.softmax(logits, dim=1)[0].cpu().tolist()
            # probs[0]=Genuine  probs[1]=Fraudulent  probs[2]=Suspicious

        # Step 5 — combine into final verdict
        fraud_label, risk_score = self._final_label_and_score(
            blip_probs, clip_score,
            rule_result["rule_score"], probs
        )

        # Step 6 — build mismatch reasons list
        mismatch_reasons = list(rule_result["flags"])
        if clip_score < 0.35:
            mismatch_reasons.append(
                f"Image and claim text are visually inconsistent "
                f"(CLIP similarity: {clip_score})"
            )
        blip_top_label = max(blip_probs, key=blip_probs.get)
        if blip_top_label != "Genuine":
            mismatch_reasons.append(
                f"Vision-language model flagged this as {blip_top_label} "
                f"(BLIP confidence: {blip_probs[blip_top_label]})"
            )

        # ----------------------------------------------------------
        # FINAL OUTPUT — exact data contract
        # ----------------------------------------------------------
        return {
            "fraud_label"      : fraud_label,
            "risk_score"       : risk_score,
            "similarity_score" : round(clip_score, 4),
            "mismatch_reasons" : mismatch_reasons,
        }


# ------------------------------------------------------------------
# Quick smoke-test — run: python fraud_detector.py
# Replace the mock values below with real Member 1/2 outputs
# ------------------------------------------------------------------
if __name__ == "__main__":

    detector = FraudDetector()

    # --- mock Member 1 output ---
    mock_image_output = {
        "damage_type"     : "scratch",
        "severity"        : "low",
        "location"        : "rear",
        "confidence"      : 0.88,
        "image_embedding" : [0.0] * 512,
    }

    # --- mock Member 2 output ---
    mock_text_output = {
        "claimed_damage"  : "collision",
        "claimed_severity": "high",
        "claimed_location": "front",
        "key_phrases"     : ["severe collision", "total loss"],
        "text_embedding"  : [0.0] * 768,
    }

    # use any car image you have locally for the smoke test
    IMAGE_PATH  = "test_car.jpg"
    CLAIM_TEXT  = "Severe front collision, airbags deployed, total loss of vehicle"

    result = detector.validate_claim(
        mock_image_output,
        mock_text_output,
        IMAGE_PATH,
        CLAIM_TEXT,
    )

    print("=" * 45)
    print("FRAUD DETECTION RESULT")
    print("=" * 45)
    print(f"Verdict          : {result['fraud_label']}")
    print(f"Risk Score       : {result['risk_score']} / 100")
    print(f"Similarity Score : {result['similarity_score']}")
    print(f"Mismatch Reasons :")
    for r in result["mismatch_reasons"]:
        print(f"  - {r}")