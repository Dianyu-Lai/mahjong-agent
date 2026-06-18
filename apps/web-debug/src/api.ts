export type CreateSessionResponse = {
  session_id: string
  actor: number
  engine: string
  engine_info?: Record<string, any>
  recording?: Record<string, any> | null
}

export type EngineKind = "mock" | "none" | "mjai-process" | "mortal"
export type EngineLifecycle = "one-shot" | "persistent"

export type EngineConfigRequest =
  | EngineKind
  | {
      kind: EngineKind
      command?: string[]
      cwd?: string
      env?: Record<string, string>
      timeout_seconds?: number
      lifecycle?: EngineLifecycle
    }

export type WebSocketMessage = {
  type: string
  session_id: string
  sequence: number
  data: any
}

export type RecordingConfigRequest = {
  enabled: boolean
  directory?: string
}

export type MortalRuntimeConfigPathRequest = {
  config_path: string
}

function url(baseUrl: string, path: string): string {
  return `${baseUrl.replace(/\/+$/, "")}${path}`
}

export function sessionWebSocketUrl(baseUrl: string, sessionId: string): string {
  return url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/ws`)
    .replace(/^http:/, "ws:")
    .replace(/^https:/, "wss:")
}

async function requestJson<T>(input: RequestInfo, init?: RequestInit): Promise<T> {
  const response = await fetch(input, init)
  const data = await response.json().catch(() => null)

  if (!response.ok) {
    const detail = data && typeof data === "object" && "detail" in data ? data.detail : null
    throw new Error(detail ? String(detail) : `Request failed with ${response.status}`)
  }

  return data as T
}

async function requestText(input: RequestInfo, init?: RequestInit): Promise<string> {
  const response = await fetch(input, init)
  const data = await response.text()

  if (!response.ok) {
    throw new Error(data || `Request failed with ${response.status}`)
  }

  return data
}

export async function healthCheck(baseUrl: string): Promise<any> {
  return requestJson(url(baseUrl, "/health"))
}

export async function mortalRuntimePreflight(
  baseUrl: string,
  configPath: string,
): Promise<any> {
  return requestJson(url(baseUrl, "/runtime/mortal/preflight"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ config_path: configPath } satisfies MortalRuntimeConfigPathRequest),
  })
}

export async function mortalRuntimeSmoke(baseUrl: string, configPath: string): Promise<any> {
  return requestJson(url(baseUrl, "/runtime/mortal/smoke"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ config_path: configPath } satisfies MortalRuntimeConfigPathRequest),
  })
}

export async function createSession(
  baseUrl: string,
  actor: number,
  engine: EngineConfigRequest,
  recording?: RecordingConfigRequest,
): Promise<CreateSessionResponse> {
  return requestJson(url(baseUrl, "/sessions"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ actor, engine, recording }),
  })
}

export async function listSessions(baseUrl: string): Promise<any> {
  return requestJson(url(baseUrl, "/sessions"))
}

export async function getSession(baseUrl: string, sessionId: string): Promise<any> {
  return requestJson(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}`))
}

export async function applyEvent(
  baseUrl: string,
  sessionId: string,
  event: unknown,
): Promise<any> {
  return requestJson(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/events`), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ event }),
  })
}

export async function resetSession(baseUrl: string, sessionId: string): Promise<any> {
  return requestJson(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/reset`), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  })
}

export async function deleteSession(baseUrl: string, sessionId: string): Promise<any> {
  return requestJson(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}`), {
    method: "DELETE",
  })
}

export async function loadReplay(
  baseUrl: string,
  sessionId: string,
  path: string,
): Promise<any> {
  return requestJson(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/replay/load`), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  })
}

export async function nextReplayEvent(baseUrl: string, sessionId: string): Promise<any> {
  return requestJson(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/replay/next`), {
    method: "POST",
  })
}

export async function resetReplay(baseUrl: string, sessionId: string): Promise<any> {
  return requestJson(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/replay/reset`), {
    method: "POST",
  })
}

export async function getRecording(baseUrl: string, sessionId: string): Promise<any> {
  return requestJson(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/recording`))
}

export async function getRecordingDecisionPoints(baseUrl: string, sessionId: string): Promise<any> {
  return requestJson(
    url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/recording/decision-points`),
  )
}

export async function finalizeRecording(baseUrl: string, sessionId: string): Promise<any> {
  return requestJson(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/recording/finalize`), {
    method: "POST",
  })
}

export async function exportRecordingEvents(baseUrl: string, sessionId: string): Promise<string> {
  return requestText(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/recording/events`))
}

export async function exportRecordingSteps(baseUrl: string, sessionId: string): Promise<string> {
  return requestText(url(baseUrl, `/sessions/${encodeURIComponent(sessionId)}/recording/steps`))
}
