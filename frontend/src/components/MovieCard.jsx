import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../services/api'

export default function MovieCard({ movie, compact = false, onWatchlistChange }) {
  const navigate = useNavigate()
  const [feedback, setFeedback] = useState('')
  const [posterFailed, setPosterFailed] = useState(false)

  async function openMovie() {
    await api.logClick(movie.id, compact ? 'carousel' : 'recommendation').catch(() => {})
    navigate(`/movie/${movie.id}`)
  }

  async function addToWatchlist(event) {
    event.stopPropagation()

    try {
      setFeedback('')
      await api.addWatchlist(movie.id)
      setFeedback('Added to watchlist.')
      onWatchlistChange?.()
    } catch (error) {
      setFeedback(error.message)
    }
  }

  async function handleOpenClick(event) {
    event.stopPropagation()
    await openMovie()
  }

  const feedbackClassName =
    feedback === 'Added to watchlist.'
      ? 'feedback-message success-message'
      : 'feedback-message error-message'

  return (
    <article className={`movie-card ${compact ? 'compact' : ''}`} onClick={openMovie}>
      <div className="movie-poster">
        {!posterFailed && movie.poster_url ? (
          <img
            src={movie.poster_url}
            alt={`${movie.title} poster`}
            onError={() => setPosterFailed(true)}
          />
        ) : (
          <span>{movie.title.slice(0, 1)}</span>
        )}
      </div>
      <div className="movie-meta">
        <div className="row between start">
          <div>
            <h3>{movie.title}</h3>
            <p className="muted">{movie.year} / {movie.language}</p>
          </div>
          <span className="badge">Star {movie.rating}</span>
        </div>
        <p className="genre-line">{movie.genres.join(' / ')}</p>
        {!compact && <p className="overview">{movie.overview}</p>}
        {movie.explanation && <p className="explanation">{movie.explanation}</p>}
        {feedback && <p className={feedbackClassName}>{feedback}</p>}
        <div className="row gap top-space">
          <button type="button" className="primary" onClick={handleOpenClick}>Open</button>
          <button type="button" className="ghost" onClick={addToWatchlist}>+ Watchlist</button>
        </div>
      </div>
    </article>
  )
}
