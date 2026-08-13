import os
import argparse
import json
import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader
from transformers import (
    DistilBertTokenizerFast,
    DistilBertModel,
    get_linear_schedule_with_warmup,
)
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    accuracy_score,
)
from sklearn.utils.class_weight import compute_class_weight
import spacy
import warnings
warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────
# CONFIGURATION — change paths here if needed
# ─────────────────────────────────────────────────────────────

MODEL_SAVE_DIR  = "text_model"          # where DistilBERT weights are saved
DATA_DIR        = "processed_data"      # output folder from dataset_processing.py
TOKENIZER_NAME  = "distilbert-base-uncased"

# Label vocabularies — must match dataset_processing.py exactly
DAMAGE_LABELS   = ["collision", "dent", "scratch", "total_loss", "fire", "flood"]
SEVERITY_LABELS = ["low", "medium", "high", "total"]
LOCATION_LABELS = ["front", "rear", "left_side", "right_side", "multiple"]

# Training hyperparameters
MAX_LEN    = 128
BATCH_SIZE = 16
EPOCHS     = 8
LR         = 2e-5


# ─────────────────────────────────────────────────────────────
# DATASET CLASS
# ─────────────────────────────────────────────────────────────

class ClaimDataset(Dataset):
    def __init__(self, df, tokenizer, max_len=MAX_LEN):
        self.texts     = df["claim_text"].tolist()
        self.damage    = df["claimed_damage"].tolist()
        self.severity  = df["claimed_severity"].tolist()
        self.location  = df["claimed_location"].tolist()
        self.fraud     = df["fraud_label"].tolist()
        self.tokenizer = tokenizer
        self.max_len   = max_len

    def __len__(self):
        return len(self.texts)

    def __getitem__(self, idx):
        encoding = self.tokenizer(
            self.texts[idx],
            max_length=self.max_len,
            padding="max_length",
            truncation=True,
            return_tensors="pt",
        )

        # Convert string labels → integers
        dmg_idx = DAMAGE_LABELS.index(self.damage[idx])   if self.damage[idx]   in DAMAGE_LABELS   else 0
        sev_idx = SEVERITY_LABELS.index(self.severity[idx]) if self.severity[idx] in SEVERITY_LABELS else 0
        loc_idx = LOCATION_LABELS.index(self.location[idx]) if self.location[idx] in LOCATION_LABELS else 0

        return {
            "input_ids":      encoding["input_ids"].squeeze(),
            "attention_mask": encoding["attention_mask"].squeeze(),
            "damage_label":   torch.tensor(dmg_idx, dtype=torch.long),
            "severity_label": torch.tensor(sev_idx, dtype=torch.long),
            "location_label": torch.tensor(loc_idx, dtype=torch.long),
            "fraud_label":    torch.tensor(int(self.fraud[idx]), dtype=torch.long),
        }


# ─────────────────────────────────────────────────────────────
# MODEL — DistilBERT + 3 classification heads + 1 fraud head
# ─────────────────────────────────────────────────────────────

class ClaimTextModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.bert = DistilBertModel.from_pretrained(TOKENIZER_NAME)

        hidden = 768  # DistilBERT CLS token size

        # Head 1: damage type  (6 classes)
        self.damage_head = torch.nn.Sequential(
            torch.nn.Dropout(0.3),
            torch.nn.Linear(hidden, 64),
            torch.nn.ReLU(),
            torch.nn.Linear(64, len(DAMAGE_LABELS)),
        )

        # Head 2: severity  (4 classes)
        self.severity_head = torch.nn.Sequential(
            torch.nn.Dropout(0.3),
            torch.nn.Linear(hidden, 64),
            torch.nn.ReLU(),
            torch.nn.Linear(64, len(SEVERITY_LABELS)),
        )

        # Head 3: location  (5 classes)
        self.location_head = torch.nn.Sequential(
            torch.nn.Dropout(0.3),
            torch.nn.Linear(hidden, 64),
            torch.nn.ReLU(),
            torch.nn.Linear(64, len(LOCATION_LABELS)),
        )

        # Head 4: fraud binary  (2 classes)
        self.fraud_head = torch.nn.Sequential(
            torch.nn.Dropout(0.3),
            torch.nn.Linear(hidden, 32),
            torch.nn.ReLU(),
            torch.nn.Linear(32, 2),
        )

    def forward(self, input_ids, attention_mask):
        output     = self.bert(input_ids=input_ids, attention_mask=attention_mask)
        cls_token  = output.last_hidden_state[:, 0, :]  # CLS = 768-dim embedding

        return (
            self.damage_head(cls_token),
            self.severity_head(cls_token),
            self.location_head(cls_token),
            self.fraud_head(cls_token),
            cls_token,   # raw embedding → goes to Member 3
        )


