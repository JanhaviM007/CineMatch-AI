from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import BASE_DIR, PARAMS

MODEL_PATH = BASE_DIR / PARAMS['paths']['model_artifact']
PROCESSED_PATH = BASE_DIR / PARAMS['paths']['processed_movies_json']


class RecommenderService:
    def __init__(self) -> None:
        self.model: dict[str, Any] | None = None
        self.movies: list[dict[str, Any]] = []
        self.movie_by_id: dict[int, dict[str, Any]] = {}
        self.id_to_index: dict[int, int] = {}
        self._model_mtime: float | None = None
        self._processed_mtime: float | None = None
        self.load()

    def load(self) -> None:
        if MODEL_PATH.exists():
            self.model = joblib.load(MODEL_PATH)
            self.movies = self.model['movies']
        elif PROCESSED_PATH.exists():
            self.movies = json.loads(PROCESSED_PATH.read_text(encoding='utf-8'))
            self.model = None
        else:
            self.movies = []
            self.model = None
        self.movie_by_id = {int(m['id']): m for m in self.movies}
        self.id_to_index = {int(m['id']): i for i, m in enumerate(self.movies)}
        self._model_mtime = MODEL_PATH.stat().st_mtime if MODEL_PATH.exists() else None
        self._processed_mtime = PROCESSED_PATH.stat().st_mtime if PROCESSED_PATH.exists() else None

    def ensure_fresh(self) -> None:
        model_mtime = MODEL_PATH.stat().st_mtime if MODEL_PATH.exists() else None
        processed_mtime = PROCESSED_PATH.stat().st_mtime if PROCESSED_PATH.exists() else None
        if model_mtime != self._model_mtime or processed_mtime != self._processed_mtime:
            self.load()

    @property
    def is_loaded(self) -> bool:
        self.ensure_fresh()
        return bool(self.movies)

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        self.ensure_fresh()
        query = query.strip().lower()
        if not query:
            return self.movies[:limit]
        results = []
        for movie in self.movies:
            haystack = ' '.join([
                movie['title'],
                movie['overview'],
                ' '.join(movie['genres']),
                ' '.join(movie['cast']),
                movie['director'],
            ]).lower()
            if query in haystack:
                results.append(movie)
        return sorted(results, key=lambda x: (query in x['title'].lower(), x['popularity']), reverse=True)[:limit]

    def get_movie(self, movie_id: int) -> dict[str, Any] | None:
        self.ensure_fresh()
        return self.movie_by_id.get(movie_id)

    def trending(self, limit: int = 10) -> list[dict[str, Any]]:
        self.ensure_fresh()
        return sorted(self.movies, key=lambda m: (m['popularity'], m['rating']), reverse=True)[:limit]

    def similar_movies(self, movie_id: int, limit: int = 8) -> list[dict[str, Any]]:
        self.ensure_fresh()
        if not self.model or movie_id not in self.id_to_index:
            return self.trending(limit)
        idx = self.id_to_index[movie_id]
        sims = cosine_similarity(self.model['tfidf_matrix'][idx], self.model['tfidf_matrix']).flatten()
        order = np.argsort(-sims)
        results = []
        for candidate_idx in order:
            candidate = self.movies[candidate_idx]
            if candidate['id'] == movie_id:
                continue
            results.append(self._movie_card(candidate, score=float(sims[candidate_idx]), explanation='Similar genres, themes, and cast profile.'))
            if len(results) >= limit:
                break
        return results

    def recommend(self, preferences: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
        self.ensure_fresh()
        if not self.movies:
            return [], 'unavailable'

        liked_ids = set(preferences.get('liked_movie_ids', []))
        watchlist_ids = set(preferences.get('watchlist_movie_ids', []))
        selected_genres = set(g.lower() for g in preferences.get('genres', []))
        selected_moods = set(m.lower() for m in preferences.get('moods', []))
        query = preferences.get('query', '').strip().lower()
        top_k = preferences.get('top_k', 12)

        if self.model:
            tfidf_matrix = self.model['tfidf_matrix']
            vectorizer = self.model['vectorizer']
            popularity = np.array([m['popularity'] / 100.0 for m in self.movies])

            content_query_parts: list[str] = []
            content_query_parts.extend(selected_genres)
            content_query_parts.extend(selected_moods)
            if query:
                content_query_parts.append(query)
            for movie_id in liked_ids | watchlist_ids:
                movie = self.movie_by_id.get(movie_id)
                if movie:
                    content_query_parts.append(movie['embedding_text'])

            content_text = ' '.join(content_query_parts).strip()
            if content_text:
                profile_vec = vectorizer.transform([content_text])
                content_scores = cosine_similarity(profile_vec, tfidf_matrix).flatten()
                strategy = 'hybrid'
            else:
                content_scores = np.zeros(len(self.movies))
                strategy = 'popularity_fallback'

            interaction_scores = np.zeros(len(self.movies))
            for movie_id in liked_ids:
                if movie_id in self.id_to_index:
                    idx = self.id_to_index[movie_id]
                    interaction_scores += cosine_similarity(tfidf_matrix[idx], tfidf_matrix).flatten()
            for movie_id in watchlist_ids:
                if movie_id in self.id_to_index:
                    idx = self.id_to_index[movie_id]
                    interaction_scores += 0.7 * cosine_similarity(tfidf_matrix[idx], tfidf_matrix).flatten()

            genre_bonus = np.array([
                len(selected_genres.intersection({g.lower() for g in movie['genres']})) * 0.15
                for movie in self.movies
            ])
            mood_bonus = np.array([
                len(selected_moods.intersection({m.lower() for m in movie['moods']})) * 0.12
                for movie in self.movies
            ])

            final_scores = (
                PARAMS['training']['content_weight'] * content_scores
                + PARAMS['training']['interaction_weight'] * interaction_scores
                + PARAMS['training']['popularity_weight'] * popularity
                + genre_bonus
                + mood_bonus
            )
        else:
            popularity = np.array([m['popularity'] for m in self.movies])
            final_scores = popularity / max(popularity.max(), 1)
            strategy = 'popularity_fallback'

        excluded_ids = liked_ids
        order = np.argsort(-final_scores)
        recommendations = []
        for idx in order:
            movie = self.movies[idx]
            if movie['id'] in excluded_ids:
                continue
            explanation = self._build_explanation(movie, selected_genres, selected_moods, liked_ids, query)
            recommendations.append(self._movie_card(movie, score=float(final_scores[idx]), explanation=explanation))
            if len(recommendations) >= top_k:
                break
        return recommendations, strategy

    def catalog_facets(self) -> dict[str, list[str]]:
        self.ensure_fresh()
        genres = sorted({genre for movie in self.movies for genre in movie.get('genres', [])})
        moods = sorted({mood for movie in self.movies for mood in movie.get('moods', [])})
        return {
            'genres': genres,
            'moods': moods,
        }

    def _build_explanation(self, movie: dict[str, Any], genres: set[str], moods: set[str], liked_ids: set[int], query: str) -> str:
        reasons: list[str] = []
        overlap_genres = genres.intersection({g.lower() for g in movie['genres']})
        overlap_moods = moods.intersection({m.lower() for m in movie['moods']})
        if overlap_genres:
            reasons.append(f"matches your genre taste: {', '.join(sorted(overlap_genres))}")
        if overlap_moods:
            reasons.append(f"fits your mood: {', '.join(sorted(overlap_moods))}")
        if liked_ids:
            liked_titles = [self.movie_by_id[m]['title'] for m in liked_ids if m in self.movie_by_id][:2]
            if liked_titles:
                reasons.append(f"shares themes with {', '.join(liked_titles)}")
        if query and query in movie['title'].lower():
            reasons.append('matches your search closely')
        if not reasons:
            reasons.append('popular and highly rated among similar viewers')
        return 'Recommended because it ' + '; '.join(reasons) + '.'

    def _movie_card(self, movie: dict[str, Any], score: float | None = None, explanation: str | None = None) -> dict[str, Any]:
        payload = dict(movie)
        payload['score'] = round(score, 4) if score is not None else None
        payload['explanation'] = explanation
        return payload


recommender_service = RecommenderService()
