// "https://github.com/owner/name" -> "owner/name"
function repoName(url) {
  return url.split('/').slice(-2).join('/')
}

export default function RepoList({ repos, selectedId, onSelect }) {
  const entries = Object.entries(repos)

  return (
    <nav aria-label="Repositories">
      <h2>Repositories</h2>
      {entries.length === 0 && <p className="hint">No repositories added yet.</p>}
      <ul className="repos">
        {entries.map(([id, repo]) => (
          <li key={id}>
            <button type="button" aria-current={id === selectedId} onClick={() => onSelect(id)}>
              <span>{repoName(repo.url)}</span>
              <small>{repo.status}</small>
            </button>
          </li>
        ))}
      </ul>
    </nav>
  )
}
