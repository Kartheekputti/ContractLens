export type ChangeFilter = 'ALL' | 'BREAKING' | 'NON_BREAKING' | 'REVIEW_REQUIRED'

interface ChangeFiltersProps {
  value: ChangeFilter
  onChange: (value: ChangeFilter) => void
  counts: Record<ChangeFilter, number>
}

const FILTERS: Array<{ id: ChangeFilter; label: string }> = [
  { id: 'ALL', label: 'All changes' },
  { id: 'BREAKING', label: 'Breaking' },
  { id: 'NON_BREAKING', label: 'Non-breaking' },
  { id: 'REVIEW_REQUIRED', label: 'Review required' },
]

export function ChangeFilters({ value, onChange, counts }: ChangeFiltersProps) {
  return (
    <div className="flex flex-wrap gap-2">
      {FILTERS.map((filter) => {
        const active = value === filter.id
        return (
          <button
            key={filter.id}
            type="button"
            onClick={() => onChange(filter.id)}
            className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
              active
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 ring-1 ring-slate-300 hover:bg-slate-50'
            }`}
          >
            {filter.label}
            <span className={`ml-2 ${active ? 'text-slate-300' : 'text-slate-400'}`}>
              {counts[filter.id]}
            </span>
          </button>
        )
      })}
    </div>
  )
}
