import { useEffect, useState } from 'react'
import MovieCard from '../components/MovieCard'
import Section from '../components/Section'
import { api } from '../services/api'

export default function WatchlistPage() {
  const [items, setItems] = useState([])
  const [metrics, setMetrics] = useState(null)
  const [error, setError] = useState('')

  async function loadPage() {
    try {
      setError('')
      const [watchlist, summary] = await Promise.all([api.watchlist(), api.metrics()])
      setItems(watchlist)
      setMetrics(summary)
    } catch (loadError) {
      setItems([])
      setMetrics(null)
      setError(loadError.message)
    }
  }

  useEffect(() => {
    loadPage()
  }, [])

  async function clearItem(movieId) {
    try {
      setError('')
      await api.removeWatchlist(movieId)
      await loadPage()
    } catch (requestError) {
      setError(requestError.message)
    }
  }

  return (
    <main className="page-layout">
      <Section title="My Watchlist" subtitle="Saved choices can also feed future retraining.">
        {error && <p className="feedback-message error-message">{error}</p>}
        {metrics && (
          <div className="stats-row">
            <div className="stat-card"><strong>{metrics.watchlist_count}</strong><span>Saved</span></div>
            <div className="stat-card"><strong>{metrics.click_events}</strong><span>Clicks</span></div>
            <div className="stat-card"><strong>{metrics.total_movies}</strong><span>Catalog</span></div>
          </div>
        )}
        <div className="grid-cards">
          {items.map((movie) => (
            <div key={movie.id}>
              <MovieCard movie={movie} />
              <button type="button" className="ghost full-width top-space" onClick={() => clearItem(movie.id)}>Remove</button>
            </div>
          ))}
          {items.length === 0 && <p className="muted">Your watchlist is empty. Add a few movies from Discover.</p>}
        </div>
      </Section>
    </main>
  )
}
