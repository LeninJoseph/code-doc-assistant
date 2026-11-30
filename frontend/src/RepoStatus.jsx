import { useState } from 'react'
import { getRepo } from './api'

const MESSAGES = {
  Processing: 'Indexing… this can take a few minutes.',
  Completed: 'Ready for questions.',
  Failed: 'Indexing failed.',
}

export default function RepoStatus({ id, repo, onUpdate, onDelete }) {
  const [checking, setChecking] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [checkedAt, setCheckedAt] = useState(null)
  const [error, setError] = useState('')

  async function handleCheck() {
    setChecking(true)
    setError('')
    try {
      const { id: repoId, ...latest } = await getRepo(id)
      onUpdate(repoId, latest)
      setCheckedAt(new Date())
    } catch (err) {
      setError(err.message)
    } finally {
      setChecking(false)
    }
  }

  async function handleDelete() {
    if (!window.confirm(`Delete ${repo.url}? Its indexed data and chat will be removed.`)) return
    setDeleting(true)
    setError('')
    try {
      await onDelete(id) // on success this panel is removed
    } catch (err) {
      setError(err.message)
      setDeleting(false)
    }
  }

  return (
    <section className="status" aria-label="Repository status">
      <div className="status-head">
        <span className={`badge ${repo.status.toLowerCase()}`}>{repo.status}</span>
        <div className="row">
          <button type="button" onClick={handleCheck} disabled={checking || deleting}>
            {checking ? 'Checking…' : 'Check status'}
          </button>
          <button
            type="button"
            className="danger"
            onClick={handleDelete}
            disabled={deleting || repo.status === 'Processing'}
            title={repo.status === 'Processing' ? 'Available when indexing finishes' : undefined}
          >
            {deleting ? 'Deleting…' : 'Delete'}
          </button>
        </div>
      </div>

      <div role="status">
        <p>{MESSAGES[repo.status]}</p>
        {repo.error && <p className="failure">{repo.error}</p>}
        {error && <p className="failure">{error}</p>}
      </div>

      <dl>
        <dt>URL</dt>
        <dd>{repo.url}</dd>
        <dt>Repository ID</dt>
        <dd>
          <code>{id}</code>
        </dd>
        {checkedAt && (
          <>
            <dt>Last checked</dt>
            <dd>{checkedAt.toLocaleTimeString()}</dd>
          </>
        )}
      </dl>
    </section>
  )
}
