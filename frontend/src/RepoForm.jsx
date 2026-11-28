import { useState } from 'react'

export default function RepoForm({ onSubmit, busy }) {
  const [url, setUrl] = useState('')

  function handleSubmit(event) {
    event.preventDefault()
    onSubmit(url.trim())
  }

  return (
    <form className="row" onSubmit={handleSubmit}>
      <input
        type="url"
        aria-label="GitHub repository URL"
        placeholder="https://github.com/owner/repository"
        value={url}
        onChange={(event) => setUrl(event.target.value)}
        required
      />
      <button type="submit" disabled={busy || !url.trim()}>
        Add repository
      </button>
    </form>
  )
}