# ─────────────────────────────────────────────────────────────
# TRAINING LOOP
# ─────────────────────────────────────────────────────────────

def train_model():
    print("\n" + "=" * 55)
    print("  Training DistilBERT on insurance claim data")
    print("=" * 55)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"\n🖥  Device: {device}")
    if str(device) == "cpu":
        print("   ⚠️  No GPU detected. Training will be slow (~30-60 min).")
        print("   Tip: Upload this script to Google Colab for free GPU.\n")

    # Load data
    train_df = pd.read_csv(f"{DATA_DIR}/train.csv")
    val_df   = pd.read_csv(f"{DATA_DIR}/val.csv")
    print(f"📂 Train: {len(train_df)} | Val: {len(val_df)}")

    # Tokenizer
    tokenizer = DistilBertTokenizerFast.from_pretrained(TOKENIZER_NAME)

    train_dataset = ClaimDataset(train_df, tokenizer)
    val_dataset   = ClaimDataset(val_df,   tokenizer)

    train_loader = DataLoader(train_dataset, batch_size=BATCH_SIZE, shuffle=True)
    val_loader   = DataLoader(val_dataset,   batch_size=BATCH_SIZE)

    # Model
    model = ClaimTextModel().to(device)

    # Class weights for fraud (handles 24294 vs 1260 imbalance)
    fraud_weights = compute_class_weight(
        class_weight="balanced",
        classes=np.array([0, 1]),
        y=train_df["fraud_label"].values
    )
    fraud_weight_tensor = torch.tensor(fraud_weights, dtype=torch.float).to(device)
    print(f"⚖️  Fraud class weights: {fraud_weights.round(2)}")

    # Loss functions
    ce_loss       = torch.nn.CrossEntropyLoss()
    fraud_ce_loss = torch.nn.CrossEntropyLoss(weight=fraud_weight_tensor)

    # Optimizer + scheduler
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    total_steps = len(train_loader) * EPOCHS
    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=total_steps // 10,
        num_training_steps=total_steps,
    )

    best_val_loss = float("inf")

    for epoch in range(1, EPOCHS + 1):
        # ── Train ──
        model.train()
        total_train_loss = 0

        for batch in train_loader:
            input_ids      = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            dmg_labels     = batch["damage_label"].to(device)
            sev_labels     = batch["severity_label"].to(device)
            loc_labels     = batch["location_label"].to(device)
            fraud_labels   = batch["fraud_label"].to(device)

            optimizer.zero_grad()

            dmg_out, sev_out, loc_out, fraud_out, _ = model(input_ids, attention_mask)

            # Combined loss — equal weight across all 4 heads
            loss = (
                ce_loss(dmg_out,   dmg_labels)   +
                ce_loss(sev_out,   sev_labels)   +
                ce_loss(loc_out,   loc_labels)   +
                fraud_ce_loss(fraud_out, fraud_labels)
            )

            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            total_train_loss += loss.item()

        avg_train = total_train_loss / len(train_loader)

        # ── Validate ──
        model.eval()
        total_val_loss = 0
        all_fraud_preds, all_fraud_true = [], []

        with torch.no_grad():
            for batch in val_loader:
                input_ids      = batch["input_ids"].to(device)
                attention_mask = batch["attention_mask"].to(device)
                dmg_labels     = batch["damage_label"].to(device)
                sev_labels     = batch["severity_label"].to(device)
                loc_labels     = batch["location_label"].to(device)
                fraud_labels   = batch["fraud_label"].to(device)

                dmg_out, sev_out, loc_out, fraud_out, _ = model(input_ids, attention_mask)

                loss = (
                    ce_loss(dmg_out,   dmg_labels)   +
                    ce_loss(sev_out,   sev_labels)   +
                    ce_loss(loc_out,   loc_labels)   +
                    fraud_ce_loss(fraud_out, fraud_labels)
                )
                total_val_loss += loss.item()

                preds = torch.argmax(fraud_out, dim=1).cpu().numpy()
                all_fraud_preds.extend(preds)
                all_fraud_true.extend(fraud_labels.cpu().numpy())

        avg_val   = total_val_loss / len(val_loader)
        fraud_f1  = f1_score(all_fraud_true, all_fraud_preds, average="weighted")

        print(f"Epoch {epoch:2d}/{EPOCHS} | "
              f"Train Loss: {avg_train:.4f} | "
              f"Val Loss: {avg_val:.4f} | "
              f"Fraud F1: {fraud_f1:.4f}")

        # Save best model
        if avg_val < best_val_loss:
            best_val_loss = avg_val
            os.makedirs(MODEL_SAVE_DIR, exist_ok=True)
            model.bert.save_pretrained(MODEL_SAVE_DIR)
            tokenizer.save_pretrained(MODEL_SAVE_DIR)
            torch.save(model.state_dict(), f"{MODEL_SAVE_DIR}/heads.pt")
            print(f"   💾 Best model saved (val_loss={avg_val:.4f})")

    print("\n✅ Training complete. Model saved to:", MODEL_SAVE_DIR)
    evaluate_model(model, tokenizer, device)


