# clip_scorer.py  —  Member 3
# Computes image-text similarity using OpenAI CLIP
# No training — out-of-the-box zero-shot similarity

import torch
from transformers import CLIPProcessor, CLIPModel
from PIL import Image


class CLIPScorer:

    def __init__(self):
        print("Loading CLIP...")
        self.device    = "cuda" if torch.cuda.is_available() else "cpu"
        self.model     = CLIPModel.from_pretrained(
                             "openai/clip-vit-base-patch32"
                         ).to(self.device)
        self.processor = CLIPProcessor.from_pretrained(
                             "openai/clip-vit-base-patch32"
                         )
        self.model.eval()
        print(f"CLIP loaded on {self.device}")

    def score(self, image_path: str, claim_text: str) -> float:
        """
        Returns cosine similarity normalised to 0-1.
        Higher = image and text agree  → likely genuine
        Lower  = image and text differ → likely fraud
        """
        image  = Image.open(image_path).convert("RGB")
        inputs = self.processor(
            text=[claim_text],
            images=image,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=77,
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        with torch.no_grad():
            out = self.model(**inputs)

        sim = torch.nn.functional.cosine_similarity(
            out.image_embeds, out.text_embeds
        ).item()

        # cosine similarity is in [-1, 1] → normalise to [0, 1]
        return round((sim + 1) / 2, 4)

    def interpret(self, score: float) -> str:
        if score >= 0.65:
            return "High similarity — consistent with genuine claim"
        elif score >= 0.45:
            return "Medium similarity — requires further review"
        return "Low similarity — image and text are inconsistent"