import { ArrowLeft } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getAnalysis } from '../api'
import { CompatibilityChart } from '../components/charts/CompatibilityChart'
import { RiskDistributionChart } from '../components/charts/RiskDistributionChart'
import { RiskScoreChart } from '../components/charts/RiskScoreChart'
import {
  ChangeFilters,
  type ChangeFilter,
} from '../components/comparison/ChangeFilters'
import { ChangeTable } from '../components/comparison/ChangeTable'
import { ComparisonSummaryCards } from '../components/comparison/ComparisonSummaryCards'
import { Card } from '../components/Card'
import { ErrorAlert } from '../components/ErrorAlert'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import { PageHeader } from '../components/PageHeader'
import type { ComparisonDetail } from '../types/api'
import { getErrorMessage } from '../utils/errors'
import { formatDate } from '../utils/format'
import { isReviewRequiredStatus } from '../utils/risk'

export function ComparisonDetailPage() {
  const { id } = useParams<{ id: string }>()
  const [comparison, setComparison] = useState<ComparisonDetail | null>(null)
  const [loading, setLoading] = useState(() => Boolean(id))
  const [error, setError] = useState<string | null>(() => (id ? null : 'Missing comparison report id.'))
  const [filter, setFilter] = useState<ChangeFilter>('ALL')

  useEffect(() => {
    if (!id) return

    let cancelled = false

    void getAnalysis(id)
      .then((data) => {
        if (cancelled) return
        setComparison(data)
        setError(null)
      })
      .catch((err: unknown) => {
        if (cancelled) return
        setComparison(null)
        setError(getErrorMessage(err, 'Failed to load comparison report.'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [id])

  const counts = useMemo(() => {
    const changes = comparison?.changes ?? []
    return {
      ALL: changes.length,
      BREAKING: changes.filter((item) => item.compatibility_status === 'BREAKING').length,
      NON_BREAKING: changes.filter((item) => item.compatibility_status === 'NON_BREAKING').length,
      REVIEW_REQUIRED: changes.filter((item) => isReviewRequiredStatus(item.compatibility_status)).length,
    }
  }, [comparison])

  const filteredChanges = useMemo(() => {
    const changes = comparison?.changes ?? []
    if (filter === 'ALL') return changes
    if (filter === 'REVIEW_REQUIRED') {
      return changes.filter((item) => isReviewRequiredStatus(item.compatibility_status))
    }
    return changes.filter((item) => item.compatibility_status === filter)
  }, [comparison, filter])

  return (
    <div>
      <PageHeader
        title="Comparison report"
        description="Detailed breaking-change analysis, risk scoring, and visualizations from the selected report."
        actions={
          <Link
            to="/history"
            className="inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-200/70"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to history
          </Link>
        }
      />

      <div className="space-y-6">
        {error ? <ErrorAlert message={error} /> : null}

        {loading ? <LoadingSkeleton rows={8} /> : null}

        {!loading && comparison ? (
          <>
            <Card>
              <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <p className="text-sm text-slate-500">Compared specifications</p>
                  <p className="mt-1 text-lg font-semibold text-slate-900">
                    {comparison.old_spec_name ?? 'Older spec'}
                    {comparison.old_api_version ? ` v${comparison.old_api_version}` : ''}
                    <span className="mx-2 text-slate-400">→</span>
                    {comparison.new_spec_name ?? 'Newer spec'}
                    {comparison.new_api_version ? ` v${comparison.new_api_version}` : ''}
                  </p>
                </div>
                <p className="text-sm text-slate-500">{formatDate(comparison.created_at)}</p>
              </div>
            </Card>

            <ComparisonSummaryCards comparison={comparison} />

            <div className="grid gap-4 xl:grid-cols-3">
              <Card>
                <h2 className="mb-2 text-sm font-semibold text-slate-900">Risk score overview</h2>
                <RiskScoreChart score={comparison.risk_score} level={comparison.risk_level} />
              </Card>
              <Card>
                <h2 className="mb-2 text-sm font-semibold text-slate-900">
                  Breaking vs non-breaking
                </h2>
                <CompatibilityChart
                  breaking={comparison.breaking_changes}
                  nonBreaking={comparison.non_breaking_changes}
                  reviewRequired={
                    comparison.review_required_changes ?? comparison.unknown_changes
                  }
                />
              </Card>
              <Card>
                <h2 className="mb-2 text-sm font-semibold text-slate-900">Risk distribution</h2>
                <RiskDistributionChart changes={comparison.changes} />
              </Card>
            </div>

            <div className="space-y-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <h2 className="text-base font-semibold text-slate-900">Change details</h2>
                <ChangeFilters value={filter} onChange={setFilter} counts={counts} />
              </div>
              <ChangeTable changes={filteredChanges} />
            </div>
          </>
        ) : null}
      </div>
    </div>
  )
}