# ─────────────────────────────────────────────────────────────
# EVALUATION ON TEST SET
# ─────────────────────────────────────────────────────────────

def evaluate_model(model=None, tokenizer=None, device=None):
    print("\n" + "=" * 55)
    print("  Evaluation on Test Set")
    print("=" * 55)

    if device is None:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    if tokenizer is None:
        tokenizer = DistilBertTokenizerFast.from_pretrained(MODEL_SAVE_DIR)

    if model is None:
        model = ClaimTextModel().to(device)
        model.load_state_dict(torch.load(f"{MODEL_SAVE_DIR}/heads.pt", map_location=device))

    test_df = pd.read_csv(f"{DATA_DIR}/test.csv")
    test_dataset = ClaimDataset(test_df, tokenizer)
    test_loader  = DataLoader(test_dataset, batch_size=BATCH_SIZE)

    model.eval()

    all_dmg_pred, all_dmg_true     = [], []
    all_sev_pred, all_sev_true     = [], []
    all_loc_pred, all_loc_true     = [], []
    all_fraud_pred, all_fraud_true = [], []

    with torch.no_grad():
        for batch in test_loader:
            input_ids      = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)

            dmg_out, sev_out, loc_out, fraud_out, _ = model(input_ids, attention_mask)

            all_dmg_pred.extend(torch.argmax(dmg_out,   dim=1).cpu().numpy())
            all_sev_pred.extend(torch.argmax(sev_out,   dim=1).cpu().numpy())
            all_loc_pred.extend(torch.argmax(loc_out,   dim=1).cpu().numpy())
            all_fraud_pred.extend(torch.argmax(fraud_out, dim=1).cpu().numpy())

            all_dmg_true.extend(batch["damage_label"].numpy())
            all_sev_true.extend(batch["severity_label"].numpy())
            all_loc_true.extend(batch["location_label"].numpy())
            all_fraud_true.extend(batch["fraud_label"].numpy())

    # Print reports — use only classes that actually appear in test data
    dmg_classes  = sorted(set(all_dmg_true)  | set(all_dmg_pred))
    sev_classes  = sorted(set(all_sev_true)  | set(all_sev_pred))
    loc_classes  = sorted(set(all_loc_true)  | set(all_loc_pred))

    print("\n── Damage Type Classification ──")
    print(classification_report(
        all_dmg_true, all_dmg_pred,
        labels=dmg_classes,
        target_names=[DAMAGE_LABELS[i] for i in dmg_classes],
        zero_division=0
    ))

    print("── Severity Classification ──")
    print(classification_report(
        all_sev_true, all_sev_pred,
        labels=sev_classes,
        target_names=[SEVERITY_LABELS[i] for i in sev_classes],
        zero_division=0
    ))

    print("── Location Classification ──")
    print(classification_report(
        all_loc_true, all_loc_pred,
        labels=loc_classes,
        target_names=[LOCATION_LABELS[i] for i in loc_classes],
        zero_division=0
    ))

    print("── Fraud Detection ──")
    print(classification_report(all_fraud_true, all_fraud_pred, target_names=["Genuine", "Fraud"], zero_division=0))

    print("── Confusion Matrix (Fraud) ──")
    print(confusion_matrix(all_fraud_true, all_fraud_pred))

    # Show 10 sample predictions
    print("\n── Sample Predictions (10 examples) ──")
    sample_df = test_df.sample(10, random_state=7).reset_index(drop=True)
    sample_dataset = ClaimDataset(sample_df, tokenizer)
    sample_loader  = DataLoader(sample_dataset, batch_size=10)

    with torch.no_grad():
        batch = next(iter(sample_loader))
        dmg_out, sev_out, loc_out, fraud_out, _ = model(
            batch["input_ids"].to(device),
            batch["attention_mask"].to(device)
        )
        dmg_preds   = torch.argmax(dmg_out,   dim=1).cpu().numpy()
        sev_preds   = torch.argmax(sev_out,   dim=1).cpu().numpy()
        loc_preds   = torch.argmax(loc_out,   dim=1).cpu().numpy()
        fraud_preds = torch.argmax(fraud_out, dim=1).cpu().numpy()

    for i in range(10):
        print(f"\n[{i+1}] Text    : {sample_df.loc[i, 'claim_text'][:80]}")
        print(f"    True    : dmg={sample_df.loc[i,'claimed_damage']}, "
              f"sev={sample_df.loc[i,'claimed_severity']}, "
              f"loc={sample_df.loc[i,'claimed_location']}, "
              f"fraud={sample_df.loc[i,'fraud_label']}")
        print(f"    Predict : dmg={DAMAGE_LABELS[dmg_preds[i]]}, "
              f"sev={SEVERITY_LABELS[sev_preds[i]]}, "
              f"loc={LOCATION_LABELS[loc_preds[i]]}, "
              f"fraud={fraud_preds[i]}")


