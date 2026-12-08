import { GitCompareArrows } from 'lucide-react'
import { useMemo, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { compareSpecifications } from '../api'
import { Button } from '../components/Button'
import { Card } from '../components/Card'
import { EmptyState } from '../components/EmptyState'
import { ErrorAlert } from '../components/ErrorAlert'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import { PageHeader } from '../components/PageHeader'
import { useSpecifications } from '../hooks/useSpecifications'
import { getErrorMessage } from '../utils/errors'
import { formatDate } from '../utils/format'

export function ComparePage() {
  const navigate = useNavigate()
  const { specifications, loading, error } = useSpecifications()
  const [oldSpecId, setOldSpecId] = useState('')
  const [newSpecId, setNewSpecId] = useState('')
  const [comparing, setComparing] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  const sortedSpecs = useMemo(
    () =>
      [...specifications].sort(
        (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
      ),
    [specifications],
  )

  async function handleCompare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)

    if (!oldSpecId || !newSpecId) {
      setFormError('Select both an older and a newer specification.')
      return
    }

    if (oldSpecId === newSpecId) {
      setFormError('Select two different specifications. The same specification cannot be compared to itself.')
      return
    }

    setComparing(true)
    try {
      const result = await compareSpecifications({
        old_spec_id: oldSpecId,
        new_spec_id: newSpecId,
      })
      void navigate(`/comparisons/${result.id}`)
    } catch (err) {
      setFormError(getErrorMessage(err, 'Comparison failed.'))
    } finally {
      setComparing(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Compare APIs"
        description="Select an older and a newer OpenAPI specification to detect breaking changes and compute risk."
      />

      <div className="space-y-4">
        {error ? <ErrorAlert message={error} /> : null}

        {loading ? (
          <LoadingSkeleton rows={4} />
        ) : specifications.length < 2 ? (
          <EmptyState
            icon={GitCompareArrows}
            title="At least two specifications are required"
            description="Upload at least two OpenAPI files before starting a comparison."
            action={
              <Link
                to="/specifications"
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800"
              >
                Upload specifications
              </Link>
            }
          />
        ) : (
          <Card>
            <form className="space-y-5" onSubmit={(event) => void handleCompare(event)}>
              <div className="grid gap-4 md:grid-cols-2">
                <label className="block text-sm">
                  <span className="mb-1.5 block font-medium text-slate-700">Older specification</span>
                  <select
                    value={oldSpecId}
                    onChange={(event) => {
                      setOldSpecId(event.target.value)
                      setFormError(null)
                    }}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20"
                  >
                    <option value="">Select older spec…</option>
                    {sortedSpecs.map((spec) => (
                      <option key={spec.id} value={spec.id} disabled={spec.id === newSpecId}>
                        {spec.name} · {spec.api_title} v{spec.api_version} · {formatDate(spec.created_at)}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block text-sm">
                  <span className="mb-1.5 block font-medium text-slate-700">Newer specification</span>
                  <select
                    value={newSpecId}
                    onChange={(event) => {
                      setNewSpecId(event.target.value)
                      setFormError(null)
                    }}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20"
                  >
                    <option value="">Select newer spec…</option>
                    {sortedSpecs.map((spec) => (
                      <option key={spec.id} value={spec.id} disabled={spec.id === oldSpecId}>
                        {spec.name} · {spec.api_title} v{spec.api_version} · {formatDate(spec.created_at)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              {formError ? <ErrorAlert message={formError} /> : null}

              {comparing ? (
                <div className="rounded-lg border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900">
                  Running compatibility analysis and risk scoring…
                </div>
              ) : null}

              <Button type="submit" loading={comparing}>
                Start comparison
              </Button>
            </form>
          </Card>
        )}
      </div>
    </div>
  )
}
