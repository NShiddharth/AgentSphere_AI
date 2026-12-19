import '../../styles/common.css'

function BrandLogo({ compact = false }) {
  return (
    <div className="as-brand">
      <div className="as-brand__mark" aria-hidden="true">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <circle cx="12" cy="12" r="8.5" stroke="#38bdf8" strokeWidth="1.7" />
          <ellipse cx="12" cy="12" rx="8.5" ry="3.8" stroke="#60a5fa" strokeWidth="1.4" transform="rotate(-28 12 12)" />
          <circle cx="12" cy="12" r="2.5" fill="#93c5fd" />
          <circle cx="18.2" cy="7.5" r="1.5" fill="#38bdf8" />
        </svg>
      </div>
      {!compact && (
        <div className="as-brand__text">
          <span className="as-brand__title">AgentSphere AI</span>
          <span className="as-brand__subtitle">Multi-Agent RAG</span>
        </div>
      )}
    </div>
  )
}

export default BrandLogo
