import { useEffect, useState } from 'react'
import healthService from '../../services/healthService'
import Sidebar from './Sidebar'
import Topbar from './Topbar'
import '../../styles/layout.css'

function AppShell({ title, subtitle, fullHeight = false, backendStatus: externalStatus, children }) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [internalStatus, setInternalStatus] = useState('checking')

  const backendStatus = externalStatus || internalStatus

  useEffect(() => {
    if (externalStatus) {
      return undefined
    }

    let cancelled = false

    const verifyHealth = async () => {
      try {
        await healthService.checkHealth()
        if (!cancelled) {
          setInternalStatus('up')
        }
      } catch {
        if (!cancelled) {
          setInternalStatus('down')
        }
      }
    }

    verifyHealth()

    return () => {
      cancelled = true
    }
  }, [externalStatus])

  return (
    <div className={`as-shell ${fullHeight ? 'as-shell--fixed' : ''}`}>
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        backendStatus={backendStatus}
      />

      <div className="as-shell__main">
        <Topbar
          title={title}
          subtitle={subtitle}
          onMenuClick={() => setSidebarOpen(true)}
          backendStatus={backendStatus}
        />
        <main className={`as-shell__content ${fullHeight ? 'as-shell__content--full' : ''}`}>
          {children}
        </main>
      </div>
    </div>
  )
}

export default AppShell
