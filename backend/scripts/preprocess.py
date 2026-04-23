from __future__ import annotations

from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_PATH = BASE_DIR / 'app/data/movies_raw.json'
PROCESSED_PATH = BASE_DIR / 'app/data/movies_processed.json'


def normalize_movie(movie: dict) -> dict:
    embedding_parts = [
        movie['title'],
        ' '.join(movie.get('genres', [])),
        ' '.join(movie.get('moods', [])),
        movie.get('overview', ''),
        ' '.join(movie.get('cast', [])),
        movie.get('director', ''),
        ' '.join(movie.get('keywords', [])),
        movie.get('language', ''),
    ]
    movie['embedding_text'] = ' '.join(part for part in embedding_parts if part).lower()
    movie['title_slug'] = movie['title'].lower().replace(':', '').replace(',', '').replace(' ', '-')
    return movie


def main() -> None:
    data = json.loads(RAW_PATH.read_text(encoding='utf-8'))
    processed = [normalize_movie(movie) for movie in data]
    PROCESSED_PATH.write_text(json.dumps(processed, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Preprocessed {len(processed)} movies -> {PROCESSED_PATH}')


if __name__ == '__main__':
    main()
