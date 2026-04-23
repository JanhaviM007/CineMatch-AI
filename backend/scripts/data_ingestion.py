from __future__ import annotations

import argparse
import json
import os
import socket
import ssl
import time
from collections import OrderedDict
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import yaml

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_PATH = BASE_DIR / 'app/data/movies_raw.json'
PARAMS_PATH = BASE_DIR / 'params.yaml'
ENV_PATH = BASE_DIR / '.env'
TMDB_IMAGE_BASE = 'https://image.tmdb.org/t/p/w500'
TMDB_BASE_URL = 'https://api.themoviedb.org/3'
WATCHMODE_BASE_URL = 'https://api.watchmode.com/v1'
DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_MAX_RETRIES = 4
BACKOFF_SECONDS = 1.5
DEFAULT_REQUEST_DELAY_SECONDS = 0.35

SOURCE_TO_PATH = {
    'popular': '/movie/popular',
    'now_playing': '/movie/now_playing',
    'upcoming': '/movie/upcoming',
}

GENRE_MOODS = {
    'Action': ['heroic', 'intense'],
    'Adventure': ['epic', 'fun'],
    'Animation': ['feel-good', 'fun'],
    'Comedy': ['feel-good', 'fun'],
    'Crime': ['gritty', 'dark'],
    'Documentary': ['informative', 'thought-provoking'],
    'Drama': ['emotional'],
    'Family': ['feel-good', 'friendship'],
    'Fantasy': ['magical', 'dreamy'],
    'History': ['thought-provoking'],
    'Horror': ['dark', 'intense'],
    'Music': ['dreamy', 'emotional'],
    'Mystery': ['mysterious', 'mind-bending'],
    'Romance': ['romantic', 'emotional'],
    'Science Fiction': ['mind-bending', 'epic'],
    'Sci-Fi': ['mind-bending', 'epic'],
    'Thriller': ['dark', 'intense'],
    'War': ['gritty', 'intense'],
}

KEYWORD_MOODS = {
    'friend': 'friendship',
    'friends': 'friendship',
    'family': 'feel-good',
    'love': 'romantic',
    'romance': 'romantic',
    'dream': 'dreamy',
    'dreams': 'dreamy',
    'space': 'epic',
    'future': 'mind-bending',
    'time': 'mind-bending',
    'murder': 'dark',
    'crime': 'gritty',
    'war': 'intense',
    'travel': 'epic',
    'magic': 'magical',
    'school': 'feel-good',
    'music': 'emotional',
}


def load_params() -> dict[str, Any]:
    return yaml.safe_load(PARAMS_PATH.read_text(encoding='utf-8'))


def load_env_file() -> None:
    if not ENV_PATH.exists():
        return

    for raw_line in ENV_PATH.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue

        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def parse_args() -> argparse.Namespace:
    params = load_params()
    ingestion = params.get('ingestion', {})
    parser = argparse.ArgumentParser(description='Prepare the raw movie catalog for CineMatch AI.')
    parser.add_argument('--source', choices=['local', 'tmdb', 'watchmode'], default=ingestion.get('source', 'local'))
    parser.add_argument('--pages', type=int, default=ingestion.get('tmdb_pages', 2))
    parser.add_argument('--region', default=ingestion.get('tmdb_region', 'US'))
    parser.add_argument('--language', default=ingestion.get('tmdb_language', 'en-US'))
    parser.add_argument('--max-movies', type=int, default=ingestion.get('tmdb_max_movies', 60))
    parser.add_argument('--timeout', type=int, default=ingestion.get('tmdb_timeout_seconds', DEFAULT_TIMEOUT_SECONDS))
    parser.add_argument('--retries', type=int, default=ingestion.get('tmdb_max_retries', DEFAULT_MAX_RETRIES))
    parser.add_argument('--delay', type=float, default=ingestion.get('tmdb_request_delay_seconds', DEFAULT_REQUEST_DELAY_SECONDS))
    parser.add_argument('--days-back', type=int, default=ingestion.get('watchmode_days_back', 120))
    parser.add_argument(
        '--lite',
        action='store_true',
        default=ingestion.get('tmdb_lite_mode', False),
        help='Use only TMDB list endpoints and skip per-movie detail requests for better reliability.',
    )
    return parser.parse_args()


