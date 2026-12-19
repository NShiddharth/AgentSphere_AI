import '../../styles/common.css'
import { AlertCircleIcon, CheckCircleIcon, CloseIcon } from './Icons'

function Alert({ variant = 'info', children, onDismiss, className = '' }) {
  if (!children) {
    return null
  }

  const icon =
    variant === 'success' ? (
      <CheckCircleIcon size={17} />
    ) : (
      <AlertCircleIcon size={17} />
    )

  return (
    <div
      className={`as-alert as-alert--${variant} ${className}`.trim()}
      role={variant === 'error' ? 'alert' : 'status'}
    >
      <span className="as-alert__icon">{icon}</span>
      <div className="as-alert__body">{children}</div>
      {onDismiss && (
        <button
          type="button"
          className="as-alert__close"
          onClick={onDismiss}
          aria-label="Dismiss message"
        >
          <CloseIcon size={15} />
        </button>
      )}
    </div>
  )
}

export default Alert
