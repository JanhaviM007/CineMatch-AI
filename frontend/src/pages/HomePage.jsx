import { useEffect, useMemo, useState } from 'react'
import MovieCard from '../components/MovieCard'
import Section from '../components/Section'
import { api } from '../services/api'

export default function HomePage() {
  const [health, setHealth] = useState(null)
  const [trending, setTrending] = useState([])
  const [availableGenres, setAvailableGenres] = useState([])
  const [availableMoods, setAvailableMoods] = useState([])
  const [recommendations, setRecommendations] = useState([])
  const [searchResults, setSearchResults] = useState([])
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    genres: [],
    moods: [],
    liked_movie_ids: [],
    watchlist_movie_ids: []
  })

  useEffect(() => {
    let ignore = false

    async function loadPage() {
      try {
        setError('')
        const [healthData, trendingData, facetsData] = await Promise.all([
          api.health(),
          api.trending(),
          api.catalogFacets()
        ])
        if (ignore) return

        setHealth(healthData)
        setTrending(trendingData)
        setAvailableGenres(facetsData.genres)
        setAvailableMoods(facetsData.moods)
        await generateRecommendations('', { silent: true })
      } catch (loadError) {
        if (!ignore) {
          setError(loadError.message)
        }
      }
    }

    loadPage()

    return () => {
      ignore = true
    }
  }, [])

  async function generateRecommendations(customQuery = query, { silent = false } = {}) {
    setLoading(true)

    try {
      if (!silent) {
        setError('')
      }

      const watchlist = await api.watchlist()
      const payload = {
        ...form,
        query: customQuery,
        watchlist_movie_ids: watchlist.map((item) => item.id),
        top_k: 12
      }
      const data = await api.recommend(payload)
      setRecommendations(data.recommendations)
    } catch (requestError) {
      setRecommendations([])
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }

  async function handleSearch(value) {
    setQuery(value)
    setError('')

    if (!value.trim()) {
      setSearchResults([])
      return
    }

    try {
      const results = await api.search(value)
      setSearchResults(results)
    } catch (requestError) {
      setSearchResults([])
      setError(requestError.message)
    }
  }

  function toggleArrayValue(key, value) {
    setForm((prev) => {
      const current = prev[key]
      const next = current.includes(value) ? current.filter((item) => item !== value) : [...current, value]
      return { ...prev, [key]: next }
    })
  }

  function toggleLikedMovie(movieId) {
    toggleArrayValue('liked_movie_ids', movieId)
  }

  const selectedTitles = useMemo(
    () => trending.filter((movie) => form.liked_movie_ids.includes(movie.id)).map((movie) => movie.title),
    [trending, form.liked_movie_ids]
  )

  return (
    <main className="page-layout">
      <section className="hero-grid">
        <div className="hero-copy">
          <p className="eyebrow">Netflix-style discovery experience</p>
          <h2>Find your next favorite movie with hybrid AI recommendations.</h2>
          <p>
            Build a dynamic taste profile from genres, moods, liked movies, search intent, and watchlist behavior.
            This keeps the project close to Hybrid Recommender + MLOps while giving it a better product feel.
          </p>
          <div className="hero-actions">
            <button type="button" className="primary" onClick={() => generateRecommendations()}>Generate Recommendations</button>
            <button type="button" className="ghost" onClick={() => window.scrollTo({ top: 700, behavior: 'smooth' })}>Customize Taste</button>
          </div>
          {health && (
            <div className="stats-row">
              <div className="stat-card"><strong>{health.total_movies}</strong><span>Movies</span></div>
              <div className="stat-card"><strong>{health.model_loaded ? 'Loaded' : 'Fallback'}</strong><span>Model</span></div>
              <div className="stat-card"><strong>{selectedTitles.length}</strong><span>Liked Picks</span></div>
            </div>
          )}
          {error && <p className="feedback-message error-message">{error}</p>}
        </div>
        <div className="hero-panel">
          <h3>Personalization Controls</h3>
          <label className="input-label">Search a movie or theme</label>
          <input value={query} onChange={(event) => handleSearch(event.target.value)} placeholder="Search Inception, space, friendship..." />
          <div className="chips">
            {availableGenres.map((genre) => (
              <button
                type="button"
                key={genre}
                className={form.genres.includes(genre) ? 'chip active' : 'chip'}
                onClick={() => toggleArrayValue('genres', genre)}
              >
                {genre}
              </button>
            ))}
          </div>
          <div className="chips muted-top">
            {availableMoods.map((mood) => (
              <button
                type="button"
                key={mood}
                className={form.moods.includes(mood) ? 'chip active' : 'chip'}
                onClick={() => toggleArrayValue('moods', mood)}
              >
                {mood}
              </button>
            ))}
          </div>
          <p className="muted small">Liked movies: {selectedTitles.join(', ') || 'None selected yet'}</p>
        </div>
      </section>

      <Section title="Quick Pick Likes" subtitle="Select a few movies you already love.">
        <div className="grid-cards compact-grid">
          {trending.map((movie) => (
            <button
              type="button"
              key={movie.id}
              className={form.liked_movie_ids.includes(movie.id) ? 'like-tile active' : 'like-tile'}
              onClick={() => toggleLikedMovie(movie.id)}
            >
              <strong>{movie.title}</strong>
              <span>{movie.genres.join(' / ')}</span>
            </button>
          ))}
        </div>
      </Section>

      {searchResults.length > 0 && (
        <Section title="Search Results" subtitle="These results also influence recommendation scoring.">
          <div className="grid-cards">
            {searchResults.map((movie) => <MovieCard key={movie.id} movie={movie} compact />)}
          </div>
        </Section>
      )}

      <Section title="Recommended For You" subtitle={loading ? 'Generating your personalized feed...' : 'Hybrid score = content + interaction + popularity.'}>
        <div className="grid-cards">
          {recommendations.map((movie) => <MovieCard key={movie.id} movie={movie} />)}
        </div>
      </Section>

      <Section title="Trending Now" subtitle="High popularity picks from the demo catalog.">
        <div className="grid-cards">
          {trending.map((movie) => <MovieCard key={movie.id} movie={movie} compact />)}
        </div>
      </Section>
    </main>
  )
}
