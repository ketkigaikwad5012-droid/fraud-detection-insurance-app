# mlp_classifier.py  —  Member 3
# Trains a small MLP that combines rule-engine score + CLIP score +
# fine-tuned BLIP score + structured label features into a 3-way
# fraud verdict: Genuine / Fraudulent / Suspicious.
#
# INPUT : train.csv, val.csv   (from make_pair.py)
# OUTPUT: mlp_model.pt
#
# NOTE: now uses the FINE-TUNED BLIP (blip_finetuned/) for scoring during
# training, not the zero-shot base model. This matters — fraud_detector.py
# feeds the MLP fine-tuned BLIP scores at real inference time, so training
# on zero-shot scores would teach the MLP to interpret a signal it will
# never actually see in production. Run this AFTER blip_trainer.py.

import os
import torch
import torch.nn as nn
import pandas as pd
from tqdm import tqdm
from sklearn.metrics import classification_report
from safetensors.torch import load_file as load_safetensors

from rule_engine import apply_fraud_rules
from clip_scorer import CLIPScorer
from transformers import BlipProcessor, BlipForImageTextRetrieval
from PIL import Image

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

TRAIN_CSV = "train.csv"
VAL_CSV   = "val.csv"
MODEL_OUT = "mlp_model.pt"
BLIP_DIR  = "blip_finetuned"

TRAIN_FEATURES_CACHE = "mlp_train_features.pt"
VAL_FEATURES_CACHE   = "mlp_val_features.pt"

EPOCHS  = 1000       # high ceiling — early stopping will halt well before this
LR      = 1e-3
PATIENCE = 40        # stop if val acc doesn't improve for this many epochs

# ---------------------------------------------------------------
# VOCAB — union of every value seen on the image side and text side,
# so one encoder handles both img_* and txt_* columns.
# ---------------------------------------------------------------
DAMAGE_VOCAB   = ["none", "scratch", "dent", "broken", "shattered", "collision", "total_loss"]
SEVERITY_VOCAB = ["low", "medium", "high", "total"]
LOCATION_VOCAB = ["front", "rear", "left_side", "right_side", "roof"]


def one_hot(value, vocab):
    vec = [0.0] * len(vocab)
    if value in vocab:
        vec[vocab.index(value)] = 1.0
    return vec  # unknown values silently become all-zero — safer than crashing


FEATURE_DIM = (
    len(DAMAGE_VOCAB) * 2 +      # img damage_type + txt claimed_damage
    len(SEVERITY_VOCAB) * 2 +    # img severity + txt claimed_severity
    len(LOCATION_VOCAB) * 2 +    # img location + txt claimed_location
    7                            # img_confidence, clip, blip, rule_score,
                                 # severity_gap, damage_match, location_match
)


def build_features(image_output, text_output, clip_score, blip_score, rule_score):
    """
    Builds the exact feature vector the MLP trains and predicts on.
    Returns a tensor of shape (1, FEATURE_DIM) — ready to feed straight
    into FraudMLP, matching how fraud_detector.py calls this.
    """
    feats = []
    feats += one_hot(image_output["damage_type"], DAMAGE_VOCAB)
    feats += one_hot(text_output["claimed_damage"], DAMAGE_VOCAB)
    feats += one_hot(image_output["severity"], SEVERITY_VOCAB)
    feats += one_hot(text_output["claimed_severity"], SEVERITY_VOCAB)
    feats += one_hot(image_output["location"], LOCATION_VOCAB)
    feats += one_hot(text_output["claimed_location"], LOCATION_VOCAB)

    sev_rank = {"low": 1, "medium": 2, "high": 3, "total": 4}
    img_sev = sev_rank.get(image_output["severity"], 0)
    txt_sev = sev_rank.get(text_output["claimed_severity"], 0)
    severity_gap = (txt_sev - img_sev) / 3.0   # normalised roughly to [-1, 1]

    damage_match   = 1.0 if image_output["damage_type"] == text_output["claimed_damage"] else 0.0
    location_match = 1.0 if image_output["location"] == text_output["claimed_location"] else 0.0

    feats += [
        float(image_output["confidence"]),
        float(clip_score),
        float(blip_score),
        float(rule_score) / 100.0,
        severity_gap,
        damage_match,
        location_match,
    ]

    return torch.tensor(feats, dtype=torch.float32).unsqueeze(0)  # (1, FEATURE_DIM)