# ─────────────────────────────────────────────────────────────
# spaCy — NAMED ENTITY / KEY PHRASE EXTRACTION
# ─────────────────────────────────────────────────────────────

def extract_key_phrases(text: str) -> list:
    """
    Extracts insurance-relevant keywords using spaCy.
    Returns list of matched phrases for Member 3's output dict.
    """
    nlp = spacy.load("en_core_web_sm")
    doc = nlp(text.lower())

    vehicle_parts = {
        "bumper", "hood", "trunk", "door", "fender", "windshield",
        "headlight", "taillight", "roof", "panel", "chassis", "frame"
    }
    incident_words = {
        "collision", "crash", "scratch", "dent", "flood", "fire",
        "theft", "impact", "accident", "damage"
    }
    intensity_words = {
        "severe", "minor", "total", "complete", "major", "slight",
        "catastrophic", "moderate", "significant", "devastating"
    }

    found = []
    for token in doc:
        word = token.lemma_
        if word in vehicle_parts or word in incident_words or word in intensity_words:
            found.append(token.text)

    # Also grab noun chunks (e.g. "front bumper", "rear collision")
    for chunk in doc.noun_chunks:
        if any(w in chunk.text for w in vehicle_parts | incident_words):
            found.append(chunk.text)

    # Deduplicate while preserving order
    seen = set()
    unique = []
    for item in found:
        if item not in seen:
            seen.add(item)
            unique.append(item)

    return unique


