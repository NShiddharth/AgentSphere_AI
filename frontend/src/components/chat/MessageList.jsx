import { useEffect, useRef } from 'react'
import { formatDateTime, getInitials } from '../../utils/formatters'
import Alert from '../common/Alert'
import Button from '../common/Button'
import { CpuIcon, RefreshIcon, SparklesIcon } from '../common/Icons'
import LoadingSpinner from '../common/LoadingSpinner'
import '../../styles/chat.css'

const AGENT_PIPELINE = [
  '1. Coordinator',
  '2. Research',
  '3. RAG Retrieval',
  '4. Analysis',
  '5. Verification',
  '6. Writer',
]

const STARTER_PROMPTS = [
  {
    label: 'Architecture Synthesis',
    prompt: 'Summarize key findings across uploaded architecture documents with source citations.',
  },
  {
    label: 'Risk & Gap Analysis',
    prompt: 'Analyze operational risks and compliance gaps across the indexed project files.',
  },
  {
    label: 'Multi-Agent Verification',
    prompt: 'Cross-check technical claims using RAG retrieval and run the verification agent.',
  },
  {
    label: 'Executive Brief',
    prompt: 'Draft an executive summary report grounded in our latest workspace documents.',
  },
]

function MessageList({
  messages,
  sourcesByMessageId = {},
  user,
  activeConversation,
  hasValidSelection,
  loading,
  error,
  sending,
  onRetry,
  onSelectPrompt,
}) {
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  return (
    <div className="as-chat-scroll">
      <div className="as-chat-inner">
        <Alert variant="info">
          <strong>AgentSphere RAG Active:</strong> Questions are processed through
          Spring Boot and the Flask AI service. Answers are generated using
          the selected knowledge document, with retrieved source references
          displayed below the response.
        </Alert>

        {error && (
          <Alert variant="error">
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '12px',
                flexWrap: 'wrap',
              }}
            >
              <span>{error}</span>
              {onRetry && (
                <Button variant="secondary" size="sm" onClick={onRetry}>
                  <RefreshIcon size={14} />
                  <span>Retry</span>
                </Button>
              )}
            </div>
          </Alert>
        )}

        {loading ? (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '10px',
              padding: '48px 16px',
              color: 'var(--text-secondary)',
              fontSize: '14px',
            }}
            role="status"
            aria-live="polite"
          >
            <LoadingSpinner size={18} />
            <span>Loading conversation messages...</span>
          </div>
        ) : messages.length === 0 ? (
          <section className="as-chat-welcome" aria-label="Chat workspace overview">
            <div className="as-chat-welcome__head">
              <span className="as-chat-welcome__icon">
                <SparklesIcon size={20} />
              </span>
              <div>
                <h2 className="as-chat-welcome__title">
                  {activeConversation
                    ? activeConversation.title
                    : hasValidSelection
                      ? 'Conversation unavailable'
                      : 'AgentSphere Multi-Agent Workspace'}
                </h2>
                <p className="as-chat-welcome__subtitle">
                  {activeConversation
                    ? `Conversation #${activeConversation.id} is ready. Select an active PDF and ask a question.`
                    : hasValidSelection
                      ? 'Select an existing conversation or create a new one on the left.'
                      : 'Select or create a conversation on the left to start using the RAG assistant.'}
                </p>
              </div>
            </div>

            <div>
              <p
                style={{
                  fontSize: '12px',
                  fontWeight: 600,
                  color: 'var(--text-muted)',
                  textTransform: 'uppercase',
                  letterSpacing: '0.06em',
                  marginBottom: '8px',
                }}
              >
                Multi-Agent AI Workflow
              </p>
              <div className="as-pipeline-strip">
                {AGENT_PIPELINE.map((stage) => (
                  <span key={stage} className="as-pipeline-pill">
                    {stage}
                  </span>
                ))}
              </div>
            </div>

            {activeConversation && (
              <div className="as-starter-grid">
                {STARTER_PROMPTS.map((item) => (
                  <button
                    key={item.label}
                    type="button"
                    className="as-starter-card"
                    onClick={() => onSelectPrompt(item.prompt)}
                  >
                    <span className="as-starter-card__label">
                      {item.label}
                    </span>
                    <span className="as-starter-card__prompt">
                      {item.prompt}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </section>
        ) : (
          messages.map((message) => {
            const isUser = message.senderRole === 'USER'
            const sources = sourcesByMessageId[message.id] || []

            return (
              <div
                key={message.id}
                className={`as-msg ${isUser ? 'as-msg--user' : 'as-msg--assistant'}`}
              >
                <div className="as-msg__avatar" aria-hidden="true">
                  {isUser ? getInitials(user?.fullName) : <CpuIcon size={17} />}
                </div>

                <div className="as-msg__bubble">
                  <div className="as-msg__head">
                    <span className="as-msg__sender">
                      {isUser ? user?.fullName || 'You' : 'AgentSphere Assistant'}
                    </span>
                    <span>•</span>
                    <span>{formatDateTime(message.createdAt)}</span>
                    <span
                      className={`as-badge ${isUser ? 'as-badge--blue' : 'as-badge--success'}`}
                      style={{ padding: '1px 8px', fontSize: '11px' }}
                    >
                      {isUser ? 'User Message' : 'AI Response'}
                    </span>
                  </div>

                  <p className="as-msg__text">{message.content}</p>

                  {!isUser && sources.length > 0 && (
                    <div className="as-source-list">
                      <p className="as-source-list__title">
                        Sources ({sources.length})
                      </p>

                      {sources.map((source, index) => (
                        <div
                          key={`${source.documentId}-${source.pageNumber}-${source.chunkIndex}-${index}`}
                          className="as-source-item"
                        >
                          <span className="as-source-item__name">
                            {source.filename || 'Knowledge document'}
                          </span>
                          <span className="as-source-item__meta">
                            Page {source.pageNumber ?? 'N/A'}
                            {' · '}
                            Chunk {source.chunkIndex ?? 'N/A'}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )
          })
        )}

        {sending && (
          <div className="as-msg as-msg--assistant" role="status" aria-live="polite">
            <div className="as-msg__avatar" aria-hidden="true">
              <CpuIcon size={17} />
            </div>
            <div className="as-msg__bubble">
              <div className="as-msg__head">
                <span className="as-msg__sender">AgentSphere Assistant</span>
                <span>•</span>
                <span>Retrieving context and generating answer...</span>
              </div>
              <div className="as-typing-dots" aria-label="Generating AI response">
                <span />
                <span />
                <span />
              </div>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>
    </div>
  )
}

export default MessageList