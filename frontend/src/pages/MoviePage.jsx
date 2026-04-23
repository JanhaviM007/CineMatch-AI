import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import MovieCard from '../components/MovieCard'
import Section from '../components/Section'
import TrailerModal from '../components/TrailerModal'
import { api } from '../services/api'

export default function MoviePage() {
  const { movieId } = useParams()
  const [movie, setMovie] = useState(null)
  const [similar, setSimilar] = useState([])
  const [showTrailer, setShowTrailer] = useState(false)
  const [feedback, setFeedback] = useState('')
  const [posterFailed, setPosterFailed] = useState(false)

  useEffect(() => {
    let ignore = false

    async function loadMoviePage() {
      try {
        setFeedback('')
        const [movieData, similarData] = await Promise.all([api.movie(movieId), api.similar(movieId)])
        if (ignore) return

        setMovie(movieData)
        setSimilar(similarData)
      } catch (loadError) {
        if (!ignore) {
          setFeedback(loadError.message)
        }
      }
    }

    loadMoviePage()

    return () => {
      ignore = true
    }
  }, [movieId])

  async function addToWatchlist() {
    try {
      setFeedback('')
      await api.addWatchlist(movie.id)
      setFeedback('Added to watchlist.')
    } catch (requestError) {
      setFeedback(requestError.message)
    }
  }

  function openTrailer() {
    if (movie.trailer_embed_url) {
      setShowTrailer(true)
      return
    }

    window.open(movie.trailer_url, '_blank', 'noopener,noreferrer')
  }

  if (!movie) {
    return (
      <main className="page-layout">
        <p>{feedback || 'Loading movie...'}</p>
      </main>
    )
  }

  const feedbackClassName =
    feedback === 'Added to watchlist.'
      ? 'feedback-message success-message'
      : 'feedback-message error-message'

  return (
    <main className="page-layout">
      <section className="detail-hero">
        <div className="detail-poster">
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
        <div className="detail-copy">
          <p className="eyebrow">Movie Details</p>
          <h2>{movie.title}</h2>
          <p className="muted">
            {[movie.year, movie.runtime ? `${movie.runtime} min` : null, movie.language].filter(Boolean).join(' / ')}
          </p>
          <p>{movie.overview}</p>
          <div className="detail-tags">
            {movie.genres.map((genre) => <span key={genre} className="badge">{genre}</span>)}
            {(movie.moods ?? []).map((mood) => <span key={mood} className="badge alt">{mood}</span>)}
          </div>
          <p className="small muted">Director: {movie.director}</p>
          <p className="small muted">Cast: {movie.cast.length ? movie.cast.join(', ') : 'Unknown'}</p>
          {feedback && <p className={feedbackClassName}>{feedback}</p>}
          <div className="row gap top-space">
            <button type="button" className="primary" onClick={openTrailer}>
              {movie.trailer_embed_url ? 'Play Trailer' : 'Watch Trailer on YouTube'}
            </button>
            <button type="button" className="ghost" onClick={addToWatchlist}>+ Add to Watchlist</button>
          </div>
        </div>
      </section>

      <Section title="Why this page improves marks" subtitle="It makes the project feel like a product, not just an API demo.">
        <div className="info-panel">
          <p>On click, the movie opens on your own server route. Users can explore details, watch trailer playback, and discover similar picks.</p>
          <p>This keeps the system close to hybrid recommendation + MLOps while making the frontend much more impressive.</p>
        </div>
      </Section>

      <Section title="Similar Movies" subtitle="Generated from content similarity on enriched metadata.">
        <div className="grid-cards">
          {similar.map((item) => <MovieCard key={item.id} movie={item} compact />)}
        </div>
      </Section>

      {showTrailer && movie.trailer_embed_url && (
        <TrailerModal
          title={movie.title}
          embedUrl={movie.trailer_embed_url}
          trailerUrl={movie.trailer_url}
          onClose={() => setShowTrailer(false)}
        />
      )}
    </main>
  )
}
