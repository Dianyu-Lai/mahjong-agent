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
  const [recordingEnabled, setRecordingEnabled] = useState(true)
  const [recordingDirectory, setRecordingDirectory] = useState("recordings")
  const [runtimeConfigPath, setRuntimeConfigPath] = useState("configs/mortal.local.json")
  const [runtimeResult, setRuntimeResult] = useState<AnyRecord | null>(null)
  const [session, setSession] = useState<CreateSessionResponse | null>(null)
  const [eventJson, setEventJson] = useState(defaultEvent)
  const [replayPath, setReplayPath] = useState("examples/simple_round.jsonl")
  const [replayStatus, setReplayStatus] = useState<AnyRecord | null>(null)
  const [decisionPointIndex, setDecisionPointIndex] = useState<AnyRecord | null>(null)
  const [selectedDecisionPoint, setSelectedDecisionPoint] = useState<AnyRecord | null>(null)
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
      setSelectedDecisionPoint(null)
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

    const player = clampSeat(akagiExamplePlayer)
    setActor(player)
    setEngine("mjai-process")
    setEngineCommand(`${python} ${botPath} ${player}`)
    setEngineCwd(directory)
    setEngineAkagiBotConfig("")
    setEngineTimeout(10)
    setEngineLifecycle("one-shot")
    setRecordingEnabled(true)
    setReplayPath("examples/simple_round.jsonl")
    setDecisionPointIndex(null)
    setSelectedDecisionPoint(null)
  }

  function handleFillAkagiMortal4pBot() {
    const directory = normalizeLocalPath(akagiMortal4pDirectory || defaultAkagiMortal4pDirectory)
    const python = normalizeLocalPath(akagiMortal4pPython) || joinLocalPath(directory, ".akagi/venv/Scripts/python.exe")
    const botPath = joinLocalPath(directory, "bot.py")

    const player = clampSeat(akagiMortal4pPlayer)
    setActor(player)
    setEngine("mjai-process")
    setEngineCommand(`${python} ${botPath} ${player}`)
    setEngineCwd(directory)
    setEngineAkagiBotConfig("")
    setEngineTimeout(30)
    setEngineLifecycle("one-shot")
    setRecordingEnabled(true)
    setReplayPath(akagiMortal4pReplayPath)
    setDecisionPointIndex(null)
    setSelectedDecisionPoint(null)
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
    setSelectedDecisionPoint(null)
  }

  async function handleDeleteSession() {
    const current = requireSession()
    const data = await run(() => deleteSession(baseUrl, current.session_id))
    if (data) {
      setSession(null)
      setReplayStatus(null)
      setDecisionPointIndex(null)
      setSelectedDecisionPoint(null)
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
    await refreshDecisionPoints({ showInRawOutput: true })
  }

  async function refreshDecisionPoints({
    showInRawOutput,
  }: {
    showInRawOutput: boolean
  }) {
    const current = requireSession()
    const data = showInRawOutput
      ? await run(() => getRecordingDecisionPoints(baseUrl, current.session_id))
      : await getRecordingDecisionPoints(baseUrl, current.session_id).catch(() => null)
    if (data && typeof data === "object") {
      const index = data as AnyRecord
      setDecisionPointIndex(index)
      setSelectedDecisionPoint(getDecisionPoints(index)[0] ?? null)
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
        setSelectedDecisionPoint(null)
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
    if (session?.recording?.active) {
      await refreshDecisionPoints({ showInRawOutput: false })
    }
  }

  async function handleResetReplay() {
    const current = requireSession()
    const data = await run(() => resetReplay(baseUrl, current.session_id))
    updateReplayStatus(data)
    setDecisionPointIndex(null)
    setSelectedDecisionPoint(null)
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
  const discardAdvice = agentAnalysis?.discard_advice
  const contextAudit = agentAnalysis?.rule_analysis?.context_audit
  const fusedTop = discardAdvice?.candidates?.[0]
  const actorPlayer = getActorPlayer(table, session?.actor ?? actor)
  const decisionPoints = decisionPointIndex ? getDecisionPoints(decisionPointIndex) : []
  const engineGuardStatus = agentAnalysis?.engine_validation?.status ?? "-"
  const sessionStatus = session ? "ready" : "not created"
  const replayLabel = replayStatus
    ? `${formatValue(replayStatus.current_index)}/${formatValue(replayStatus.event_count)}`
    : "-"
  const recordingLabel = formatRecording(session?.recording)

  return (
    <main className="page workspace-page">
      <header className="workspace-header">
        <div>
          <h1>麻将调试台 / Web Debug</h1>
          <p>本地 Mortal 回放联调工作台 / Local review workspace</p>
        </div>
        <div className="header-actions">
          <label>
            后端地址 / Backend URL
            <input value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)} />
          </label>
          <button onClick={() => run(() => healthCheck(baseUrl))}>健康检查 / Health</button>
          <button onClick={() => run(() => listSessions(baseUrl))}>会话列表 / Sessions</button>
        </div>
      </header>

      <div className="status-strip">
        <StatusCard title="会话 / Session" value={sessionStatus} detail={session?.session_id ?? "-"} />
        <StatusCard title="回放 / Replay" value={replayLabel} detail={`has_next=${formatValue(replayStatus?.has_next)}`} />
        <StatusCard title="记录 / Recording" value={session?.recording?.active ? "active" : "off"} detail={recordingLabel} />
        <StatusCard title="引擎校验 / Guard" value={formatValue(engineGuardStatus)} detail={formatEngineValidation(agentAnalysis?.engine_validation)} />
        <StatusCard title="推送 / WebSocket" value={wsStatus} detail={wsMessage ? `${wsMessage.type} #${wsMessage.sequence}` : "-"} />
      </div>

      <div className="workflow-strip">
        <StepCard number="1" title="选模型 / Engine" detail="点 Fill Akagi mortal4p" />
        <StepCard number="2" title="开会话 / Session" detail="Create session" />
        <StepCard number="3" title="跑回放 / Replay" detail="Load replay -> Next event" />
        <StepCard number="4" title="看决策 / Review" detail="Decision points + Table state" />
      </div>

      <div className="workspace-grid">
        <aside className="control-column">
          <section className="panel setup-panel">
            <PanelTitle title="1. 模型预设 / Engine Presets" meta="Akagi / Mortal4p" />
            <div className="preset-stack">
              <div className="engine-preset recommended-preset">
                <div className="preset-heading">
                  <strong>本地简单模型 / Local Mortal4p</strong>
                  <span>推荐先用这个跑通 replay 与 decision points</span>
                </div>
                <label>
                  Mortal4p 目录 / Folder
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
                  座位 / Player
                  <input
                    min="0"
                    max="3"
                    type="number"
                    value={akagiMortal4pPlayer}
                    onChange={(event) => setAkagiMortal4pPlayer(clampSeat(Number(event.target.value)))}
                  />
                </label>
                <button className="primary-button" onClick={handleFillAkagiMortal4pBot}>
                  使用本地 Mortal4p / Use Local
                </button>
              </div>
              <details className="nested-details">
                <summary>其他预设 / Other presets</summary>
                <div className="engine-preset">
                <label>
                  示例 Bot 目录 / Example folder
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
                  座位 / Player
                  <input
                    min="0"
                    max="3"
                    type="number"
                    value={akagiExamplePlayer}
                    onChange={(event) => setAkagiExamplePlayer(clampSeat(Number(event.target.value)))}
                  />
                </label>
                <button onClick={handleFillAkagiExampleBot}>填示例 / Fill</button>
              </div>
              <div className="engine-preset">
                <label>
                  在线配置 / Online settings
                  <input
                    value={akagiMortal4pOnlineSettings}
                    onChange={(event) => setAkagiMortal4pOnlineSettings(event.target.value)}
                    placeholder="E:/mahjong-agent/configs/akagi-mortal4p-online-settings.local.json"
                  />
                </label>
                <label>
                  Mortal4p 目录 / Folder
                  <input
                    value={akagiMortal4pDirectory}
                    onChange={(event) => setAkagiMortal4pDirectory(event.target.value)}
                    placeholder="D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p"
                  />
                </label>
                <label>
                  座位 / Player
                  <input
                    min="0"
                    max="3"
                    type="number"
                    value={akagiMortal4pPlayer}
                    onChange={(event) => setAkagiMortal4pPlayer(clampSeat(Number(event.target.value)))}
                  />
                </label>
                <button onClick={handleFillAkagiMortal4pOnlineBot}>填在线 / Online</button>
              </div>
              </details>
            </div>
          </section>

          <section className="panel">
            <PanelTitle title="2. 会话 / Session" meta={formatEngine(session)} />
            <div className="session-controls">
              <label>
                分析座位 / Actor
                <input
                  min="0"
                  max="3"
                  type="number"
                  value={actor}
                  onChange={(event) => setActor(clampSeat(Number(event.target.value)))}
                />
              </label>
              <label>
                引擎 / Engine
                <select value={engine} onChange={(event) => setEngine(event.target.value as EngineKind)}>
                  <option value="mock">mock</option>
                  <option value="none">none</option>
                  <option value="mjai-process">mjai-process</option>
                  <option value="mortal">mortal</option>
                </select>
              </label>
              {isProcessEngine(engine) ? (
                <>
                  <label className="wide-field">
                    命令 / Command
                    <input
                      value={engineCommand}
                      onChange={(event) => setEngineCommand(event.target.value)}
                      placeholder="python E:/mjai-bots/mortal/bot.py"
                    />
                  </label>
                  <label>
                    工作目录 / Working dir
                    <input
                      value={engineCwd}
                      onChange={(event) => setEngineCwd(event.target.value)}
                      placeholder="E:/mjai-bots/mortal"
                    />
                  </label>
                  <label>
                    Bot 配置 / Config
                    <input
                      value={engineAkagiBotConfig}
                      onChange={(event) => setEngineAkagiBotConfig(event.target.value)}
                      placeholder="E:/mahjong-agent/configs/akagi-mortal4p-online-settings.local.json"
                    />
                  </label>
                  <label>
                    超时 / Timeout
                    <input
                      min="0.1"
                      step="0.1"
                      type="number"
                      value={engineTimeout}
                      onChange={(event) => setEngineTimeout(Number(event.target.value))}
                    />
                  </label>
                  <label>
                    生命周期 / Lifecycle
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
                记录 / Record
              </label>
              {recordingEnabled ? (
                <label>
                  记录目录 / Recording dir
                  <input
                    value={recordingDirectory}
                    onChange={(event) => setRecordingDirectory(event.target.value)}
                  />
                </label>
              ) : null}
            </div>
            <div className="primary-actions">
              <button className="primary-button" onClick={handleCreateSession}>
                创建会话 / Create
              </button>
              <button onClick={() => run(() => getSession(baseUrl, requireSession().session_id))}>
                获取 / Get
              </button>
              <button onClick={handleResetSession}>重置 / Reset</button>
              <button onClick={handleDeleteSession}>删除 / Delete</button>
            </div>
            <dl className="session-details session-overview">
              <InfoStat title="会话 ID / Session" value={session?.session_id ?? "-"} />
              <InfoStat title="座位 / Actor" value={session?.actor ?? "-"} />
              <InfoStat title="引擎 / Engine" value={formatEngine(session)} />
              <InfoStat title="记录 / Recording" value={formatRecording(session?.recording)} />
            </dl>
            <div className="actions">
              <button className="primary-button" onClick={handleGetDecisionPoints}>
                决策点 / Decision Points
              </button>
            </div>
            <details className="nested-details">
              <summary>记录工具 / Recording tools</summary>
              <div className="actions">
                <button onClick={handleGetRecording}>记录信息 / Info</button>
                <button onClick={handleFinalizeRecording}>结束记录 / Finalize</button>
                <button onClick={handleExportRecordingEvents}>导出事件 / Events</button>
                <button onClick={handleExportRecordingSteps}>导出步骤 / Steps</button>
              </div>
            </details>
          </section>

          <section className="panel">
            <PanelTitle title="3. 回放 / Replay" meta={replayLabel} />
            <label>
              回放路径 / Replay path
              <input value={replayPath} onChange={(event) => setReplayPath(event.target.value)} />
            </label>
            <div className="primary-actions">
              <button className="primary-button" onClick={handleLoadReplay}>加载 / Load</button>
              <button onClick={handleNextReplayEvent}>下一步 / Next</button>
              <button onClick={handleResetReplay}>重置回放 / Reset</button>
            </div>
            <dl className="session-details replay-details">
              <InfoStat title="当前位置 / Index" value={formatValue(replayStatus?.current_index)} />
              <InfoStat title="事件数 / Events" value={formatValue(replayStatus?.event_count)} />
              <InfoStat title="还有下一步 / Has next" value={formatValue(replayStatus?.has_next)} />
            </dl>
          </section>

          <details className="panel advanced-panel">
            <summary>高级：手动事件 / Advanced: Manual Event</summary>
            <label>
              Event JSON
              <textarea value={eventJson} onChange={(event) => setEventJson(event.target.value)} />
            </label>
            <div className="actions">
              <button onClick={handleApplyEvent}>应用事件 / Apply</button>
              <button onClick={() => setQuickEvent({ type: "tsumo", actor: quickActor, pai: "5m" })}>
                tsumo 5m
              </button>
              <button onClick={() => setQuickEvent({ type: "dahai", actor: quickActor, pai: "1m" })}>
                dahai 1m
              </button>
              <button onClick={() => setQuickEvent({ type: "reach", actor: quickActor })}>
                reach
              </button>
              <button onClick={() => setQuickEvent({ type: "reach_accepted", actor: quickActor })}>
                reach accepted
              </button>
              <button onClick={() => setQuickEvent({ type: "dora", dora_marker: "9p" })}>
                dora 9p
              </button>
            </div>
          </details>

          <details className="panel advanced-panel">
            <summary>高级：运行时与推送 / Advanced: Runtime & Socket</summary>
            <label>
              Runtime 配置路径 / Config path
              <input
                value={runtimeConfigPath}
                onChange={(event) => setRuntimeConfigPath(event.target.value)}
                placeholder="configs/mortal.local.json"
              />
            </label>
            <div className="actions">
              <button onClick={handleRuntimePreflight}>Preflight</button>
              <button onClick={handleRuntimeSmoke}>Smoke</button>
              <button onClick={handleConnectWebSocket} disabled={!session}>
                Connect WS
              </button>
              <button onClick={disconnectWebSocket}>Disconnect WS</button>
            </div>
            <dl className="session-details runtime-details">
              <InfoStat title="运行时 / Runtime" value={formatRuntimeStatus(runtimeResult)} />
              <InfoStat title="问题 / Issues" value={formatRuntimeIssues(runtimeResult)} />
              <InfoStat title="引擎 / Engine" value={formatValue(runtimeResult?.config?.engine_name)} />
              <InfoStat title="推荐 / Decision" value={formatRecommendation(runtimeResult?.engine_result?.decision?.recommended_action)} />
            </dl>
          </details>
        </aside>

        <section className="review-column">
          {error ? (
            <section className="panel error-panel">
              <PanelTitle title="错误 / Error" />
              <pre>{error}</pre>
            </section>
          ) : null}

          <section className="panel readable-panel">
            <PanelTitle title="4. 牌桌状态 / Table State" meta={view?.summary ?? "-"} />
            {view ? (
              <>
                <div className="focus-grid">
                  <div className="focus-block recommendation-block">
                    <span>引擎推荐 / Engine recommendation</span>
                    <strong>
                      <RecommendationInline candidate={agentAnalysis?.recommended_action} />
                    </strong>
                    <small>{agentAnalysis?.explanation ?? "-"}</small>
                  </div>
                  <div className="focus-block">
                    <span>综合候选 / Multi-objective</span>
                    <strong>
                      {fusedTop ? <TileBadge tile={String(fusedTop.tile)} compact /> : "-"}
                    </strong>
                    <small>
                      {formatAdviceSummary(
                        discardAdvice,
                        agentAnalysis?.engine_advice_comparison,
                      )}
                    </small>
                  </div>
                  <div className="focus-block">
                    <span>向听 / Shanten</span>
                    <strong>{formatShantenLabel(agentAnalysis?.shanten)}</strong>
                    <small>{formatShanten(agentAnalysis?.shanten)}</small>
                  </div>
                  <div className="focus-block">
                    <span>局况 / Round</span>
                    <strong>{formatRound(table?.round)}</strong>
                    <small>turn={formatValue(table?.round?.turn)} wall={formatValue(table?.round?.wall_remaining)}</small>
                  </div>
                  <div className="focus-block">
                    <span>引擎校验 / Guard</span>
                    <strong>{formatValue(engineGuardStatus)}</strong>
                    <small>{formatEngineValidation(agentAnalysis?.engine_validation)}</small>
                  </div>
                  <div className="focus-block">
                    <span>Context confidence</span>
                    <strong>{formatValue(contextAudit?.combined_recommendation)}</strong>
                    <small>{formatContextAudit(contextAudit)}</small>
                  </div>
                </div>

                <div className="board-grid">
                  <div className="board-main">
                    <h3>分析手牌 / Actor hand</h3>
                    <TileList tiles={actorPlayer?.hand ?? []} />
                  </div>
                  <div>
                    <h3>宝牌指示 / Dora</h3>
                    <TileList tiles={table?.dora_indicators ?? []} />
                  </div>
                  <div>
                    <h3>听牌 / Waits</h3>
                    <TileMetricList items={agentAnalysis?.waits ?? []} empty="No waits" />
                  </div>
                  <div>
                    <h3>待牌打点下界 / Wait value</h3>
                    <WaitValueList
                      scenarios={agentAnalysis?.wait_value_scenarios ?? []}
                    />
                  </div>
                  <div>
                    <h3>进张 / Ukeire</h3>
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
                    <h3>牌效・打点・防守 / Decision advice</h3>
                    <DiscardAdviceList advice={discardAdvice} />
                  </div>
                  <div>
                    <h3>牌效打牌候选 / Shape discards</h3>
                    <DiscardOptionList
                      items={agentAnalysis?.discard_options ?? []}
                      safetyItems={agentAnalysis?.rule_analysis?.discard_safety ?? []}
                    />
                  </div>
                </div>

                <div>
                  <h3>各家弃牌 / Discards</h3>
                  <div className="discard-grid">
                    {(table?.players ?? []).map((player: AnyRecord) => (
                      <div className="discard-player" key={player.seat}>
                        <strong>玩家 / Player {player.seat}</strong>
                        <TileList tiles={(player.discards ?? []).map((discard: AnyRecord) => discard.tile)} />
                      </div>
                    ))}
                  </div>
                </div>
              </>
            ) : (
              <div className="empty-state">还没有步骤结果 / No session step loaded.</div>
            )}
          </section>

          <section className="panel decision-panel">
            <PanelTitle
              title="决策点 / Decision Points"
              meta={`${formatValue(decisionPointIndex?.summary?.point_count)} points`}
            />
            <dl className="session-details decision-summary">
              <InfoStat title="可用 / Usable" value={formatValue(decisionPointIndex?.summary?.usable_count)} />
              <InfoStat title="无效 / Invalid" value={formatValue(decisionPointIndex?.summary?.invalid_count)} />
              <InfoStat title="不可用 / Unavailable" value={formatValue(decisionPointIndex?.summary?.unavailable_count)} />
              <InfoStat title="错误 / Errors" value={formatValue(decisionPointIndex?.summary?.error_count)} />
              <InfoStat title="警告 / Warnings" value={formatValue(decisionPointIndex?.summary?.warning_count)} />
              <InfoStat
                title="牌效候选 / Shape"
                value={formatValue(decisionPointIndex?.summary?.shape_candidate_point_count)}
              />
              <InfoStat
                title="精确匹配 / Exact"
                value={formatValue(decisionPointIndex?.summary?.shape_exact_match_count)}
              />
              <InfoStat
                title="同种匹配 / Kind"
                value={formatValue(decisionPointIndex?.summary?.shape_kind_match_count)}
              />
              <InfoStat
                title="未匹配 / Unmatched"
                value={formatValue(decisionPointIndex?.summary?.shape_unmatched_count)}
              />
              <InfoStat
                title="实际弃牌关联 / Actual"
                value={formatValue(decisionPointIndex?.summary?.actual_action_link_count)}
              />
              <InfoStat
                title="引擎与实际不同 / Different"
                value={formatValue(decisionPointIndex?.summary?.engine_actual_different_count)}
              />
            </dl>
            {decisionPoints.length ? (
              <div className="decision-workspace">
                <div className="decision-list">
                  {decisionPoints.map((point) => {
                    const isSelected = selectedDecisionPoint === point
                    return (
                      <button
                        className={`decision-point-row${isSelected ? " is-selected" : ""}`}
                        key={point.sequence ?? point.event_index}
                        onClick={() => {
                          setSelectedDecisionPoint(point)
                          setResult(point)
                        }}
                      >
                        <span className="decision-sequence">#{formatValue(point.sequence)}</span>
                        <span>{formatValue(point.event_type)}</span>
                        <span>
                          <RecommendationInline candidate={point.recommended_action} />
                          <DecisionPointShapeSummary point={point} />
                        </span>
                        <span className={`status-pill status-${statusClass(point.engine_status)}`}>
                          {formatValue(point.engine_status)}
                        </span>
                        <span className={`status-pill status-${statusClass(point.validation_status)}`}>
                          {formatValue(point.validation_status)}
                        </span>
                      </button>
                    )
                  })}
                </div>
                <details className="nested-details decision-detail-toggle">
                  <summary>选中项 JSON / Selected raw</summary>
                  <pre className="decision-raw">
                    {selectedDecisionPoint ? JSON.stringify(selectedDecisionPoint, null, 2) : ""}
                  </pre>
                </details>
              </div>
            ) : (
              <div className="empty-state">还没有决策点 / No decision point index loaded.</div>
            )}
          </section>

          <details className="panel advanced-panel">
            <summary>高级：原始输出 / Advanced: Raw Output</summary>
            <pre className="output">{result ? JSON.stringify(result, null, 2) : ""}</pre>
          </details>
        </section>
      </div>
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

function clampSeat(value: number): number {
  if (!Number.isFinite(value)) {
    return 0
  }
  return Math.min(3, Math.max(0, Math.trunc(value)))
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

function getActorPlayer(table: AnyRecord | undefined, actor: number): AnyRecord | null {
  if (!table || !Array.isArray(table.players)) {
    return null
  }
  return table.players.find((player: AnyRecord) => player.seat === actor) ?? null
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

function formatShantenLabel(shanten: AnyRecord | undefined): string {
  if (!shanten) {
    return "-"
  }
  return formatValue(shanten.label ?? shanten.best)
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

function PanelTitle({ title, meta }: { title: string; meta?: string }) {
  return (
    <div className="panel-title">
      <h2>{title}</h2>
      {meta ? <span>{meta}</span> : null}
    </div>
  )
}

function StatusCard({ title, value, detail }: { title: string; value: string; detail?: string }) {
  return (
    <div className="status-card">
      <span>{title}</span>
      <strong>{value}</strong>
      {detail ? <small>{detail}</small> : null}
    </div>
  )
}

function StepCard({ number, title, detail }: { number: string; title: string; detail: string }) {
  return (
    <div className="step-card">
      <span className="step-number">{number}</span>
      <div>
        <strong>{title}</strong>
        <small>{detail}</small>
      </div>
    </div>
  )
}

function InfoStat({ title, value }: { title: string; value: unknown }) {
  return (
    <div>
      <dt>{title}</dt>
      <dd>{formatValue(value)}</dd>
    </div>
  )
}

function TileList({ tiles }: { tiles: string[] }) {
  if (!tiles.length) {
    return <p>-</p>
  }
  return (
    <div className="tile-list">
      {tiles.map((tile, index) => (
        <TileBadge key={`${tile}-${index}`} tile={tile} />
      ))}
    </div>
  )
}

function RecommendationInline({ candidate }: { candidate: AnyRecord | undefined | null }) {
  if (!candidate) {
    return <>-</>
  }
  const action = formatValue(candidate.action_type)
  const tile = typeof candidate.tile === "string" ? candidate.tile : ""
  return (
    <span className="recommendation-inline">
      <span className="recommendation-action">{action}</span>
      {tile ? <TileBadge tile={tile} compact /> : null}
    </span>
  )
}

function DecisionPointShapeSummary({ point }: { point: AnyRecord }) {
  const match = point.recommendation_shape_match
  const matchedOption = match?.matched_option
  const option = matchedOption ?? (
    Array.isArray(point.discard_options) ? point.discard_options[0] : null
  )
  const actual = point.actual_action
  const actualShape = point.actual_shape_match
  const engineActual = point.engine_actual_match
  if (!option && !actual) {
    return match ? <small>shape match: {formatValue(match.status)}</small> : null
  }
  return (
    <span>
      {option ? (
        <small>
          shape {formatValue(match?.status ?? "top")} #{formatValue(option.rank)}: {" "}
          <TileBadge tile={String(option.tile)} compact /> {option.resulting_shanten}-shanten ·
          {` ${option.total_effective_tiles} effective`}
        </small>
      ) : null}
      {actual ? (
        <small>
          actual: <TileBadge tile={String(actual.tile)} compact /> · shape {formatValue(actualShape?.status)}
          {` · engine ${formatValue(engineActual?.status)}`}
        </small>
      ) : null}
    </span>
  )
}

function TileBadge({ tile, compact = false }: { tile: string; compact?: boolean }) {
  const display = tileDisplay(tile)
  return (
    <span
      className={`tile tile-${display.suit}${display.red ? " tile-red" : ""}${compact ? " tile-compact" : ""}`}
      title={tile}
    >
      <span className="tile-rank">{display.rank}</span>
      {display.suitMark ? <span className="tile-suit-mark">{display.suitMark}</span> : null}
    </span>
  )
}

function tileDisplay(tile: string): { rank: string; red: boolean; suit: string; suitMark: string } {
  const red = tile.endsWith("r") || tile.startsWith("0")
  const base = red && tile.endsWith("r") ? tile.slice(0, -1) : tile
  const honor: Record<string, string> = {
    E: "東",
    S: "南",
    W: "西",
    N: "北",
    P: "白",
    F: "發",
    C: "中",
  }
  if (honor[base]) {
    return { rank: honor[base], red, suit: "honor", suitMark: "" }
  }

  const suit = base.slice(-1)
  const rawRank = base.slice(0, -1)
  const rank = rawRank === "0" ? "5" : rawRank
  const suitMap: Record<string, { className: string; mark: string }> = {
    m: { className: "man", mark: "萬" },
    p: { className: "pin", mark: "筒" },
    s: { className: "sou", mark: "索" },
  }
  const suitInfo = suitMap[suit] ?? { className: "unknown", mark: suit }
  return { rank, red, suit: suitInfo.className, suitMark: suitInfo.mark }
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
          <TileBadge tile={String(item.tile)} compact /> {item.remaining}
          {suffix ? suffix(item) : ""}
        </li>
      ))}
    </ul>
  )
}

function WaitValueList({ scenarios }: { scenarios: AnyRecord[] }) {
  if (!scenarios.length) {
    return <p>Only available in tenpai</p>
  }
  return (
    <div>
      {scenarios.map((scenario) => (
        <div key={String(scenario.name)}>
          <strong>
            {scenario.riichi ? "立直假设 / Riichi" : "当前状态 / Current"}
          </strong>
          <ul className="metric-list">
            {(scenario.estimates ?? []).map((estimate: AnyRecord) => (
              <li key={`${scenario.name}-${estimate.tile_kind}`}>
                <TileBadge tile={String(estimate.tile)} compact />
                {` ×${formatValue(estimate.remaining)} · 荣和 ${formatPointLowerBound(estimate.ron)}`}
                {` · 自摸 ${formatPointLowerBound(estimate.tsumo)}`}
              </li>
            ))}
          </ul>
        </div>
      ))}
      <small>仅含当前已支持役种的保守打点下界，不是完整最终点数。</small>
    </div>
  )
}

function formatPointLowerBound(result: AnyRecord | undefined): string {
  if (!result || result.status !== "ok" || !result.points) {
    return formatValue(result?.status ?? "unavailable")
  }
  return `${formatValue(result.points.total_gain)}点`
}

function formatAdviceSummary(
  advice: AnyRecord | undefined,
  comparison: AnyRecord | undefined,
): string {
  if (!advice?.candidates?.length) {
    return "Only available after a draw"
  }
  const top = advice.candidates[0]
  const match = comparison
    ? ` · engine=${formatValue(comparison.status)} · pareto=${formatValue(comparison.pareto_match)}`
    : ""
  return [
    `profile=${formatValue(advice.profile)}`,
    `score=${formatValue(top.weighted_score)}`,
    `pareto=${formatValue(top.pareto)}`,
  ].join(" · ") + match
}

function formatContextAudit(audit: AnyRecord | undefined): string {
  if (!audit) {
    return "context not audited"
  }
  const capabilities = audit.capabilities ?? {}
  const unavailable = ["scoring", "defense"].filter(
    (name) => capabilities[name]?.status !== "available",
  )
  if (!unavailable.length) {
    return `source=${formatValue(audit.source)} · scoring and defense available`
  }
  return `source=${formatValue(audit.source)} · unavailable=${unavailable.join(",")}`
}

function DiscardAdviceList({ advice }: { advice: AnyRecord | undefined }) {
  const candidates = advice?.candidates ?? []
  if (!candidates.length) {
    return <p>No fused discard advice</p>
  }
  return (
    <div>
      <ol className="metric-list">
        {candidates.slice(0, 8).map((item: AnyRecord) => (
          <li key={String(item.tile)}>
            <TileBadge tile={String(item.tile)} compact />
            {` ${item.resulting_shanten}-shanten · ${item.effective_tiles} effective`}
            {` · value≥${formatValue(item.best_point_lower_bound)}`}
            {` · safety=${formatValue(item.priority_safety)}`}
            {item.pareto ? " · Pareto" : ""}
            <small>
              {` score=${formatValue(item.weighted_score)}`}
              {` [S ${formatMetricContribution(item, "shanten")}`}
              {` / E ${formatMetricContribution(item, "effective_tiles")}`}
              {` / V ${formatMetricContribution(item, "wait_value")}`}
              {` / D ${formatMetricContribution(item, "safety")}]`}
            </small>
          </li>
        ))}
      </ol>
      <small>
        加权分仅用于可配置排序；打点为支持役种下界，防守为证据等级，不是胜率或放铳率。
      </small>
    </div>
  )
}

function formatMetricContribution(item: AnyRecord, name: string): string {
  const metric = item.metrics?.[name]
  if (!metric) {
    return "-"
  }
  return `${formatValue(metric.contribution)}(w=${formatValue(metric.weight)})`
}

function DefenseSafetyInline({ item }: { item: AnyRecord | undefined }) {
  if (!item) {
    return null
  }
  const opponents = Array.isArray(item.priority_opponents)
    ? item.priority_opponents.join(",")
    : "-"
  return (
    <small>
      {` defense=${formatValue(item.priority_safety)} vs ${opponents}`}
    </small>
  )
}

function DiscardOptionList({
  items,
  safetyItems,
}: {
  items: AnyRecord[]
  safetyItems: AnyRecord[]
}) {
  if (!items.length) {
    return <p>No draw-phase discard options</p>
  }
  const safetyByTile = new Map(
    safetyItems.map((item) => [String(item.tile), item]),
  )
  return (
    <ol className="metric-list">
      {items.slice(0, 8).map((item) => (
        <li key={String(item.tile)}>
          <TileBadge tile={String(item.tile)} compact /> {item.resulting_shanten}-shanten
          <DefenseSafetyInline item={safetyByTile.get(String(item.tile))} />
          {` · ${item.total_effective_tiles} effective`}
        </li>
      ))}
    </ol>
  )
}
