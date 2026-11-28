export default function RepoDetails({ repo }) {
  const details = repo?.details

  return (
    <section aria-label="Repository details">
      <h2>Details</h2>
      {!details ? (
        <p className="hint">
          {repo?.status === 'Processing'
            ? 'Details appear when indexing finishes.'
            : 'No details to show.'}
        </p>
      ) : (
        <>
          <p>
            <a href={details.url} target="_blank" rel="noreferrer">
              {details.name}
            </a>
          </p>
          <dl>
            <dt>Branch</dt>
            <dd>{details.branch ?? 'Detached'}</dd>
            <dt>Files indexed</dt>
            <dd>{details.file_count}</dd>
            <dt>Chunks</dt>
            <dd>{details.chunk_count}</dd>
          </dl>

          {details.commit && (
            <>
              <h3>Latest commit</h3>
              <p>{details.commit.message}</p>
              <p className="hint">
                <code>{details.commit.sha}</code> by {details.commit.author} on{' '}
                {new Date(details.commit.date).toLocaleDateString()}
              </p>
            </>
          )}

          <h3>Languages (files)</h3>
          <ul className="languages">
            {Object.entries(details.languages).map(([language, count]) => (
              <li key={language}>
                <span>{language}</span>
                <span>{count}</span>
              </li>
            ))}
          </ul>

          <h3>Indexed files</h3>
          <ul className="files">
            {details.files.map((file) => (
              <li key={file}>{file}</li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
