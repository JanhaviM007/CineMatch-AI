from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.schemas import ClickEvent, MetricsSummary, PreferenceInput, RecommendationResponse, WatchlistRequest
from app.services.recommender import recommender_service
from app.services.storage import add_to_watchlist, get_watchlist, log_click, remove_from_watchlist, load_json, CLICK_LOG_PATH

app = FastAPI(title='CineMatch AI API', version='2.0.0')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


@app.get('/api/health')
def health() -> dict:
    return {
        'status': 'ok',
        'model_loaded': recommender_service.is_loaded,
        'total_movies': len(recommender_service.movies),
    }


@app.get('/api/trending')
def trending(limit: int = 10) -> list[dict]:
    return recommender_service.trending(limit)


@app.get('/api/search')
def search(q: str = '', limit: int = 10) -> list[dict]:
    return recommender_service.search(q, limit)


@app.get('/api/catalog-facets')
def catalog_facets() -> dict[str, list[str]]:
    return recommender_service.catalog_facets()


@app.get('/api/movies/{movie_id}')
def movie_detail(movie_id: int) -> dict:
    movie = recommender_service.get_movie(movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail='Movie not found.')
    return movie


@app.get('/api/movies/{movie_id}/similar')
def similar_movies(movie_id: int, limit: int = 8) -> list[dict]:
    return recommender_service.similar_movies(movie_id, limit)


@app.post('/api/recommend', response_model=RecommendationResponse)
def recommend(payload: PreferenceInput) -> RecommendationResponse:
    preferences = payload.model_dump()
    if not preferences['watchlist_movie_ids']:
        preferences['watchlist_movie_ids'] = get_watchlist()
    recommendations, strategy = recommender_service.recommend(preferences)
    return RecommendationResponse(recommendations=recommendations, strategy=strategy)


@app.get('/api/watchlist')
def watchlist() -> list[dict]:
    ids = get_watchlist()
    return [recommender_service.get_movie(movie_id) for movie_id in ids if recommender_service.get_movie(movie_id)]


@app.post('/api/watchlist')
def add_watchlist(payload: WatchlistRequest) -> dict:
    movie = recommender_service.get_movie(payload.movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail='Movie not found.')
    items = add_to_watchlist(payload.movie_id)
    return {'message': 'Added to watchlist.', 'watchlist_ids': items}


@app.delete('/api/watchlist/{movie_id}')
def delete_watchlist(movie_id: int) -> dict:
    items = remove_from_watchlist(movie_id)
    return {'message': 'Removed from watchlist.', 'watchlist_ids': items}


@app.post('/api/interactions/click')
def click_event(payload: ClickEvent) -> dict:
    result = log_click(payload.movie_id, payload.source)
    return {'message': 'Click logged.', 'events': len(result['events'])}


@app.get('/api/metrics/summary', response_model=MetricsSummary)
def metrics_summary() -> MetricsSummary:
    clicks = load_json(CLICK_LOG_PATH, {'events': []})
    return MetricsSummary(
        total_movies=len(recommender_service.movies),
        watchlist_count=len(get_watchlist()),
        click_events=len(clicks['events']),
        model_loaded=recommender_service.is_loaded,
    )
