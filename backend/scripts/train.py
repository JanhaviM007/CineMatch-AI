from __future__ import annotations

from pathlib import Path
import json

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer

BASE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_PATH = BASE_DIR / 'app/data/movies_processed.json'
MODEL_PATH = BASE_DIR / 'app/models/recommender.joblib'


def main() -> None:
    movies = json.loads(PROCESSED_PATH.read_text(encoding='utf-8'))
    corpus = [movie['embedding_text'] for movie in movies]
    vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2), max_features=5000)
    tfidf_matrix = vectorizer.fit_transform(corpus)
    artifact = {
        'movies': movies,
        'vectorizer': vectorizer,
        'tfidf_matrix': tfidf_matrix,
    }
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, MODEL_PATH)
    print(f'Trained and saved model -> {MODEL_PATH}')


if __name__ == '__main__':
    main()
