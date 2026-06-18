import { useEffect, useRef, useState } from "react"

import {
  applyEvent,
  createSession,
  deleteSession,
  exportRecordingEvents,
  exportRecordingSteps,
  finalizeRecording,
  getRecording,
  getRecordingDecisionPoints,
  getSession,
  healthCheck,
  listSessions,
  loadReplay,
  mortalRuntimePreflight,
  mortalRuntimeSmoke,
  nextReplayEvent,
  resetSession,
  resetReplay,
  sessionWebSocketUrl,
  type CreateSessionResponse,
  type EngineConfigRequest,
  type EngineKind,
  type EngineLifecycle,
  type RecordingConfigRequest,
  type WebSocketMessage,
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

const defaultAkagiExampleDirectory = "E:/Akagi-3/Akagi-3/mjai_bot/example"
const defaultAkagiMortal4pDirectory =
  "D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p"
const defaultAkagiMortal4pOnlineSettings =
  "E:/mahjong-agent/configs/akagi-mortal4p-online-settings.local.json"
const akagiMortal4pReplayPath = "examples/akagi_mortal4p_start_game.jsonl"

type AnyRecord = Record<string, any>

export function App() {
  const [baseUrl, setBaseUrl] = useState("http://127.0.0.1:8000")
  const [actor, setActor] = useState(0)
  const [engine, setEngine] = useState<EngineKind>("mock")
  const [engineCommand, setEngineCommand] = useState("")
  const [engineCwd, setEngineCwd] = useState("")
  const [engineAkagiBotConfig, setEngineAkagiBotConfig] = useState("")
  const [engineTimeout, setEngineTimeout] = useState(1)
  const [engineLifecycle, setEngineLifecycle] = useState<EngineLifecycle>("one-shot")
  const [akagiExampleDirectory, setAkagiExampleDirectory] = useState(defaultAkagiExampleDirectory)
  const [akagiExamplePython, setAkagiExamplePython] = useState("")
  const [akagiExamplePlayer, setAkagiExamplePlayer] = useState(0)
  const [akagiMortal4pDirectory, setAkagiMortal4pDirectory] = useState(
    defaultAkagiMortal4pDirectory,
  )
  const [akagiMortal4pPython, setAkagiMortal4pPython] = useState("")
  const [akagiMortal4pPlayer, setAkagiMortal4pPlayer] = useState(0)
  const [akagiMortal4pOnlineSettings, setAkagiMortal4pOnlineSettings] = useState(
    defaultAkagiMortal4pOnlineSettings,
  )
  const [recordingEnabled, setRecordingEnabled] = useState(false)
  const [recordingDirectory, setRecordingDirectory] = useState("recordings")
  const [runtimeConfigPath, setRuntimeConfigPath] = useState("configs/mortal.local.json")
  const [runtimeResult, setRuntimeResult] = useState<AnyRecord | null>(null)
  const [session, setSession] = useState<CreateSessionResponse | null>(null)
  const [eventJson, setEventJson] = useState(defaultEvent)
  const [replayPath, setReplayPath] = useState("examples/simple_round.jsonl")
  const [replayStatus, setReplayStatus] = useState<AnyRecord | null>(null)
  const [decisionPointIndex, setDecisionPointIndex] = useState<AnyRecord | null>(null)
  const [result, setResult] = useState<unknown>(null)
  const [wsStatus, setWsStatus] = useState("disconnected")
  const [wsMessage, setWsMessage] = useState<WebSocketMessage | null>(null)
  const [error, setError] = useState("")
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    return () => {
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [])

  useEffect(() => {
    disconnectWebSocket()
  }, [baseUrl, session?.session_id])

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
    const data = await run(() =>
      createSession(baseUrl, actor, buildEngineConfig(), buildRecordingConfig())
    )
    if (data) {
      setSession(data as CreateSessionResponse)
      setDecisionPointIndex(null)
      setReplayStatus(null)
    }
  }

  function buildEngineConfig(): EngineConfigRequest {
    if (!isProcessEngine(engine)) {
      return engine
    }
    const command = engineCommand.trim().split(/\s+/).filter(Boolean)
    return {
      kind: engine,
      command,
      cwd: engineCwd.trim() || undefined,
      env: buildEngineEnv(),
      timeout_seconds: engineTimeout,
      lifecycle: engineLifecycle,
    }
  }

  function buildEngineEnv(): Record<string, string> | undefined {
    const akagiBotConfig = engineAkagiBotConfig.trim()
    if (!akagiBotConfig) {
      return undefined
    }
    return { AKAGI_BOT_CONFIG: akagiBotConfig }
  }

  function buildRecordingConfig(): RecordingConfigRequest | undefined {
    if (!recordingEnabled) {
      return undefined
    }
    return {
      enabled: true,
      directory: recordingDirectory.trim() || "recordings",
    }
  }

  function handleFillAkagiExampleBot() {
    const directory = normalizeLocalPath(akagiExampleDirectory || defaultAkagiExampleDirectory)
    const python = normalizeLocalPath(akagiExamplePython) || joinLocalPath(directory, ".venv/Scripts/python.exe")
    const botPath = joinLocalPath(directory, "bot.py")

    setActor(akagiExamplePlayer)
    setEngine("mjai-process")
    setEngineCommand(`${python} ${botPath} ${akagiExamplePlayer}`)
    setEngineCwd(directory)
    setEngineAkagiBotConfig("")
    setEngineTimeout(10)
    setEngineLifecycle("one-shot")
    setRecordingEnabled(true)
    setReplayPath("examples/simple_round.jsonl")
    setDecisionPointIndex(null)
  }

  function handleFillAkagiMortal4pBot() {
    const directory = normalizeLocalPath(akagiMortal4pDirectory || defaultAkagiMortal4pDirectory)
    const python = normalizeLocalPath(akagiMortal4pPython) || joinLocalPath(directory, ".akagi/venv/Scripts/python.exe")
    const botPath = joinLocalPath(directory, "bot.py")

    setActor(akagiMortal4pPlayer)
    setEngine("mjai-process")
    setEngineCommand(`${python} ${botPath} ${akagiMortal4pPlayer}`)
    setEngineCwd(directory)
    setEngineAkagiBotConfig("")
    setEngineTimeout(30)
    setEngineLifecycle("one-shot")
    setRecordingEnabled(true)
    setReplayPath(akagiMortal4pReplayPath)
    setDecisionPointIndex(null)
  }

  function handleFillAkagiMortal4pOnlineBot() {
    handleFillAkagiMortal4pBot()
    setEngineAkagiBotConfig(
      akagiMortal4pOnlineSettings.trim() || defaultAkagiMortal4pOnlineSettings,
    )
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
    setDecisionPointIndex(null)
  }

  async function handleDeleteSession() {
    const current = requireSession()
    const data = await run(() => deleteSession(baseUrl, current.session_id))
    if (data) {
      setSession(null)
      setReplayStatus(null)
      setDecisionPointIndex(null)
      disconnectWebSocket()
    }
  }

  async function handleGetRecording() {
    const current = requireSession()
    await run(() => getRecording(baseUrl, current.session_id))
  }

  async function handleFinalizeRecording() {
    const current = requireSession()
    await run(() => finalizeRecording(baseUrl, current.session_id))
  }

  async function handleExportRecordingEvents() {
    const current = requireSession()
    await run(() => exportRecordingEvents(baseUrl, current.session_id))
  }

  async function handleExportRecordingSteps() {
    const current = requireSession()
    await run(() => exportRecordingSteps(baseUrl, current.session_id))
  }

  async function handleGetDecisionPoints() {
    const current = requireSession()
    const data = await run(() => getRecordingDecisionPoints(baseUrl, current.session_id))
    if (data && typeof data === "object") {
      setDecisionPointIndex(data as AnyRecord)
    }
  }

  async function handleRuntimePreflight() {
    const data = await run(() => mortalRuntimePreflight(baseUrl, runtimeConfigPath))
    if (data && typeof data === "object") {
      setRuntimeResult(data as AnyRecord)
    }
  }

  async function handleRuntimeSmoke() {
    const data = await run(() => mortalRuntimeSmoke(baseUrl, runtimeConfigPath))
    if (data && typeof data === "object") {
      setRuntimeResult(data as AnyRecord)
    }
  }

  function handleConnectWebSocket() {
    const current = requireSession()
    disconnectWebSocket()

    const websocket = new WebSocket(sessionWebSocketUrl(baseUrl, current.session_id))
    wsRef.current = websocket
    setWsStatus("connecting")
    setWsMessage(null)

    websocket.onopen = () => {
      setWsStatus("connected")
    }
    websocket.onmessage = (event) => {
      const message = JSON.parse(event.data) as WebSocketMessage
      setWsMessage(message)
      setResult(message)
      updateReplayStatus(message.data)
      if (message.type === "session_deleted") {
        setSession(null)
        setReplayStatus(null)
        setDecisionPointIndex(null)
      }
    }
    websocket.onerror = () => {
      setWsStatus("error")
    }
    websocket.onclose = () => {
      if (wsRef.current === websocket) {
        wsRef.current = null
      }
      setWsStatus("disconnected")
    }
  }

  function disconnectWebSocket() {
    wsRef.current?.close()
    wsRef.current = null
    setWsStatus("disconnected")
  }

  async function handleLoadReplay() {
    const current = requireSession()
    const data = await run(() => loadReplay(baseUrl, current.session_id, replayPath))
    updateReplayStatus(data)
  }

  async function handleNextReplayEvent() {
    const current = requireSession()
    const data = await run(() => nextReplayEvent(baseUrl, current.session_id))
    updateReplayStatus(data)
  }

  async function handleResetReplay() {
    const current = requireSession()
    const data = await run(() => resetReplay(baseUrl, current.session_id))
    updateReplayStatus(data)
    setDecisionPointIndex(null)
  }

  function updateReplayStatus(data: unknown) {
    if (data && typeof data === "object" && "replay" in data) {
      setReplayStatus((data as AnyRecord).replay)
    }
  }

  const quickActor = session?.actor ?? actor
  const view = getView(result)
  const table = view?.table
  const agentAnalysis = view?.agent_analysis
  const actorPlayer = getActorPlayer(table)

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

      <section className="panel runtime-panel">
        <h2>Local Mortal runtime</h2>
        <label>
          Runtime config path
          <input
            value={runtimeConfigPath}
            onChange={(event) => setRuntimeConfigPath(event.target.value)}
            placeholder="configs/mortal.local.json"
          />
        </label>
        <div className="actions">
          <button onClick={handleRuntimePreflight}>Preflight</button>
          <button onClick={handleRuntimeSmoke}>Smoke</button>
        </div>
        <dl className="session-details runtime-details">
          <div>
            <dt>Status</dt>
            <dd>{formatRuntimeStatus(runtimeResult)}</dd>
          </div>
          <div>
            <dt>Issues</dt>
            <dd>{formatRuntimeIssues(runtimeResult)}</dd>
          </div>
          <div>
            <dt>Engine</dt>
            <dd>{formatValue(runtimeResult?.config?.engine_name)}</dd>
          </div>
          <div>
            <dt>Decision</dt>
            <dd>{formatRecommendation(runtimeResult?.engine_result?.decision?.recommended_action)}</dd>
          </div>
        </dl>
      </section>

      <section className="panel">
        <div className="engine-preset">
          <label>
            Akagi example folder
            <input
              value={akagiExampleDirectory}
              onChange={(event) => setAkagiExampleDirectory(event.target.value)}
              placeholder="E:/Akagi-3/Akagi-3/mjai_bot/example"
            />
          </label>
          <label>
            Python
            <input
              value={akagiExamplePython}
              onChange={(event) => setAkagiExamplePython(event.target.value)}
              placeholder=".venv/Scripts/python.exe"
            />
          </label>
          <label>
            Player
            <input
              min="0"
              max="3"
              type="number"
              value={akagiExamplePlayer}
              onChange={(event) => setAkagiExamplePlayer(Number(event.target.value))}
            />
          </label>
          <button onClick={handleFillAkagiExampleBot}>Fill Akagi example</button>
        </div>
        <div className="engine-preset">
          <label>
            Akagi mortal4p folder
            <input
              value={akagiMortal4pDirectory}
              onChange={(event) => setAkagiMortal4pDirectory(event.target.value)}
              placeholder="D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p"
            />
          </label>
          <label>
            Python
            <input
              value={akagiMortal4pPython}
              onChange={(event) => setAkagiMortal4pPython(event.target.value)}
              placeholder=".akagi/venv/Scripts/python.exe"
            />
          </label>
          <label>
            Player
            <input
              min="0"
              max="3"
              type="number"
              value={akagiMortal4pPlayer}
              onChange={(event) => setAkagiMortal4pPlayer(Number(event.target.value))}
            />
          </label>
          <button onClick={handleFillAkagiMortal4pBot}>Fill Akagi mortal4p</button>
        </div>
        <div className="engine-preset">
          <label>
            Akagi online settings
            <input
              value={akagiMortal4pOnlineSettings}
              onChange={(event) => setAkagiMortal4pOnlineSettings(event.target.value)}
              placeholder="E:/mahjong-agent/configs/akagi-mortal4p-online-settings.local.json"
            />
          </label>
          <label>
            Mortal4p folder
            <input
              value={akagiMortal4pDirectory}
              onChange={(event) => setAkagiMortal4pDirectory(event.target.value)}
              placeholder="D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p"
            />
          </label>
          <label>
            Player
            <input
              min="0"
              max="3"
              type="number"
              value={akagiMortal4pPlayer}
              onChange={(event) => setAkagiMortal4pPlayer(Number(event.target.value))}
            />
          </label>
          <button onClick={handleFillAkagiMortal4pOnlineBot}>Fill mortal4p online</button>
        </div>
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
            <select value={engine} onChange={(event) => setEngine(event.target.value as EngineKind)}>
              <option value="mock">mock</option>
              <option value="none">none</option>
              <option value="mjai-process">mjai-process</option>
              <option value="mortal">mortal</option>
            </select>
          </label>
          {isProcessEngine(engine) ? (
            <>
              <label>
                Command
                <input
                  value={engineCommand}
                  onChange={(event) => setEngineCommand(event.target.value)}
                  placeholder="python E:/mjai-bots/mortal/bot.py"
                />
              </label>
              <label>
                Working dir
                <input
                  value={engineCwd}
                  onChange={(event) => setEngineCwd(event.target.value)}
                  placeholder="E:/mjai-bots/mortal"
                />
              </label>
              <label>
                Bot config
                <input
                  value={engineAkagiBotConfig}
                  onChange={(event) => setEngineAkagiBotConfig(event.target.value)}
                  placeholder="E:/mahjong-agent/configs/akagi-mortal4p-online-settings.local.json"
                />
              </label>
              <label>
                Timeout
                <input
                  min="0.1"
                  step="0.1"
                  type="number"
                  value={engineTimeout}
                  onChange={(event) => setEngineTimeout(Number(event.target.value))}
                />
              </label>
              <label>
                Lifecycle
                <select
                  value={engineLifecycle}
                  onChange={(event) => setEngineLifecycle(event.target.value as EngineLifecycle)}
                >
                  <option value="one-shot">one-shot</option>
                  <option value="persistent">persistent</option>
                </select>
              </label>
            </>
          ) : null}
          <label className="checkbox-label">
            <input
              checked={recordingEnabled}
              type="checkbox"
              onChange={(event) => setRecordingEnabled(event.target.checked)}
            />
            Record
          </label>
          {recordingEnabled ? (
            <label>
              Recording dir
              <input
                value={recordingDirectory}
                onChange={(event) => setRecordingDirectory(event.target.value)}
              />
            </label>
          ) : null}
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
            <dd>{formatEngine(session)}</dd>
          </div>
          <div>
            <dt>Recording</dt>
            <dd>{formatRecording(session?.recording)}</dd>
          </div>
        </dl>

        <div className="actions">
          <button onClick={() => run(() => getSession(baseUrl, requireSession().session_id))}>
            Get current session
          </button>
          <button onClick={handleResetSession}>Reset session</button>
          <button onClick={handleDeleteSession}>Delete session</button>
          <button onClick={handleGetRecording}>Recording info</button>
          <button onClick={handleFinalizeRecording}>Finalize recording</button>
          <button onClick={handleExportRecordingEvents}>Export events</button>
          <button onClick={handleExportRecordingSteps}>Export steps</button>
          <button onClick={handleGetDecisionPoints}>Decision points</button>
        </div>
      </section>

      <section className="panel">
        <h2>Realtime WebSocket</h2>
        <dl className="session-details websocket-details">
          <div>
            <dt>Status</dt>
            <dd>{wsStatus}</dd>
          </div>
          <div>
            <dt>Message</dt>
            <dd>{wsMessage ? wsMessage.type : "-"}</dd>
          </div>
          <div>
            <dt>Sequence</dt>
            <dd>{formatValue(wsMessage?.sequence)}</dd>
          </div>
        </dl>
        <div className="actions">
          <button onClick={handleConnectWebSocket} disabled={!session}>
            Connect
          </button>
          <button onClick={disconnectWebSocket}>Disconnect</button>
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

      <section className="panel">
        <h2>Replay playback</h2>
        <label>
          Replay path
          <input value={replayPath} onChange={(event) => setReplayPath(event.target.value)} />
        </label>
        <div className="actions">
          <button onClick={handleLoadReplay}>Load replay</button>
          <button onClick={handleNextReplayEvent}>Next event</button>
          <button onClick={handleResetReplay}>Reset replay</button>
        </div>
        <dl className="session-details replay-details">
          <div>
            <dt>Current index</dt>
            <dd>{formatValue(replayStatus?.current_index)}</dd>
          </div>
          <div>
            <dt>Event count</dt>
            <dd>{formatValue(replayStatus?.event_count)}</dd>
          </div>
          <div>
            <dt>Has next</dt>
            <dd>{formatValue(replayStatus?.has_next)}</dd>
          </div>
        </dl>
      </section>

      {error ? (
        <section className="panel error-panel">
          <h2>Error</h2>
          <pre>{error}</pre>
        </section>
      ) : null}

      {decisionPointIndex ? (
        <section className="panel decision-panel">
          <h2>Decision points</h2>
          <dl className="session-details decision-summary">
            <div>
              <dt>Points</dt>
              <dd>{formatValue(decisionPointIndex.summary?.point_count)}</dd>
            </div>
            <div>
              <dt>Usable</dt>
              <dd>{formatValue(decisionPointIndex.summary?.usable_count)}</dd>
            </div>
            <div>
              <dt>Invalid</dt>
              <dd>{formatValue(decisionPointIndex.summary?.invalid_count)}</dd>
            </div>
            <div>
              <dt>Unavailable</dt>
              <dd>{formatValue(decisionPointIndex.summary?.unavailable_count)}</dd>
            </div>
            <div>
              <dt>Errors</dt>
              <dd>{formatValue(decisionPointIndex.summary?.error_count)}</dd>
            </div>
            <div>
              <dt>Warnings</dt>
              <dd>{formatValue(decisionPointIndex.summary?.warning_count)}</dd>
            </div>
          </dl>
          <div className="decision-list">
            {getDecisionPoints(decisionPointIndex).map((point) => (
              <button
                className="decision-point-row"
                key={point.sequence ?? point.event_index}
                onClick={() => setResult(point)}
              >
                <span className="decision-sequence">#{formatValue(point.sequence)}</span>
                <span>{formatValue(point.event_type)}</span>
                <span>{formatRecommendation(point.recommended_action)}</span>
                <span className={`status-pill status-${statusClass(point.engine_status)}`}>
                  {formatValue(point.engine_status)}
                </span>
                <span>{formatValue(point.validation_status)}</span>
              </button>
            ))}
          </div>
        </section>
      ) : null}

      {view ? (
        <section className="panel readable-panel">
          <h2>Readable view</h2>
          {view.summary ? <p className="summary-line">{view.summary}</p> : null}
          <div className="readable-grid">
            <div>
              <h3>Round info</h3>
              <dl className="compact-list">
                <div>
                  <dt>Round</dt>
                  <dd>{formatRound(table?.round)}</dd>
                </div>
                <div>
                  <dt>Oya</dt>
                  <dd>{formatValue(table?.round?.oya)}</dd>
                </div>
                <div>
                  <dt>Turn</dt>
                  <dd>{formatValue(table?.round?.turn)}</dd>
                </div>
                <div>
                  <dt>Wall</dt>
                  <dd>{formatValue(table?.round?.wall_remaining)}</dd>
                </div>
                <div>
                  <dt>Current actor</dt>
                  <dd>{formatValue(table?.current_actor)}</dd>
                </div>
              </dl>
            </div>

            <div>
              <h3>Player 0 hand</h3>
              <TileList tiles={table?.players?.[0]?.hand ?? []} />
            </div>

            <div>
              <h3>Dora indicators</h3>
              <TileList tiles={table?.dora_indicators ?? []} />
            </div>

            <div>
              <h3>Shanten summary</h3>
              <p>{formatShanten(agentAnalysis?.shanten)}</p>
            </div>

            <div>
              <h3>Waits</h3>
              <TileMetricList items={agentAnalysis?.waits ?? []} empty="No waits" />
            </div>

            <div>
              <h3>Ukeire</h3>
              <TileMetricList
                items={agentAnalysis?.ukeire ?? []}
                empty="No ukeire"
                suffix={(item) =>
                  item.resulting_shanten === undefined
                    ? ""
                    : ` -> ${item.resulting_shanten}`
                }
              />
            </div>

            <div>
              <h3>Recommended action</h3>
              <p>{formatRecommendation(agentAnalysis?.recommended_action)}</p>
            </div>

            <div>
              <h3>Engine guard</h3>
              <p>{formatEngineValidation(agentAnalysis?.engine_validation)}</p>
            </div>

            <div>
              <h3>Explanation</h3>
              <p>{agentAnalysis?.explanation ?? "-"}</p>
            </div>
          </div>

          <div>
            <h3>Discards by player</h3>
            <div className="discard-grid">
              {(table?.players ?? []).map((player: AnyRecord) => (
                <div className="discard-player" key={player.seat}>
                  <strong>Player {player.seat}</strong>
                  <TileList tiles={(player.discards ?? []).map((discard: AnyRecord) => discard.tile)} />
                </div>
              ))}
            </div>
          </div>

          {actorPlayer ? (
            <div>
              <h3>Actor hand</h3>
              <TileList tiles={actorPlayer.hand ?? []} />
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="panel">
        <h2>Output</h2>
        <pre className="output">{result ? JSON.stringify(result, null, 2) : ""}</pre>
      </section>
    </main>
  )
}

function getView(result: unknown): AnyRecord | null {
  if (!result || typeof result !== "object") {
    return null
  }
  const data = result as AnyRecord
  if (data.view && typeof data.view === "object") {
    return data.view
  }
  if (data.data && typeof data.data === "object") {
    const messageData = data.data as AnyRecord
    if (messageData.view && typeof messageData.view === "object") {
      return messageData.view
    }
  }
  return null
}

function isProcessEngine(engine: EngineKind): boolean {
  return engine === "mjai-process" || engine === "mortal"
}

function normalizeLocalPath(value: string): string {
  return value.trim().replace(/\\/g, "/").replace(/\/+$/, "")
}

function joinLocalPath(base: string, child: string): string {
  const normalizedBase = normalizeLocalPath(base)
  const normalizedChild = normalizeLocalPath(child).replace(/^\/+/, "")
  return [normalizedBase, normalizedChild].filter(Boolean).join("/")
}

function formatEngine(session: CreateSessionResponse | null): string {
  if (!session) {
    return "-"
  }
  const configured = session.engine_info?.configured
  const lifecycle = session.engine_info?.lifecycle
  const status = session.engine_info?.status
  const parts = [`${session.engine}`]
  if (configured !== undefined) {
    parts.push(`configured=${configured}`)
  }
  if (lifecycle) {
    parts.push(`lifecycle=${lifecycle}`)
  }
  if (status) {
    parts.push(`status=${status}`)
  }
  return parts.join(" ")
}

function formatRecording(recording: AnyRecord | null | undefined): string {
  if (!recording) {
    return "-"
  }
  const active = recording.active === undefined ? "?" : String(recording.active)
  return [
    recording.recording_id,
    `active=${active}`,
    `events=${recording.event_count ?? 0}`,
    `steps=${recording.step_count ?? 0}`,
  ]
    .filter(Boolean)
    .join(" ")
}

function getActorPlayer(table: AnyRecord | undefined): AnyRecord | null {
  if (!table || !Array.isArray(table.players)) {
    return null
  }
  return table.players.find((player: AnyRecord) => player.seat === table.actor) ?? null
}

function formatRound(round: AnyRecord | undefined): string {
  if (!round) {
    return "-"
  }
  return `${round.bakaze ?? "?"}${round.kyoku ?? "?"} honba=${round.honba ?? 0} kyotaku=${round.kyotaku ?? 0}`
}

function formatValue(value: unknown): string {
  return value === null || value === undefined || value === "" ? "-" : String(value)
}

function formatShanten(shanten: AnyRecord | undefined): string {
  if (!shanten) {
    return "-"
  }
  return `${shanten.label ?? shanten.best} (normal=${shanten.normal}, chiitoitsu=${shanten.chiitoitsu}, kokushi=${shanten.kokushi})`
}

function formatRecommendation(candidate: AnyRecord | undefined | null): string {
  if (!candidate) {
    return "-"
  }
  return [candidate.action_type, candidate.tile].filter(Boolean).join(" ")
}

function formatEngineValidation(validation: AnyRecord | undefined | null): string {
  if (!validation) {
    return "-"
  }
  const issues = Array.isArray(validation.issues) ? validation.issues : []
  const firstIssue = issues[0]
  const warning =
    validation.fallback_reason ??
    (firstIssue && typeof firstIssue === "object" ? firstIssue.message : null)
  return [validation.status, warning].filter(Boolean).join(": ")
}

function formatRuntimeStatus(result: AnyRecord | null): string {
  if (!result) {
    return "-"
  }
  return result.ok ? "ok" : formatValue(result.diagnostics?.status ?? "failed")
}

function formatRuntimeIssues(result: AnyRecord | null): string {
  if (!result) {
    return "-"
  }
  return `errors=${result.error_count ?? 0} warnings=${result.warning_count ?? 0}`
}

function getDecisionPoints(index: AnyRecord): AnyRecord[] {
  return Array.isArray(index.decision_points) ? index.decision_points : []
}

function statusClass(value: unknown): string {
  return String(value ?? "unknown")
    .replace(/[^a-z0-9_-]/gi, "-")
    .toLowerCase()
}

function TileList({ tiles }: { tiles: string[] }) {
  if (!tiles.length) {
    return <p>-</p>
  }
  return (
    <div className="tile-list">
      {tiles.map((tile, index) => (
        <span className="tile" key={`${tile}-${index}`}>
          {tile}
        </span>
      ))}
    </div>
  )
}

function TileMetricList({
  items,
  empty,
  suffix,
}: {
  items: AnyRecord[]
  empty: string
  suffix?: (item: AnyRecord) => string
}) {
  if (!items.length) {
    return <p>{empty}</p>
  }
  return (
    <ul className="metric-list">
      {items.map((item) => (
        <li key={`${item.tile}-${item.tile_kind}`}>
          {item.tile}: {item.remaining}
          {suffix ? suffix(item) : ""}
        </li>
      ))}
    </ul>
  )
}
