from __future__ import annotations

from pydantic import BaseModel, Field
from typing import List


class PreferenceInput(BaseModel):
    genres: List[str] = Field(default_factory=list)
    moods: List[str] = Field(default_factory=list)
    liked_movie_ids: List[int] = Field(default_factory=list)
    watchlist_movie_ids: List[int] = Field(default_factory=list)
    query: str = ''
    top_k: int = Field(default=12, ge=1, le=30)


class MovieCard(BaseModel):
    id: int
    title: str
    year: int
    genres: List[str]
    language: str
    overview: str
    runtime: int
    rating: float
    popularity: float
    moods: List[str]
    cast: List[str]
    director: str
    trailer_embed_url: str | None = None
    poster_url: str | None = None
    explanation: str | None = None
    score: float | None = None


class RecommendationResponse(BaseModel):
    recommendations: List[MovieCard]
    strategy: str


class WatchlistRequest(BaseModel):
    movie_id: int


class ClickEvent(BaseModel):
    movie_id: int
    source: str = 'unknown'


class MetricsSummary(BaseModel):
    total_movies: int
    watchlist_count: int
    click_events: int
    model_loaded: bool
