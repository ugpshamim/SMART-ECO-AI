"""SMART ECO AI cascade backend.

Default /predict uses both existing classifiers:
- The 30-class legacy model handles common recyclable/organic categories.
- The 5-class model checks special waste and other_waste.
- Special classes are accepted only above a high confidence + margin threshold.
- other_waste is routed to the legacy classifier for a more specific category.

No model weights or training datasets are changed.
"""
import io
import os
import json
import traceback
from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image, UnidentifiedImageError
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "model_local"
LEGACY_CONFIG = MODEL_DIR / "config.json"
LEGACY_WEIGHTS = MODEL_DIR / "model.weights.h5"
NEW_MODEL_PATH = MODEL_DIR / "new_waste_model.keras"
NEW_CLASSES_PATH = MODEL_DIR / "classes.json"
MAX_IMAGE_BYTES = 10 * 1024 * 1024

# Existing trained 30-class model labels. Keep this order aligned to its output.
LEGACY_CLASSES = [
    "aerosol_cans", "aluminum_food_cans", "aluminum_soda_cans",
    "cardboard_boxes", "cardboard_packaging", "clothing", "coffee_grounds",
    "disposable_plastic_cutlery", "eggshells", "food_waste",
    "glass_beverage_bottles", "glass_cosmetic_containers", "glass_food_jars",
    "magazines", "newspaper", "office_paper", "paper_cups",
    "plastic_cup_lids", "plastic_detergent_bottles", "plastic_food_containers",
    "plastic_shopping_bags", "plastic_soda_bottles", "plastic_straws",
    "plastic_trash_bags", "plastic_water_bottles", "shoes", "steel_food_cans",
    "styrofoam_cups", "styrofoam_food_containers", "tea_bags"
]
NEW_CLASSES_EXPECTED = ["battery", "e_waste", "hazardous_special", "other_waste", "sanitary_waste"]

# Conservative gate: 4-class softmax always picks a class, even for unrelated photos.
# Raise/lower only after testing on real photos of specials AND ordinary items.
SPECIAL_MIN_CONFIDENCE = float(os.getenv("SPECIAL_MIN_CONFIDENCE", "88.0"))
SPECIAL_MIN_MARGIN = float(os.getenv("SPECIAL_MIN_MARGIN", "25.0"))

legacy_model = None
new_model = None
new_classes = NEW_CLASSES_EXPECTED.copy()
legacy_load_error = None
new_load_error = None

app = FastAPI(title="SMART ECO AI Cascade Waste Classifier", version="3.0.0")

