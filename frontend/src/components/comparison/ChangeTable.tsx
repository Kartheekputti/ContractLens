import { FileSearch } from 'lucide-react'
import type { ChangeDetail } from '../../types/api'
import { formatValue } from '../../utils/format'
import { riskLevelFromScore } from '../../utils/risk'
import { CompatibilityBadge } from '../CompatibilityBadge'
import { EmptyState } from '../EmptyState'
import { RiskBadge } from '../RiskBadge'

interface ChangeTableProps {
  changes: ChangeDetail[]
}

export function ChangeTable({ changes }: ChangeTableProps) {
  if (changes.length === 0) {
    return (
      <EmptyState
        icon={FileSearch}
        title="No matching changes"
        description="Try a different filter to inspect other change categories."
      />
    )
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
        <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-500 uppercase">
          <tr>
            <th className="px-4 py-3">Endpoint</th>
            <th className="px-4 py-3">Method</th>
            <th className="px-4 py-3">Category</th>
            <th className="px-4 py-3">Previous value</th>
            <th className="px-4 py-3">New value</th>
            <th className="px-4 py-3">Compatibility</th>
            <th className="px-4 py-3">Severity</th>
            <th className="px-4 py-3">Description</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {changes.map((change) => {
            const severity = change.severity ?? riskLevelFromScore(change.risk_score)
            return (
              <tr key={change.id} className="align-top hover:bg-slate-50/80">
                <td className="px-4 py-3 font-mono text-xs text-slate-800">
                  {change.endpoint ?? '—'}
                </td>
                <td className="px-4 py-3">
                  {change.http_method ? (
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-700">
                      {change.http_method.toUpperCase()}
                    </span>
                  ) : (
                    '—'
                  )}
                </td>
                <td className="px-4 py-3 text-slate-700">
                  <div className="font-medium">{change.category}</div>
                  <div className="mt-0.5 text-xs text-slate-400">{change.change_type}</div>
                </td>
                <td className="px-4 py-3">
                  <pre className="max-w-48 overflow-x-auto whitespace-pre-wrap font-mono text-xs text-slate-600">
                    {formatValue(change.old_value)}
                  </pre>
                </td>
                <td className="px-4 py-3">
                  <pre className="max-w-48 overflow-x-auto whitespace-pre-wrap font-mono text-xs text-slate-600">
                    {formatValue(change.new_value)}
                  </pre>
                </td>
                <td className="px-4 py-3">
                  <CompatibilityBadge status={change.compatibility_status} />
                </td>
                <td className="px-4 py-3">
                  <RiskBadge level={severity} score={change.risk_score} />
                </td>
                <td className="max-w-xs px-4 py-3 text-slate-600">{change.explanation}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
