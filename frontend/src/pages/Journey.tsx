import { useCallback, useEffect, useState } from 'react'
import { getApplicationJourney, SankeyData } from '../api/client'
import TrackerJourneySankey from '../components/TrackerJourneySankey'
import JobSearchBar from '../components/JobSearchBar'
import JourneyFlowTable from '../components/JourneyFlowTable'
import ErrorPanel from '../components/ui/ErrorPanel'
import PageHeader from '../components/ui/PageHeader'
import { LoadingRegion, Skeleton } from '../components/ui/Skeleton'

export default function Journey() {
  const [journeyData, setJourneyData] = useState<SankeyData>({ nodes: [], links: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchId, setSearchId] = useState<number | null>(null)
  const [searchesReady, setSearchesReady] = useState(false)
  const onSearch = useCallback((id: number | null) => {
    setSearchId(id)
    setSearchesReady(true)
  }, [])

  const load = useCallback(() => {
    if (!searchesReady) return
    setLoading(true)
    setError(null)
    getApplicationJourney(searchId)
      .then((res) => setJourneyData(res.data))
      .catch(() => setError('Failed to load your journey.'))
      .finally(() => setLoading(false))
  }, [searchesReady, searchId])

  useEffect(load, [load])

  return (
    <div className="flex flex-col gap-5">
      <JobSearchBar onChange={onSearch} />
      <PageHeader description="See how your applications flow through each stage." />
      {error ? (
        <ErrorPanel title={error} detail="The API didn't respond. Check that the backend is running, then try again." onRetry={load} />
      ) : (
        <div className="rounded-panel border border-line bg-surface p-4 md:p-5">
          {loading ? (
            <LoadingRegion label="Loading your journey…">
              <Skeleton className="h-[520px] rounded-control" />
            </LoadingRegion>
          ) : (
            <>
              <TrackerJourneySankey data={journeyData} height={520} />
              <JourneyFlowTable data={journeyData} />
            </>
          )}
        </div>
      )}
    </div>
  )
}
