const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim()
const isLocalDevOrigin =
  typeof window !== 'undefined'
  && ['localhost', '127.0.0.1', '::1', '[::1]'].includes(window.location.hostname)
  && window.location.port !== '8000'
const jsonHeaders = { 'Content-Type': 'application/json' }
const POSTER_URLS = {
  'Inception': 'https://upload.wikimedia.org/wikipedia/en/2/2e/Inception_%282010%29_theatrical_poster.jpg',
  'Interstellar': 'https://upload.wikimedia.org/wikipedia/en/b/bc/Interstellar_film_poster.jpg',
  'The Dark Knight': 'https://upload.wikimedia.org/wikipedia/en/1/1c/The_Dark_Knight_%282008_film%29.jpg',
  'The Matrix': 'https://upload.wikimedia.org/wikipedia/en/d/db/The_Matrix.png',
  'Shutter Island': 'https://upload.wikimedia.org/wikipedia/en/7/76/Shutterislandposter.jpg',
  'La La Land': 'https://upload.wikimedia.org/wikipedia/en/a/ab/La_La_Land_%28film%29.png',
  'Whiplash': 'https://upload.wikimedia.org/wikipedia/en/0/01/Whiplash_poster.jpg',
  'Spider-Man: Into the Spider-Verse': 'https://upload.wikimedia.org/wikipedia/en/f/fa/Spider-Man_Into_the_Spider-Verse_poster.png',
  'Coco': 'https://upload.wikimedia.org/wikipedia/en/9/98/Coco_%282017_film%29_poster.jpg',
  'Parasite': 'https://upload.wikimedia.org/wikipedia/en/5/53/Parasite_%282019_film%29.png',
  'Dune': 'https://upload.wikimedia.org/wikipedia/en/thumb/8/8e/Dune_%282021_film%29.jpg/250px-Dune_%282021_film%29.jpg',
  'Blade Runner 2049': 'https://upload.wikimedia.org/wikipedia/en/9/9b/Blade_Runner_2049_poster.png',
  'The Grand Budapest Hotel': 'https://upload.wikimedia.org/wikipedia/en/1/1c/The_Grand_Budapest_Hotel.png',
  'Avengers: Endgame': 'https://upload.wikimedia.org/wikipedia/en/0/0d/Avengers_Endgame_poster.jpg',
  'Your Name': 'https://upload.wikimedia.org/wikipedia/en/0/0b/Your_Name_poster.png',
  'The Social Network': 'https://upload.wikimedia.org/wikipedia/en/8/8c/The_Social_Network_film_poster.png',
  'Zindagi Na Milegi Dobara': 'https://upload.wikimedia.org/wikipedia/en/1/17/Zindagi_Na_Milegi_Dobara.jpg',
  '3 Idiots': 'https://upload.wikimedia.org/wikipedia/en/d/df/3_idiots_poster.jpg',
  'Andhadhun': 'https://upload.wikimedia.org/wikipedia/en/4/47/Andhadhun_poster.jpg',
  'The Shawshank Redemption': 'https://upload.wikimedia.org/wikipedia/en/8/81/ShawshankRedemptionMoviePoster.jpg'
}

let cachedMovies = null
let resolvedModernBaseUrlPromise = null

function buildYoutubeSearchUrl(title) {
  return `https://www.youtube.com/results?search_query=${encodeURIComponent(`${title} trailer`)}`
}

function toYoutubeWatchUrl(embedUrl) {
  if (!embedUrl) {
    return ''
  }

  try {
    const url = new URL(embedUrl)
    const segments = url.pathname.split('/').filter(Boolean)
    const embedIndex = segments.indexOf('embed')
    const videoId = embedIndex >= 0 ? segments[embedIndex + 1] : segments.at(-1)

    return videoId ? `https://www.youtube.com/watch?v=${videoId}` : embedUrl
  } catch {
    return embedUrl
  }
}

