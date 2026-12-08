import { useCallback, useEffect, useState } from 'react'
import { listAnalyses } from '../api'
import type { ComparisonSummary } from '../types/api'
import { getErrorMessage } from '../utils/errors'

interface UseAnalysesResult {
  analyses: ComparisonSummary[]
  loading: boolean
  error: string | null
  refresh: () => Promise<void>
}

export function useAnalyses(): UseAnalysesResult {
  const [analyses, setAnalyses] = useState<ComparisonSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await listAnalyses()
      setAnalyses(data)
    } catch (err) {
      setAnalyses([])
      setError(getErrorMessage(err, 'Failed to load comparison history.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    void listAnalyses()
      .then((data) => {
        if (!active) return
        setAnalyses(data)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setAnalyses([])
        setError(getErrorMessage(err, 'Failed to load comparison history.'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  return { analyses, loading, error, refresh }
}