def load_local_catalog() -> list[dict[str, Any]]:
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not RAW_PATH.exists():
        raise FileNotFoundError(
            'movies_raw.json not found. Provide a local catalog or run with --source tmdb and a TMDB API key.'
        )
    return json.loads(RAW_PATH.read_text(encoding='utf-8'))


class TmdbClient:
    def __init__(self, language: str, region: str, timeout: int, retries: int) -> None:
        self.language = language
        self.region = region
        self.timeout = max(timeout, 5)
        self.retries = max(retries, 1)
        self.read_token = os.getenv('TMDB_API_READ_ACCESS_TOKEN', '').strip()
        self.api_key = os.getenv('TMDB_API_KEY', '').strip()
        if not self.read_token and not self.api_key:
            raise RuntimeError(
                'TMDB credentials missing. Set TMDB_API_READ_ACCESS_TOKEN or TMDB_API_KEY before running TMDB sync.'
            )

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        query = dict(params or {})
        if self.api_key:
            query['api_key'] = self.api_key

        url = f'{TMDB_BASE_URL}{path}'
        if query:
            url = f'{url}?{urlencode(query)}'

        headers = {
            'accept': 'application/json',
            'User-Agent': 'CineMatch-AI/1.0 (TMDB ingestion script)',
        }
        if self.read_token:
            headers['Authorization'] = f'Bearer {self.read_token}'

        request = Request(url, headers=headers)
        last_error: Exception | None = None

        for attempt in range(1, self.retries + 1):
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    return json.loads(response.read().decode('utf-8'))
            except HTTPError as error:
                if error.code in {401, 403}:
                    raise RuntimeError(
                        'TMDB rejected the request. Check TMDB_API_READ_ACCESS_TOKEN or TMDB_API_KEY.'
                    ) from error
                if error.code == 429:
                    retry_after = error.headers.get('Retry-After')
                    wait_seconds = float(retry_after) if retry_after and retry_after.isdigit() else BACKOFF_SECONDS * attempt
                    if attempt < self.retries:
                        print(f'Rate limited by TMDB on {path}. Retrying in {wait_seconds:.1f}s...')
                        time.sleep(wait_seconds)
                        last_error = error
                        continue
                    raise RuntimeError('TMDB rate limit hit repeatedly. Wait a bit and retry the sync.') from error
                raise RuntimeError(f'TMDB request failed with HTTP {error.code} for {path}.') from error
            except (TimeoutError, socket.timeout, ConnectionResetError, ssl.SSLError, URLError) as error:
                last_error = error
                if attempt < self.retries:
                    wait_seconds = BACKOFF_SECONDS * attempt
                    print(f'Network issue while calling TMDB {path}. Retry {attempt}/{self.retries - 1} in {wait_seconds:.1f}s...')
                    time.sleep(wait_seconds)
                    continue
                break

        raise RuntimeError(
            'TMDB request failed after retries. This is usually a temporary network reset, proxy/firewall issue, '
            'or blocked HTTPS connection. Retry once more, or try a different network/VPN.'
        ) from last_error


