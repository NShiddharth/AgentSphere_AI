import '../../styles/common.css'

function StatCard({ label, value, meta, icon, tone = 'blue' }) {
  return (
    <article className={`as-stat-card as-stat-card--${tone}`}>
      <div className="as-stat-card__top">
        <span className="as-stat-card__label">{label}</span>
        {icon && <span className="as-stat-card__icon">{icon}</span>}
      </div>
      <div className="as-stat-card__value">{value}</div>
      {meta && <p className="as-stat-card__meta">{meta}</p>}
    </article>
  )
}

export default StatCard