# ---------------------------------------------------------------
# MODEL
# ---------------------------------------------------------------
class FraudMLP(nn.Module):
    def __init__(self, input_dim=FEATURE_DIM, num_classes=3):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(32, num_classes),
        )

    def forward(self, x):
        return self.net(x)


# ---------------------------------------------------------------
# FINE-TUNED BLIP LOADING — same robust pattern used in fraud_detector.py
# and blip_trainer.py: let from_pretrained() handle the model body (it
# correctly translates legacy .gamma/.beta LayerNorm naming on some
# transformers versions), then manually patch in itm_head + the 6
# auxiliary heads, since ignore_mismatched_sizes=True would otherwise
# randomly reinitialize them instead of loading the trained weights.
# ---------------------------------------------------------------
def load_finetuned_blip():
    model = BlipForImageTextRetrieval.from_pretrained(BLIP_DIR, ignore_mismatched_sizes=True)
    text_hidden   = model.itm_head.in_features
    vision_hidden = model.vision_proj.in_features

    model.itm_head           = nn.Linear(text_hidden, 3)
    model.img_damage_head    = nn.Linear(vision_hidden, 5)
    model.img_severity_head  = nn.Linear(vision_hidden, 3)
    model.img_location_head  = nn.Linear(vision_hidden, 5)
    model.txt_damage_head    = nn.Linear(text_hidden, 6)
    model.txt_severity_head  = nn.Linear(text_hidden, 4)
    model.txt_location_head  = nn.Linear(text_hidden, 5)

    safetensors_path = os.path.join(BLIP_DIR, "model.safetensors")
    bin_path = os.path.join(BLIP_DIR, "pytorch_model.bin")
    raw_sd = load_safetensors(safetensors_path) if os.path.exists(safetensors_path) \
             else torch.load(bin_path, map_location="cpu")
    for head_name in ["itm_head", "img_damage_head", "img_severity_head",
                      "img_location_head", "txt_damage_head",
                      "txt_severity_head", "txt_location_head"]:
        getattr(model, head_name).weight.data.copy_(raw_sd[f"{head_name}.weight"])
        getattr(model, head_name).bias.data.copy_(raw_sd[f"{head_name}.bias"])

    return model.to(DEVICE).eval()


def blip_finetuned_score(model, processor, image_path, claim_text):
    """
    Returns P(Genuine) from the fine-tuned 3-class model — matches exactly
    what fraud_detector.py's _blip_probs()["Genuine"] returns at inference.
    """
    image = Image.open(image_path).convert("RGB")
    inputs = processor(images=image, text=claim_text, return_tensors="pt",
                       padding=True, truncation=True, max_length=128)
    inputs = {k: v.to(DEVICE) for k, v in inputs.items()}
    with torch.no_grad():
        out = model(**inputs)
        probs = torch.softmax(out.itm_score, dim=1)
    return round(probs[0][0].item(), 4)   # index 0 = Genuine


