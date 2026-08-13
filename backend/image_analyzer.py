"""
image_analyzer.py
Member 1 — Car Damage Image Analysis Module
Loads trained ResNet50 model(s) and outputs the agreed data contract format
for integration with Member 3 (VLM fraud detection) and Member 4 (backend).
"""
import os
import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import models, transforms
from PIL import Image
import numpy as np

# ── Config ─────────────────────────────────────────────────────────
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

CLASSES = ['broken', 'dent', 'scratch', 'shattered',
           'front', 'rear', 'left_side', 'right_side', 'roof',
           'high', 'medium', 'low']

DAMAGE_TYPES = ['broken', 'dent', 'scratch', 'shattered']
LOCATIONS    = ['front', 'rear', 'left_side', 'right_side', 'roof']
SEVERITIES   = ['high', 'medium', 'low']

LOCATION_MAP = {
    'front': 'front',
    'rear': 'rear',
    'left_side': 'left_side',
    'right_side': 'right_side',
    'roof': 'roof'
}

transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406],
                          [0.229, 0.224, 0.225])
])


def build_resnet(num_classes=12):
    m = models.resnet50(weights=None)
    m.fc = nn.Sequential(
        nn.Dropout(0.5),
        nn.Linear(2048, 256),
        nn.ReLU(),
        nn.Dropout(0.3),
        nn.Linear(256, num_classes)
    )
    return m


