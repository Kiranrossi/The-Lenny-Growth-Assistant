import { useState, useRef, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import './App.css'

const API_BASE = 'http://localhost:8000'

function timeAgo(iso) {
  const diff = Date.now() - new Date(iso).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  return new Date(iso).toLocaleDateString()
}

function ModeIcon({ mode }) {
  if (mode === 'essay') return <span className="mode-icon">📝</span>
  if (mode === 'artifact') return <span className="mode-icon">📄</span>
  return <span className="mode-icon">💬</span>
}

function App() {
  const [sessions, setSessions] = useState([])
  const [sessionId, setSessionId] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [mode, setMode] = useState('answer')
  const [loading, setLoading] = useState(false)
  const [provider, setProvider] = useState(null)
  const [artifactHtml, setArtifactHtml] = useState(null)
  const [artifactMarkdown, setArtifactMarkdown] = useState(null)
  const [artifactTab, setArtifactTab] = useState('rendered')
  const [copied, setCopied] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  useEffect(() => {
    refreshSessions()
  }, [])

  async function refreshSessions() {
    try {
      const resp = await fetch(`${API_BASE}/sessions`)
      if (resp.ok) setSessions(await resp.json())
    } catch {
      // silent — sidebar is a nice-to-have, not core functionality
    }
  }

  async function newSession() {
    // Don't hit the backend yet — an empty session with no messages is
    // clutter in the sidebar. The real session gets created on first send.
    setSessionId(null)
    setMessages([])
    setArtifactHtml(null)
    setProvider(null)
    inputRef.current?.focus()
  }

  async function openSession(id) {
    setSessionId(id)
    setArtifactHtml(null)
    setMessages([])
    try {
      const resp = await fetch(`${API_BASE}/sessions/${id}/messages`)
      if (resp.ok) {
        const history = await resp.json()
        setMessages(history)
      }
    } catch {
      // leave empty on failure rather than crash
    }
  }

  async function ensureSession() {
    if (sessionId) return sessionId
    const resp = await fetch(`${API_BASE}/sessions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: input.slice(0, 40) || 'New conversation' }),
    })
    const data = await resp.json()
    setSessionId(data.id)
    refreshSessions()
    return data.id
  }

  async function send() {
    const text = input.trim()
    if (!text || loading) return

    const sid = await ensureSession()
    setMessages((prev) => [...prev, { role: 'user', text, mode }])
    setInput('')
    setLoading(true)
    setArtifactHtml(null)

    try {
      const resp = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sid, message: text, mode }),
      })

      if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: resp.statusText }))
        setMessages((prev) => [
          ...prev,
          { role: 'assistant', text: `⚠️ ${err.detail || 'request failed'}`, error: true },
        ])
        return
      }

      const data = await resp.json()
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: data.reply, sources: data.sources, mode, artifactHtml: data.artifact_html },
      ])
      setProvider(data.provider_used)
      if (data.artifact_html) {
        setArtifactHtml(data.artifact_html)
        setArtifactMarkdown(data.reply)
        setArtifactTab('rendered')
      }
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `⚠️ Connection error: ${e.message}. Is the backend running on ${API_BASE}?`, error: true },
      ])
    } finally {
      setLoading(false)
    }
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  async function downloadArtifact() {
    if (!artifactMarkdown) return
    try {
      const resp = await fetch(`${API_BASE}/export/docx`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ markdown: artifactMarkdown, filename: 'lenny-artifact' }),
      })
      if (!resp.ok) throw new Error('export failed')
      const blob = await resp.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'lenny-artifact.docx'
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      // fall back to HTML download if the docx export endpoint fails
      const blob = new Blob([artifactHtml], { type: 'text/html' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'lenny-artifact.html'
      a.click()
      URL.revokeObjectURL(url)
    }
  }

  function copyArtifact() {
    navigator.clipboard.writeText(artifactHtml)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div className="app">
      {sidebarOpen && (
        <aside className="sidebar">
          <div className="sidebar-header">
            <span>Sessions</span>
            <button className="icon-btn" onClick={newSession} title="New conversation">
              +
            </button>
          </div>
          <div className="session-list">
            {sessions.length === 0 && (
              <div className="session-empty">No conversations yet</div>
            )}
            {sessions.map((s) => (
              <button
                key={s.id}
                className={`session-item ${s.id === sessionId ? 'active' : ''}`}
                onClick={() => openSession(s.id)}
              >
                <div className="session-title">{s.title || 'Untitled'}</div>
                <div className="session-time">{timeAgo(s.created_at)}</div>
              </button>
            ))}
          </div>
        </aside>
      )}

      <div className="main">
        <header>
          <div className="header-left">
            <button className="icon-btn" onClick={() => setSidebarOpen((v) => !v)} title="Toggle sidebar">
              ☰
            </button>
            <h1>Lenny Growth Assistant</h1>
          </div>
          {provider && <span className="badge">{provider}</span>}
        </header>

        <div className="messages">
          {messages.length === 0 && (
            <div className="empty-state">
              <div className="empty-icon">🎙️</div>
              <h2>Ask anything from Lenny's Podcast</h2>
              <p>Grounded answers, styled essays, or rendered documents — all sourced from real transcripts.</p>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`msg-row ${m.role}`}>
              <div className={`avatar ${m.role}`}>{m.role === 'user' ? 'Y' : 'L'}</div>
              <div className={`msg ${m.role} ${m.error ? 'error' : ''}`}>
                {m.mode && m.role === 'user' && <ModeIcon mode={m.mode} />}
                <div className="msg-text">
                  <ReactMarkdown>{m.text}</ReactMarkdown>
                </div>
                {m.sources && m.sources.length > 0 && (
                  <div className="sources">
                    <div className="sources-label">Sources</div>
                    {m.sources.map((s, j) => (
                      <a
                        key={j}
                        className="source-chip"
                        href={s.source_url || undefined}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {j + 1}. {s.episode_title}
                      </a>
                    ))}
                  </div>
                )}
                {m.artifactHtml && (
                  <button
                    className="view-artifact-btn"
                    onClick={() => {
                      setArtifactHtml(m.artifactHtml)
                      setArtifactMarkdown(m.text)
                      setArtifactTab('rendered')
                    }}
                  >
                    📄 View artifact
                  </button>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="msg-row assistant">
              <div className="avatar assistant">L</div>
              <div className="msg assistant loading-msg">
                <span className="dot" />
                <span className="dot" />
                <span className="dot" />
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <div className="input-area">
          <div className="mode-tabs">
            {['answer', 'essay', 'artifact'].map((m) => (
              <button
                key={m}
                className={`mode-tab ${mode === m ? 'active' : ''}`}
                onClick={() => setMode(m)}
              >
                <ModeIcon mode={m} />
                {m === 'answer' ? 'Answer' : m === 'essay' ? 'Essay' : 'Artifact'}
              </button>
            ))}
          </div>
          <div className="input-row">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about anything from Lenny's Podcast..."
              rows={1}
            />
            <button className="send-btn" onClick={send} disabled={loading || !input.trim()}>
              {loading ? '···' : '↑'}
            </button>
          </div>
        </div>
      </div>

      {artifactHtml && (
        <div className="artifact-pane">
          <div className="artifact-header">
            <span>Artifact Preview</span>
            <div className="artifact-actions">
              <div className="artifact-tabs">
                <button
                  className={artifactTab === 'rendered' ? 'active' : ''}
                  onClick={() => setArtifactTab('rendered')}
                >
                  Preview
                </button>
                <button
                  className={artifactTab === 'raw' ? 'active' : ''}
                  onClick={() => setArtifactTab('raw')}
                >
                  Raw
                </button>
              </div>
              <button className="icon-btn small" onClick={copyArtifact} title="Copy">
                {copied ? '✓' : '⧉'}
              </button>
              <button className="icon-btn small" onClick={downloadArtifact} title="Download as .docx">
                ⬇
              </button>
              <button className="icon-btn small" onClick={() => setArtifactHtml(null)} title="Close">
                ✕
              </button>
            </div>
          </div>
          {artifactTab === 'rendered' ? (
            <iframe title="artifact" sandbox="allow-scripts" srcDoc={artifactHtml} />
          ) : (
            <pre className="artifact-raw">{artifactHtml}</pre>
          )}
        </div>
      )}
    </div>
  )
}

export default App
