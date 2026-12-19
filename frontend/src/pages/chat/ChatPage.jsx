import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import ConversationSidebar from '../../components/chat/ConversationSidebar'
import DocumentPanel from '../../components/chat/DocumentPanel'
import MessageComposer from '../../components/chat/MessageComposer'
import MessageList from '../../components/chat/MessageList'
import Alert from '../../components/common/Alert'
import Button from '../../components/common/Button'
import { MenuIcon } from '../../components/common/Icons'
import AppShell from '../../components/layout/AppShell'
import { useAuth } from '../../context/AuthContext'
import conversationService from '../../services/conversationService'
import messageService from '../../services/messageService'
import { extractApiError, isUnauthorizedError } from '../../utils/errorUtils'
import '../../styles/chat.css'

function ChatPage() {
  const { conversationId } = useParams()
  const navigate = useNavigate()
  const { user, logout } = useAuth()

  const [conversations, setConversations] = useState([])
  const [loadingList, setLoadingList] = useState(true)
  const [listError, setListError] = useState('')
  const [actionError, setActionError] = useState('')
  const [mutating, setMutating] = useState(false)
  const [sidebarOpenMobile, setSidebarOpenMobile] = useState(false)

  const [draftMessage, setDraftMessage] = useState('')
  const [sending, setSending] = useState(false)
  const [messagesByConversation, setMessagesByConversation] = useState({})
  const [selectedDocumentId, setSelectedDocumentId] = useState(null)
  const [sourcesByMessageId, setSourcesByMessageId] = useState({})
  const [messagesErrorByConversation, setMessagesErrorByConversation] = useState({})
  const [retryingConversationKey, setRetryingConversationKey] = useState(null)
  const sendInFlightRef = useRef(false)

  const applyConversationLoadResult = useCallback(
    (data, error) => {
      if (error) {
        if (isUnauthorizedError(error)) {
          logout()
          return
        }
        setListError(extractApiError(error, 'Failed to load conversations.'))
      } else {
        setConversations(Array.isArray(data) ? data : [])
      }
      setLoadingList(false)
    },
    [logout],
  )

  const loadConversations = useCallback(async () => {
    setLoadingList(true)
    setListError('')
    try {
      const data = await conversationService.getAll()
      applyConversationLoadResult(data, null)
    } catch (error) {
      applyConversationLoadResult(null, error)
    }
  }, [applyConversationLoadResult])

  useEffect(() => {
    let cancelled = false

    conversationService
      .getAll()
      .then((data) => {
        if (!cancelled) {
          applyConversationLoadResult(data, null)
        }
      })
      .catch((error) => {
        if (!cancelled) {
          applyConversationLoadResult(null, error)
        }
      })

    return () => {
      cancelled = true
    }
  }, [applyConversationLoadResult])

  const selectedId = conversationId ? Number(conversationId) : null
  const hasValidSelection = Number.isInteger(selectedId) && selectedId > 0
  const sessionKey = hasValidSelection ? String(selectedId) : null

  const activeConversation = useMemo(
    () =>
      hasValidSelection
        ? conversations.find((conv) => Number(conv.id) === selectedId) || null
        : null,
    [conversations, hasValidSelection, selectedId],
  )

  const applyMessagesLoadResult = useCallback(
    (targetKey, data, error) => {
      if (error) {
        if (isUnauthorizedError(error)) {
          logout()
          return
        }
        setMessagesErrorByConversation((prev) => ({
          ...prev,
          [targetKey]: extractApiError(error, 'Failed to load conversation messages.'),
        }))
      } else {
        setMessagesByConversation((prev) => ({
          ...prev,
          [targetKey]: Array.isArray(data) ? data : [],
        }))
        setMessagesErrorByConversation((prev) => {
          if (!prev[targetKey]) {
            return prev
          }
          const next = { ...prev }
          delete next[targetKey]
          return next
        })
      }
      setRetryingConversationKey((current) => (current === targetKey ? null : current))
    },
    [logout],
  )

  useEffect(() => {
    if (!hasValidSelection || !sessionKey) {
      return undefined
    }

    let cancelled = false

    messageService
      .getByConversation(selectedId)
      .then((data) => {
        if (!cancelled) {
          applyMessagesLoadResult(sessionKey, data, null)
        }
      })
      .catch((error) => {
        if (!cancelled) {
          applyMessagesLoadResult(sessionKey, null, error)
        }
      })

    return () => {
      cancelled = true
    }
  }, [applyMessagesLoadResult, hasValidSelection, selectedId, sessionKey])

  const retryLoadMessages = useCallback(async () => {
    if (!hasValidSelection || !sessionKey) {
      return
    }
    setRetryingConversationKey(sessionKey)
    setMessagesErrorByConversation((prev) => {
      const next = { ...prev }
      delete next[sessionKey]
      return next
    })
    try {
      const data = await messageService.getByConversation(selectedId)
      applyMessagesLoadResult(sessionKey, data, null)
    } catch (error) {
      applyMessagesLoadResult(sessionKey, null, error)
    }
  }, [applyMessagesLoadResult, hasValidSelection, selectedId, sessionKey])

  const currentMessages = sessionKey ? messagesByConversation[sessionKey] || [] : []
  const currentMessagesError = sessionKey ? messagesErrorByConversation[sessionKey] || '' : ''
  const loadingMessages = Boolean(
    sessionKey &&
      (retryingConversationKey === sessionKey ||
        (!(sessionKey in messagesByConversation) && !currentMessagesError)),
  )

  const handleSelectConversation = (id) => {
    setActionError('')
    navigate(`/chat/${id}`)
  }

  const handleCreateConversation = async (title) => {
    setMutating(true)
    setActionError('')
    try {
      const created = await conversationService.create(title)
      setConversations((prev) => [created, ...prev])
      setMessagesByConversation((prev) => ({
        ...prev,
        [String(created.id)]: [],
      }))
      navigate(`/chat/${created.id}`)
      return created
    } catch (error) {
      if (isUnauthorizedError(error)) {
        logout()
        return null
      }
      setActionError(extractApiError(error, 'Failed to create conversation.'))
      return null
    } finally {
      setMutating(false)
    }
  }

  const handleRenameConversation = async (id, title) => {
    setMutating(true)
    setActionError('')
    try {
      const updated = await conversationService.update(id, title)
      setConversations((prev) =>
        [updated, ...prev.filter((item) => item.id !== id)],
      )
      return updated
    } catch (error) {
      if (isUnauthorizedError(error)) {
        logout()
        return null
      }
      setActionError(extractApiError(error, 'Failed to rename conversation.'))
      return null
    } finally {
      setMutating(false)
    }
  }

  const handleDeleteConversation = async (id) => {
    setMutating(true)
    setActionError('')
    try {
      await conversationService.remove(id)
      const idKey = String(id)
      setConversations((prev) => prev.filter((item) => item.id !== id))
      setMessagesByConversation((prev) => {
        const next = { ...prev }
        delete next[idKey]
        return next
      })
      setMessagesErrorByConversation((prev) => {
        const next = { ...prev }
        delete next[idKey]
        return next
      })
      if (Number(selectedId) === Number(id)) {
        navigate('/chat', { replace: true })
      }
    } catch (error) {
      if (isUnauthorizedError(error)) {
        logout()
        return
      }
      setActionError(extractApiError(error, 'Failed to delete conversation.'))
    } finally {
      setMutating(false)
    }
  }

  const handleSendMessage = async () => {
    const trimmed = draftMessage.trim()

    if (
      !trimmed ||
      !activeConversation ||
      !sessionKey ||
      sendInFlightRef.current
    ) {
      return
    }

    if (!selectedDocumentId) {
      setActionError('Please select an active PDF document before asking a question.')
      return
    }

    sendInFlightRef.current = true
    setSending(true)
    setActionError('')

    try {
      const response = await messageService.ask(
        activeConversation.id,
        trimmed,
        selectedDocumentId,
        5,
      )

      if (!response.userMessage || !response.assistantMessage) {
        throw new Error('The RAG service returned an incomplete response.')
      }

      const returnedMessages = [
        response.userMessage,
        response.assistantMessage,
      ]

      setMessagesByConversation((previous) => {
        const existing = previous[sessionKey] || []
        const existingIds = new Set(existing.map((item) => item.id))

        return {
          ...previous,
          [sessionKey]: [
            ...existing,
            ...returnedMessages.filter(
              (item) => !existingIds.has(item.id),
            ),
          ],
        }
      })

      if (Array.isArray(response.sources)) {
        setSourcesByMessageId((previous) => ({
          ...previous,
          [response.assistantMessage.id]: response.sources,
        }))
      }

      setConversations((previous) => {
        const current = previous.find(
          (item) => Number(item.id) === Number(activeConversation.id),
        )

        if (!current) {
          return previous
        }

        const refreshed = {
          ...current,
          updatedAt:
            response.assistantMessage.updatedAt ||
            response.assistantMessage.createdAt ||
            new Date().toISOString(),
        }

        return [
          refreshed,
          ...previous.filter(
            (item) => Number(item.id) !== Number(activeConversation.id),
          ),
        ]
      })

      setDraftMessage('')
    } catch (error) {
      if (isUnauthorizedError(error)) {
        logout()
        return
      }

      setActionError(
        extractApiError(error, 'Failed to get an AI response.'),
      )
    } finally {
      sendInFlightRef.current = false
      setSending(false)
    }
  }

  return (
    <AppShell
      title="AI Chat Workspace"
      subtitle={
        activeConversation
          ? activeConversation.title
          : 'Conversation management and message persistence'
      }
      fullHeight
    >
      <div className="as-chat-workspace">
        {sidebarOpenMobile && (
          <div
            className="as-chat-backdrop"
            onClick={() => setSidebarOpenMobile(false)}
            aria-hidden="true"
          />
        )}
        <ConversationSidebar
          conversations={conversations}
          selectedId={selectedId}
          loading={loadingList}
          error={listError}
          mutating={mutating}
          isOpenMobile={sidebarOpenMobile}
          onSelect={handleSelectConversation}
          onCreate={handleCreateConversation}
          onRename={handleRenameConversation}
          onDelete={handleDeleteConversation}
          onRetry={loadConversations}
          onCloseMobile={() => setSidebarOpenMobile(false)}
        />

        <section className="as-chat-main" aria-label="Message thread">
          <div className="as-chat-header">
            <div className="as-chat-header__left">
              <Button
                variant="secondary"
                size="sm"
                className="as-chat-mobile-toggle"
                onClick={() => setSidebarOpenMobile((prev) => !prev)}
              >
                <MenuIcon size={16} />
                <span>Threads</span>
              </Button>
              <div style={{ minWidth: 0 }}>
                <h2 className="as-chat-header__title">
                  {activeConversation
                    ? activeConversation.title
                    : hasValidSelection && !loadingList
                      ? 'Conversation not found'
                      : 'Multi-Agent RAG Workspace'}
                </h2>
                <p className="as-chat-header__meta">
                  {activeConversation
                    ? `Synced thread #${activeConversation.id}`
                    : 'Select or create a conversation to view and send messages'}
                </p>
              </div>
            </div>

            <span className="as-badge as-badge--blue">
              <span className="as-badge__dot" />
              Messages: MySQL Synced | RAG: Connected
            </span>
          </div>

          {actionError && (
            <div style={{ padding: '12px 24px 0' }}>
              <Alert variant="error" onDismiss={() => setActionError('')}>
                {actionError}
              </Alert>
            </div>
          )}

          {activeConversation && (
            <DocumentPanel
              selectedDocumentId={selectedDocumentId}
              onSelect={setSelectedDocumentId}
              onUnauthorized={logout}
            />
          )}

          <MessageList
            messages={currentMessages}
            sourcesByMessageId={sourcesByMessageId}
            user={user}
            activeConversation={activeConversation}
            hasValidSelection={hasValidSelection}
            loading={loadingMessages}
            error={currentMessagesError}
            sending={sending}
            onRetry={retryLoadMessages}
            onSelectPrompt={(prompt) => setDraftMessage(prompt)}
          />

          <MessageComposer
            value={draftMessage}
            onChange={setDraftMessage}
            onSend={handleSendMessage}
            sending={sending}
            disabled={!activeConversation || !selectedDocumentId}
          />
        </section>
      </div>
    </AppShell>
  )
}

export default ChatPage
