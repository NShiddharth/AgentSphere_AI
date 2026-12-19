import { useState } from 'react'
import { formatRelativeTime } from '../../utils/formatters'
import Alert from '../common/Alert'
import Button from '../common/Button'
import { EditIcon, PlusIcon, RefreshIcon, SearchIcon, TrashIcon } from '../common/Icons'
import LoadingSpinner from '../common/LoadingSpinner'
import '../../styles/chat.css'

function ConversationSidebar({
  conversations,
  selectedId,
  loading,
  error,
  mutating,
  isOpenMobile,
  onSelect,
  onCreate,
  onRename,
  onDelete,
  onRetry,
  onCloseMobile,
}) {
  const [searchQuery, setSearchQuery] = useState('')
  const [showNewForm, setShowNewForm] = useState(false)
  const [newTitle, setNewTitle] = useState('')
  const [editingId, setEditingId] = useState(null)
  const [editingTitle, setEditingTitle] = useState('')

  const filteredConversations = conversations.filter((conv) =>
    conv.title.toLowerCase().includes(searchQuery.trim().toLowerCase()),
  )

  const handleCreateSubmit = async (event) => {
    event.preventDefault()
    const trimmed = newTitle.trim()
    if (!trimmed) {
      return
    }
    const created = await onCreate(trimmed)
    if (created) {
      setNewTitle('')
      setShowNewForm(false)
    }
  }

  const startRename = (conversation) => {
    setEditingId(conversation.id)
    setEditingTitle(conversation.title)
  }

  const handleRenameSubmit = async (event, id) => {
    event.preventDefault()
    const trimmed = editingTitle.trim()
    if (!trimmed) {
      return
    }
    const updated = await onRename(id, trimmed)
    if (updated) {
      setEditingId(null)
      setEditingTitle('')
    }
  }

  return (
    <aside
      className={`as-chat-sidebar ${isOpenMobile ? 'as-chat-sidebar--open' : ''}`}
      aria-label="Conversations sidebar"
    >
      <div className="as-chat-sidebar__header">
        <div className="as-chat-sidebar__top">
          <h2 className="as-chat-sidebar__title">Conversations</h2>
          <div style={{ display: 'flex', gap: '6px' }}>
            <Button
              variant="ghost"
              size="sm"
              onClick={onRetry}
              disabled={loading}
              aria-label="Refresh conversations"
              title="Refresh conversations"
            >
              <RefreshIcon size={15} />
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => setShowNewForm((prev) => !prev)}
            >
              <PlusIcon size={15} />
              <span>New</span>
            </Button>
          </div>
        </div>

        <div className="as-chat-search">
          <span className="as-chat-search__icon">
            <SearchIcon size={15} />
          </span>
          <input
            type="search"
            className="as-input"
            placeholder="Search conversations..."
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            aria-label="Search conversations"
          />
        </div>
      </div>

      {showNewForm && (
        <form className="as-chat-new-form" onSubmit={handleCreateSubmit}>
          <input
            type="text"
            className="as-input"
            placeholder="Conversation title (e.g., Q4 RAG Audit)"
            value={newTitle}
            maxLength={150}
            onChange={(event) => setNewTitle(event.target.value)}
            autoFocus
            disabled={mutating}
          />
          <div className="as-chat-new-form__actions">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setShowNewForm(false)
                setNewTitle('')
              }}
              disabled={mutating}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              loading={mutating}
              disabled={!newTitle.trim()}
            >
              Create
            </Button>
          </div>
        </form>
      )}

      <div className="as-chat-sidebar__list">
        {error && (
          <Alert variant="error">
            <div>{error}</div>
          </Alert>
        )}

        {loading ? (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '10px', padding: '28px 12px', color: 'var(--text-secondary)', fontSize: '13px' }}>
            <LoadingSpinner size={16} />
            <span>Loading conversations...</span>
          </div>
        ) : filteredConversations.length === 0 ? (
          <div style={{ padding: '26px 14px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '13px' }}>
            {conversations.length === 0
              ? 'No saved conversations yet. Create one above to start organizing sessions.'
              : 'No conversations match your search.'}
          </div>
        ) : (
          filteredConversations.map((conversation) => {
            const isActive = Number(selectedId) === Number(conversation.id)
            const isEditing = editingId === conversation.id

            if (isEditing) {
              return (
                <form
                  key={conversation.id}
                  className="as-conv-rename"
                  onSubmit={(event) => handleRenameSubmit(event, conversation.id)}
                >
                  <input
                    type="text"
                    className="as-input"
                    value={editingTitle}
                    maxLength={150}
                    onChange={(event) => setEditingTitle(event.target.value)}
                    autoFocus
                    disabled={mutating}
                  />
                  <div className="as-chat-new-form__actions">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setEditingId(null)}
                      disabled={mutating}
                    >
                      Cancel
                    </Button>
                    <Button
                      type="submit"
                      variant="primary"
                      size="sm"
                      loading={mutating}
                      disabled={!editingTitle.trim()}
                    >
                      Save
                    </Button>
                  </div>
                </form>
              )
            }

            return (
              <div
                key={conversation.id}
                className={`as-conv-item ${isActive ? 'as-conv-item--active' : ''}`}
              >
                <button
                  type="button"
                  className="as-conv-item__main"
                  onClick={() => {
                    onSelect(conversation.id)
                    onCloseMobile()
                  }}
                >
                  <span className="as-conv-item__title">{conversation.title}</span>
                  <span className="as-conv-item__time">
                    Updated {formatRelativeTime(conversation.updatedAt)}
                  </span>
                </button>
                <div className="as-conv-item__actions">
                  <button
                    type="button"
                    className="as-icon-btn"
                    onClick={() => startRename(conversation)}
                    aria-label={`Rename ${conversation.title}`}
                    title="Rename conversation"
                  >
                    <EditIcon size={14} />
                  </button>
                  <button
                    type="button"
                    className="as-icon-btn as-icon-btn--danger"
                    onClick={() => onDelete(conversation.id)}
                    aria-label={`Delete ${conversation.title}`}
                    title="Delete conversation"
                  >
                    <TrashIcon size={14} />
                  </button>
                </div>
              </div>
            )
          })
        )}
      </div>
    </aside>
  )
}

export default ConversationSidebar
