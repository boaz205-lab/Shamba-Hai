from __future__ import annotations

import io
import json
import os
import time
from pathlib import Path
from typing import Any, Optional

from app.config import BASE_DIR

try:
    import numpy as np
    import onnxruntime as ort
    from PIL import Image
except ImportError:  # pragma: no cover
    np = None  # type: ignore
    ort = None  # type: ignore
    Image = None  # type: ignore

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None  # type: ignore

MOBILENET_REPO = "onnx-community/mobilenet_v2_1.0_224-plant-disease-identification-ONNX"
MOBILENET_DIR = Path(os.getenv("PLANT_MODEL_DIR", str(BASE_DIR / "data" / "models" / "plant_disease_mobilenetv2")))
PLANTCLEF_REPO = "PlantNet/mobilenetv4-conv-s-plantclef2024"
PLANTCLEF_DIR = Path(os.getenv("PLANTCLEF_MODEL_DIR", str(BASE_DIR / "data" / "models" / "plantclef2024")))
PLANTCLEF_MIN_BYTES = 49_000_000

# Map PlantVillage class prefixes to canonical crop keys in app/language.py
LABEL_CROP_MAP: dict[str, str] = {
    "corn (maize)": "maize",
    "maize": "maize",
    "potato": "potatoes",
    "tomato": "tomatoes",
    "bell pepper": "peppers",
    "pepper": "peppers",
    "soybean": "soybeans",
    "squash": "cabbage",
    "apple": "avocado",
    "orange": "mangoes",
}

# Map botanical scientific species/genera from PlantCLEF 7,806-species model to canonical crops
SCIENTIFIC_CROP_MAP: dict[str, str] = {
    "zea mays": "maize",
    "phaseolus vulgaris": "beans",
    "phaseolus": "beans",
    "solanum lycopersicum": "tomatoes",
    "solanum tuberosum": "potatoes",
    "ipomoea batatas": "sweet_potatoes",
    "oryza sativa": "rice",
    "oryza": "rice",
    "coffea": "coffee",
    "camellia sinensis": "tea",
    "manihot esculenta": "cassava",
    "sorghum": "sorghum",
    "eleusine coracana": "millet",
    "pennisetum glaucum": "millet",
    "allium cepa": "onions",
    "brassica oleracea": "cabbage",
    "daucus carota": "carrots",
    "capsicum": "peppers",
    "musa": "bananas",
    "persea americana": "avocado",
    "mangifera indica": "mangoes",
    "passiflora edulis": "passion_fruit",
    "triticum": "wheat",
    "hordeum vulgare": "barley",
    "helianthus annuus": "sunflower",
    "vigna unguiculata": "cowpeas",
    "cajanus cajan": "pigeon_peas",
    "vigna radiata": "green_grams",
    "arachis hypogaea": "groundnuts",
    "glycine max": "soybeans",
    "colocasia esculenta": "arrowroots",
    "saccharum": "sugarcane",
}


def _softmax(logits: Any) -> Any:
    x = logits - np.max(logits)
    exp = np.exp(x)
    return exp / np.sum(exp)


