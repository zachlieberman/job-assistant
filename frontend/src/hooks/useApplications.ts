import { useCallback, useEffect, useState } from 'react'
import { listApplications, type Application } from '../api/client'

interface State {
  applications: Application[]
  loading: boolean
  error: string | null
}

/** `enabled` false waits. `searchId` null loads every application. A number loads that search. */
export function useApplications(searchId: number | null, enabled: boolean) {
  const [state, setState] = useState<State>({ applications: [], loading: true, error: null })

  const reload = useCallback(async () => {
    if (!enabled) return
    setState((s) => ({ ...s, loading: true, error: null }))
    try {
      const params = searchId == null ? undefined : { search_id: String(searchId) }
      const res = await listApplications(params)
      setState({ applications: res.data, loading: false, error: null })
    } catch {
      setState((s) => ({ ...s, loading: false, error: 'Failed to load applications.' }))
    }
  }, [enabled, searchId])

  useEffect(() => {
    void reload()
  }, [reload])

  const updateStatus = useCallback((id: number, status: string) => {
    setState((s) => ({
      ...s,
      applications: s.applications.map((a) => (a.id === id ? { ...a, status } : a)),
    }))
  }, [])

  return { ...state, reload, updateStatus }
}
