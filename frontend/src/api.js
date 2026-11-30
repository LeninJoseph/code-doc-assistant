async function request(path, options) {
  let response
  try {
    response = await fetch(`/api${path}`, options)
  } catch {
    throw new Error('Cannot reach the app server. Is it still running?')
  }

  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = typeof body?.detail === 'string' ? body.detail : null
    const error = new Error(
      detail ?? `Request failed (${response.status}). Check that the backend is running.`,
    )
    error.status = response.status
    throw error
  }
  return body
}

// The repo endpoints answer with { [repoId]: { url, status, error?, details? } }
function toRepo(body) {
  const [id, state] = Object.entries(body)[0]
  return { id, ...state }
}

export async function submitRepo(repoUrl) {
  return toRepo(
    await request('/repo', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_url: repoUrl }),
    }),
  )
}

export async function getRepo(repoId) {
  return toRepo(await request(`/repo/${encodeURIComponent(repoId)}`))
}

export function deleteRepo(repoId) {
  return request(`/repo/${encodeURIComponent(repoId)}`, { method: 'DELETE' })
}

export function listRepos() {
  return request('/repos')
}

export function askQuestion(repoId, question, sessionId) {
  const params = new URLSearchParams({ repo_id: repoId, question, session_id: sessionId })
  return request(`/ask?${params}`)
}
