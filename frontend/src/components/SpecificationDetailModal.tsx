import { X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { getSpecification } from '../api'
import type { SpecificationDetail } from '../types/api'
import { getErrorMessage } from '../utils/errors'
import { formatDate } from '../utils/format'
import { Badge } from './Badge'
import { Button } from './Button'
import { ErrorAlert } from './ErrorAlert'
import { LoadingSkeleton } from './LoadingSkeleton'

interface SpecificationDetailModalProps {
  specId: string | null
  onClose: () => void
}

export function SpecificationDetailModal({ specId, onClose }: SpecificationDetailModalProps) {
  const [detail, setDetail] = useState<SpecificationDetail | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showRaw, setShowRaw] = useState(false)

  useEffect(() => {
    if (!specId) return
    let active = true

    void getSpecification(specId)
      .then((data) => {
        if (!active) return
        setDetail(data)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setDetail(null)
        setError(getErrorMessage(err, 'Failed to load specification details.'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [specId])

  if (!specId) return null

  const isLoading = loading || (!detail && !error)

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="spec-detail-title"
    >
      <div className="flex max-h-[85vh] w-full max-w-3xl flex-col rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h3 id="spec-detail-title" className="text-base font-semibold text-slate-900">
              {detail ? detail.name : 'Specification details'}
            </h3>
            {detail ? (
              <p className="mt-0.5 text-xs text-slate-500">
                {detail.api_title} · v{detail.api_version} · Uploaded {formatDate(detail.created_at)}
              </p>
            ) : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
            aria-label="Close specification details"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {error ? <ErrorAlert message={error} /> : null}
          {isLoading ? <LoadingSkeleton rows={6} /> : null}

          {!isLoading && detail ? (
            <>
              {detail.parsed_summary ? (
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <p className="text-xs text-slate-500">OpenAPI version</p>
                    <p className="mt-1 font-semibold text-slate-900">
                      {detail.parsed_summary.openapi_version}
                    </p>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <p className="text-xs text-slate-500">Endpoints / Operations</p>
                    <p className="mt-1 font-semibold text-slate-900">
                      {detail.parsed_summary.endpoint_count} / {detail.parsed_summary.operation_count}
                    </p>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <p className="text-xs text-slate-500">Component schemas</p>
                    <p className="mt-1 font-semibold text-slate-900">
                      {detail.parsed_summary.component_schema_count}
                    </p>
                  </div>
                </div>
              ) : null}

              {detail.parsed_summary?.endpoints.length ? (
                <div>
                  <h4 className="mb-2 text-sm font-semibold text-slate-900">Extracted endpoints</h4>
                  <div className="overflow-x-auto rounded-lg border border-slate-200">
                    <table className="min-w-full divide-y divide-slate-200 text-sm">
                      <thead className="bg-slate-50 text-xs font-semibold text-slate-500 uppercase">
                        <tr>
                          <th className="px-4 py-2 text-left">Path</th>
                          <th className="px-4 py-2 text-left">Methods</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {detail.parsed_summary.endpoints.map((ep) => (
                          <tr key={ep.path}>
                            <td className="px-4 py-2 font-mono text-xs text-slate-800">{ep.path}</td>
                            <td className="px-4 py-2">
                              <div className="flex flex-wrap gap-1">
                                {ep.methods.map((method) => (
                                  <Badge
                                    key={method}
                                    className="bg-slate-100 font-mono text-slate-700 ring-slate-200"
                                  >
                                    {method}
                                  </Badge>
                                ))}
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : null}

              <div>
                <div className="mb-2 flex items-center justify-between">
                  <h4 className="text-sm font-semibold text-slate-900">Raw specification</h4>
                  <Button variant="secondary" size="sm" onClick={() => setShowRaw((prev) => !prev)}>
                    {showRaw ? 'Hide JSON' : 'Show JSON'}
                  </Button>
                </div>
                {showRaw ? (
                  <pre className="max-h-72 overflow-auto rounded-lg border border-slate-200 bg-slate-950 p-3 font-mono text-xs text-slate-100">
                    {JSON.stringify(detail.specification_content, null, 2)}
                  </pre>
                ) : null}
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
  )
}