function toPosterUrl(movie) {
  if (POSTER_URLS[movie.title]) {
    return POSTER_URLS[movie.title]
  }

  if (movie.poster_url) {
    return movie.poster_url
  }

  if (movie.poster) {
    return movie.poster
  }

  const watchUrl = toYoutubeWatchUrl(movie.trailer_embed_url)
  if (!watchUrl) {
    return ''
  }

  try {
    const url = new URL(watchUrl)
    const videoId = url.searchParams.get('v')
    return videoId ? `https://img.youtube.com/vi/${videoId}/hqdefault.jpg` : ''
  } catch {
    return ''
  }
}

function normalizeMovie(movie) {
  if (!movie) {
    return null
  }

  const trailerEmbedUrl = movie.trailer_embed_url ?? ''
  const trailerUrl = movie.trailer_url ?? toYoutubeWatchUrl(trailerEmbedUrl) ?? buildYoutubeSearchUrl(movie.title)

  return {
    ...movie,
    runtime: movie.runtime ?? null,
    director: movie.director ?? 'Unknown',
    cast: Array.isArray(movie.cast) ? movie.cast : [],
    trailer_embed_url: trailerEmbedUrl,
    trailer_url: trailerUrl || buildYoutubeSearchUrl(movie.title),
    poster_url: toPosterUrl(movie),
    explanation: movie.explanation ?? movie.why_recommended ?? null,
    score: movie.score ?? movie.hybrid_score ?? movie.match_score ?? null
  }
}

function normalizeMovieList(payload) {
  if (Array.isArray(payload)) {
    return payload.map(normalizeMovie)
  }

  if (Array.isArray(payload?.results)) {
    return payload.results.map(normalizeMovie)
  }

  if (Array.isArray(payload?.movies)) {
    return payload.movies.map(normalizeMovie)
  }

  if (Array.isArray(payload?.recommendations)) {
    return payload.recommendations.map(normalizeMovie)
  }

  return []
}

async function canReach(path, baseUrl) {
  try {
    const response = await fetch(`${baseUrl}${path}`)
    return response.ok
  } catch {
    return false
  }
}

async function resolveModernBaseUrl() {
  if (configuredBaseUrl) {
    return configuredBaseUrl
  }

  if (!import.meta.env.DEV || !isLocalDevOrigin) {
    return ''
  }

  if (!resolvedModernBaseUrlPromise) {
    const candidates = [
      'http://127.0.0.1:8001',
      'http://127.0.0.1:8000',
      'http://localhost:8001',
      'http://localhost:8000'
    ]

    resolvedModernBaseUrlPromise = (async () => {
      for (const candidate of candidates) {
        if (await canReach('/api/health', candidate)) {
          return candidate
        }
      }
      return 'http://127.0.0.1:8000'
    })()
  }

  return resolvedModernBaseUrlPromise
}

async function rawRequest(path, options = {}) {
  const apiBaseUrl = await resolveModernBaseUrl()
  let response

  try {
    response = await fetch(`${apiBaseUrl}${path}`, options)
  } catch {
    const backendTarget = apiBaseUrl || 'the current origin'
    throw new Error(`Unable to reach the backend at ${backendTarget}. Start the FastAPI server and try again.`)
  }

  if (!response.ok) {
    const data = await response.json().catch(() => ({ detail: 'Request failed' }))
    const error = new Error(data.detail || 'Request failed')
    error.status = response.status
    throw error
  }

  return response.json()
}

async function requestWithFallback(primaryPath, fallbackPath, options = {}) {
  try {
    return await rawRequest(primaryPath, options)
  } catch (error) {
    if (error.status === 404 && fallbackPath) {
      return rawRequest(fallbackPath, options)
    }
    throw error
  }
}

async function getAllMovies() {
  if (cachedMovies) {
    return cachedMovies
  }

  const payload = await requestWithFallback('/api/trending?limit=100', '/movies')
  const normalized = normalizeMovieList(payload)

  if (normalized.length > 0) {
    cachedMovies = normalized
    return normalized
  }

  const fallbackPayload = await rawRequest('/movies')
  cachedMovies = normalizeMovieList(fallbackPayload)
  return cachedMovies
}