class WatchmodeClient:
    def __init__(self, timeout: int, retries: int) -> None:
        self.timeout = max(timeout, 5)
        self.retries = max(retries, 1)
        self.api_key = os.getenv('WATCHMODE_API_KEY', '').strip()
        if not self.api_key:
            raise RuntimeError('Watchmode credentials missing. Set WATCHMODE_API_KEY before running Watchmode sync.')

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        query = dict(params or {})
        query['apiKey'] = self.api_key
        url = f'{WATCHMODE_BASE_URL}{path}'
        if query:
            url = f'{url}?{urlencode(query)}'

        headers = {
            'accept': 'application/json',
            'User-Agent': 'CineMatch-AI/1.0 (Watchmode ingestion script)',
        }
        request = Request(url, headers=headers)
        last_error: Exception | None = None

        for attempt in range(1, self.retries + 1):
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    return json.loads(response.read().decode('utf-8'))
            except HTTPError as error:
                if error.code in {401, 403}:
                    raise RuntimeError('Watchmode rejected the request. Check WATCHMODE_API_KEY.') from error
                if error.code == 429:
                    retry_after = error.headers.get('Retry-After')
                    wait_seconds = float(retry_after) if retry_after and retry_after.isdigit() else BACKOFF_SECONDS * attempt
                    if attempt < self.retries:
                        print(f'Rate limited by Watchmode on {path}. Retrying in {wait_seconds:.1f}s...')
                        time.sleep(wait_seconds)
                        last_error = error
                        continue
                    raise RuntimeError('Watchmode rate limit hit repeatedly. Wait a bit and retry the sync.') from error
                raise RuntimeError(f'Watchmode request failed with HTTP {error.code} for {path}.') from error
            except (TimeoutError, socket.timeout, ConnectionResetError, ssl.SSLError, URLError) as error:
                last_error = error
                if attempt < self.retries:
                    wait_seconds = BACKOFF_SECONDS * attempt
                    print(f'Network issue while calling Watchmode {path}. Retry {attempt}/{self.retries - 1} in {wait_seconds:.1f}s...')
                    time.sleep(wait_seconds)
                    continue
                break

        raise RuntimeError(
            'Watchmode request failed after retries. This is usually a temporary network reset, proxy/firewall issue, '
            'or blocked HTTPS connection. Retry once more, or try a different network/VPN.'
        ) from last_error


def fetch_tmdb_catalog(
    pages: int,
    region: str,
    language: str,
    max_movies: int,
    timeout: int,
    retries: int,
    delay: float,
    genre_lookup: dict[int, str],
    lite: bool,
) -> list[dict[str, Any]]:
    params = load_params()
    sources = params.get('ingestion', {}).get('tmdb_sources', ['popular', 'now_playing', 'upcoming'])
    client = TmdbClient(language=language, region=region, timeout=timeout, retries=retries)
    ordered_ids: OrderedDict[int, None] = OrderedDict()
    seed_movies: dict[int, dict[str, Any]] = {}

    for source in sources:
        path = SOURCE_TO_PATH.get(source)
        if not path:
            continue

        for page in range(1, pages + 1):
            payload = client.get(
                path,
                {
                    'language': language,
                    'region': region,
                    'page': page,
                },
            )
            for movie in payload.get('results', []):
                movie_id = movie.get('id')
                if movie_id is None:
                    continue
                genre_ids = movie.get('genre_ids') or []
                movie['genre_names'] = [genre_lookup[item] for item in genre_ids if item in genre_lookup]
                ordered_ids[movie_id] = None
                seed_movies[movie_id] = movie
                if len(ordered_ids) >= max_movies:
                    break
            if len(ordered_ids) >= max_movies:
                break
        if len(ordered_ids) >= max_movies:
            break

    movies = []
    raw_popularity = []

    for movie_id in ordered_ids.keys():
        if lite:
            movie = build_movie_payload_from_seed(seed_movies.get(movie_id, {}), language)
            if movie is None:
                continue
            movies.append(movie)
            raw_popularity.append(float(movie.get('popularity') or 0.0))
            continue

        if delay > 0:
            time.sleep(delay)
        try:
            details = client.get(
                f'/movie/{movie_id}',
                {
                    'language': language,
                    'append_to_response': 'credits,videos,keywords',
                },
            )
            movie = build_movie_payload(details)
        except RuntimeError as error:
            print(f'Falling back to list payload for movie {movie_id}: {error}')
            movie = build_movie_payload_from_seed(seed_movies.get(movie_id, {}), language)
        if movie is None:
            continue
        movies.append(movie)
        raw_popularity.append(float(movie.get('popularity') or seed_movies.get(movie_id, {}).get('popularity') or 0.0))

    apply_popularity_scale(movies, raw_popularity)
    return movies


