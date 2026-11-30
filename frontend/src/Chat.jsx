import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import { askQuestion } from './api'

export default function Chat({ repoId }) {
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([])
  const [waiting, setWaiting] = useState(false)
  // Identifies this chat, so the backend can remember it for follow-up questions
  const [sessionId] = useState(() => crypto.randomUUID())
  const endRef = useRef(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [messages, waiting])

  function addMessage(role, text) {
    setMessages((previous) => [...previous, { role, text }])
  }

  async function handleSubmit(event) {
    event.preventDefault()
    const text = question.trim()
    if (!text || waiting) return

    addMessage('user', text)
    setQuestion('')
    setWaiting(true)
    try {
      addMessage('assistant', await askQuestion(repoId, text, sessionId))
    } catch (error) {
      addMessage('error', error.message)
    } finally {
      setWaiting(false)
    }
  }

  return (
    <section className="chat">
      {/* Focusable, so the history can be scrolled with the keyboard */}
      <div className="messages" aria-live="polite" tabIndex={0}>
        {messages.length === 0 && (
          <p className="hint">Ask something about the code, such as “What does this project do?”</p>
        )}
        {messages.map((message, index) => (
          <div key={index} className={`message ${message.role}`}>
            {message.role === 'assistant' ? <Markdown>{message.text}</Markdown> : message.text}
          </div>
        ))}
        {waiting && <p className="hint">Thinking…</p>}
        <div ref={endRef} />
      </div>
      <form className="row" onSubmit={handleSubmit}>
        <input
          aria-label="Question"
          placeholder="Ask about this repository"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
        />
        <button type="submit" disabled={waiting || !question.trim()}>
          Ask
        </button>
      </form>
    </section>
  )
}
