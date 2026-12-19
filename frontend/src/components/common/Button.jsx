import '../../styles/common.css'
import LoadingSpinner from './LoadingSpinner'

function Button({
  children,
  variant = 'primary',
  size = 'md',
  fullWidth = false,
  loading = false,
  disabled = false,
  type = 'button',
  className = '',
  ...props
}) {
  const classes = [
    'as-btn',
    `as-btn--${variant}`,
    `as-btn--${size}`,
    fullWidth ? 'as-btn--full' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <button
      type={type}
      className={classes}
      disabled={disabled || loading}
      {...props}
    >
      {loading && <LoadingSpinner size={15} />}
      {children}
    </button>
  )
}

export default Button