def fetch_watchmode_catalog(
    region: str,
    language: str,
    max_movies: int,
    timeout: int,
    retries: int,
    delay: float,
    days_back: int,
) -> list[dict[str, Any]]:
    client = WatchmodeClient(timeout=timeout, retries=retries)
    end_date = date.today()
    start_date = end_date - timedelta(days=max(days_back, 7))
    print(
        f'Fetching Watchmode releases from {start_date.isoformat()} to {end_date.isoformat()} '
        f'for region {region}...',
        flush=True,
    )
    releases_payload = client.get(
        '/releases/',
        {
            'start_date': int(start_date.strftime('%Y%m%d')),
            'end_date': int(end_date.strftime('%Y%m%d')),
            'limit': min(max(max_movies * 3, 30), 250),
        },
    )

    release_items = releases_payload.get('releases', [])
    print(f'Watchmode returned {len(release_items)} release items. Building catalog...', flush=True)
    movies: list[dict[str, Any]] = []
    raw_popularity: list[float] = []
    seen_ids: set[int] = set()

    for index, release in enumerate(release_items, start=1):
        title_id = release.get('id')
        if title_id is None or title_id in seen_ids:
            continue
        if release.get('type') != 'movie':
            continue
        seen_ids.add(title_id)

        if delay > 0:
            time.sleep(delay)

        print(f'[{len(movies) + 1}/{max_movies}] Fetching Watchmode title {title_id}...', flush=True)

        try:
            details = client.get(
                f'/title/{title_id}/details/',
                {
                    'language': normalize_watchmode_language(language),
                },
            )
            movie = build_watchmode_movie_payload(details, region)
        except RuntimeError as error:
            print(f'Falling back to Watchmode release payload for title {title_id}: {error}')
            movie = build_watchmode_movie_from_release(release, region, language)

        if movie is None:
            print(f'Skipping title {title_id}: insufficient data.', flush=True)
            continue

        movies.append(movie)
        raw_popularity.append(float(movie.get('popularity') or 0.0))
        if index % 10 == 0 or len(movies) >= max_movies:
            print(f'Collected {len(movies)} movies so far.', flush=True)
        if len(movies) >= max_movies:
            break

    apply_popularity_scale(movies, raw_popularity)
    return movies


def build_movie_payload(details: dict[str, Any]) -> dict[str, Any] | None:
    title = (details.get('title') or '').strip()
    overview = (details.get('overview') or '').strip()
    release_date = (details.get('release_date') or '').strip()

    if not title or not overview:
        return None

    genres = [item['name'] for item in details.get('genres', []) if item.get('name')]
    keyword_items = details.get('keywords', {}).get('keywords') or details.get('keywords', {}).get('results') or []
    keywords = [item['name'] for item in keyword_items if item.get('name')][:6]
    cast = [item['name'] for item in details.get('credits', {}).get('cast', []) if item.get('name')][:4]
    director = next(
        (item.get('name') for item in details.get('credits', {}).get('crew', []) if item.get('job') == 'Director'),
        'Unknown',
    )
    spoken_languages = details.get('spoken_languages') or []
    language = next(
        (
            item.get('english_name')
            for item in spoken_languages
            if item.get('english_name')
        ),
        details.get('original_language', '').upper() or 'Unknown',
    )
    trailer_embed_url = select_trailer_embed_url(details.get('videos', {}).get('results', []))
    poster_path = details.get('poster_path')
    poster_url = f'{TMDB_IMAGE_BASE}{poster_path}' if poster_path else ''

    return {
        'id': int(details['id']),
        'title': title,
        'year': int(release_date[:4]) if len(release_date) >= 4 and release_date[:4].isdigit() else 0,
        'genres': genres,
        'language': language,
        'overview': overview,
        'runtime': int(details.get('runtime') or 0),
        'rating': round(float(details.get('vote_average') or 0.0), 1),
        'popularity': 0.0,
        'moods': infer_moods(genres, overview, keywords),
        'cast': cast,
        'director': director,
        'trailer_embed_url': trailer_embed_url,
        'poster_url': poster_url,
        'keywords': keywords,
    }


