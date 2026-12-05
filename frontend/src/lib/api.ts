/* Secure cookie-authenticated API client with double-submit X-CSRF-Token */
/* Cookie-only session auth; zero browser web-storage token writes; zero secrets */

import type {
  AgentChatSessionDetailResponse,
  AgentChatSessionListResponse,
  AgentCreateRequest,
  AgentMemoryStatsResponse,
  AgentResponse,
  AgentStreamEvent,
  AgentUpdateRequest,
  AssistantNotificationItem,
  AssistantNotificationListResponse,
  AuditLogListResponse,
  AuthResponse,
  CallbackCallResponse,
  CallbackFinishResponse,
  CallbackReportListResponse,
  CallbackStartResponse,
  CorrectionApplyRequest,
  CorrectionPreviewRequest,
  CorrectionPreviewResponse,
  DepartmentSummary,
  EmployeePerformance,
  EvalRunResponse,
  ModelsTelemetryResponse,
  MonitoringSummaryResponse,
  ObserverSweepResponse,
  PatchTicketRequest,
  ScriptTemplateResponse,
  ScriptTemplateUpdateRequest,
  SendChatMessageResponse,
  SettingsResponse,
  SettingsUpdateRequest,
  SkillMappingListResponse,
  SolutionMemoryListResponse,
  SystemPerformanceResponse,
  TicketDetail,
  TicketE2ETraceResponse,
  TicketListResponse,
  UserResponse,
  VoicemailUploadResponse,
  WorkforceOverviewResponse,
} from "./types";

const CONFIGURED_BASE = (import.meta.env.VITE_API_BASE || "").replace(/\/+$/, "");

/** Build API URL: defaults to same-origin /api proxy via Vite proxy / Nginx. */
export function apiUrl(path: string): string {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  if (CONFIGURED_BASE) {
    return `${CONFIGURED_BASE}${normalized}`;
  }
  return normalized;
}

/** Build WebSocket URL for /ws/queue. */
export function queueWsUrl(): string {
  if (CONFIGURED_BASE) {
    const wsBase = CONFIGURED_BASE.replace(/^http/, "ws");
    return `${wsBase}/ws/queue`;
  }
  if (typeof window === "undefined") {
    return "ws://127.0.0.1:8000/ws/queue";
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.hostname || "127.0.0.1";
  const port = window.location.port === "3000" ? "8000" : window.location.port;
  return `${proto}//${host}${port ? `:${port}` : ""}/ws/queue`;
}

/** Read a non-HttpOnly cookie by name (used for svr_csrf). */
export function readCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const prefix = `${name}=`;
  const parts = document.cookie.split(";");
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return "";
}

let inMemoryCsrfToken = "";

export function setCsrfTokenMemory(token: string): void {
  inMemoryCsrfToken = token;
}

function getCsrfToken(): string {
  return readCookie("svr_csrf") || inMemoryCsrfToken;
}

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail)) {
      return data.detail
        .map((item: { msg?: string; loc?: unknown[] }) => item?.msg || "Validation error")
        .join("; ");
    }
    if (typeof data?.message === "string") return data.message;
  } catch (err) {
    console.warn("Failed to parse JSON error body:", err);
  }
  return `Request failed with status ${res.status}`;
}

async function request<T>(
  path: string,
  options: {
    method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
    body?: unknown;
    formData?: FormData;
    headers?: Record<string, string>;
  } = {}
): Promise<T> {
  const method = options.method || "GET";
  const headers: Record<string, string> = { ...(options.headers || {}) };

  if (method !== "GET") {
    const csrf = getCsrfToken();
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
  }

  let fetchBody: BodyInit | undefined;
  if (options.formData) {
    fetchBody = options.formData;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    fetchBody = JSON.stringify(options.body);
  }

  const res = await fetch(apiUrl(path), {
    method,
    headers,
    body: fetchBody,
    credentials: "include",
    cache: "no-store",
  });

  if (!res.ok) {
    const detail = await parseErrorDetail(res);
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

function buildQuery(params: Record<string, string | number | boolean | null | undefined>): string {
  const usp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      usp.set(k, String(v));
    }
  }
  const qs = usp.toString();
  return qs ? `?${qs}` : "";
}

