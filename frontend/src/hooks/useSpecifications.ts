import { useCallback, useEffect, useState } from 'react'
import { deleteSpecification, listSpecifications, uploadSpecification } from '../api'
import type { SpecificationSummary, SpecificationUploadResponse } from '../types/api'
import { getErrorMessage } from '../utils/errors'

interface UseSpecificationsResult {
  specifications: SpecificationSummary[]
  loading: boolean
  error: string | null
  refresh: () => Promise<void>
  upload: (file: File, name?: string) => Promise<SpecificationUploadResponse>
  remove: (id: string) => Promise<void>
}

export function useSpecifications(): UseSpecificationsResult {
  const [specifications, setSpecifications] = useState<SpecificationSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await listSpecifications()
      setSpecifications(data)
    } catch (err) {
      setSpecifications([])
      setError(getErrorMessage(err, 'Failed to load specifications.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    void listSpecifications()
      .then((data) => {
        if (!active) return
        setSpecifications(data)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setSpecifications([])
        setError(getErrorMessage(err, 'Failed to load specifications.'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const upload = useCallback(async (file: File, name?: string) => {
    const created = await uploadSpecification(file, name)
    setSpecifications((current) => [created, ...current.filter((item) => item.id !== created.id)])
    return created
  }, [])

  const remove = useCallback(async (id: string) => {
    await deleteSpecification(id)
    setSpecifications((current) => current.filter((item) => item.id !== id))
  }, [])

  return { specifications, loading, error, refresh, upload, remove }
}
