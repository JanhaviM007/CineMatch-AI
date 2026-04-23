import { NavLink, Route, Routes } from 'react-router-dom'
import HomePage from './pages/HomePage'
import MoviePage from './pages/MoviePage'
import WatchlistPage from './pages/WatchlistPage'

export default function App() {
  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Hybrid Recommender + MLOps</p>
          <h1>CineMatch AI</h1>
        </div>
        <nav className="nav-links">
          <NavLink to="/">Discover</NavLink>
          <NavLink to="/watchlist">Watchlist</NavLink>
        </nav>
      </header>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/movie/:movieId" element={<MoviePage />} />
        <Route path="/watchlist" element={<WatchlistPage />} />
      </Routes>
    </div>
  )
}
