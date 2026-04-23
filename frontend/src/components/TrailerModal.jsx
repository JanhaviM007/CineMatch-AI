export default function TrailerModal({ title, embedUrl, trailerUrl, onClose }) {
  if (!embedUrl) return null
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="row between start">
          <h3>{title} Trailer</h3>
          <div className="row gap">
            {trailerUrl && (
              <button type="button" className="ghost" onClick={() => window.open(trailerUrl, '_blank', 'noopener,noreferrer')}>
                Open in YouTube
              </button>
            )}
            <button type="button" className="ghost" onClick={onClose}>Close</button>
          </div>
        </div>
        <div className="video-frame">
          <iframe
            src={embedUrl}
            title={`${title} trailer`}
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
            allowFullScreen
          />
        </div>
      </div>
    </div>
  )
}
