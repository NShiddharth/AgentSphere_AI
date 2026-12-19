import { useEffect, useRef, useState } from 'react'
import Alert from '../common/Alert'
import Button from '../common/Button'
import documentService from '../../services/documentService'
import { extractApiError, isUnauthorizedError } from '../../utils/errorUtils'
import '../../styles/chat.css'

function DocumentPanel({ selectedDocumentId, onSelect, onUnauthorized }) {
  const fileInputRef = useRef(null)

  const [documents, setDocuments] = useState([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  useEffect(() => {
    let isMounted = true

    const fetchDocuments = async () => {
      try {
        const result = await documentService.getAll()

        if (isMounted) {
          setDocuments(Array.isArray(result) ? result : [])
        }
      } catch (requestError) {
        if (!isMounted) return

        if (isUnauthorizedError(requestError)) {
          onUnauthorized()
          return
        }

        setError(extractApiError(requestError, 'Unable to load documents.'))
      } finally {
        if (isMounted) {
          setLoading(false)
        }
      }
    }

    fetchDocuments()

    return () => {
      isMounted = false
    }
  }, [onUnauthorized])

  const handleUpload = async (event) => {
    const file = event.target.files?.[0]

    if (!file) {
      return
    }

    setError('')
    setSuccess('')

    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Only PDF files are supported.')
      event.target.value = ''
      return
    }

    if (file.size > 10 * 1024 * 1024) {
      setError('PDF file cannot exceed 10 MB.')
      event.target.value = ''
      return
    }

    setUploading(true)

    try {
      const uploaded = await documentService.upload(file)

      setDocuments((previous) => [
        uploaded,
        ...previous.filter(
          (item) => item.documentId !== uploaded.documentId,
        ),
      ])

      if (uploaded.status === 'ACTIVE') {
        onSelect(uploaded.documentId)
        setSuccess(`Successfully uploaded ${uploaded.filename}.`)
      } else {
        setSuccess('Upload completed, but the document is not active yet.')
      }
    } catch (requestError) {
      if (isUnauthorizedError(requestError)) {
        onUnauthorized()
        return
      }

      setError(extractApiError(requestError, 'Document upload failed.'))
    } finally {
      setUploading(false)
      event.target.value = ''
    }
  }

  return (
    <section className="as-document-panel" aria-label="Knowledge documents">
      <div className="as-document-panel__heading">
        <div>
          <h3>Knowledge Documents</h3>
          <p>Upload a PDF to use as RAG context.</p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          loading={uploading}
          disabled={uploading}
          onClick={() => fileInputRef.current?.click()}
        >
          Upload PDF
        </Button>

        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          onChange={handleUpload}
          hidden
          aria-label="Upload PDF document"
        />
      </div>

      {error && (
        <Alert variant="error" onDismiss={() => setError('')}>
          {error}
        </Alert>
      )}

      {success && (
        <Alert variant="success" onDismiss={() => setSuccess('')}>
          {success}
        </Alert>
      )}

      <label className="as-document-panel__label" htmlFor="rag-document">
        Document for AI retrieval
      </label>

      <select
        id="rag-document"
        className="as-document-panel__select"
        value={selectedDocumentId || ''}
        onChange={(event) => onSelect(event.target.value || null)}
        disabled={loading || uploading}
      >
        <option value="">Select an active document</option>

        {documents
          .filter((document) => document.status === 'ACTIVE')
          .map((document) => (
            <option
              key={document.documentId}
              value={document.documentId}
            >
              {document.filename} ({document.pageCount} pages)
            </option>
          ))}
      </select>

      <p className="as-document-panel__hint">
        {loading
          ? 'Loading documents...'
          : documents.filter((document) => document.status === 'ACTIVE').length === 0
            ? 'No active documents. Upload a PDF to get started.'
            : 'Only active documents can be used for RAG queries.'}
      </p>
    </section>
  )
}

export default DocumentPanel