export const api = {
  async health() {
    const data = await requestWithFallback('/api/health', '/health')
    return {
      status: data.status ?? 'ok',
      model_loaded: data.model_loaded ?? Boolean(data.movies_loaded),
      total_movies: data.total_movies ?? data.movies_loaded ?? 0
    }
  },

  async catalogFacets() {
    try {
      const data = await rawRequest('/api/catalog-facets')
      return {
        genres: Array.isArray(data.genres) ? data.genres : [],
        moods: Array.isArray(data.moods) ? data.moods : []
      }
    } catch (error) {
      if (error.status !== 404) {
        throw error
      }

      const movies = await getAllMovies()
      return {
        genres: [...new Set(movies.flatMap((movie) => movie.genres ?? []))].sort(),
        moods: [...new Set(movies.flatMap((movie) => movie.moods ?? []))].sort()
      }
    }
  },

  async trending() {
    const data = await requestWithFallback('/api/trending?limit=10', '/trending?limit=10')
    return normalizeMovieList(data)
  },

  async search(q) {
    const data = await requestWithFallback(
      `/api/search?q=${encodeURIComponent(q)}&limit=12`,
      `/movies/search?q=${encodeURIComponent(q)}`
    )
    return normalizeMovieList(data)
  },

  async recommend(payload) {
    try {
      const data = await rawRequest('/api/recommend', {
        method: 'POST',
        headers: jsonHeaders,
        body: JSON.stringify(payload)
      })
      return {
        recommendations: normalizeMovieList(data.recommendations),
        strategy: data.strategy ?? 'hybrid'
      }
    } catch (error) {
      if (error.status !== 404) {
        throw error
      }

      const legacyPayload = {
        userId: 'frontend-user',
        genres: payload.genres,
        moods: payload.moods,
        favoriteMovies: [],
        top_k: payload.top_k
      }
      const data = await rawRequest('/recommend', {
        method: 'POST',
        headers: jsonHeaders,
        body: JSON.stringify(legacyPayload)
      })

      return {
        recommendations: normalizeMovieList(data),
        strategy: 'hybrid'
      }
    }
  },

  async movie(id) {
    try {
      const data = await rawRequest(`/api/movies/${id}`)
      return normalizeMovie(data)
    } catch (error) {
      if (error.status !== 404) {
        throw error
      }

      const movies = await getAllMovies()
      const movie = movies.find((item) => String(item.id) === String(id))
      if (!movie) {
        throw new Error('Movie not found.')
      }
      return movie
    }
  },

  async similar(id) {
    try {
      const data = await rawRequest(`/api/movies/${id}/similar?limit=8`)
      return normalizeMovieList(data)
    } catch (error) {
      if (error.status !== 404) {
        throw error
      }

      const data = await rawRequest(`/similar/${id}`)
      return normalizeMovieList(data)
    }
  },

  async watchlist() {
    const data = await requestWithFallback('/api/watchlist', '/watchlist')
    return normalizeMovieList(data)
  },

  async addWatchlist(movie_id) {
    const options = {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify({ movie_id })
    }

    try {
      return await rawRequest('/api/watchlist', options)
    } catch (error) {
      if (error.status !== 404) {
        throw error
      }

      return rawRequest('/watchlist', options)
    }
  },

  async removeWatchlist(movie_id) {
    return requestWithFallback(`/api/watchlist/${movie_id}`, `/watchlist/${movie_id}`, { method: 'DELETE' })
  },

  async logClick(movie_id, source) {
    try {
      return await rawRequest('/api/interactions/click', {
        method: 'POST',
        headers: jsonHeaders,
        body: JSON.stringify({ movie_id, source })
      })
    } catch (error) {
      if (error.status === 404) {
        return { message: 'Click logging unavailable.' }
      }
      throw error
    }
  },

  async metrics() {
    try {
      return await rawRequest('/api/metrics/summary')
    } catch (error) {
      if (error.status !== 404) {
        throw error
      }

      const [healthData, watchlist] = await Promise.all([this.health(), this.watchlist()])
      return {
        total_movies: healthData.total_movies,
        watchlist_count: watchlist.length,
        click_events: 0,
        model_loaded: healthData.model_loaded
      }
    }
  }
}
