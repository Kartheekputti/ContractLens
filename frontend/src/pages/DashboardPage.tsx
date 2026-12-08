import { FileCode2, GitCompareArrows, ShieldAlert, TriangleAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Card } from '../components/Card'
import { EmptyState } from '../components/EmptyState'
import { ErrorAlert } from '../components/ErrorAlert'
import { LoadingSkeleton, StatSkeletonGrid } from '../components/LoadingSkeleton'
import { PageHeader } from '../components/PageHeader'
import { RiskBadge } from '../components/RiskBadge'
import { StatCard } from '../components/StatCard'
import { useAnalyses } from '../hooks/useAnalyses'
import { useSpecifications } from '../hooks/useSpecifications'
import { formatDate, truncateId } from '../utils/format'

export function DashboardPage() {
  const {
    specifications,
    loading: specsLoading,
    error: specsError,
  } = useSpecifications()
  const {
    analyses,
    loading: analysesLoading,
    error: analysesError,
  } = useAnalyses()

  const loading = specsLoading || analysesLoading
  const totalBreaking = analyses.reduce((sum, item) => sum + item.breaking_changes, 0)
  const latest = analyses[0] ?? null
  const recent = analyses.slice(0, 8)

  const specNameById = new Map(specifications.map((spec) => [spec.id, spec.name]))

  return (
    <div>
      <PageHeader
        title="Dashboard"
        description="Overview of uploaded OpenAPI specifications, comparisons, and risk trends from live backend data."
      />

      <div className="space-y-4">
        {specsError ? <ErrorAlert message={specsError} /> : null}
        {analysesError ? <ErrorAlert message={analysesError} /> : null}

        {loading ? (
          <>
            <StatSkeletonGrid />
            <LoadingSkeleton rows={5} />
          </>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Uploaded specifications"
                value={specifications.length}
                icon={FileCode2}
              />
              <StatCard
                label="Comparisons performed"
                value={analyses.length}
                icon={GitCompareArrows}
              />
              <StatCard
                label="Breaking changes detected"
                value={totalBreaking}
                icon={TriangleAlert}
                hint="Summed across stored comparison reports"
              />
              <StatCard
                label="Latest risk score"
                value={latest ? latest.risk_score : '—'}
                icon={ShieldAlert}
                hint={latest ? `Level ${latest.risk_level}` : 'No comparisons yet'}
              />
            </div>

            <Card padding={false}>
              <div className="border-b border-slate-200 px-5 py-4">
                <h2 className="text-base font-semibold text-slate-900">Recent comparison history</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Open a previous report to inspect breaking and non-breaking changes.
                </p>
              </div>

              {recent.length === 0 ? (
                <div className="p-5">
                  <EmptyState
                    icon={GitCompareArrows}
                    title="No comparisons yet"
                    description="Upload two OpenAPI specifications and run a comparison to populate this dashboard."
                    action={
                      <Link
                        to="/compare"
                        className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800"
                      >
                        Compare APIs
                      </Link>
                    }
                  />
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                      <tr>
                        <th className="px-5 py-3 text-left">Comparison</th>
                        <th className="px-5 py-3 text-left">Specs</th>
                        <th className="px-5 py-3 text-left">Changes</th>
                        <th className="px-5 py-3 text-left">Risk</th>
                        <th className="px-5 py-3 text-left">Created</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {recent.map((item) => (
                        <tr key={item.id} className="hover:bg-slate-50/80">
                          <td className="px-5 py-3">
                            <Link
                              to={`/comparisons/${item.id}`}
                              className="font-mono text-xs text-teal-700 hover:underline"
                            >
                              {truncateId(item.id, 10)}
                            </Link>
                          </td>
                          <td className="px-5 py-3 text-slate-700">
                            <div>
                              {specNameById.get(item.old_spec_id) ?? truncateId(item.old_spec_id)}
                            </div>
                            <div className="text-xs text-slate-400">
                              → {specNameById.get(item.new_spec_id) ?? truncateId(item.new_spec_id)}
                            </div>
                          </td>
                          <td className="px-5 py-3 text-slate-700">
                            {item.total_changes}
                            <span className="ml-2 text-xs text-rose-600">
                              {item.breaking_changes} breaking
                            </span>
                          </td>
                          <td className="px-5 py-3">
                            <RiskBadge level={item.risk_level} score={item.risk_score} />
                          </td>
                          <td className="px-5 py-3 text-slate-500">{formatDate(item.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          </>
        )}
      </div>
    </div>
  )
}