frontend_origin = os.getenv("FRONTEND_ORIGIN", "*").strip()
allowed_origins = ["*"] if frontend_origin == "*" else [
    origin.strip() for origin in frontend_origin.split(",") if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def rebuild_legacy_weights_if_needed():
    """Reassemble existing GitHub-uploaded weight chunks when full H5 is absent."""
    expected_size = 28042792
    if LEGACY_WEIGHTS.exists() and LEGACY_WEIGHTS.stat().st_size == expected_size:
        return
    parts_dir = MODEL_DIR / "weights_parts"
    parts = sorted(parts_dir.glob("part_*.bin")) if parts_dir.exists() else []
    if not parts:
        raise FileNotFoundError("Legacy model weights/config not found in model_local.")
    temp_path = LEGACY_WEIGHTS.with_suffix(".h5.tmp")
    with temp_path.open("wb") as out:
        for part in parts:
            out.write(part.read_bytes())
    if temp_path.stat().st_size != expected_size:
        size = temp_path.stat().st_size
        temp_path.unlink(missing_ok=True)
        raise RuntimeError(f"Legacy weights size mismatch: {size} bytes, expected {expected_size}.")
    temp_path.replace(LEGACY_WEIGHTS)


@app.on_event("startup")
def load_both_models():
    global legacy_model, new_model, new_classes, legacy_load_error, new_load_error

    try:
        if not LEGACY_CONFIG.exists():
            raise FileNotFoundError(f"Missing {LEGACY_CONFIG}")
        rebuild_legacy_weights_if_needed()
        architecture = LEGACY_CONFIG.read_text(encoding="utf-8")
        legacy_model = tf.keras.models.model_from_json(architecture)
        legacy_model.load_weights(str(LEGACY_WEIGHTS))
        if int(legacy_model.output_shape[-1]) != len(LEGACY_CLASSES):
            raise RuntimeError(
                f"Legacy output count {legacy_model.output_shape[-1]} != {len(LEGACY_CLASSES)} class names"
            )
        legacy_load_error = None
        print("SMART ECO AI LEGACY 30-CLASS MODEL LOADED")
    except Exception as exc:
        legacy_model = None
        legacy_load_error = str(exc)
        print("LEGACY MODEL LOAD FAILED:", exc)
        traceback.print_exc()

    try:
        if not NEW_MODEL_PATH.exists():
            raise FileNotFoundError(f"Missing {NEW_MODEL_PATH}")
        new_model = tf.keras.models.load_model(str(NEW_MODEL_PATH), compile=False)
        if NEW_CLASSES_PATH.exists():
            loaded_names = json.loads(NEW_CLASSES_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded_names, dict):
                loaded_names = loaded_names.get("classes", loaded_names.get("class_names", []))
            if not isinstance(loaded_names, list) or not loaded_names:
                raise ValueError("classes.json must contain a JSON list of class names.")
            new_classes = [str(name) for name in loaded_names]
        if int(new_model.output_shape[-1]) != len(new_classes):
            raise RuntimeError(
                f"New model output count {new_model.output_shape[-1]} != {len(new_classes)} class names"
            )
        new_load_error = None
        print("SMART ECO AI NEW 5-CLASS MODEL LOADED:", new_classes)
    except Exception as exc:
        new_model = None
        new_load_error = str(exc)
        print("NEW 5-CLASS MODEL LOAD FAILED:", exc)
        traceback.print_exc()


@app.get("/")
def home():
    return {
        "service": "SMART ECO AI Cascade Waste Classifier",
        "status": "online",
        "endpoint": "/predict",
        "default_model": "auto-cascade",
        "special_gate_confidence": SPECIAL_MIN_CONFIDENCE,
        "special_gate_margin": SPECIAL_MIN_MARGIN,
        "new_model_loaded": new_model is not None,
        "legacy_model_loaded": legacy_model is not None,
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": legacy_model is not None or new_model is not None,
        "new_model_loaded": new_model is not None,
        "new_classes": new_classes,
        "legacy_model_loaded": legacy_model is not None,
        "legacy_classes": len(LEGACY_CLASSES),
        "special_gate_confidence": SPECIAL_MIN_CONFIDENCE,
        "special_gate_margin": SPECIAL_MIN_MARGIN,
        "new_model_error": new_load_error,
        "legacy_model_error": legacy_load_error,
    }


def prepare_image(raw: bytes):
    try:
        image = Image.open(io.BytesIO(raw)).convert("RGB").resize((224, 224))
        return np.expand_dims(np.asarray(image, dtype=np.float32), axis=0)
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid image.")


def predict_one(model, image_array, classes):
    scores = np.asarray(model.predict(image_array, verbose=0)[0], dtype=float)
    if scores.ndim != 1 or len(scores) != len(classes):
        raise RuntimeError("Model output and class list do not match.")
    order = np.argsort(scores)[::-1]
    top_idx = int(order[0])
    second_score = float(scores[order[1]]) if len(order) > 1 else 0.0
    return {
        "label": classes[top_idx],
        "confidence": float(scores[top_idx]) * 100.0,
        "margin": (float(scores[top_idx]) - second_score) * 100.0,
        "scores": scores,
    }


def get_bin_guide(label: str):
    wet_classes = {"coffee_grounds", "eggshells", "food_waste", "tea_bags"}
    special_classes = {"battery", "e_waste", "hazardous_special"}
    if label in special_classes:
        return "SPECIAL", "Battery/e-waste/special items should go to an authorized collection point. Do not place them in ordinary bins."
    if label == "sanitary_waste":
        return "SANITARY", "Wrap sanitary waste securely and follow local municipal disposal rules."
    if label in wet_classes:
        return "GREEN", "Wet/biodegradable waste; verify local municipal rules."
    return "BLUE", "Dry waste; clean and sort recyclable items where possible. Verify local municipal rules."


async def run_prediction(file: UploadFile, model_choice: str):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload an image file.")
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds the 10 MB limit.")
    image_array = prepare_image(raw)

    special_result = None
    if new_model is not None:
        try:
            special_result = predict_one(new_model, image_array, new_classes)
        except Exception as exc:
            print("Special model prediction failed:", exc)

    # Explicit testing options remain available.
    if model_choice == "new":
        if new_model is None:
            raise HTTPException(status_code=503, detail=f"New 5-class model unavailable. {new_load_error or ''}")
        chosen = special_result
        model_used = "new-5-class"
    elif model_choice == "legacy":
        if legacy_model is None:
            raise HTTPException(status_code=503, detail=f"Legacy model unavailable. {legacy_load_error or ''}")
        chosen = predict_one(legacy_model, image_array, LEGACY_CLASSES)
        model_used = "legacy-30-class"
    else:
        # Default cascade: only accept special model output when it passes both
        # a high score and a clear lead. Otherwise use the broad existing model.
        special_labels = {"battery", "e_waste", "hazardous_special", "sanitary_waste"}
        accepted_special = (
            special_result is not None
            and special_result["label"] in special_labels
            and special_result["confidence"] >= SPECIAL_MIN_CONFIDENCE
            and special_result["margin"] >= SPECIAL_MIN_MARGIN
        )

        if accepted_special:
            chosen = special_result
            model_used = "new-special-gated"
        elif legacy_model is not None:
            chosen = predict_one(legacy_model, image_array, LEGACY_CLASSES)
            model_used = "legacy-fallback"
        elif special_result is not None:
            chosen = special_result
            model_used = "special-only-no-legacy"
        else:
            raise HTTPException(status_code=503, detail="No AI model is available.")

    label = chosen["label"]
    confidence = chosen["confidence"]
    bin_name, stream_text = get_bin_guide(label)

    return {
        "success": True,
        "label": label,
        "display_name": label.replace("_", " ").title(),
        "confidence": round(confidence, 2),
        "waste_stream": stream_text,
        "bin": bin_name,
        "model_used": model_used,
        "special_model_label": special_result["label"] if special_result else None,
        "special_model_confidence": round(special_result["confidence"], 2) if special_result else None,
        "special_model_margin": round(special_result["margin"], 2) if special_result else None,
        "note": "AI prediction is an estimate, not a guarantee. This classifier only knows its trained categories; verify disposal guidance with local rules.",
    }


@app.post("/predict")
async def predict(file: UploadFile = File(...), model: str = Query(default="auto", pattern="^(auto|new|legacy)$")):
    """Default auto cascade. Use ?model=legacy or ?model=new for controlled testing."""
    return await run_prediction(file, model)


@app.post("/predict-legacy")
async def predict_legacy(file: UploadFile = File(...)):
    return await run_prediction(file, "legacy")