# ---------------------------------------------------------------
# FEATURE EXTRACTION (cached — CLIP/BLIP forward passes are the slow part)
# ---------------------------------------------------------------
def extract_features(csv_path, cache_path, clip, blip_model, blip_processor):
    if os.path.exists(cache_path):
        print(f"Loading cached features from {cache_path}")
        data = torch.load(cache_path)
        return data["X"], data["y"]

    df = pd.read_csv(csv_path)
    X, y = [], []

    for _, row in tqdm(df.iterrows(), total=len(df), desc=f"Extracting features ({csv_path})"):
        image_output = {
            "damage_type": row["img_damage_type"],
            "severity":    row["img_severity"],
            "location":    row["img_location"],
            "confidence":  row["img_confidence"],
        }
        text_output = {
            "claimed_damage":   row["txt_claimed_damage"],
            "claimed_severity": row["txt_claimed_severity"],
            "claimed_location": row["txt_claimed_location"],
        }

        rule_result = apply_fraud_rules(image_output, text_output)
        clip_score  = clip.score(row["image_path"], row["claim_text"])
        blip_score  = blip_finetuned_score(blip_model, blip_processor,
                                           row["image_path"], row["claim_text"])

        feat = build_features(image_output, text_output, clip_score,
                              blip_score, rule_result["rule_score"])
        X.append(feat.squeeze(0))
        y.append(int(row["label"]))

    X = torch.stack(X)
    y = torch.tensor(y, dtype=torch.long)
    torch.save({"X": X, "y": y}, cache_path)
    print(f"Cached features to {cache_path}")
    return X, y


# ---------------------------------------------------------------
# TRAIN
# ---------------------------------------------------------------
def train():
    print(f"Training on: {DEVICE}")
    print(f"Feature dimension: {FEATURE_DIM}")

    if not os.path.exists(BLIP_DIR):
        raise FileNotFoundError(
            f"'{BLIP_DIR}' not found — run blip_trainer.py first, "
            f"the MLP needs your fine-tuned BLIP to extract correct features."
        )

    clip = CLIPScorer()
    print(f"Loading fine-tuned BLIP from {BLIP_DIR}...")
    blip_processor = BlipProcessor.from_pretrained(BLIP_DIR)
    blip_model = load_finetuned_blip()

    X_train, y_train = extract_features(TRAIN_CSV, TRAIN_FEATURES_CACHE, clip, blip_model, blip_processor)
    X_val, y_val     = extract_features(VAL_CSV, VAL_FEATURES_CACHE, clip, blip_model, blip_processor)

    X_train, y_train = X_train.to(DEVICE), y_train.to(DEVICE)
    X_val, y_val     = X_val.to(DEVICE), y_val.to(DEVICE)

    model     = FraudMLP().to(DEVICE)
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)
    criterion = nn.CrossEntropyLoss()

    best_val_acc = 0.0
    epochs_since_improvement = 0
    stopped_epoch = EPOCHS

    for epoch in range(EPOCHS):
        model.train()
        optimizer.zero_grad()
        logits = model(X_train)
        loss = criterion(logits, y_train)
        loss.backward()
        optimizer.step()

        train_acc = (logits.argmax(dim=1) == y_train).float().mean().item()

        model.eval()
        with torch.no_grad():
            val_logits = model(X_val)
            val_acc = (val_logits.argmax(dim=1) == y_val).float().mean().item()

        if (epoch + 1) % 5 == 0 or epoch == 0:
            print(f"Epoch {epoch+1}/{EPOCHS} | loss {loss.item():.4f} | "
                  f"train acc {train_acc:.4f} | val acc {val_acc:.4f}")

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            epochs_since_improvement = 0
            torch.save(model.state_dict(), MODEL_OUT)
        else:
            epochs_since_improvement += 1

        if epochs_since_improvement >= PATIENCE:
            stopped_epoch = epoch + 1
            print(f"\nEarly stopping at epoch {stopped_epoch} "
                  f"(no val improvement for {PATIENCE} epochs)")
            break

    print(f"\nTraining complete after {stopped_epoch} epochs. "
          f"Best val accuracy: {best_val_acc:.4f}")
    print(f"Saved best model to {MODEL_OUT}")

    # final report on val set using best-saved weights
    model.load_state_dict(torch.load(MODEL_OUT))
    model.eval()
    with torch.no_grad():
        val_preds = model(X_val).argmax(dim=1).cpu().tolist()
    print("\nValidation classification report:")
    print(classification_report(y_val.cpu().tolist(), val_preds,
                                target_names=["Genuine", "Fraudulent", "Suspicious"]))


if __name__ == "__main__":
    train()