def normalize_watchmode_language(language: str) -> str:
    if not language:
        return 'en'
    return language.split('-')[0].lower()


def build_watchmode_movie_payload(details: dict[str, Any], region: str) -> dict[str, Any] | None:
    title = (details.get('title') or details.get('original_title') or '').strip()
    overview = (details.get('plot_overview') or '').strip()
    release_date = (details.get('release_date') or '').strip()

    if not title or not overview:
        return None

    poster_url = details.get('posterLarge') or details.get('posterMedium') or details.get('poster') or ''
    trailer_url = details.get('trailer') or ''
    trailer_embed_url = to_youtube_embed_url(trailer_url)
    genre_names = details.get('genre_names') or []
    cast_names = [
        person.get('full_name')
        for person in details.get('cast', [])
        if person.get('full_name') and person.get('type') == 'Cast'
    ][:4]
    director = next(
        (
            person.get('full_name')
            for person in details.get('cast', [])
            if person.get('full_name') and person.get('type') == 'Crew' and person.get('role') == 'Director'
        ),
        'Unknown',
    )
    rating = details.get('user_rating')
    popularity = details.get('popularity_percentile') or details.get('relevance_percentile') or 0.0

    return {
        'id': int(details['id']),
        'title': title,
        'year': int(details.get('year') or 0),
        'genres': genre_names,
        'language': details.get('original_language', 'Unknown') or 'Unknown',
        'overview': overview,
        'runtime': int(details.get('runtime_minutes') or 0),
        'rating': round(float(rating or 0.0), 1),
        'popularity': float(popularity or 0.0),
        'moods': infer_moods(genre_names, overview, []),
        'cast': cast_names,
        'director': director,
        'trailer_embed_url': trailer_embed_url,
        'trailer_url': trailer_url,
        'poster_url': poster_url,
        'keywords': [],
        'region': region,
    }


def build_watchmode_movie_from_release(release: dict[str, Any], region: str, language: str) -> dict[str, Any] | None:
    title = (release.get('title') or '').strip()
    if not title:
        return None

    poster_url = release.get('poster_url') or ''
    return {
        'id': int(release['id']),
        'title': title,
        'year': 0,
        'genres': ['Drama'],
        'language': normalize_watchmode_language(language),
        'overview': f'Latest streaming release on {release.get("source_name", "Watchmode source")}.',
        'runtime': 0,
        'rating': 0.0,
        'popularity': 0.0,
        'moods': ['thought-provoking'],
        'cast': [],
        'director': 'Unknown',
        'trailer_embed_url': '',
        'trailer_url': '',
        'poster_url': poster_url,
        'keywords': [],
        'region': region,
        'source_release_date': release.get('source_release_date', ''),
    }


def to_youtube_embed_url(url: str) -> str:
    if not url:
        return ''
    if 'youtube.com/watch?v=' in url:
        video_id = url.split('watch?v=', 1)[1].split('&', 1)[0]
        if video_id:
            return f'https://www.youtube.com/embed/{video_id}'
    if 'youtu.be/' in url:
        video_id = url.rsplit('/', 1)[-1].split('?', 1)[0]
        if video_id:
            return f'https://www.youtube.com/embed/{video_id}'
    return url


def build_movie_payload_from_seed(seed: dict[str, Any], language_hint: str) -> dict[str, Any] | None:
    title = (seed.get('title') or '').strip()
    overview = (seed.get('overview') or '').strip()
    release_date = (seed.get('release_date') or '').strip()

    if not title or not overview:
        return None

    genre_names = seed.get('genre_names') or []
    if not genre_names:
        genre_names = ['Drama']

    poster_path = seed.get('poster_path')
    poster_url = f'{TMDB_IMAGE_BASE}{poster_path}' if poster_path else ''

    return {
        'id': int(seed['id']),
        'title': title,
        'year': int(release_date[:4]) if len(release_date) >= 4 and release_date[:4].isdigit() else 0,
        'genres': genre_names,
        'language': language_hint,
        'overview': overview,
        'runtime': int(seed.get('runtime') or 0),
        'rating': round(float(seed.get('vote_average') or 0.0), 1),
        'popularity': float(seed.get('popularity') or 0.0),
        'moods': infer_moods(genre_names, overview, []),
        'cast': [],
        'director': 'Unknown',
        'trailer_embed_url': '',
        'poster_url': poster_url,
        'keywords': [],
    }


