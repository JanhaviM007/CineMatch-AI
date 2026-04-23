from __future__ import annotations

from pathlib import Path
import json
from statistics import mean

import joblib
from sklearn.metrics.pairwise import cosine_similarity

BASE_DIR = Path(__file__).resolve().parents[1]
MODEL_PATH = BASE_DIR / 'app/models/recommender.joblib'


def main() -> None:
    artifact = joblib.load(MODEL_PATH)
    movies = artifact['movies']
    matrix = artifact['tfidf_matrix']
    genre_hit_scores = []

    for idx, movie in enumerate(movies):
        sims = cosine_similarity(matrix[idx], matrix).flatten()
        ranked = sims.argsort()[::-1][1:6]
        target_genres = set(movie['genres'])
        hits = 0
        for neighbor_idx in ranked:
            if target_genres.intersection(set(movies[neighbor_idx]['genres'])):
                hits += 1
        genre_hit_scores.append(hits / 5)

    metrics = {'proxy_precision_at_5': round(mean(genre_hit_scores), 4)}
    print(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    main()
