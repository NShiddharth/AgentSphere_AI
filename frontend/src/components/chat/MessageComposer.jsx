import { useEffect, useRef } from 'react'
import Button from '../common/Button'
import { SendIcon } from '../common/Icons'
import '../../styles/chat.css'

function MessageComposer({ value, onChange, onSend, sending, disabled }) {
  const textareaRef = useRef(null)

  useEffect(() => {
    const element = textareaRef.current
    if (!element) {
      return
    }

    element.style.height = 'auto'
    element.style.height = `${Math.min(element.scrollHeight, 160)}px`
  }, [value])

  const handleSubmit = (event) => {
    event.preventDefault()

    if (!value.trim() || sending || disabled) {
      return
    }

    onSend()
  }

  const handleKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()

      if (value.trim() && !sending && !disabled) {
        onSend()
      }
    }
  }

  return (
    <div className="as-composer-wrap">
      <form className="as-composer" onSubmit={handleSubmit}>
        <textarea
          ref={textareaRef}
          className="as-composer__textarea"
          rows={1}
          maxLength={10000}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={
            disabled
              ? 'Select a conversation and an active PDF to continue...'
              : 'Ask a question about the selected PDF...'
          }
          disabled={sending || disabled}
          aria-label="Ask a question about the selected document"
        />

        <div className="as-composer__footer">
          <span className="as-composer__hint">
            {disabled
              ? 'Select a conversation and an active PDF to enable questions.'
              : 'Enter to ask, Shift+Enter for a new line. Answers use the selected PDF.'}
          </span>

          <Button
            type="submit"
            variant="primary"
            size="sm"
            loading={sending}
            disabled={!value.trim() || disabled}
          >
            <SendIcon size={15} />
            <span>{sending ? 'Generating...' : 'Ask AI'}</span>
          </Button>
        </div>
      </form>
    </div>
  )
}

export default MessageComposer