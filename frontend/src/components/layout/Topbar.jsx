import { useAuth } from '../../context/AuthContext'
import { getInitials } from '../../utils/formatters'
import Button from '../common/Button'
import { LogoutIcon, MenuIcon } from '../common/Icons'
import '../../styles/layout.css'

function Topbar({ title, subtitle, onMenuClick, backendStatus }) {
  const { user, logout } = useAuth()

  const badgeClass =
    backendStatus === 'up'
      ? 'as-badge as-badge--success'
      : backendStatus === 'down'
        ? 'as-badge as-badge--warning'
        : 'as-badge as-badge--blue'

  const badgeText =
    backendStatus === 'up'
      ? 'API Connected'
      : backendStatus === 'down'
        ? 'Backend Offline'
        : 'Checking API'

  return (
    <header className="as-topbar">
      <div className="as-topbar__left">
        <button
          type="button"
          className="as-topbar__menu-btn"
          onClick={onMenuClick}
          aria-label="Open navigation menu"
        >
          <MenuIcon size={19} />
        </button>
        <div className="as-topbar__title-wrap">
          <h1 className="as-topbar__title">{title}</h1>
          {subtitle && <p className="as-topbar__subtitle">{subtitle}</p>}
        </div>
      </div>

      <div className="as-topbar__right">
        <span className={`${badgeClass} as-topbar__health-badge`}>
          <span className="as-badge__dot" />
          {badgeText}
        </span>

        <div className="as-topbar__user">
          <div className="as-avatar" aria-hidden="true">
            {getInitials(user?.fullName)}
          </div>
          <span className="as-topbar__user-name">
            {user?.fullName || 'User'}
          </span>
        </div>

        <Button variant="secondary" size="sm" onClick={logout}>
          <LogoutIcon size={15} />
          <span>Logout</span>
        </Button>
      </div>
    </header>
  )
}

export default Topbar
