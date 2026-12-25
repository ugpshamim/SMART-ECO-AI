SMART ECO AI — CLEAN REUPLOAD PACKAGE

This package is arranged for the current FastAPI/Render backend:
- main.py and render.yaml are at repository root.
- model_local/config.json and metadata.json are in model_local/.
- The 28 MB model weights are split into 4 MiB parts under model_local/weights_parts/.
  Each part is small enough for GitHub's browser file upload limit.
- On Render startup, main.py joins those parts into model_local/model.weights.h5,
  then loads the Keras model.

IMPORTANT:
1. Extract this ZIP. Upload the CONTENTS of the extracted folder to the root of
   the existing GitHub repository (not the ZIP itself and not a parent folder).
2. Include EVERY file and subfolder, especially all model_local/weights_parts/part_*.bin files.
3. Do not upload a separate large model.weights.h5 file; the backend reconstructs it.
4. GitHub's web uploader should accept each chunk individually, but still verify all
   part files appear in the repository after upload.
5. Render Root Directory should be blank. Use the root render.yaml Blueprint or the
   existing service's Build Command: pip install -r requirements.txt and
   Start Command: uvicorn main:app --host 0.0.0.0 --port $PORT.
6. Python is pinned to 3.11.11 for the Keras version used here.
7. After uploading, trigger a fresh Render deploy and inspect logs.

Frontend:
- index.html, style.css and script.js are included.
- After Render becomes Live, replace the placeholder API URL in script.js with
  your real Render service URL ending in /predict, then commit/push that update.
- Deploy the static frontend using GitHub Pages.

Model limitation:
- The classifier's prediction is an estimate and bin guidance is general. Confirm
  disposal rules with local municipal guidance.
- This package has not been tested by running TensorFlow inference on Render.
  Render's free memory limit may still cause a model-load crash; logs will show that.


## Install like an app (PWA)
This project now includes a web app manifest, service worker and install button. Deploy the frontend on HTTPS (GitHub Pages is HTTPS) and connect it to the deployed FastAPI Render API by changing `AI_API_URL` in `script.js` to your actual Render URL ending in `/predict`. The app shell can reopen offline after it has been visited once, but **AI classification needs an internet connection and the live backend**. Camera permission works on HTTPS or localhost.

### Phone (Android / Chrome)
1. Open your live GitHub Pages website in Chrome.
2. Tap **Install App** if shown, or Chrome menu (⋮) > **Install app** / **Add to Home screen**.
3. Launch SMART ECO AI from the new home-screen icon. Tap **Use camera**, allow permission, capture waste, then tap **Detect waste**.

### Laptop / Desktop (Chrome or Edge)
1. Open the live HTTPS website.
2. Click **Install App** if shown, or use the browser's install icon/menu > **Install SMART ECO AI**.
3. Use **Use camera** to open the webcam, or upload an image.

### Important
The ZIP is prepared for deployment, but the live Render backend URL must be inserted before AI detection can work online. The model runs on the backend, not inside the phone browser. Camera access is blocked by most browsers on plain non-secure HTTP websites except localhost.


## Run on your own Windows PC (local)
1. Install Python 3.11 if it is not already installed. During installation select **Add Python to PATH**.
2. Extract this ZIP.
3. Double-click `SETUP_LOCAL.bat` once. It downloads Python packages, so the first setup needs internet and may take a while.
4. When it says setup finished, double-click `START_SMART_ECO_AI.bat`. Keep both black command windows open.
5. The browser opens `http://127.0.0.1:5500`. Click **Use camera**, allow permission, capture an item, then click **Detect waste**. The local AI backend is at `http://127.0.0.1:8000`.
6. After packages and model are set up, local inference can work without internet.

The local launcher uses localhost API. For GitHub Pages / online use, edit `AI_API_URL` in `script.js` to the actual Render API URL ending with `/predict`, then push that updated file. A phone cannot access your PC's `127.0.0.1` backend; online use needs a deployed backend.