export const api = {
  // Auth
  async login(email: string, password: string): Promise<AuthResponse> {
    const res = await request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: { email, password },
    });
    if (res.csrf_token) {
      setCsrfTokenMemory(res.csrf_token);
    }
    return res;
  },

  async logout(): Promise<{ message: string }> {
    const res = await request<{ message: string }>("/api/auth/logout", { method: "POST" });
    setCsrfTokenMemory("");
    return res;
  },

  me(): Promise<UserResponse> {
    return request<UserResponse>("/api/auth/me");
  },

  // Voicemails
  uploadVoicemail(file: File, idempotencyKey?: string): Promise<VoicemailUploadResponse> {
    const formData = new FormData();
    formData.append("file", file, file.name);
    const headers: Record<string, string> = {};
    if (idempotencyKey) {
      headers["Idempotency-Key"] = idempotencyKey;
    }
    return request<VoicemailUploadResponse>("/api/voicemails", {
      method: "POST",
      formData,
      headers,
    });
  },

  // Tickets
  listTickets(params: {
    limit?: number;
    cursor?: string | null;
    bucket?: string;
    category?: string;
    status?: string;
    assigned_agent_id?: string;
    department_id?: string;
    needs_human_review?: boolean;
    review_reason?: string;
    q?: string;
  } = {}): Promise<TicketListResponse> {
    return request<TicketListResponse>(`/api/tickets${buildQuery(params)}`);
  },

  getTicket(ticketId: string): Promise<TicketDetail> {
    return request<TicketDetail>(`/api/tickets/${encodeURIComponent(ticketId)}`);
  },

  previewCorrection(
    ticketId: string,
    payload: CorrectionPreviewRequest
  ): Promise<CorrectionPreviewResponse> {
    return request<CorrectionPreviewResponse>(
      `/api/tickets/${encodeURIComponent(ticketId)}/preview-correction`,
      { method: "POST", body: payload }
    );
  },

  applyCorrection(ticketId: string, payload: CorrectionApplyRequest): Promise<TicketDetail> {
    return request<TicketDetail>(`/api/tickets/${encodeURIComponent(ticketId)}/correct`, {
      method: "POST",
      body: payload,
    });
  },

  patchTicket(ticketId: string, payload: PatchTicketRequest): Promise<TicketDetail> {
    return request<TicketDetail>(`/api/tickets/${encodeURIComponent(ticketId)}`, {
      method: "PATCH",
      body: payload,
    });
  },

  // Agents & Departments Workforce KPIs
  listAgents(departmentId?: string): Promise<AgentResponse[]> {
    return request<AgentResponse[]>(`/api/agents${buildQuery({ department_id: departmentId })}`);
  },

  listDepartments(): Promise<WorkforceOverviewResponse> {
    return request<WorkforceOverviewResponse>("/api/departments");
  },

  getDepartment(slugOrId: string): Promise<DepartmentSummary> {
    return request<DepartmentSummary>(`/api/departments/${encodeURIComponent(slugOrId)}`);
  },

  getEmployeePerformance(agentId: string): Promise<EmployeePerformance> {
    return request<EmployeePerformance>(`/api/employees/${encodeURIComponent(agentId)}/performance`);
  },

  createAgent(payload: AgentCreateRequest): Promise<AgentResponse> {
    return request<AgentResponse>("/api/agents", { method: "POST", body: payload });
  },

  updateAgent(agentId: string, payload: AgentUpdateRequest): Promise<AgentResponse> {
    return request<AgentResponse>(`/api/agents/${encodeURIComponent(agentId)}`, {
      method: "PATCH",
      body: payload,
    });
  },

  // Settings, Skills, Templates
  getSettings(): Promise<SettingsResponse> {
    return request<SettingsResponse>("/api/settings");
  },

  updateSettings(payload: SettingsUpdateRequest): Promise<SettingsResponse> {
    return request<SettingsResponse>("/api/settings", { method: "PATCH", body: payload });
  },

  getSkillMappings(): Promise<SkillMappingListResponse> {
    return request<SkillMappingListResponse>("/api/settings/skills");
  },

  updateSkillMappings(mappings: Record<string, string>): Promise<SkillMappingListResponse> {
    return request<SkillMappingListResponse>("/api/settings/skills", {
      method: "PUT",
      body: { mappings },
    });
  },

  getTemplates(): Promise<ScriptTemplateResponse[]> {
    return request<ScriptTemplateResponse[]>("/api/settings/templates");
  },

  updateTemplate(
    category: string,
    payload: ScriptTemplateUpdateRequest
  ): Promise<ScriptTemplateResponse> {
    return request<ScriptTemplateResponse>(
      `/api/settings/templates/${encodeURIComponent(category)}`,
      { method: "PUT", body: payload }
    );
  },

  // Evaluation & Monitoring
  getEvalRuns(): Promise<EvalRunResponse[]> {
    return request<EvalRunResponse[]>("/api/evaluation/runs");
  },

  getMonitoringSummary(): Promise<MonitoringSummaryResponse> {
    return request<MonitoringSummaryResponse>("/api/monitoring/summary");
  },

  getSystemPerformance(): Promise<SystemPerformanceResponse> {
    return request<SystemPerformanceResponse>("/api/system-performance");
  },

  getModelsTelemetry(): Promise<ModelsTelemetryResponse> {
    return request<ModelsTelemetryResponse>("/api/monitoring/models");
  },

  getAgentMemoryStats(): Promise<AgentMemoryStatsResponse> {
    return request<AgentMemoryStatsResponse>("/api/agent/memory/stats");
  },

  trainingExportUrl(format: "jsonl" | "csv"): string {
    return apiUrl(`/api/agent/memory/training-export?format=${format}`);
  },

  // Audit Log
  listAuditLogs(params: {
    limit?: number;
    cursor?: string | null;
    entity_type?: string;
    entity_id?: string;
    action?: string;
    actor?: string;
  } = {}): Promise<AuditLogListResponse> {
    return request<AuditLogListResponse>(`/api/audit-logs${buildQuery(params)}`);
  },

  auditExportUrl(format: "csv" | "json"): string {
    return apiUrl(`/api/audit-logs/export?format=${format}`);
  },

  // Callbacks & Outcome Reports
  startCallback(ticketId: string): Promise<CallbackStartResponse> {
    return request<CallbackStartResponse>(
      `/api/tickets/${encodeURIComponent(ticketId)}/callbacks/start`,
      { method: "POST" }
    );
  },

  finishCallback(
    ticketId: string,
    callId: string,
    payload: { outcome: "resolved" | "follow_up"; specialistNote?: string; file?: File | null }
  ): Promise<CallbackFinishResponse> {
    const fd = new FormData();
    fd.append("outcome", payload.outcome);
    if (payload.specialistNote) {
      fd.append("specialist_note", payload.specialistNote);
    }
    if (payload.file) {
      fd.append("file", payload.file);
    }
    return request<CallbackFinishResponse>(
      `/api/tickets/${encodeURIComponent(ticketId)}/callbacks/${encodeURIComponent(callId)}/finish`,
      { method: "POST", formData: fd }
    );
  },

  cancelCallback(ticketId: string, callId: string): Promise<CallbackCallResponse> {
    return request<CallbackCallResponse>(
      `/api/tickets/${encodeURIComponent(ticketId)}/callbacks/${encodeURIComponent(callId)}/cancel`,
      { method: "POST" }
    );
  },

  listTicketCallbacks(ticketId: string): Promise<CallbackCallResponse[]> {
    return request<CallbackCallResponse[]>(
      `/api/tickets/${encodeURIComponent(ticketId)}/callbacks`
    );
  },

  callbackAudioUrl(callId: string): string {
    return apiUrl(`/api/callbacks/${encodeURIComponent(callId)}/audio`);
  },

  listResolvedReports(params: {
    category?: string;
    q?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<CallbackReportListResponse> {
    return request<CallbackReportListResponse>(`/api/reports/resolved${buildQuery(params)}`);
  },

  listFollowUpReports(params: {
    category?: string;
    q?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<CallbackReportListResponse> {
    return request<CallbackReportListResponse>(`/api/reports/follow-up${buildQuery(params)}`);
  },

  listSolutionKnowledge(params: {
    memory_type?: string;
    category?: string;
    q?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<SolutionMemoryListResponse> {
    return request<SolutionMemoryListResponse>(`/api/assistant/knowledge${buildQuery(params)}`);
  },

  // AI Copilot & Persistent Assistant
  listAssistantSessions(params: {
    status_filter?: "all" | "active" | "completed";
    limit?: number;
    offset?: number;
  } = {}): Promise<AgentChatSessionListResponse> {
    return request<AgentChatSessionListResponse>(`/api/assistant/sessions${buildQuery(params)}`);
  },

  getTicketAssistantSession(
    ticketId: string,
    params: { mark_read?: boolean } = {}
  ): Promise<AgentChatSessionDetailResponse> {
    return request<AgentChatSessionDetailResponse>(
      `/api/assistant/sessions/by-ticket/${encodeURIComponent(ticketId)}${buildQuery(params)}`
    );
  },

  refreshTicketAssistantBrief(ticketId: string): Promise<AgentChatSessionDetailResponse> {
    return request<AgentChatSessionDetailResponse>(
      `/api/assistant/sessions/by-ticket/${encodeURIComponent(ticketId)}/prewarm`,
      { method: "POST" }
    );
  },

  getAssistantSessionMessages(
    sessionId: string,
    params: { mark_read?: boolean } = {}
  ): Promise<AgentChatSessionDetailResponse> {
    return request<AgentChatSessionDetailResponse>(
      `/api/assistant/sessions/${encodeURIComponent(sessionId)}/messages${buildQuery(params)}`
    );
  },

  sendAssistantMessage(
    sessionId: string,
    content: string,
    images?: string[]
  ): Promise<SendChatMessageResponse> {
    return request<SendChatMessageResponse>(
      `/api/assistant/sessions/${encodeURIComponent(sessionId)}/messages`,
      { method: "POST", body: images && images.length > 0 ? { content, images } : { content } }
    );
  },

  async streamAssistantMessage(
    sessionId: string,
    content: string,
    onEvent: (event: AgentStreamEvent) => void,
    images?: string[]
  ): Promise<void> {
    const csrf = getCsrfToken();
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
    const resp = await fetch(
      apiUrl(`/api/assistant/sessions/${encodeURIComponent(sessionId)}/messages/stream`),
      {
        method: "POST",
        credentials: "include",
        headers,
        body: JSON.stringify(images && images.length > 0 ? { content, images } : { content }),
      }
    );
    if (!resp.ok || !resp.body) {
      let detail = `Request failed (${resp.status})`;
      try {
        const errJson = (await resp.json()) as { detail?: string };
        if (errJson.detail) detail = errJson.detail;
      } catch {
        // ignore JSON parse failure
      }
      throw new ApiError(resp.status, detail);
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx = buffer.indexOf("\n\n");
      while (idx !== -1) {
        const rawBlock = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        const lines = rawBlock.split("\n");
        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith("data:")) continue;
          const payload = trimmed.slice(5).trim();
          if (!payload) continue;
          const parsed = JSON.parse(payload) as AgentStreamEvent;
          onEvent(parsed);
        }
        idx = buffer.indexOf("\n\n");
      }
    }
  },

  resetAssistantSession(sessionId: string): Promise<{ deleted: number }> {
    return request<{ deleted: number }>(
      `/api/assistant/sessions/${encodeURIComponent(sessionId)}/messages`,
      { method: "DELETE" }
    );
  },

  getTicketE2ETrace(ticketId: string): Promise<TicketE2ETraceResponse> {
    return request<TicketE2ETraceResponse>(
      `/api/assistant/tickets/${encodeURIComponent(ticketId)}/trace`
    );
  },

  listAssistantNotifications(params: {
    unread_only?: boolean;
    limit?: number;
    offset?: number;
  } = {}): Promise<AssistantNotificationListResponse> {
    return request<AssistantNotificationListResponse>(
      `/api/assistant/notifications${buildQuery(params)}`
    );
  },

  markNotificationRead(notificationId: string): Promise<AssistantNotificationItem> {
    return request<AssistantNotificationItem>(
      `/api/assistant/notifications/${encodeURIComponent(notificationId)}/read`,
      { method: "POST" }
    );
  },

  markAllNotificationsRead(): Promise<{ marked_read: number }> {
    return request<{ marked_read: number }>("/api/assistant/notifications/read-all", {
      method: "POST",
    });
  },

  generateDailyBriefing(): Promise<AssistantNotificationItem> {
    return request<AssistantNotificationItem>("/api/assistant/briefing/generate", {
      method: "POST",
    });
  },

  runObserverSweep(): Promise<ObserverSweepResponse> {
    return request<ObserverSweepResponse>("/api/assistant/observer/run", {
      method: "POST",
    });
  },
};
