import { History } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Card } from '../components/Card'
import { EmptyState } from '../components/EmptyState'
import { ErrorAlert } from '../components/ErrorAlert'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import { PageHeader } from '../components/PageHeader'
import { RiskBadge } from '../components/RiskBadge'
import { SearchInput } from '../components/SearchInput'
import { Button } from '../components/Button'
import { useAnalyses } from '../hooks/useAnalyses'
import { useSpecifications } from '../hooks/useSpecifications'
import { formatDate, truncateId } from '../utils/format'

export function HistoryPage() {
  const { analyses, loading: analysesLoading, error: analysesError, refresh } = useAnalyses()
  const { specifications, loading: specsLoading, error: specsError } = useSpecifications()
  const [search, setSearch] = useState('')

  const specNameById = useMemo(
    () => new Map(specifications.map((spec) => [spec.id, spec.name])),
    [specifications],
  )

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return analyses
    return analyses.filter((item) => {
      const oldName = specNameById.get(item.old_spec_id) ?? item.old_spec_id
      const newName = specNameById.get(item.new_spec_id) ?? item.new_spec_id
      return [item.id, oldName, newName, item.risk_level, String(item.risk_score)]
        .join(' ')
        .toLowerCase()
        .includes(query)
    })
  }, [analyses, search, specNameById])

  const loading = analysesLoading || specsLoading

  return (
    <div>
      <PageHeader
        title="Comparison history"
        description="Browse previous comparison reports and reopen detailed breaking-change analysis."
        actions={
          <Button variant="secondary" onClick={() => void refresh()} disabled={loading}>
            Refresh
          </Button>
        }
      />

      <div className="space-y-4">
        {analysesError ? <ErrorAlert message={analysesError} /> : null}
        {specsError ? <ErrorAlert message={specsError} /> : null}

        <Card padding={false}>
          <div className="flex flex-col gap-3 border-b border-slate-200 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Stored reports</h2>
              <p className="mt-1 text-sm text-slate-500">{analyses.length} comparisons</p>
            </div>
            <SearchInput
              value={search}
              onChange={setSearch}
              placeholder="Search by ID, specs, or risk"
            />
          </div>

          {loading ? (
            <div className="p-5">
              <LoadingSkeleton rows={6} />
            </div>
          ) : filtered.length === 0 ? (
            <div className="p-5">
              <EmptyState
                icon={History}
                title={analyses.length === 0 ? 'No comparison history' : 'No matches'}
                description={
                  analyses.length === 0
                    ? 'Run a comparison to create your first report.'
                    : 'Try a different search term.'
                }
                action={
                  analyses.length === 0 ? (
                    <Link
                      to="/compare"
                      className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800"
                    >
                      Compare APIs
                    </Link>
                  ) : undefined
                }
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                  <tr>
                    <th className="px-5 py-3 text-left">Comparison ID</th>
                    <th className="px-5 py-3 text-left">Old specification</th>
                    <th className="px-5 py-3 text-left">New specification</th>
                    <th className="px-5 py-3 text-left">Changes</th>
                    <th className="px-5 py-3 text-left">Risk score</th>
                    <th className="px-5 py-3 text-left">Risk level</th>
                    <th className="px-5 py-3 text-left">Created</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filtered.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-50/80">
                      <td className="px-5 py-3 font-mono text-xs text-slate-700">
                        {truncateId(item.id, 12)}
                      </td>
                      <td className="px-5 py-3 text-slate-700">
                        {specNameById.get(item.old_spec_id) ?? truncateId(item.old_spec_id)}
                      </td>
                      <td className="px-5 py-3 text-slate-700">
                        {specNameById.get(item.new_spec_id) ?? truncateId(item.new_spec_id)}
                      </td>
                      <td className="px-5 py-3 text-slate-700">
                        {item.total_changes}
                        <span className="ml-2 text-xs text-rose-600">
                          {item.breaking_changes} breaking
                        </span>
                      </td>
                      <td className="px-5 py-3 font-semibold text-slate-800">{item.risk_score}</td>
                      <td className="px-5 py-3">
                        <RiskBadge level={item.risk_level} />
                      </td>
                      <td className="px-5 py-3 text-slate-500">{formatDate(item.created_at)}</td>
                      <td className="px-5 py-3 text-right">
                        <Link
                          to={`/comparisons/${item.id}`}
                          className="text-sm font-medium text-teal-700 hover:underline"
                        >
                          Open report
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
