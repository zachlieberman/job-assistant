import { useEffect, useState, type FormEvent } from 'react'
import { listSearches, startSearch, type JobSearch } from '../api/client'
import { buttonPrimary, buttonSecondary, inputClass, labelClass } from './ui/formStyles'

interface Props {
  onChange: (searchId: number | null) => void
}

function optionLabel(search: JobSearch): string {
  if (search.open) return `${search.name} (Current)`
  return search.closed_on ? `${search.name} (closed ${search.closed_on})` : search.name
}

export default function JobSearchBar({ onChange }: Props) {
  const [searches, setSearches] = useState<JobSearch[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    listSearches()
      .then((res) => {
        if (cancelled) return
        const list = res.data
        setSearches(list)
        const open = list.find((search) => search.open) ?? null
        setSelectedId(open?.id ?? null)
        onChange(open?.id ?? null)
      })
      .catch(() => {
        if (cancelled) return
        setError('Failed to load job searches.')
        onChange(null)
      })
    return () => {
      cancelled = true
    }
  }, [onChange])

  function choose(id: number) {
    setSelectedId(id)
    onChange(id)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const created = (await startSearch({ name: name.trim() })).data
      setSearches((current) => [
        created,
        ...current.map((search) =>
          search.open ? { ...search, open: false, closed_on: created.started_on } : search,
        ),
      ])
      setSelectedId(created.id)
      onChange(created.id)
      setName('')
      setCreating(false)
    } catch {
      setError('Could not start that search. Try again.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="flex flex-col gap-3 rounded-panel border border-line bg-surface p-4 md:p-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex items-center gap-2">
          <label htmlFor="job-search" className={labelClass}>
            Job search
          </label>
          <select
            id="job-search"
            value={selectedId == null ? '' : String(selectedId)}
            onChange={(event) => {
              if (event.target.value) choose(Number(event.target.value))
            }}
            className={`${inputClass} !w-auto`}
          >
            {searches.length === 0 && <option value="">No searches yet</option>}
            {searches.map((search) => (
              <option key={search.id} value={search.id}>
                {optionLabel(search)}
              </option>
            ))}
          </select>
        </div>
        {!creating && (
          <button type="button" onClick={() => setCreating(true)} className={buttonSecondary}>
            Start a new search
          </button>
        )}
      </div>
      {creating && (
        <form onSubmit={submit} className="flex flex-col gap-2">
          <label htmlFor="search-name" className={labelClass}>
            Search name
          </label>
          <input
            id="search-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Current search"
            className={inputClass}
          />
          <p className="text-sm text-muted">
            Applications in the current search stay saved, and the board switches to the new search.
          </p>
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={saving} className={buttonPrimary}>
              {saving ? 'Starting…' : 'Start search'}
            </button>
            <button type="button" onClick={() => setCreating(false)} className={buttonSecondary}>
              Cancel
            </button>
          </div>
        </form>
      )}
      {error && <p className="text-sm text-fg">{error}</p>}
    </section>
  )
}
