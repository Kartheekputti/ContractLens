import { Eye, FileCode2, Trash2, Upload } from 'lucide-react'
import { useMemo, useState, type FormEvent } from 'react'
import { Badge } from '../components/Badge'
import { Button } from '../components/Button'
import { Card } from '../components/Card'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { ErrorAlert } from '../components/ErrorAlert'
import { LoadingSkeleton } from '../components/LoadingSkeleton'
import { PageHeader } from '../components/PageHeader'
import { SearchInput } from '../components/SearchInput'
import { SpecificationDetailModal } from '../components/SpecificationDetailModal'
import { useSpecifications } from '../hooks/useSpecifications'
import type { SpecificationSummary } from '../types/api'
import { getErrorMessage } from '../utils/errors'
import { formatDate } from '../utils/format'

const ACCEPTED_EXTENSIONS = ['.json', '.yaml', '.yml']

function hasSupportedExtension(filename: string): boolean {
  const lower = filename.toLowerCase()
  return ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext))
}

export function SpecificationsPage() {
  const { specifications, loading, error, refresh, upload, remove } = useSpecifications()
  const [name, setName] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [search, setSearch] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [formSuccess, setFormSuccess] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<SpecificationSummary | null>(null)
  const [inspectSpecId, setInspectSpecId] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return specifications
    return specifications.filter((spec) =>
      [spec.name, spec.api_title, spec.api_version, spec.format]
        .join(' ')
        .toLowerCase()
        .includes(query),
    )
  }, [search, specifications])

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    setFormSuccess(null)
    setActionError(null)

    if (!file) {
      setFormError('Select an OpenAPI JSON or YAML file to upload.')
      return
    }

    if (!hasSupportedExtension(file.name)) {
      setFormError('Unsupported file format. Upload a .json, .yaml, or .yml OpenAPI file.')
      return
    }

    setUploading(true)
    try {
      const created = await upload(file, name)
      setFormSuccess(
        `Uploaded “${created.name}” (${created.api_title} v${created.api_version}).`,
      )
      setFile(null)
      setName('')
      const input = document.getElementById('spec-file-input') as HTMLInputElement | null
      if (input) input.value = ''
    } catch (err) {
      setFormError(getErrorMessage(err, 'Failed to upload specification.'))
    } finally {
      setUploading(false)
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return
    setDeleting(true)
    setActionError(null)
    try {
      await remove(deleteTarget.id)
      setDeleteTarget(null)
    } catch (err) {
      setActionError(getErrorMessage(err, 'Failed to delete specification.'))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Specifications"
        description="Upload OpenAPI 3.x JSON/YAML files, inspect metadata, and manage stored specifications."
        actions={
          <Button variant="secondary" onClick={() => void refresh()} disabled={loading}>
            Refresh
          </Button>
        }
      />

      <div className="space-y-6">
        {error ? <ErrorAlert message={error} /> : null}
        {actionError ? <ErrorAlert message={actionError} onDismiss={() => setActionError(null)} /> : null}

        <Card>
          <div className="mb-4 flex items-center gap-2">
            <Upload className="h-4 w-4 text-teal-700" />
            <h2 className="text-base font-semibold text-slate-900">Upload specification</h2>
          </div>

          <form className="space-y-4" onSubmit={(event) => void handleUpload(event)}>
            <div className="grid gap-4 md:grid-cols-2">
              <label className="block text-sm">
                <span className="mb-1.5 block font-medium text-slate-700">Specification name</span>
                <input
                  type="text"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder="Optional display name"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20"
                />
              </label>

              <label className="block text-sm">
                <span className="mb-1.5 block font-medium text-slate-700">OpenAPI file</span>
                <input
                  id="spec-file-input"
                  type="file"
                  accept=".json,.yaml,.yml,application/json,application/x-yaml,text/yaml"
                  onChange={(event) => {
                    const next = event.target.files?.[0] ?? null
                    setFile(next)
                    setFormError(null)
                    setFormSuccess(null)
                  }}
                  className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-sm file:font-medium file:text-slate-700 hover:file:bg-slate-200"
                />
              </label>
            </div>

            {formError ? <ErrorAlert message={formError} /> : null}
            {formSuccess ? (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
                {formSuccess}
              </div>
            ) : null}

            <Button type="submit" loading={uploading}>
              Upload specification
            </Button>
          </form>
        </Card>

        <Card padding={false}>
          <div className="flex flex-col gap-3 border-b border-slate-200 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Uploaded specifications</h2>
              <p className="mt-1 text-sm text-slate-500">{specifications.length} total</p>
            </div>
            <SearchInput
              value={search}
              onChange={setSearch}
              placeholder="Search by name, title, or version"
            />
          </div>

          {loading ? (
            <div className="p-5">
              <LoadingSkeleton rows={5} />
            </div>
          ) : filtered.length === 0 ? (
            <div className="p-5">
              <EmptyState
                icon={FileCode2}
                title={specifications.length === 0 ? 'No specifications uploaded' : 'No matches'}
                description={
                  specifications.length === 0
                    ? 'Upload an OpenAPI JSON or YAML file to get started.'
                    : 'Try a different search term.'
                }
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                  <tr>
                    <th className="px-5 py-3 text-left">Name</th>
                    <th className="px-5 py-3 text-left">API title</th>
                    <th className="px-5 py-3 text-left">Version</th>
                    <th className="px-5 py-3 text-left">Format</th>
                    <th className="px-5 py-3 text-left">Uploaded</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filtered.map((spec) => (
                    <tr key={spec.id} className="hover:bg-slate-50/80">
                      <td className="px-5 py-3 font-medium text-slate-900">{spec.name}</td>
                      <td className="px-5 py-3 text-slate-700">{spec.api_title}</td>
                      <td className="px-5 py-3 text-slate-700">{spec.api_version}</td>
                      <td className="px-5 py-3">
                        <Badge className="bg-slate-100 text-slate-700 ring-slate-200">
                          {spec.format.toUpperCase()}
                        </Badge>
                      </td>
                      <td className="px-5 py-3 text-slate-500">{formatDate(spec.created_at)}</td>
                      <td className="px-5 py-3 text-right">
                        <div className="inline-flex items-center gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setInspectSpecId(spec.id)}
                            aria-label={`Inspect ${spec.name}`}
                          >
                            <Eye className="h-4 w-4 text-slate-600" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setDeleteTarget(spec)}
                            aria-label={`Delete ${spec.name}`}
                          >
                            <Trash2 className="h-4 w-4 text-rose-600" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete specification?"
        description={
          deleteTarget
            ? `Delete “${deleteTarget.name}”? Associated comparison reports will also be removed.`
            : ''
        }
        loading={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void handleDelete()}
      />

      <SpecificationDetailModal
        key={inspectSpecId ?? 'closed'}
        specId={inspectSpecId}
        onClose={() => setInspectSpecId(null)}
      />
    </div>
  )
}
