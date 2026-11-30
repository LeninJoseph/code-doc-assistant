import { useEffect, useState } from 'react'
import { deleteRepo, listRepos, submitRepo } from './api'
import Chat from './Chat'
import RepoDetails from './RepoDetails'
import RepoForm from './RepoForm'
import RepoList from './RepoList'
import RepoStatus from './RepoStatus'

const POLL_MS = 2000

export default function App() {
  const [repos, setRepos] = useState({}) // { [id]: { url, status, error?, details? } }
  const [selectedId, setSelectedId] = useState(null)
  const [loaded, setLoaded] = useState(false)
  const [retries, setRetries] = useState(0)
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const [loadError, setLoadError] = useState('')

  function updateRepo(id, repo) {
    setRepos((previous) => ({ ...previous, [id]: repo }))
  }

  async function handleDelete(id) {
    try {
      await deleteRepo(id)
    } catch (err) {
      // 404 means it is already gone, so it can still be removed from the list
      if (err.status !== 404) throw err
    }
    setRepos((previous) => {
      const next = { ...previous }
      delete next[id]
      return next
    })
  }

  async function handleSubmit(url) {
    setSubmitting(true)
    setSubmitError('')
    try {
      const { id, ...repo } = await submitRepo(url)
      updateRepo(id, repo)
      setSelectedId(id)
    } catch (err) {
      setSubmitError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  // Load the list once, then keep polling while any repository is being indexed
  const stale = !loaded || Object.values(repos).some((repo) => repo.status === 'Processing')

  useEffect(() => {
    if (!stale) return
    let cancelled = false
    const timer = setTimeout(
      async () => {
        try {
          const next = await listRepos()
          if (cancelled) return
          setRepos(next)
          setLoaded(true)
          setLoadError('')
        } catch (err) {
          if (cancelled) return
          setLoadError(err.message)
          setRetries((count) => count + 1) // schedules the next attempt
        }
      },
      loaded || retries ? POLL_MS : 0,
    )

    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [stale, repos, loaded, retries])

  // Fall back to the first repository until one is picked
  const activeId = repos[selectedId] ? selectedId : Object.keys(repos)[0]
  const repo = repos[activeId]
  const error = submitError || loadError

  return (
    <div className="layout">
      <aside className="sidebar">
        <RepoList repos={repos} selectedId={activeId} onSelect={setSelectedId} />
        {repo && <RepoDetails repo={repo} />}
      </aside>

      <main>
        <header>
          <h1>Code Document Assistant</h1>
          <p className="hint">Index public GitHub repositories, then ask questions about them.</p>
        </header>

        <RepoForm onSubmit={handleSubmit} busy={submitting} />

        <div role="status">
          {submitting && <p className="hint">Checking repository…</p>}
          {error && <p className="failure">{error}</p>}
        </div>

        {repo && (
          <RepoStatus
            key={activeId}
            id={activeId}
            repo={repo}
            onUpdate={updateRepo}
            onDelete={handleDelete}
          />
        )}

        {/* Every chat stays mounted, so switching repositories keeps its history */}
        {Object.entries(repos)
          .filter(([, item]) => item.status === 'Completed')
          .map(([id]) => (
            <div key={id} className="chat-slot" hidden={id !== activeId}>
              <Chat repoId={id} />
            </div>
          ))}
      </main>
    </div>
  )
}