class EmbeddingProjector(nn.Module):
    """
    Projects ResNet's 2048-dim avgpool feature down to the 512-dim
    embedding required by the data contract.
    NOTE: randomly initialized (not trained) — placeholder to satisfy
    the contract shape. Not semantically meaningful yet for similarity.
    """
    def __init__(self, in_dim=2048, out_dim=512, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.proj = nn.Linear(in_dim, out_dim)
        self.proj.eval()

    def forward(self, x):
        return self.proj(x)


def load_model(model_path, device=None):
    if device is None:
        device = DEVICE
    model = build_resnet(num_classes=len(CLASSES))
    state_dict = torch.load(model_path, map_location=device)
    model.load_state_dict(state_dict)
    model = model.to(device).eval()
    projector = EmbeddingProjector().to(device).eval()
    return model, projector, device


def load_ensemble(model_paths, weights=None, device=None):
    """
    model_paths: e.g. ["car_damage_v2.pt", "car_damage_v3.pt"]
    weights: e.g. [0.3, 0.7]
    Returns (list_of_models, weights, projector, device)
    """
    if device is None:
        device = DEVICE
    models_list = []
    for path in model_paths:
        m = build_resnet(num_classes=len(CLASSES))
        m.load_state_dict(torch.load(path, map_location=device))
        m = m.to(device).eval()
        models_list.append(m)
    if weights is None:
        weights = [1.0 / len(models_list)] * len(models_list)
    projector = EmbeddingProjector().to(device).eval()
    return models_list, weights, projector, device


def _raw_predict(image_tensor, model_or_models, weights=None, device=None):
    if device is None:
        device = DEVICE
    image_tensor = image_tensor.unsqueeze(0).to(device)
    with torch.no_grad():
        if isinstance(model_or_models, list):
            all_probs = []
            feat_accum = None
            for i, m in enumerate(model_or_models):
                feats = {}

                def hook(module, inp, out):
                    feats['avgpool'] = out.flatten(1)

                h = m.avgpool.register_forward_hook(hook)
                logits = m(image_tensor)
                probs = torch.sigmoid(logits).cpu().numpy()[0]
                all_probs.append(probs * weights[i])
                if feat_accum is None:
                    feat_accum = feats['avgpool'] * weights[i]
                else:
                    feat_accum += feats['avgpool'] * weights[i]
                h.remove()
            final_probs = np.sum(all_probs, axis=0)
            final_feats = feat_accum.squeeze(0)
            return final_probs, final_feats
        else:
            m = model_or_models
            feats = {}

            def hook(module, inp, out):
                feats['avgpool'] = out.flatten(1)

            h = m.avgpool.register_forward_hook(hook)
            logits = m(image_tensor)
            probs = torch.sigmoid(logits).cpu().numpy()[0]
            final_feats = feats['avgpool'].squeeze(0)
            h.remove()
            return probs, final_feats


def analyze_image(image_path, model, projector, device=None,
                   ensemble_weights=None, thresholds=None):
    """
    Main entry point — matches the agreed data contract.
    Returns:
        {
          "damage_type": str,
          "severity": str,
          "location": str,
          "confidence": float,
          "image_embedding": list[float]  # 512 floats
        }
    """
    if device is None:
        device = DEVICE
    if thresholds is None:
        thresholds = {c: 0.5 for c in CLASSES}
    img = Image.open(image_path).convert("RGB")
    tensor = transform(img)
    probs, raw_features = _raw_predict(tensor, model, ensemble_weights, device)
    label_probs = dict(zip(CLASSES, probs))

    damage_scores = {c: label_probs[c] for c in DAMAGE_TYPES}
    best_damage = max(damage_scores, key=damage_scores.get)
    damage_confidence = damage_scores[best_damage]
    damage_type = "none" if damage_confidence < thresholds.get(best_damage, 0.5) else best_damage

    severity_scores = {c: label_probs[c] for c in SEVERITIES}
    best_severity = max(severity_scores, key=severity_scores.get)

    location_scores = {c: label_probs[c] for c in LOCATIONS}
    best_location = max(location_scores, key=location_scores.get)
    mapped_location = LOCATION_MAP.get(best_location, best_location)

    overall_confidence = float(np.mean([
        damage_confidence,
        severity_scores[best_severity],
        location_scores[best_location]
    ]))

    with torch.no_grad():
        embedding_512 = projector(raw_features.unsqueeze(0)).squeeze(0)
    embedding_list = embedding_512.cpu().numpy().tolist()

    return {
        "damage_type": damage_type,
        "severity": best_severity,
        "location": mapped_location,
        "confidence": round(overall_confidence, 4),
        "image_embedding": embedding_list,
        "_raw_label_probs": {k: round(float(v), 4) for k, v in label_probs.items()}
    }


def _gradcam_for_single_model(image_tensor, model, target_class_idx: int):
    activations = {}
    gradients = {}

    def _save_gradient(grad):
        gradients["value"] = grad

    def _forward_hook(_, __, output):
        activations["value"] = output
        output.register_hook(_save_gradient)

    hook = model.layer4.register_forward_hook(_forward_hook)

    model.zero_grad(set_to_none=True)
    logits = model(image_tensor)
    score = logits[:, target_class_idx].sum()
    score.backward()
    hook.remove()

    if "value" not in activations or "value" not in gradients:
        raise RuntimeError("Grad-CAM hooks did not capture activations/gradients")

    acts = activations["value"]
    grads = gradients["value"]

    weights = grads.mean(dim=(2, 3), keepdim=True)
    cam = torch.relu((weights * acts).sum(dim=1, keepdim=True))
    cam = F.interpolate(cam, size=(224, 224), mode="bilinear", align_corners=False)
    cam = cam[0, 0]
    cam = cam - cam.min()
    cam = cam / cam.max().clamp_min(1e-8)
    return cam.detach().cpu().numpy()


def generate_damage_heatmap(image_path, model_or_models, output_path,
                            ensemble_weights=None, device=None, target_label=None):
    """
    Generate and save a Grad-CAM style heatmap overlay image.
    Returns absolute/relative output_path that was written.
    """
    if device is None:
        device = DEVICE

    image = Image.open(image_path).convert("RGB")
    tensor = transform(image)
    batch = tensor.unsqueeze(0).to(device)

    class_index = {label: idx for idx, label in enumerate(CLASSES)}

    if target_label not in class_index:
        probs, _ = _raw_predict(tensor, model_or_models, ensemble_weights, device)
        label_probs = dict(zip(CLASSES, probs))
        target_label = max(DAMAGE_TYPES, key=lambda lbl: label_probs[lbl])

    target_class_idx = class_index[target_label]

    if isinstance(model_or_models, list):
        if ensemble_weights is None:
            ensemble_weights = [1.0 / len(model_or_models)] * len(model_or_models)

        cams = []
        for idx, model in enumerate(model_or_models):
            cam = _gradcam_for_single_model(batch, model, target_class_idx)
            cams.append(cam * ensemble_weights[idx])
        cam_map = np.sum(cams, axis=0)
    else:
        cam_map = _gradcam_for_single_model(batch, model_or_models, target_class_idx)

    cam_map = cam_map - cam_map.min()
    cam_map = cam_map / max(float(cam_map.max()), 1e-8)

    base_img = np.asarray(image.resize((224, 224), Image.BILINEAR), dtype=np.float32)
    heat = np.clip(cam_map * 255.0, 0, 255).astype(np.uint8)
    green = np.clip(255 - np.abs(heat.astype(np.int16) - 128) * 2, 0, 255).astype(np.uint8)
    heat_rgb = np.stack([heat, green, 255 - heat], axis=-1).astype(np.float32)
    overlay = np.clip((0.45 * base_img) + (0.55 * heat_rgb), 0, 255).astype(np.uint8)

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    Image.fromarray(overlay).save(output_path)
    return output_path