class OpenSourcePlantVision:
    """
    Zero-API-key, open-source real-time ONNX plant species & crop disease classifier.
    - Disease & 14-crop baseline: `onnx-community/mobilenet_v2_1.0_224-plant-disease-identification-ONNX` (2.6 MB)
    - 7,806-species botanical recognition: `PlantNet/mobilenetv4-conv-s-plantclef2024` (49.9 MB, Apache-2.0)
    """

    def __init__(
        self,
        model_dir: Optional[Path] = None,
        plantclef_dir: Optional[Path] = None,
        allow_auto_download: bool = True,
    ) -> None:
        self.model_dir = Path(model_dir or MOBILENET_DIR)
        self.plantclef_dir = Path(plantclef_dir or PLANTCLEF_DIR)
        self.allow_auto_download = allow_auto_download
        self._session: Any = None
        self._labels: dict[int, str] = {}
        self._pc_session: Any = None
        self._pc_labels: list[dict[str, str]] = []

    @staticmethod
    def dependencies_available() -> bool:
        return np is not None and ort is not None and Image is not None

    def warmup(self) -> dict[str, bool]:
        """Preload available ONNX sessions at app startup for sub-100ms real-time inference."""
        return {
            "mobilenet_disease_loaded": self.ensure_mobilenet_loaded(),
            "plantclef_species_loaded": self.ensure_plantclef_loaded(),
        }

    def _download_file(self, url: str, dest: Path) -> bool:
        if not self.allow_auto_download or requests is None:
            return False
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with requests.get(url, stream=True, timeout=60) as resp:
                if resp.status_code >= 400:
                    return False
                tmp = dest.with_suffix(dest.suffix + ".part")
                with open(tmp, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=65536):
                        if chunk:
                            f.write(chunk)
                tmp.replace(dest)
            return True
        except Exception:
            return False

    def ensure_mobilenet_loaded(self) -> bool:
        if not self.dependencies_available():
            return False
        if self._session is not None and self._labels:
            return True

        model_path = self.model_dir / "model_quantized.onnx"
        config_path = self.model_dir / "config.json"

        if not config_path.exists():
            self._download_file(f"https://huggingface.co/{MOBILENET_REPO}/resolve/main/config.json", config_path)
        if not model_path.exists():
            self._download_file(
                f"https://huggingface.co/{MOBILENET_REPO}/resolve/main/onnx/model_quantized.onnx",
                model_path,
            )

        if not model_path.exists() or not config_path.exists():
            return False

        try:
            cfg = json.loads(config_path.read_text(encoding="utf-8"))
            raw_id2label = cfg.get("id2label", {})
            self._labels = {int(k): str(v) for k, v in raw_id2label.items()}
            self._session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
            return True
        except Exception:
            self._session = None
            return False

    def ensure_plantclef_loaded(self) -> bool:
        """Load 7,806-species open-source Pl@ntNet ONNX model when complete on disk."""
        if not self.dependencies_available():
            return False
        if self._pc_session is not None and self._pc_labels:
            return True

        model_path = self.plantclef_dir / "model.onnx"
        labels_path = self.plantclef_dir / "labels.json"
        if not (model_path.exists() and labels_path.exists()):
            return False
        if model_path.stat().st_size < PLANTCLEF_MIN_BYTES:
            return False

        try:
            raw_labels = json.loads(labels_path.read_text(encoding="utf-8"))
            parsed: list[dict[str, str]] = []
            if isinstance(raw_labels, list):
                for entry in raw_labels:
                    if isinstance(entry, dict):
                        parsed.append(
                            {
                                "species_id": str(entry.get("species_id", "")),
                                "species": str(entry.get("species", "")),
                                "genus": str(entry.get("genus", "")),
                                "family": str(entry.get("family", "")),
                            }
                        )
                    else:
                        parsed.append({"species_id": "", "species": str(entry), "genus": "", "family": ""})
            self._pc_labels = parsed
            self._pc_session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
            return True
        except Exception:
            self._pc_session = None
            return False

    @staticmethod
    def _preprocess_mobilenet(image_bytes: bytes) -> Any:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        w, h = img.size
        if w < h:
            new_w = 256
            new_h = max(256, int(round(h * 256 / max(w, 1))))
        else:
            new_h = 256
            new_w = max(256, int(round(w * 256 / max(h, 1))))
        img = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
        left = (new_w - 224) // 2
        top = (new_h - 224) // 2
        img = img.crop((left, top, left + 224, top + 224))
        arr = np.asarray(img, dtype=np.float32) / 255.0
        arr = (arr - 0.5) / 0.5
        return np.transpose(arr, (2, 0, 1))[None, ...]

    @staticmethod
    def _preprocess_plantclef(image_bytes: bytes) -> Any:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        w, h = img.size
        scale_target = int(round(512 / 0.95))
        if w < h:
            new_w = scale_target
            new_h = max(scale_target, int(round(h * scale_target / max(w, 1))))
        else:
            new_h = scale_target
            new_w = max(scale_target, int(round(w * scale_target / max(h, 1))))
        img = img.resize((new_w, new_h), Image.Resampling.BICUBIC)
        left = (new_w - 512) // 2
        top = (new_h - 512) // 2
        img = img.crop((left, top, left + 512, top + 512))
        arr = np.asarray(img, dtype=np.float32) / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        arr = (arr - mean) / std
        return np.transpose(arr, (2, 0, 1))[None, ...]

    @staticmethod
    def infer_crop_from_label(label: str) -> Optional[str]:
        low = label.lower()
        for key, canonical in LABEL_CROP_MAP.items():
            if key in low:
                return canonical
        return None

    @staticmethod
    def infer_crop_from_scientific(species: str) -> Optional[str]:
        low = species.lower()
        for sci, canonical in SCIENTIFIC_CROP_MAP.items():
            if sci in low:
                return canonical
        return None

    def classify(self, image_bytes: bytes, top_k: int = 3) -> Optional[dict[str, Any]]:
        t0 = time.perf_counter()
        has_mobilenet = self.ensure_mobilenet_loaded()
        has_plantclef = self.ensure_plantclef_loaded()
        if not has_mobilenet and not has_plantclef:
            return None

        top_predictions: list[dict[str, Any]] = []
        disease_label = ""
        disease_conf = 0.0
        is_healthy = True
        inferred_crop: Optional[str] = None

        if has_mobilenet:
            inp = self._preprocess_mobilenet(image_bytes)
            input_name = self._session.get_inputs()[0].name
            logits = self._session.run(None, {input_name: inp})[0][0]
            probs = _softmax(logits)
            top_indices = np.argsort(probs)[::-1][:top_k]
            top_predictions = [
                {
                    "label": self._labels.get(int(idx), f"class_{idx}"),
                    "confidence": round(float(probs[idx]), 4),
                }
                for idx in top_indices
            ]
            disease_label = top_predictions[0]["label"]
            disease_conf = top_predictions[0]["confidence"]
            is_healthy = "healthy" in disease_label.lower()
            if disease_conf >= 0.25:
                inferred_crop = self.infer_crop_from_label(disease_label)

        species_predictions: list[dict[str, Any]] = []
        species_crop: Optional[str] = None
        if has_plantclef:
            pc_inp = self._preprocess_plantclef(image_bytes)
            pc_name = self._pc_session.get_inputs()[0].name
            pc_logits = self._pc_session.run(None, {pc_name: pc_inp})[0][0]
            pc_probs = _softmax(pc_logits)
            pc_top = np.argsort(pc_probs)[::-1][:top_k]
            for idx in pc_top:
                i = int(idx)
                meta = self._pc_labels[i] if i < len(self._pc_labels) else {"species": f"species_{i}", "genus": "", "family": ""}
                species_predictions.append(
                    {
                        "species": meta.get("species", f"species_{i}"),
                        "genus": meta.get("genus", ""),
                        "family": meta.get("family", ""),
                        "confidence": round(float(pc_probs[i]), 4),
                    }
                )
            if species_predictions and species_predictions[0]["confidence"] >= 0.15:
                species_crop = self.infer_crop_from_scientific(species_predictions[0]["species"])
                if species_crop:
                    inferred_crop = species_crop

        top_conf = disease_conf or (species_predictions[0]["confidence"] if species_predictions else 0.0)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return {
            "available": True,
            "model": MOBILENET_REPO if has_mobilenet else PLANTCLEF_REPO,
            "species_model": PLANTCLEF_REPO if has_plantclef else None,
            "top_label": disease_label or (species_predictions[0]["species"] if species_predictions else ""),
            "confidence": top_conf,
            "low_confidence": inferred_crop is None and top_conf < 0.25,
            "is_healthy": is_healthy,
            "inferred_crop": inferred_crop,
            "top_predictions": top_predictions,
            "species_predictions": species_predictions,
            "inference_ms": elapsed_ms,
        }