# ─────────────────────────────────────────────────────────────
# PDF TEXT EXTRACTOR
# ─────────────────────────────────────────────────────────────

def extract_text_from_file(file_path: str) -> str:
    """
    Accepts .txt, .pdf, or scanned .pdf
    Returns raw text string ready for analyze_text()
    """
    ext = os.path.splitext(file_path)[1].lower()

    def _postprocess_text(raw: str) -> str:
        # Replace common ligatures and weird encodings that break models
        replacements = {
            '\ufb01': 'fi',  # ﬂ, ﬁ etc
            '\ufb02': 'fl',
            '\u2013': '-',
            '\u2014': '-',
            '\u2018': "'",
            '\u2019': "'",
            '\u201c': '"',
            '\u201d': '"',
            '\u2026': '...',
            '\xa0': ' ',
        }
        text = raw
        for k, v in replacements.items():
            text = text.replace(k, v)
        # Collapse multiple whitespace
        text = ' '.join(text.split())
        return text.strip()

    if ext == ".txt":
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return _postprocess_text(f.read())

    # Try DOCX first (if someone uploaded .docx)
    if ext == ".docx":
        try:
            from docx import Document
            doc = Document(file_path)
            full_text = []
            for para in doc.paragraphs:
                full_text.append(para.text)
            return _postprocess_text('\n'.join(full_text))
        except ImportError:
            raise ImportError("Install python-docx: pip install python-docx")

    elif ext == ".pdf":
        # Try multiple PDF extractors in order of reliability for broken encodings
        # 1) pdfplumber (wraps pdfminer, often handles odd encodings)
        try:
            import pdfplumber
            with pdfplumber.open(file_path) as p:
                pages = [page.extract_text() or '' for page in p.pages]
            text = '\n'.join(pages).strip()
            if text:
                print("📄 PDF text extracted via pdfplumber")
                return _postprocess_text(text)
        except ImportError:
            # pdfplumber not installed; proceed to next method
            pass
        except Exception:
            # Extraction failed — continue to next approach
            pass

        # 2) PyMuPDF as previous
        try:
            import fitz  # PyMuPDF
            doc  = fitz.open(file_path)
            text = "\n".join(page.get_text() for page in doc)

            if text.strip():
                print("📄 PDF text extracted via PyMuPDF")
                return _postprocess_text(text)

            # Scanned PDF — no text layer → use OCR
            print("🔍 Scanned PDF detected, using EasyOCR...")
            import easyocr
            reader = easyocr.Reader(["en"])
            ocr_text = []
            for page in doc:
                pix    = page.get_pixmap(dpi=150)
                img_np = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                    pix.height, pix.width, pix.n
                )
                result = reader.readtext(img_np, detail=0)
                ocr_text.extend(result)
            return _postprocess_text(" ".join(ocr_text))

        except ImportError:
            raise ImportError(
                "Install PyMuPDF:  pip install pymupdf\n"
                "Install EasyOCR:  pip install easyocr\n"
                "Optional: pip install pdfplumber python-docx for better extraction"
            )
        except Exception as e:
            # If any unexpected runtime extraction error occurs, raise
            raise

    # Support common image formats (camera-captured documents)
    elif ext in ('.png', '.jpg', '.jpeg'):
        try:
            print("🔍 Image file detected, running EasyOCR...")
            import easyocr
            reader = easyocr.Reader(["en"])
            # easyocr accepts file paths directly
            result = reader.readtext(file_path, detail=0)
            return _postprocess_text(" ".join(result))
        except ImportError:
            raise ImportError(
                "Install EasyOCR:  pip install easyocr"
            )
    else:
        raise ValueError(f"Unsupported file type: {ext}. Use .txt, .pdf, .docx or an image (jpg/png)")


