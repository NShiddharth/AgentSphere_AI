import { NavLink } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { getInitials } from '../../utils/formatters'
import BrandLogo from '../common/BrandLogo'
import Button from '../common/Button'
import { ChatIcon, CloseIcon, CpuIcon, DashboardIcon, LogoutIcon } from '../common/Icons'
import '../../styles/layout.css'

function Sidebar({ isOpen, onClose, backendStatus }) {
  const { user, logout } = useAuth()

  return (
    <>
      <div
        className={`as-sidebar-backdrop ${isOpen ? 'as-sidebar-backdrop--open' : ''}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside
        className={`as-sidebar ${isOpen ? 'as-sidebar--open' : ''}`}
        aria-label="Primary sidebar"
      >
        <div className="as-sidebar__header">
          <BrandLogo />
          <button
            type="button"
            className="as-sidebar__close"
            onClick={onClose}
            aria-label="Close navigation menu"
          >
            <CloseIcon size={17} />
          </button>
        </div>

        <div>
          <p className="as-sidebar__section-label">Workspace</p>
          <nav className="as-sidebar__nav">
            <NavLink
              to="/dashboard"
              onClick={onClose}
              className={({ isActive }) =>
                `as-nav-link ${isActive ? 'as-nav-link--active' : ''}`
              }
            >
              <DashboardIcon size={18} />
              <span>Dashboard</span>
            </NavLink>
            <NavLink
              to="/chat"
              onClick={onClose}
              className={({ isActive }) =>
                `as-nav-link ${isActive ? 'as-nav-link--active' : ''}`
              }
            >
              <ChatIcon size={18} />
              <span>AI Chat Workspace</span>
            </NavLink>
          </nav>
        </div>

        <div className="as-sidebar__stack-card">
          <div className="as-sidebar__stack-title">
            <CpuIcon size={15} />
            <span>Platform Services</span>
          </div>
          <div className="as-sidebar__stack-row">
            <span>Spring Boot API</span>
            <span
              className={`as-sidebar__stack-pill ${
                backendStatus === 'up'
                  ? 'as-sidebar__stack-pill--up'
                  : backendStatus === 'down'
                    ? 'as-sidebar__stack-pill--down'
                    : 'as-sidebar__stack-pill--pending'
              }`}
            >
              {backendStatus === 'up' ? 'Online' : backendStatus === 'down' ? 'Offline' : 'Checking'}
            </span>
          </div>
          <div className="as-sidebar__stack-row">
            <span>Flask AI Engine</span>
            <span className="as-sidebar__stack-pill as-sidebar__stack-pill--up">
              Integrated
            </span>
          </div>
        </div>

        <div className="as-sidebar__profile">
          <div className="as-user-chip">
            <div className="as-avatar" aria-hidden="true">
              {getInitials(user?.fullName)}
            </div>
            <div className="as-user-chip__meta">
              <span className="as-user-chip__name">{user?.fullName || 'User'}</span>
              <span className="as-user-chip__email">{user?.email || '—'}</span>
            </div>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={logout}
            title="Sign out"
            aria-label="Sign out"
          >
            <LogoutIcon size={16} />
          </Button>
        </div>
      </aside>
    </>
  )
}

export default Sidebar
