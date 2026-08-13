"""
clip_scorer.py
Computes cosine similarity between a car damage image and
claim text using OpenAI's CLIP model (no fine-tuning needed).
"""

import torch
import torch.nn.functional as F
from PIL import Image
from transformers import CLIPProcessor, CLIPModel


class CLIPScorer:

    def __init__(self):
        model_name = "openai/clip-vit-base-patch32"
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Loading CLIP on {self.device}...")
        self.processor = CLIPProcessor.from_pretrained(model_name)
        self.model = CLIPModel.from_pretrained(model_name).to(self.device)
        self.model.eval()
        print("CLIP ready.")

    def score(self, image_path: str, text: str) -> float:
        """
        Returns cosine similarity between image and text embeddings.
        Output: float between 0.0 and 1.0
          - High score (~0.8+) means image and text match well
          - Low score (~0.2-) means they are inconsistent
        """
        image = Image.open(image_path).convert("RGB")

        inputs = self.processor(
            text=[text],
            images=image,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=77,
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self.model(
                input_ids=inputs["input_ids"],
                attention_mask=inputs["attention_mask"],
                pixel_values=inputs["pixel_values"],
                return_dict=True,
            )

            image_features = outputs.image_embeds
            text_features = outputs.text_embeds

            # Normalize to unit vectors then cosine similarity
            image_features = F.normalize(image_features, dim=-1)
            text_features = F.normalize(text_features, dim=-1)
            similarity = (image_features * text_features).sum(dim=-1).item()

        # Map from [-1, 1] to [0, 1]
        similarity_normalized = (similarity + 1) / 2
        return round(float(similarity_normalized), 4)