# ─────────────────────────────────────────────────────────────
# MAIN INFERENCE FUNCTION — analyze_text()
# This is what Member 3 and Member 4 will call
# ─────────────────────────────────────────────────────────────

def load_model():
    """Load saved model and tokenizer into memory (call once at startup)."""
    device    = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = DistilBertTokenizerFast.from_pretrained(MODEL_SAVE_DIR)
    model     = ClaimTextModel().to(device)
    model.load_state_dict(torch.load(f"{MODEL_SAVE_DIR}/heads.pt", map_location=device))
    model.eval()
    return model, tokenizer, device


def analyze_text(claim_text: str, model=None, tokenizer=None, device=None) -> dict:
    """
    Main function called by Member 3 and Member 4.

    Input : plain text string (typed or extracted from PDF)
    Output: dict matching the agreed data contract exactly

    Example:
        result = analyze_text("severe front collision, high damage")
        # returns:
        {
            "claimed_damage":   "collision",
            "claimed_severity": "high",
            "claimed_location": "front",
            "key_phrases":      ["severe", "front collision", "collision"],
            "text_embedding":   [0.45, 0.12, ...]   # 768 floats → for Member 3
        }
    """
    if model is None or tokenizer is None:
        model, tokenizer, device = load_model()

    if device is None:
        device = torch.device("cpu")

    # Tokenize
    encoding = tokenizer(
        claim_text,
        max_length=MAX_LEN,
        padding="max_length",
        truncation=True,
        return_tensors="pt",
    )

    input_ids      = encoding["input_ids"].to(device)
    attention_mask = encoding["attention_mask"].to(device)

    # Inference
    with torch.no_grad():
        dmg_out, sev_out, loc_out, _, cls_embedding = model(input_ids, attention_mask)

    # Predicted labels
    claimed_damage   = DAMAGE_LABELS[torch.argmax(dmg_out,   dim=1).item()]
    claimed_severity = SEVERITY_LABELS[torch.argmax(sev_out, dim=1).item()]
    claimed_location = LOCATION_LABELS[torch.argmax(loc_out, dim=1).item()]

    # Key phrases via spaCy
    key_phrases = extract_key_phrases(claim_text)

    # CLS embedding → 768 floats for Member 3
    text_embedding = cls_embedding.squeeze().cpu().numpy().tolist()

    return {
        "claimed_damage":   claimed_damage,
        "claimed_severity": claimed_severity,
        "claimed_location": claimed_location,
        "key_phrases":      key_phrases,
        "text_embedding":   text_embedding,   # 768 floats
    }


# ─────────────────────────────────────────────────────────────
# CLI ENTRY POINT
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["train", "evaluate", "test"], default="train")
    parser.add_argument("--text", type=str, default=None,
                        help="Claim text for --mode test")
    parser.add_argument("--file", type=str, default=None,
                        help="Path to .txt or .pdf file for --mode test")
    args = parser.parse_args()

    if args.mode == "train":
        train_model()

    elif args.mode == "evaluate":
        evaluate_model()

    elif args.mode == "test":
        if args.file:
            raw_text = extract_text_from_file(args.file)
            print(f"\n📄 Extracted text:\n{raw_text[:300]}\n")
        elif args.text:
            raw_text = args.text
        else:
            print("Provide --text or --file")
            exit(1)

        print("Loading model...")
        result = analyze_text(raw_text)
        print("\n📊 analyze_text() output:")
        print(json.dumps({k: v if k != "text_embedding" else f"[{len(v)} floats]"
                          for k, v in result.items()}, indent=2))