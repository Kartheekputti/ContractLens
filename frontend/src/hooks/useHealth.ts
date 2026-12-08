import { useCallback, useEffect, useState } from 'react'
import { getHealth } from '../api'
import type { HealthResponse } from '../types/api'
import { getErrorMessage } from '../utils/errors'

interface UseHealthResult {
  health: HealthResponse | null
  loading: boolean
  error: string | null
  refresh: () => Promise<void>
}

export function useHealth(): UseHealthResult {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadHealth = useCallback(async () => {
    try {
      const data = await getHealth()
      setHealth(data)
      setError(null)
    } catch (err) {
      setHealth(null)
      setError(getErrorMessage(err, 'Backend health check failed.'))
    } finally {
      setLoading(false)
    }
  }, [])

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    await loadHealth()
  }, [loadHealth])

  useEffect(() => {
    let active = true
    void getHealth()
      .then((data) => {
        if (!active) return
        setHealth(data)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setHealth(null)
        setError(getErrorMessage(err, 'Backend health check failed.'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  return { health, loading, error, refresh }
}
