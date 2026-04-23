from __future__ import annotations

from app.services.recommender import recommender_service


def main() -> None:
    prefs = {
        'genres': ['Sci-Fi', 'Thriller'],
        'moods': ['mind-bending'],
        'liked_movie_ids': [1, 4],
        'watchlist_movie_ids': [],
        'query': '',
        'top_k': 5,
    }
    recs, strategy = recommender_service.recommend(prefs)
    print(f'Strategy: {strategy}')
    for item in recs:
        print('-', item['title'], '|', item['explanation'])


if __name__ == '__main__':
    main()
