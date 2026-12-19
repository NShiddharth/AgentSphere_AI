import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Alert from '../../components/common/Alert'
import Button from '../../components/common/Button'
import {
  ActivityIcon,
  ArrowRightIcon,
  ChatIcon,
  CpuIcon,
  PlusIcon,
  RefreshIcon,
  ShieldIcon,
  UserIcon,
} from '../../components/common/Icons'
import LoadingSpinner from '../../components/common/LoadingSpinner'
import StatCard from '../../components/common/StatCard'
import AppShell from '../../components/layout/AppShell'
import { useAuth } from '../../context/AuthContext'
import conversationService from '../../services/conversationService'
import healthService from '../../services/healthService'
import { extractApiError, isUnauthorizedError } from '../../utils/errorUtils'
import { formatDateTime, formatRelativeTime } from '../../utils/formatters'
import '../../styles/dashboard.css'

const PLANNED_AGENTS = [
  { name: 'Coordinator Agent', stage: 'Routing & Planning' },
  { name: 'Research Agent', stage: 'Topic Discovery' },
  { name: 'RAG Agent', stage: 'Vector Retrieval' },
  { name: 'Analysis Agent', stage: 'Pattern Synthesis' },
  { name: 'Verification Agent', stage: 'Fact Grounding' },
  { name: 'Writer Agent', stage: 'Structured Output' },
]