def infer_moods(genres: list[str], overview: str, keywords: list[str]) -> list[str]:
    moods: list[str] = []

    for genre in genres:
        for mood in GENRE_MOODS.get(genre, []):
            if mood not in moods:
                moods.append(mood)

    haystack = f"{overview} {' '.join(keywords)}".lower()
    for token, mood in KEYWORD_MOODS.items():
        if token in haystack and mood not in moods:
            moods.append(mood)

    if not moods:
        moods.append('thought-provoking')

    return moods[:4]


def select_trailer_embed_url(videos: list[dict[str, Any]]) -> str:
    if not videos:
        return ''

    def sort_key(video: dict[str, Any]) -> tuple[int, int, str]:
        type_rank = 0 if video.get('type') == 'Trailer' else 1
        official_rank = 0 if video.get('official') else 1
        return (type_rank, official_rank, video.get('name', ''))

    youtube_videos = [
        video
        for video in videos
        if video.get('site') == 'YouTube' and video.get('key')
    ]
    if not youtube_videos:
        return ''

    best = sorted(youtube_videos, key=sort_key)[0]
    return f"https://www.youtube.com/embed/{best['key']}"


def apply_popularity_scale(movies: list[dict[str, Any]], raw_popularity: list[float]) -> None:
    if not movies:
        return

    minimum = min(raw_popularity) if raw_popularity else 0.0
    maximum = max(raw_popularity) if raw_popularity else 0.0

    if maximum <= minimum:
        for movie in movies:
            movie['popularity'] = 80.0
        return

    for movie, raw_value in zip(movies, raw_popularity, strict=False):
        normalized = (raw_value - minimum) / (maximum - minimum)
        movie['popularity'] = round(60 + normalized * 39, 1)


def main() -> None:
    load_env_file()
    args = parse_args()
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)

    if args.source == 'watchmode':
        print('Starting Watchmode ingestion...', flush=True)
        data = fetch_watchmode_catalog(
            region=args.region,
            language=args.language,
            max_movies=max(args.max_movies, 1),
            timeout=args.timeout,
            retries=args.retries,
            delay=max(args.delay, 0.0),
            days_back=max(args.days_back, 7),
        )
        RAW_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'Watchmode ingestion complete. Saved {len(data)} movies -> {RAW_PATH}')
        return

    if args.source == 'tmdb':
        print('Starting TMDB ingestion...', flush=True)
        genre_lookup = {}
        try:
            genre_client = TmdbClient(language=args.language, region=args.region, timeout=args.timeout, retries=args.retries)
            genre_payload = genre_client.get('/genre/movie/list', {'language': args.language})
            genre_lookup = {item['id']: item['name'] for item in genre_payload.get('genres', []) if item.get('id') and item.get('name')}
        except RuntimeError:
            genre_lookup = {}

        data = fetch_tmdb_catalog(
            pages=max(args.pages, 1),
            region=args.region,
            language=args.language,
            max_movies=max(args.max_movies, 1),
            timeout=args.timeout,
            retries=args.retries,
            delay=max(args.delay, 0.0),
            genre_lookup=genre_lookup,
            lite=args.lite,
        )
        RAW_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'TMDB ingestion complete. Saved {len(data)} movies -> {RAW_PATH}')
        return

    data = load_local_catalog()
    print(f'Local ingestion ready. Found {len(data)} raw movies in {RAW_PATH}.')


if __name__ == '__main__':
    main()
