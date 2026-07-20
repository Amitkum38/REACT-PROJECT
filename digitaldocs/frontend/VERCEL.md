# Vercel deploy (frontend)

This app’s **UI** goes on Vercel. The **Python Mera Kisan API** (PDF extract, OCR, SQLite downloads) should run on a VPS / Railway / Render — not on Vercel serverless.

## 1. Deploy frontend on Vercel

### Option A — Dashboard
1. Push this repo to GitHub.
2. [vercel.com/new](https://vercel.com/new) → Import the repo.
3. Set **Root Directory** to `frontend` (or leave root and use root `vercel.json`).
4. Framework: Vite.
5. Build command: `npm run build`
6. Output: `dist`
7. Add Environment Variable:
   - `VITE_API_URL` = `https://YOUR-PYTHON-API-URL` (no trailing slash)
8. Deploy.

### Option B — CLI
```bash
cd frontend
npm i -g vercel
vercel login
vercel
```
Production:
```bash
vercel --prod
```

Set env:
```bash
vercel env add VITE_API_URL
# paste https://api.yourdomain.com
```
Then redeploy so the build picks up the variable.

## 2. Host Python API elsewhere

Example (Railway / Render / any VPS):

```bash
cd farmer-card/backend
pip install -r requirements.txt
# install Tesseract on the server
uvicorn main:app --host 0.0.0.0 --port 8000
```

CORS is already `allow_origins=["*"]` in `main.py`.

Put that public URL into Vercel’s `VITE_API_URL`.

## 3. Check after deploy

- Open the Vercel site → User Login → Dashboard  
- Mera Kisan → upload Registry PDF (needs API online)  
- Download → appears in dashboard stats from SQLite on the API server  

## Notes

- Without `VITE_API_URL`, production calls go to the same origin and `/api` will 404 on Vercel.
- SQLite file lives on the API host (`farmer-card/backend/data/downloads.db`), not on Vercel.
- Login users are still browser `localStorage` until you move auth to the backend.
