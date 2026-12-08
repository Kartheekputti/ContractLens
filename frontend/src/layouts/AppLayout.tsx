import { useMemo, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { useHealth } from '../hooks/useHealth'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'

const TITLE_MAP: Record<string, string> = {
  '/': 'Dashboard',
  '/specifications': 'Specifications',
  '/compare': 'Compare APIs',
  '/history': 'Comparison History',
}

export function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const location = useLocation()
  const { health, loading, error, refresh } = useHealth()

  const title = useMemo(() => {
    if (location.pathname.startsWith('/comparisons/')) return 'Comparison Report'
    return TITLE_MAP[location.pathname] ?? 'ContractLens'
  }, [location.pathname])

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900 lg:flex">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <TopBar
          title={title}
          health={health}
          healthError={error}
          healthLoading={loading}
          onMenuClick={() => setSidebarOpen(true)}
          onRefreshHealth={() => {
            void refresh()
          }}
        />
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
