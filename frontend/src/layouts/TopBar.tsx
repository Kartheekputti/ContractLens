import { Menu, RefreshCw } from 'lucide-react'
import type { HealthResponse } from '../types/api'
import { Button } from '../components/Button'

interface TopBarProps {
  title: string
  health: HealthResponse | null
  healthError: string | null
  healthLoading: boolean
  onMenuClick: () => void
  onRefreshHealth: () => void
}

export function TopBar({
  title,
  health,
  healthError,
  healthLoading,
  onMenuClick,
  onRefreshHealth,
}: TopBarProps) {
  const healthy = health?.status === 'ok' && health.database === 'connected'

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur">
      <div className="flex items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <button
            type="button"
            className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
            onClick={onMenuClick}
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div>
            <p className="text-sm font-medium text-slate-900">{title}</p>
            <p className="text-xs text-slate-500">API change impact & intelligence</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs sm:flex">
            <span
              className={`h-2 w-2 rounded-full ${
                healthError ? 'bg-rose-500' : healthy ? 'bg-emerald-500' : 'bg-amber-500'
              }`}
            />
            <span className="text-slate-600">
              {healthError
                ? 'Backend unavailable'
                : health
                  ? `${health.app_name} · DB ${health.database}`
                  : healthLoading
                    ? 'Checking backend…'
                    : 'Unknown status'}
            </span>
          </div>
          <Button variant="ghost" size="sm" onClick={onRefreshHealth} aria-label="Refresh health">
            <RefreshCw className={`h-4 w-4 ${healthLoading ? 'animate-spin' : ''}`} />
          </Button>
        </div>
      </div>
    </header>
  )
}
