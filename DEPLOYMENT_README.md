# SMART ECO AI - Online Deployment

## Project contents
- `index.html`, `style.css`, `script.js`: static frontend
- `main.py`: FastAPI image prediction backend
- `model_local/config.json` + `model_local/model.weights.h5`: local Keras model files
- `requirements.txt`: pinned backend dependencies
- `.python-version`: Python 3.10.11 hint
- `render.yaml`: Render Blueprint service configuration

## Important
The ZIP you supplied had the frontend, requirements and model files, but did **not** include the Python FastAPI entrypoint (`main.py`). This deployment package adds it.

The backend reconstructs the Keras model from `config.json` and loads `model.weights.h5`. The 30 labels are listed in the same alphabetic order shown in the model README. Verify class-index order against the original training/export code if available before treating predictions as production-grade.

## Deploy backend on Render
1. Create a GitHub repository for this project.
2. Extract this ZIP and upload the **contents of this folder** to the repository root (so `main.py`, `render.yaml`, `index.html` and `model_local/` are at the repo root).
3. In Render, choose **New + > Blueprint** and connect the GitHub repository. Render reads `render.yaml`.
   - Alternatively create a **Web Service** manually with Root Directory blank (repo root), Build Command `pip install -r requirements.txt`, Start Command `uvicorn main:app --host 0.0.0.0 --port $PORT`.
4. Wait for the build and deploy to finish. Check `https://YOUR-RENDER-SERVICE.onrender.com/health`. It should return JSON with `"model_loaded": true`.
5. Open `https://YOUR-RENDER-SERVICE.onrender.com/` to see service status.
6. Copy the actual Render URL. In `script.js`, replace `https://YOUR-RENDER-SERVICE.onrender.com/predict` with `https://YOUR-ACTUAL-SERVICE.onrender.com/predict`.
7. Commit/push the changed `script.js` to GitHub.

## Deploy frontend on GitHub Pages
1. In the GitHub repo, open Settings > Pages.
2. Choose deploy from branch (usually `main`, folder `/`), save.
3. Wait for GitHub Pages to publish, then open the public site URL and test upload + prediction.

## API checks
- `GET /` service info
- `GET /health` model readiness
- `POST /predict` accepts multipart form data with field name `file`

## Notes / limitations
- Render free instances may have limited RAM and can sleep when idle. TensorFlow installation is large; the first deploy may take time or fail if the service exceeds available memory.
- Model confidence is a prediction score, not guaranteed accuracy. The model README reports 87.3% validation accuracy on its dataset, not a guarantee on real-world photos.
- The bin mapping is a simple prototype mapping: coffee grounds, eggshells, food waste and tea bags -> Green; all other classes -> Blue. This is not a definitive municipal waste rule. Sanitary/special waste categories are not separately predicted by this model.
- `FRONTEND_ORIGIN` is currently `*` for easy initial setup. After deployment, set it to your exact GitHub Pages origin (e.g. `https://username.github.io`) in Render environment settings for tighter CORS.
- Do not upload API keys, passwords, or private credentials into the repository.