function DashboardPage() {
  const navigate = useNavigate()
  const { user, logout } = useAuth()

  const [conversations, setConversations] = useState([])
  const [backendStatus, setBackendStatus] = useState('checking')
  const [healthMessage, setHealthMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [quickTitle, setQuickTitle] = useState('')
  const [creating, setCreating] = useState(false)

  const fetchDashboardSnapshot = useCallback(async () => {
    const [healthResult, convResult] = await Promise.allSettled([
      healthService.checkHealth(),
      conversationService.getAll(),
    ])
    return { healthResult, convResult }
  }, [])

  const applyDashboardSnapshot = useCallback(
    ({ healthResult, convResult }) => {
      if (healthResult.status === 'fulfilled') {
        setBackendStatus('up')
        setHealthMessage(healthResult.value?.message || 'Spring Boot backend online')
      } else {
        setBackendStatus('down')
        setHealthMessage('Spring Boot backend unreachable')
      }

      if (convResult.status === 'fulfilled') {
        setConversations(Array.isArray(convResult.value) ? convResult.value : [])
      } else {
        const reason = convResult.reason
        if (isUnauthorizedError(reason)) {
          logout()
          return
        }
        setErrorMessage(
          extractApiError(reason, 'Unable to load conversations from the backend.'),
        )
      }

      setLoading(false)
    },
    [logout],
  )

  const loadDashboardData = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    const snapshot = await fetchDashboardSnapshot()
    applyDashboardSnapshot(snapshot)
  }, [applyDashboardSnapshot, fetchDashboardSnapshot])

  useEffect(() => {
    let cancelled = false

    fetchDashboardSnapshot().then((snapshot) => {
      if (!cancelled) {
        applyDashboardSnapshot(snapshot)
      }
    })

    return () => {
      cancelled = true
    }
  }, [applyDashboardSnapshot, fetchDashboardSnapshot])

  const handleQuickCreate = async (event) => {
    event.preventDefault()
    const trimmed = quickTitle.trim()
    if (!trimmed) {
      return
    }

    setCreating(true)
    setErrorMessage('')
    try {
      const created = await conversationService.create(trimmed)
      setQuickTitle('')
      setConversations((prev) => [created, ...prev])
      navigate(`/chat/${created.id}`)
    } catch (error) {
      if (isUnauthorizedError(error)) {
        logout()
        return
      }
      setErrorMessage(extractApiError(error, 'Failed to create conversation.'))
    } finally {
      setCreating(false)
    }
  }

  const recentConversations = conversations.slice(0, 5)

  return (
    <AppShell
      title="Dashboard"
      subtitle="Authenticated workspace overview and Spring Boot API telemetry"
      backendStatus={backendStatus}
    >
      <div className="as-dashboard">
        {/* Welcome Banner */}
        <section className="as-welcome-banner" aria-label="Welcome summary">
          <div className="as-welcome-banner__content">
            <div className="as-welcome-banner__meta-row">
              <span className="as-badge as-badge--blue">
                <span className="as-badge__dot" />
                Role: {user?.role || 'USER'}
              </span>
              {user?.createdAt && (
                <span className="as-badge">
                  Member since {formatDateTime(user.createdAt)}
                </span>
              )}
            </div>
            <h2 className="as-welcome-banner__title">
              Welcome back, {user?.fullName || 'Workspace User'}
            </h2>
            <p className="as-welcome-banner__subtitle">
              Your Spring Boot JWT session is active. Manage saved conversations below
              or launch the AI workspace UI to organize sessions and preview workflows.
            </p>
          </div>

          <div className="as-welcome-banner__actions">
            <Button variant="primary" size="md" onClick={() => navigate('/chat')}>
              <ChatIcon size={16} />
              <span>Open AI Workspace</span>
            </Button>
            <Button
              variant="secondary"
              size="md"
              onClick={loadDashboardData}
              loading={loading}
            >
              {!loading && <RefreshIcon size={15} />}
              <span>Refresh</span>
            </Button>
          </div>
        </section>

        {errorMessage && (
          <Alert variant="error" onDismiss={() => setErrorMessage('')}>
            {errorMessage}
          </Alert>
        )}

        {/* Statistics Cards */}
        <section className="as-stats-grid" aria-label="Platform statistics">
          <StatCard
            label="Saved Conversations"
            value={loading ? '...' : conversations.length}
            meta="Loaded from GET /api/v1/conversations"
            icon={<ChatIcon size={18} />}
            tone="blue"
          />
          <StatCard
            label="Spring Boot API"
            value={
              backendStatus === 'up'
                ? 'Online'
                : backendStatus === 'down'
                  ? 'Offline'
                  : 'Checking'
            }
            meta={healthMessage || 'Checking http://localhost:8080/api/v1/health'}
            icon={<ActivityIcon size={18} />}
            tone={backendStatus === 'up' ? 'success' : 'warning'}
          />
          <StatCard
            label="Auth & Session"
            value="JWT Active"
            meta={`Authenticated as ${user?.email || 'user'}`}
            icon={<ShieldIcon size={18} />}
            tone="indigo"
          />
          <StatCard
            label="RAG Integration"
            value="Working"
            meta="PDF retrieval and AI responses successfully tested"
            icon={<CpuIcon size={18} />}
            tone="success"
          />
        </section>

        {/* Main Content Grid */}
        <div className="as-dashboard-grid">
          {/* Recent Conversations */}
          <section className="as-panel" aria-label="Recent conversations">
            <div className="as-panel__header">
              <div>
                <h3 className="as-panel__title">Recent Conversations</h3>
                <p className="as-panel__subtitle">
                  Ordered by most recently updated in MySQL
                </p>
              </div>
              <Button variant="ghost" size="sm" onClick={() => navigate('/chat')}>
                <span>View All</span>
                <ArrowRightIcon size={14} />
              </Button>
            </div>

            <form className="as-quick-create-form" onSubmit={handleQuickCreate}>
              <input
                type="text"
                className="as-input"
                placeholder="Start a new conversation (e.g., RAG Architecture Audit)"
                value={quickTitle}
                maxLength={150}
                onChange={(event) => setQuickTitle(event.target.value)}
                disabled={creating}
                aria-label="New conversation title"
              />
              <Button
                type="submit"
                variant="primary"
                size="md"
                loading={creating}
                disabled={!quickTitle.trim()}
              >
                <PlusIcon size={16} />
                <span>Create</span>
              </Button>
            </form>

            {loading ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '10px', padding: '32px 12px', color: 'var(--text-secondary)' }}>
                <LoadingSpinner size={18} />
                <span>Loading conversations...</span>
              </div>
            ) : recentConversations.length === 0 ? (
              <div className="as-empty-box">
                <p className="as-empty-box__title">No conversations created yet</p>
                <p className="as-empty-box__desc">
                  Create your first conversation above to persist a thread record in Spring
                  Boot and open it inside the AI Chat Workspace.
                </p>
              </div>
            ) : (
              <div className="as-conv-list">
                {recentConversations.map((conversation) => (
                  <div key={conversation.id} className="as-conv-row">
                    <div className="as-conv-row__info">
                      <span className="as-conv-row__icon">
                        <ChatIcon size={17} />
                      </span>
                      <div style={{ minWidth: 0 }}>
                        <p className="as-conv-row__title">{conversation.title}</p>
                        <p className="as-conv-row__time">
                          Updated {formatRelativeTime(conversation.updatedAt)} •{' '}
                          {formatDateTime(conversation.updatedAt)}
                        </p>
                      </div>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => navigate(`/chat/${conversation.id}`)}
                    >
                      <span>Open</span>
                      <ArrowRightIcon size={14} />
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Right Column: Quick Actions, Profile & Architecture */}
          <div className="as-side-stack">
            <section className="as-panel" aria-label="Quick actions">
              <div className="as-panel__header">
                <div>
                  <h3 className="as-panel__title">Quick Actions</h3>
                  <p className="as-panel__subtitle">
                    Jump directly into core workflows
                  </p>
                </div>
              </div>

              <div className="as-quick-actions">
                <button
                  type="button"
                  className="as-action-tile"
                  onClick={() => navigate('/chat')}
                >
                  <span className="as-action-tile__left">
                    <span className="as-action-tile__icon">
                      <ChatIcon size={17} />
                    </span>
                    <span>
                      <span className="as-action-tile__title" style={{ display: 'block' }}>
                        Launch AI Chat Workspace
                      </span>
                      <span className="as-action-tile__desc">
                        Manage threads and preview message composer
                      </span>
                    </span>
                  </span>
                  <ArrowRightIcon size={15} />
                </button>

                <button
                  type="button"
                  className="as-action-tile"
                  onClick={loadDashboardData}
                >
                  <span className="as-action-tile__left">
                    <span className="as-action-tile__icon">
                      <RefreshIcon size={17} />
                    </span>
                    <span>
                      <span className="as-action-tile__title" style={{ display: 'block' }}>
                        Verify Backend Connectivity
                      </span>
                      <span className="as-action-tile__desc">
                        Ping /api/v1/health and sync conversations
                      </span>
                    </span>
                  </span>
                  <ArrowRightIcon size={15} />
                </button>
              </div>
            </section>

            <section className="as-panel" aria-label="User profile details">
              <div className="as-panel__header">
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <UserIcon size={17} />
                  <h3 className="as-panel__title">User Profile</h3>
                </div>
              </div>

              <div className="as-profile-kv">
                <div className="as-profile-kv__row">
                  <span className="as-profile-kv__key">Full Name</span>
                  <span className="as-profile-kv__val">{user?.fullName || '—'}</span>
                </div>
                <div className="as-profile-kv__row">
                  <span className="as-profile-kv__key">Email</span>
                  <span className="as-profile-kv__val">{user?.email || '—'}</span>
                </div>
                <div className="as-profile-kv__row">
                  <span className="as-profile-kv__key">Role</span>
                  <span className="as-profile-kv__val">{user?.role || 'USER'}</span>
                </div>
                <div className="as-profile-kv__row">
                  <span className="as-profile-kv__key">User ID</span>
                  <span className="as-profile-kv__val">#{user?.id ?? '—'}</span>
                </div>
              </div>
            </section>

            <section className="as-panel" aria-label="Multi-agent architecture status">
              <div className="as-panel__header">
                <div>
                  <h3 className="as-panel__title">Multi-Agent Pipeline</h3>
                  <p className="as-panel__subtitle">
                    Scheduled for Flask &amp; LangGraph AI Service integration
                  </p>
                </div>
                <span className="as-badge as-badge--warning">Planned</span>
              </div>

              <div className="as-agent-chips">
                {PLANNED_AGENTS.map((agent) => (
                  <div key={agent.name} className="as-agent-chip">
                    <span className="as-agent-chip__name">{agent.name}</span>
                    <span className="as-agent-chip__state">{agent.stage}</span>
                  </div>
                ))}
              </div>
            </section>
          </div>
        </div>
      </div>
    </AppShell>
  )
}

export default DashboardPage
