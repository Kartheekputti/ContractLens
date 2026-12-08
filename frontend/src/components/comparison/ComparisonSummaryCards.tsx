import { AlertTriangle, GitCompareArrows, HelpCircle, ShieldAlert } from 'lucide-react'
import type { ComparisonDetail } from '../../types/api'
import { RiskBadge } from '../RiskBadge'
import { StatCard } from '../StatCard'
import { Card } from '../Card'

interface ComparisonSummaryCardsProps {
  comparison: ComparisonDetail
}

export function ComparisonSummaryCards({ comparison }: ComparisonSummaryCardsProps) {
  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Total changes"
          value={comparison.total_changes}
          icon={GitCompareArrows}
        />
        <StatCard
          label="Breaking changes"
          value={comparison.breaking_changes}
          icon={AlertTriangle}
        />
        <StatCard
          label="Non-breaking changes"
          value={comparison.non_breaking_changes}
          icon={ShieldAlert}
        />
        <StatCard
          label="Review-required changes"
          value={comparison.review_required_changes ?? comparison.unknown_changes}
          icon={HelpCircle}
        />
      </div>

      <Card>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-sm font-medium text-slate-500">Overall risk</p>
            <p className="mt-1 text-2xl font-semibold text-slate-900">
              Score {comparison.risk_score}
            </p>
            {comparison.risk_aggregation?.description ? (
              <p className="mt-2 max-w-3xl text-sm text-slate-500">
                {comparison.risk_aggregation.description}
              </p>
            ) : null}
          </div>
          <RiskBadge level={comparison.risk_level} score={comparison.risk_score} />
        </div>
      </Card>
    </div>
  )
}
