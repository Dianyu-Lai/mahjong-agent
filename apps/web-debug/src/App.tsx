import { useState } from "react"

import {
  applyEvent,
  createSession,
  deleteSession,
  getSession,
  healthCheck,
  listSessions,
  resetSession,
  type CreateSessionResponse,
} from "./api"

const defaultEvent = `{
  "type": "start_kyoku",
  "bakaze": "E",
  "kyoku": 1,
  "honba": 0,
  "kyotaku": 0,
  "oya": 0,
  "scores": [25000, 25000, 25000, 25000],
  "tehais": [
    ["1m", "2m", "3m", "4p", "5p", "6p", "7s", "8s", "9s", "E", "E", "P", "P"],
    [],
    [],
    []
  ],
  "dora_marker": "4m"
}`

type EngineName = "mock" | "none"

export function App() {
  const [baseUrl, setBaseUrl] = useState("http://127.0.0.1:8000")
  const [actor, setActor] = useState(0)
  const [engine, setEngine] = useState<EngineName>("mock")
  const [session, setSession] = useState<CreateSessionResponse | null>(null)
  const [eventJson, setEventJson] = useState(defaultEvent)
  const [result, setResult] = useState<unknown>(null)
  const [error, setError] = useState("")

  async function run(action: () => Promise<unknown>) {
    setError("")
    try {
      const data = await action()
      setResult(data)
      return data
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
      return null
    }
  }

  function requireSession(): CreateSessionResponse {
    if (!session) {
      throw new Error("Create a session first.")
    }
    return session
  }

  function setQuickEvent(event: unknown) {
    setEventJson(JSON.stringify(event, null, 2))
  }

  async function handleCreateSession() {
    const data = await run(() => createSession(baseUrl, actor, engine))
    if (data) {
      setSession(data as CreateSessionResponse)
    }
  }

  async function handleApplyEvent() {
    await run(async () => {
      const current = requireSession()
      let parsed: unknown
      try {
        parsed = JSON.parse(eventJson)
      } catch (err) {
        throw new Error(err instanceof Error ? err.message : "Invalid JSON")
      }
      return applyEvent(baseUrl, current.session_id, parsed)
    })
  }

  async function handleResetSession() {
    const current = requireSession()
    await run(() => resetSession(baseUrl, current.session_id))
  }

  async function handleDeleteSession() {
    const current = requireSession()
    const data = await run(() => deleteSession(baseUrl, current.session_id))
    if (data) {
      setSession(null)
    }
  }

  const quickActor = session?.actor ?? actor

  return (
    <main className="page">
      <header className="header">
        <h1>mahjong-agent web debug</h1>
      </header>

      <section className="panel">
        <label>
          Backend base URL
          <input value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)} />
        </label>
        <div className="actions">
          <button onClick={() => run(() => healthCheck(baseUrl))}>Health check</button>
          <button onClick={() => run(() => listSessions(baseUrl))}>List sessions</button>
        </div>
      </section>

      <section className="panel">
        <div className="session-controls">
          <label>
            Actor
            <input
              min="0"
              max="3"
              type="number"
              value={actor}
              onChange={(event) => setActor(Number(event.target.value))}
            />
          </label>
          <label>
            Engine
            <select value={engine} onChange={(event) => setEngine(event.target.value as EngineName)}>
              <option value="mock">mock</option>
              <option value="none">none</option>
            </select>
          </label>
          <button onClick={handleCreateSession}>Create session</button>
        </div>

        <dl className="session-details">
          <div>
            <dt>Session id</dt>
            <dd>{session?.session_id ?? "-"}</dd>
          </div>
          <div>
            <dt>Actor</dt>
            <dd>{session?.actor ?? "-"}</dd>
          </div>
          <div>
            <dt>Engine</dt>
            <dd>{session?.engine ?? "-"}</dd>
          </div>
        </dl>

        <div className="actions">
          <button onClick={() => run(() => getSession(baseUrl, requireSession().session_id))}>
            Get current session
          </button>
          <button onClick={handleResetSession}>Reset session</button>
          <button onClick={handleDeleteSession}>Delete session</button>
        </div>
      </section>

      <section className="panel">
        <label>
          Event JSON
          <textarea value={eventJson} onChange={(event) => setEventJson(event.target.value)} />
        </label>
        <div className="actions">
          <button onClick={handleApplyEvent}>Apply event</button>
          <button onClick={() => setQuickEvent({ type: "tsumo", actor: quickActor, pai: "5m" })}>
            tsumo 5m
          </button>
          <button onClick={() => setQuickEvent({ type: "dahai", actor: quickActor, pai: "1m" })}>
            dahai 1m
          </button>
          <button onClick={() => setQuickEvent({ type: "reach", actor: quickActor })}>
            reach actor 0
          </button>
          <button onClick={() => setQuickEvent({ type: "reach_accepted", actor: quickActor })}>
            reach_accepted actor 0
          </button>
          <button onClick={() => setQuickEvent({ type: "dora", dora_marker: "9p" })}>
            dora 9p
          </button>
        </div>
      </section>

      {error ? (
        <section className="panel error-panel">
          <h2>Error</h2>
          <pre>{error}</pre>
        </section>
      ) : null}

      <section className="panel">
        <h2>Output</h2>
        <pre className="output">{result ? JSON.stringify(result, null, 2) : ""}</pre>
      </section>
    </main>
  )
}
