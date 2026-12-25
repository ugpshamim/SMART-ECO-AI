import io
import os
from pathlib import Path

import numpy as np
import keras
from PIL import Image, UnidentifiedImageError
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "model_local"
CONFIG_PATH = MODEL_DIR / "config.json"
WEIGHTS_PATH = MODEL_DIR / "model.weights.h5"

CLASS_NAMES = [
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

MAX_IMAGE_BYTES = 10 * 1024 * 1024
model = None

app = FastAPI(title="SMART ECO AI Waste Classifier", version="1.0.0")

# Set FRONTEND_ORIGIN to the exact GitHub Pages origin for tighter CORS.
# During initial deployment, '*' allows the static frontend to call this API.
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

@app.on_event("startup")
def rebuild_weights_from_parts():
    """Rebuild the original H5 weights from GitHub-web-upload-friendly chunks."""
    if WEIGHTS_PATH.exists() and WEIGHTS_PATH.stat().st_size == 28042792:
        return

    parts_dir = MODEL_DIR / "weights_parts"
    parts = sorted(parts_dir.glob("part_*.bin")) if parts_dir.exists() else []
    if not parts:
        raise RuntimeError(
            "Model weights are missing. Upload all files from "
            "model_local/weights_parts/ along with model_local/config.json."
        )

    temporary_path = WEIGHTS_PATH.with_suffix(".h5.tmp")
    with temporary_path.open("wb") as output_file:
        for part in parts:
            output_file.write(part.read_bytes())

    if temporary_path.stat().st_size != 28042792:
        temporary_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"Rebuilt model weights have an unexpected size "
            f"({temporary_path.stat().st_size} bytes). Make sure every "
            f"model_local/weights_parts/ file was uploaded."
        )

    temporary_path.replace(WEIGHTS_PATH)


def load_model():
    global model
    rebuild_weights_from_parts()
    if not CONFIG_PATH.exists() or not WEIGHTS_PATH.exists():
        raise RuntimeError(
            "Model files missing. Expected model_local/config.json and "
            "model_local/model.weights.h5 beside main.py."
        )
    config_text = CONFIG_PATH.read_text(encoding="utf-8")
    model = keras.models.model_from_json(config_text)
    model.load_weights(str(WEIGHTS_PATH))
    if model.output_shape[-1] != len(CLASS_NAMES):
        raise RuntimeError(
            f"Model output count ({model.output_shape[-1]}) does not match "
            f"class list ({len(CLASS_NAMES)}). Check class-index order."
        )

@app.on_event("startup")
def startup_load_ai_model():
    try:
        load_model()
        print("SMART ECO AI MODEL LOADED SUCCESSFULLY!")
    except Exception:
        import traceback
        print("SMART ECO AI MODEL LOADING FAILED:")
        traceback.print_exc()

@app.get("/")
def home():
    return {
        "service": "SMART ECO AI Waste Classifier",
        "status": "online",
        "endpoint": "/predict",
        "model_loaded": model is not None,
    }

@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": model is not None}

@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    if model is None:
        raise HTTPException(status_code=503, detail="AI model is not loaded yet.")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload an image file.")

    raw = await file.read(MAX_IMAGE_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds the 10 MB limit.")

    try:
        image = Image.open(io.BytesIO(raw)).convert("RGB")
        image = image.resize((224, 224))
        image_array = np.asarray(image, dtype=np.float32)
        image_array = np.expand_dims(image_array, axis=0)
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid image.")

    try:
        predictions = model.predict(image_array, verbose=0)[0]
    except Exception as exc:
        raise HTTPException(status_code=500, detail="AI prediction failed.") from exc

    index = int(np.argmax(predictions))
    label = CLASS_NAMES[index]
    confidence = float(predictions[index]) * 100.0

    wet_classes = {"coffee_grounds", "eggshells", "food_waste", "tea_bags"}
    stream = "GREEN" if label in wet_classes else "BLUE"
    stream_text = "Wet waste; verify local municipal rules" if stream == "GREEN" else "Dry waste; verify local municipal rules"

    display_name = label.replace("_", " ").title()
    return {
        "success": True,
        "label": label,
        "display_name": display_name,
        "confidence": round(confidence, 2),
        "waste_stream": stream_text,
        "bin": stream,
        "note": "AI prediction is a model estimate, not a guarantee. Bin guidance is general; local municipal rules and item contamination may change disposal.",
    }
