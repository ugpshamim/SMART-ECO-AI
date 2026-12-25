"""SMART ECO AI FastAPI backend: keep legacy 29/30-class model and add new 4-class model.

Existing frontend continues to call POST /predict. That route uses the NEW 4-class model
by default and keeps the existing JSON response keys. Use POST /predict?model=legacy or
POST /predict-legacy to run the old classifier without changing frontend files.
"""
import io
import os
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
NEW_CLASSES_EXPECTED = ["battery", "e_waste", "hazardous_special", "sanitary_waste"]

legacy_model = None
new_model = None
new_classes = NEW_CLASSES_EXPECTED.copy()
legacy_load_error = None
new_load_error = None

app = FastAPI(title="SMART ECO AI Dual Model Waste Classifier", version="2.0.0")

# Keep the static GitHub Pages frontend compatible. For production, set FRONTEND_ORIGIN
# to your exact GitHub Pages origin (for example https://ugpshamim.github.io).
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
    """Reassemble old GitHub-uploaded 4 MB weight chunks when the full H5 is absent."""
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
        print("SMART ECO AI LEGACY MODEL LOADED (30-class classifier)")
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
            import json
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
        if new_classes != NEW_CLASSES_EXPECTED:
            print("NOTE: New model class order is:", new_classes)
        new_load_error = None
        print("SMART ECO AI NEW 4-CLASS MODEL LOADED SUCCESSFULLY!")
        print("Classes:", new_classes)
    except Exception as exc:
        new_model = None
        new_load_error = str(exc)
        print("NEW 4-CLASS MODEL LOAD FAILED:", exc)
        traceback.print_exc()


@app.get("/")
def home():
    return {
        "service": "SMART ECO AI Dual Model Waste Classifier",
        "status": "online",
        "endpoint": "/predict",
        "default_model": "new-4-class",
        "new_model_loaded": new_model is not None,
        "legacy_model_loaded": legacy_model is not None,
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": new_model is not None,  # compatible with old health-check field
        "new_model_loaded": new_model is not None,
        "new_classes": new_classes,
        "legacy_model_loaded": legacy_model is not None,
        "legacy_classes": len(LEGACY_CLASSES),
        "new_model_error": new_load_error,
        "legacy_model_error": legacy_load_error,
    }


def prepare_image(raw: bytes):
    try:
        image = Image.open(io.BytesIO(raw)).convert("RGB").resize((224, 224))
        return np.expand_dims(np.asarray(image, dtype=np.float32), axis=0)
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid image.")


def get_bin_guide(label: str, use_new_model: bool):
    if use_new_model:
        if label in {"battery", "e_waste", "hazardous_special"}:
            return "SPECIAL", "Special/hazardous waste; use an authorized collection point and follow local rules."
        if label == "sanitary_waste":
            return "SANITARY", "Sanitary waste; wrap securely and follow local municipal disposal rules."
        return "SPECIAL", "Special waste; verify local municipal disposal instructions."
    wet_classes = {"coffee_grounds", "eggshells", "food_waste", "tea_bags"}
    stream = "GREEN" if label in wet_classes else "BLUE"
    text = "Wet waste; verify local municipal rules" if stream == "GREEN" else "Dry waste; verify local municipal rules"
    return stream, text


async def run_prediction(file: UploadFile, model_choice: str):
    selected_model = new_model if model_choice == "new" else legacy_model
    classes = new_classes if model_choice == "new" else LEGACY_CLASSES
    if selected_model is None:
        reason = new_load_error if model_choice == "new" else legacy_load_error
        raise HTTPException(status_code=503, detail=f"Requested AI model is not loaded. {reason or ''}")
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload an image file.")
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds the 10 MB limit.")
    image_array = prepare_image(raw)
    try:
        predictions = selected_model.predict(image_array, verbose=0)[0]
    except Exception as exc:
        print("AI prediction error:", exc)
        raise HTTPException(status_code=500, detail="AI prediction failed.") from exc
    index = int(np.argmax(predictions))
    label = classes[index]
    confidence = float(predictions[index]) * 100.0
    bin_name, stream_text = get_bin_guide(label, model_choice == "new")
    return {
        "success": True,
        "label": label,
        "display_name": label.replace("_", " ").title(),
        "confidence": round(confidence, 2),
        "waste_stream": stream_text,
        "bin": bin_name,
        "model_used": "new-4-class" if model_choice == "new" else "legacy-30-class",
        "note": "AI prediction is a model estimate, not a guarantee. Bin guidance is general; local municipal rules and item contamination may change disposal.",
    }


@app.post("/predict")
async def predict(file: UploadFile = File(...), model: str = Query(default="new", pattern="^(new|legacy)$")):
    """Existing frontend route: new model by default; ?model=legacy selects old model."""
    return await run_prediction(file, model)


@app.post("/predict-legacy")
async def predict_legacy(file: UploadFile = File(...)):
    """Direct route for the original classifier, useful for Swagger/API testing."""
    return await run_prediction(file, "legacy")
