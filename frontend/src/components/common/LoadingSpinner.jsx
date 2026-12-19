import '../../styles/common.css'

function LoadingSpinner({ size = 16, label }) {
  return (
    <span
      className="as-spinner"
      style={{ width: `${size}px`, height: `${size}px` }}
      role={label ? 'status' : undefined}
      aria-label={label || undefined}
    />
  )
}

export default LoadingSpinner
