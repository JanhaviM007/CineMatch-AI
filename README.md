# CineMatch AI — Upgraded Hybrid Recommender + MLOps Project

A Netflix-style movie discovery platform built for academic demo and marks.

## What this version includes
- React OTT-style frontend
- FastAPI backend
- No numeric user ID input
- Search, movie details, watchlist, and trailer playback support
- Hybrid recommendation engine using content + interaction + popularity
- Explanation text for each recommendation
- Click logging for future retraining
- MLOps-style scripts: ingestion, preprocessing, training, evaluation, inference
- Docker support

## Run locally

### Backend
```bash
cd backend
py -3.12 -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python scripts/data_ingestion.py
python scripts/preprocess.py
python scripts/train.py
python -m uvicorn app.main:app --reload --port 8001
```

Use Python 3.12 for the backend. Python 3.14 can fail to install `scikit-learn`, which prevents `uvicorn` and the rest of the backend dependencies from being set up correctly.

### Sync Latest Movies From TMDB
```bash
cd backend
# Windows PowerShell
$env:TMDB_API_READ_ACCESS_TOKEN="your_tmdb_read_access_token"
python scripts/data_ingestion.py --source tmdb --pages 2 --max-movies 60 --region US --language en-US
python scripts/preprocess.py
python scripts/train.py
```

`data_ingestion.py` can now pull current movies from TMDB and store them in `backend/app/data/movies_raw.json`.
That keeps the project in the MLOps pattern: TMDB is the ingestion source, while preprocessing, training, evaluation, and serving still happen in this repo.

If you prefer the old static sample catalog, keep using `python scripts/data_ingestion.py` without `--source tmdb`.

### Sync Latest Movies From Watchmode
```bash
cd backend
# Windows PowerShell
$env:WATCHMODE_API_KEY="your_watchmode_api_key"
python scripts/data_ingestion.py --source watchmode --max-movies 40 --region US --language en-US --days-back 120 --timeout 45 --retries 6 --delay 0.5
python scripts/preprocess.py
python scripts/train.py
```

Watchmode uses an API key query parameter and supports release feeds plus title details, which makes it a good fallback when TMDB requests are unstable on your network.

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Create `frontend/.env.local` from `frontend/.env.example` and set:

```bash
VITE_API_BASE_URL=http://127.0.0.1:8001
```

Backend runs on `http://127.0.0.1:8001`
Frontend runs on `http://127.0.0.1:5173`

Create `backend/.env` from `backend/.env.example` if you want TMDB or Watchmode sync without retyping keys every session.

## Main endpoints
- `GET /api/health`
- `GET /api/trending`
- `GET /api/search?q=inception`
- `GET /api/movies/{movie_id}`
- `GET /api/movies/{movie_id}/similar`
- `POST /api/recommend`
- `GET /api/watchlist`
- `POST /api/watchlist`
- `DELETE /api/watchlist/{movie_id}`
- `POST /api/interactions/click`
- `GET /api/metrics/summary`

## Demo flow
1. Open app.
2. Pick genres, moods, and movies you like.
3. Get personalized recommendations.
4. Click a movie to open details page.
5. Play trailer in modal.
6. Add to watchlist.
7. Explore similar movies.

## Note about trailers and movie watching
This project is designed for metadata, recommendation, and trailer/demo playback. Do not host full copyrighted films unless you have rights. Replace sample trailer URLs or enrich metadata using TMDB/YouTube APIs for final submission.
