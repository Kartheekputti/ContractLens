import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ChangeDetail } from '../../types/api'
import { riskLevelFromScore } from '../../utils/risk'

interface RiskDistributionChartProps {
  changes: ChangeDetail[]
}

const BUCKET_LABELS: Record<string, string> = {
  LOW: 'Low (0-29)',
  MEDIUM: 'Medium (30-59)',
  HIGH: 'High (60-84)',
  CRITICAL: 'Critical (85-100)',
}

export function RiskDistributionChart({ changes }: RiskDistributionChartProps) {
  const buckets = [
    { name: 'Low (0-29)', count: 0 },
    { name: 'Medium (30-59)', count: 0 },
    { name: 'High (60-84)', count: 0 },
    { name: 'Critical (85-100)', count: 0 },
  ]

  for (const change of changes) {
    const level = change.severity ?? riskLevelFromScore(change.risk_score)
    const label = BUCKET_LABELS[level] ?? BUCKET_LABELS[riskLevelFromScore(change.risk_score)]
    const bucket = buckets.find((item) => item.name === label)
    if (bucket) bucket.count += 1
  }

  if (changes.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-slate-500">
        No risk distribution available.
      </div>
    )
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={buckets}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
          <XAxis dataKey="name" tick={{ fontSize: 11 }} stroke="#94a3b8" />
          <YAxis allowDecimals={false} tick={{ fontSize: 12 }} stroke="#94a3b8" />
          <Tooltip />
          <Bar dataKey="count" fill="#0f766e" radius={[6, 6, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
