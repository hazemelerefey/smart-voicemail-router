/* Strict TypeScript types aligned with backend/svr_platform/api/schemas.py */

export type UserRole = "admin" | "supervisor" | "agent";

export interface UserResponse {
  id: string;
  organization_id: string;
  email: string;
  full_name: string;
  role: UserRole;
  active: boolean;
  linked_agent_id: string | null;
  department_id?: string | null;
  created_at: string;
}

export interface AuthResponse {
  user: UserResponse;
  csrf_token: string;
  message: string;
}

export interface VoicemailUploadResponse {
  voicemail_id: string;
  ticket_id: string;
  status: string;
  deduplicated: boolean;
  file_name: string;
  format: string;
  size_bytes: number;
  duration_seconds: number;
  recommendation_note: string | null;
  idempotency_key: string;
}

export interface AIInteractionLogResponse {
  id: string;
  ticket_id: string;
  stage: string;
  model: string;
  input_ref: string;
  output: Record<string, unknown>;
  latency_ms: number;
  created_at: string;
}

export interface AuditEventResponse {
  id: string;
  organization_id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  actor: string;
  old_value: Record<string, unknown> | null;
  new_value: Record<string, unknown> | null;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditEventResponse[];
  limit: number;
  next_cursor: string | null;
  prev_cursor: string | null;
  total: number;
}

export interface TicketSummary {
  id: string;
  voicemail_id: string;
  status: string;
  file_name: string;
  duration_seconds: number;
  summary: string;
  customer_request: string;
  suggested_script: string;
  complaint_category: string | null;
  complaint_urgency: string | null;
  customer_state: string | null;
  churn_risk: string | null;
  confidence: number;
  confidence_threshold_snapshot: number;
  priority_score: number | null;
  queue_priority: string | null;
  assigned_agent_id: string | null;
  assigned_agent_name: string | null;
  department_id?: string | null;
  route_reason: string;
  needs_human_review: boolean;
  review_reason: string | null;
  language_mix: string | null;
  stage_status: Record<string, string>;
  processing_ms: number;
  callback_attempts_count?: number;
  last_call_id?: string | null;
  sla_target_minutes?: number | null;
  sla_started_at?: string | null;
  sla_due_at?: string | null;
  first_callback_at?: string | null;
  response_time_seconds?: number | null;
  sla_delay_seconds?: number | null;
  sla_remaining_seconds?: number | null;
  sla_is_overdue?: boolean;
  sla_state?: string;
  resolved_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface TicketListResponse {
  items: TicketSummary[];
  limit: number;
  next_cursor: string | null;
  prev_cursor: string | null;
  total: number;
  counts_by_bucket: Record<string, number>;
  counts_by_status: Record<string, number>;
  human_review_count: number;
}

export interface TranscriptVerificationChange {
  from: string;
  to: string;
  reason?: string;
}

export interface TranscriptVerificationRound {
  round: number;
  thinking: string;
  input_text: string;
  candidate_text: string;
  confidence: number;
  is_coherent: boolean;
  accepted: boolean;
  critique?: string | null;
  changes?: TranscriptVerificationChange[];
}

export interface OrchestratorAdjudicationSummary {
  mode: string;
  marbert_original_labels: Record<string, string | null>;
  agent_final_labels: Record<string, string | null>;
  label_sources: Record<string, string>;
  changed_fields: string[];
  flagged_fields: string[];
  trigger_reasons: string[];
  calibrated_confidence: number;
  reasoning: string;
  learned_lesson: string;
  memory_episodes_used: number;
  max_episode_similarity: number;
  semantic_rules_used: number;
  procedural_rules_used: number;
  resolved_gate_uncertainty: boolean;
  escalate_to_human: boolean;
  latency_ms: number;
  error?: string;
}

export interface TranscriptVerificationReport {
  agent_name: string;
  model: string;
  backend_used: string;
  status: string;
  raw_text: string;
  corrected_text: string;
  correction_applied: boolean;
  rounds_run: number;
  confidence: number;
  convergence_reason: string;
  needs_human_review: boolean;
  review_reason?: string | null;
  signal_summary?: Record<string, unknown>;
  changes: TranscriptVerificationChange[];
  trace: TranscriptVerificationRound[];
  orchestrator_adjudication?: OrchestratorAdjudicationSummary | null;
  latency_ms: number;
  error?: string;
}

export interface TicketDetail {
  id: string;
  voicemail_id: string;
  organization_id: string;
  status: string;
  file_name: string;
  format: string;
  size_bytes: number;
  duration_seconds: number;
  audio_url: string;
  transcript: string;
  text_norm: string;
  language_mix: string | null;
  stt_v1_json: Record<string, unknown> | null;
  transcript_verification?: TranscriptVerificationReport | null;
  complaint_category: string | null;
  complaint_urgency: string | null;
  customer_state: string | null;
  churn_risk: string | null;
  label_sources: Record<string, string>;
  probabilities: Record<string, Record<string, number>>;
  confidence: number;
  confidence_threshold_snapshot: number;
  priority_score: number | null;
  queue_priority: string | null;
  priority_signals: Record<string, unknown>;
  priority_reason: string;
  route_reason: string;
  assigned_agent_id: string | null;
  assigned_agent_name: string | null;
  department_id?: string | null;
  summary: string;
  customer_request: string;
  suggested_script: string;
  needs_human_review: boolean;
  review_reason: string | null;
  model_version: string;
  stage_status: Record<string, string>;
  stage_timing_ms: Record<string, number>;
  processing_ms: number;
  callback_attempts_count?: number;
  last_call_id?: string | null;
  sla_target_minutes?: number | null;
  sla_started_at?: string | null;
  sla_due_at?: string | null;
  first_callback_at?: string | null;
  response_time_seconds?: number | null;
  sla_delay_seconds?: number | null;
  sla_remaining_seconds?: number | null;
  sla_is_overdue?: boolean;
  sla_state?: string;
  resolved_at?: string | null;
  config_snapshot: Record<string, unknown>;
  ai_logs: AIInteractionLogResponse[];
  audit_events: AuditEventResponse[];
  pipeline_stations?: TicketPipelineStation[];
  created_at: string;
  updated_at: string;
}

export interface CorrectionPreviewRequest {
  complaint_category?: string | null;
  complaint_urgency?: string | null;
  customer_state?: string | null;
  churn_risk?: string | null;
}

export interface CorrectionPreviewResponse {
  proposed_labels: Record<string, string | null>;
  priority_score: number | null;
  queue_priority: string | null;
  priority_signals: Record<string, unknown>;
  priority_reason: string;
  recommended_agent_id: string | null;
  recommended_agent_name: string | null;
  required_skill: string | null;
  route_reason: string;
  summary: string;
  customer_request: string;
  suggested_script: string;
  needs_human_review: boolean;
  review_reason: string | null;
}

export interface CorrectionApplyRequest extends CorrectionPreviewRequest {
  apply_recommended_route?: boolean;
  clear_human_review?: boolean;
  note?: string | null;
}

export interface PatchTicketRequest {
  status?: string | null;
  assigned_agent_id?: string | null;
  unassign?: boolean;
  needs_human_review?: boolean | null;
  review_reason?: string | null;
  note?: string | null;
}

export interface AgentResponse {
  id: string;
  organization_id: string;
  department_id?: string | null;
  employee_code?: string | null;
  email?: string | null;
  name: string;
  job_title?: string;
  shift?: string;
  experience_level?: string;
  skills: string[];
  tech_skills?: string[];
  soft_skills?: string[];
  languages?: string[];
  capacity: number;
  current_load: number;
  available: boolean;
  active: boolean;
  seed_order: number;
  created_at: string;
  updated_at: string;
}

export interface AgentCreateRequest {
  name: string;
  skills: string[];
  capacity: number;
  available: boolean;
  seed_order: number;
}

export interface AgentUpdateRequest {
  name?: string;
  skills?: string[];
  capacity?: number;
  available?: boolean;
  active?: boolean;
  seed_order?: number;
}

export interface SkillMappingItem {
  category: string;
  skill_name: string;
  updated_at: string | null;
}

export interface SkillMappingListResponse {
  mappings: SkillMappingItem[];
}

export interface SettingsResponse {
  organization_id: string;
  confidence_threshold: number;
  auto_routing_enabled: boolean;
  retention_days: number;
  weekly_sample_rate: number;
  updated_at: string;
}

export interface SettingsUpdateRequest {
  confidence_threshold?: number;
  auto_routing_enabled?: boolean;
  retention_days?: number;
  weekly_sample_rate?: number;
}

export interface ScriptTemplateResponse {
  category: string;
  template_ar: string;
  template_en: string;
  customer_request_ar: string;
  customer_request_en: string;
  version: number;
  updated_at: string;
}

export interface ScriptTemplateUpdateRequest {
  template_ar: string;
  template_en: string;
  customer_request_ar: string;
  customer_request_en: string;
}

export interface EvalRunResponse {
  id: string;
  organization_id: string;
  dataset_version: string;
  split: string;
  model_version: string;
  config: Record<string, unknown>;
  metrics: Record<string, unknown>;
  guard_claim_id: string | null;
  created_at: string;
  created_by: string;
}

export interface MonitoringAlert {
  code: string;
  severity: string;
  message: string;
  value: number;
  threshold: number;
}

export interface MonitoringSummaryResponse {
  total_tickets: number;
  tickets_last_24h: intLike;
  tickets_by_status: Record<string, number>;
  classification_distribution: Record<string, Record<string, number>>;
  confidence_histogram: Array<{ bucket?: string; label?: string; range?: string; count: number }>;
  human_review_rate: number;
  human_review_rate_24h: number;
  qa_sampled_count: number;
  qa_sample_rate: number;
  processing_success_rate: number;
  end_to_end_latency_ms: Record<string, number>;
  end_to_end_latency_24h_ms: Record<string, number>;
  stage_latency_ms: Record<string, Record<string, number>>;
  alerts: MonitoringAlert[];
  auto_routing_enabled: boolean;
  active_ws_connections: number;
}

export interface AgentMemoryLessonItem {
  id: string;
  rule_type: string;
  trigger_pattern: string;
  instruction: string;
  support_count: number;
  success_count: number;
  source: string;
  updated_at: string;
}

export interface AgentMemoryStatsResponse {
  organization_id: string;
  memory_enabled: boolean;
  adjudicator_enabled: boolean;
  embed_model: string;
  episodic_total: number;
  episodic_by_source: Record<string, number>;
  semantic_entries_count: number;
  procedural_rules_active_count: number;
  training_feedback_total: number;
  training_feedback_by_tier: Record<string, number>;
  recent_procedural_lessons: AgentMemoryLessonItem[];
}

export interface CohereRecentResult {
  ticket_id: string;
  file_name: string;
  transcript_preview: string;
  min_avg_logprob: number | null;
  max_no_speech_prob: number | null;
  needs_review: boolean;
  latency_ms: number;
  status: string;
  created_at: string;
}

export interface CohereModelTelemetry {
  name: string;
  model_id: string;
  backend: string;
  device: string;
  status: string;
  total_runs: number;
  success_rate: number;
  latency_ms: Record<string, number>;
  avg_logprob: number | null;
  avg_no_speech_prob: number | null;
  flagged_rate: number;
  recent_results: CohereRecentResult[];
}

export interface MarbertRecentResult {
  ticket_id: string;
  file_name: string;
  complaint_category: string | null;
  complaint_urgency: string | null;
  customer_state: string | null;
  churn_risk: string | null;
  confidence: number;
  agreed_with_orchestrator: boolean;
  latency_ms: number;
  status: string;
  created_at: string;
}

export interface MarbertModelTelemetry {
  name: string;
  model_id: string;
  backend: string;
  checkpoints_ready: boolean;
  status: string;
  total_runs: number;
  avg_confidence: number;
  below_threshold_rate: number;
  latency_ms: Record<string, number>;
  per_head_avg_confidence: Record<string, number>;
  category_distribution: Record<string, number>;
  recent_results: MarbertRecentResult[];
}

export interface OrchestratorRecentResult {
  ticket_id: string;
  file_name: string;
  gate_status: string;
  adjudicator_mode: string;
  changed_fields: string[];
  memory_episodes_used: number;
  max_episode_similarity: number;
  calibrated_confidence: number;
  assigned_agent_name: string | null;
  reasoning_preview: string;
  latency_ms: number;
  created_at: string;
}

export interface OrchestratorModelTelemetry {
  name: string;
  model_id: string;
  embed_model: string;
  status: string;
  total_runs: number;
  fast_path_count: number;
  repaired_count: number;
  uncertain_count: number;
  fast_verified_count: number;
  adjudicated_count: number;
  override_count: number;
  agreement_rate: number;
  verify_latency_ms: Record<string, number>;
  adjudicate_latency_ms: Record<string, number>;
  memory: AgentMemoryStatsResponse;
  recent_results: OrchestratorRecentResult[];
}

export interface ModelsTelemetryResponse {
  generated_at: string;
  total_tickets: number;
  ready_tickets: number;
  unassigned_tickets: number;
  failed_tickets: number;
  escalated_human_review_count: number;
  escalated_human_review_rate: number;
  qa_sampled_count: number;
  qa_sample_rate: number;
  avg_confidence: number;
  active_ws_connections: number;
  e2e_latency_ms: Record<string, number>;
  cohere_asr: CohereModelTelemetry;
  marbert_v2: MarbertModelTelemetry;
  voicegate_orchestrator: OrchestratorModelTelemetry;
}

type intLike = number;

export interface QueueWsEvent {
  type: string;
  ticket_id?: string;
  session_id?: string;
  status?: string;
  stage?: string;
  assigned_agent_id?: string | null;
  owner_user_id?: string;
  prewarm_status?: string;
  reason?: string;
  message_id?: string;
  message_kind?: string;
  unread_count?: number;
  auto_routing_enabled?: boolean;
  [key: string]: unknown;
}

export interface CallbackDiarizedSegment {
  speaker_id: string;
  role: string;
  start_s: number;
  end_s: number;
  text: string;
}

export interface CallbackReportBrief {
  id: string;
  call_id: string;
  outcome: string;
  problem_category: string | null;
  attempt_number: number;
  call_summary: string;
  resolution_summary: string;
  next_action: string;
  learned_memory_id: string | null;
  created_at: string;
}

export interface CallbackCallResponse {
  id: string;
  ticket_id: string;
  organization_id: string;
  agent_id: string | null;
  agent_name: string | null;
  recorded_by_user_id: string;
  attempt_number: number;
  file_name: string | null;
  format: string | null;
  size_bytes: number;
  duration_seconds: number;
  audio_url: string | null;
  outcome: string;
  processing_status: string;
  diarized_segments: CallbackDiarizedSegment[];
  full_transcript: string;
  specialist_note: string;
  report: CallbackReportBrief | null;
  started_at: string;
  ended_at: string | null;
  created_at: string;
}

export interface CallbackStartResponse {
  call: CallbackCallResponse;
  ticket_status: string;
}

export interface CallbackFinishResponse {
  call: CallbackCallResponse;
  report: CallbackReportBrief;
  ticket_status: string;
  callback_attempts_count: number;
}

export interface CallbackReportItem {
  ticket_id: string;
  call_id: string;
  voicemail_id: string;
  ticket_status: string;
  outcome: string;
  problem_category: string | null;
  complaint_urgency: string | null;
  customer_state: string | null;
  churn_risk: string | null;
  queue_priority: string | null;
  priority_score: number | null;
  attempt_number: intLike;
  assigned_agent_id: string | null;
  assigned_agent_name: string | null;
  call_summary: string;
  resolution_summary: string;
  next_action: string;
  full_transcript: string;
  specialist_note: string;
  audio_url: string | null;
  voicemail_summary: string;
  learned_memory_id: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface CallbackReportListResponse {
  items: CallbackReportItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface SolutionMemoryItem {
  id: string;
  organization_id: string;
  memory_type: "solved_playbook" | "failure_antipattern" | string;
  complaint_category: string;
  source_ticket_id: string;
  source_call_id: string;
  linked_call_ids: string[];
  problem_signature: string;
  root_cause: string;
  winning_intro: string;
  diagnostic_questions: string[];
  resolution_steps: string[];
  verification_check: string;
  failed_steps: string[];
  failure_reason: string;
  what_to_avoid: string;
  recommended_next_step: string;
  support_count: number;
  success_count: number;
  attempts_to_resolve_avg: number;
  confidence_score: number;
  created_at: string;
  updated_at: string;
}

export interface SolutionMemoryListResponse {
  items: SolutionMemoryItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface CopilotBriefCitation {
  type?: string;
  memory_id?: string | null;
  source_ticket_id?: string | null;
  source_call_id?: string | null;
  similarity?: number | null;
  label?: string | null;
}

export interface CopilotBrief {
  mode?: "prewarm_brief" | "retry_brief" | string;
  matched_playbook?: boolean;
  intro?: string;
  questions?: string[];
  steps?: string[];
  warnings?: string[];
  confidence_note?: string;
  narrative_summary?: string;
  matched_playbooks?: Array<Record<string, unknown>>;
  antipatterns?: Array<Record<string, unknown>>;
  ticket_snapshot?: {
    ticket_id?: string;
    status?: string;
    category?: string | null;
    urgency?: string | null;
    customer_state?: string | null;
    callback_attempts_count?: number;
  };
}

export interface AgentTraceStep {
  id: string;
  kind: "thinking" | "tool" | "artifact" | string;
  title: string;
  detail?: string;
  status: "running" | "done" | string;
  duration_ms: number;
}

export interface AgentTracePayload {
  total_ms: number;
  thinking_ms?: number;
  steps: AgentTraceStep[];
}

export interface AgentArtifactFile {
  id: string;
  filename: string;
  mime_type: string;
  title: string;
  size_bytes: number;
  content: string;
}

export interface AgentStreamEvent {
  type: "user_message" | "step_start" | "step_done" | "artifact" | "token" | "done" | "error";
  message?: AgentChatMessage;
  step?: AgentTraceStep;
  artifact?: AgentArtifactFile;
  delta?: string;
  session?: AgentChatSession;
  user_message?: AgentChatMessage;
  assistant_message?: AgentChatMessage;
  detail?: string;
}

export interface AgentChatMessage {
  id: string;
  session_id: string;
  role: "assistant" | "user" | "event" | string;
  message_kind:
    | "prewarm_brief"
    | "retry_brief"
    | "chat"
    | "farewell"
    | "notification"
    | "daily_briefing"
    | string;
  content: string;
  structured_json: Record<string, unknown> | null;
  citations: CopilotBriefCitation[];
  created_at: string;
}

export interface AgentChatSession {
  id: string;
  organization_id: string;
  owner_user_id: string;
  owner_agent_id: string | null;
  ticket_id: string | null;
  session_type: "main" | "ticket" | string;
  title: string;
  status: "active" | "completed" | string;
  prewarm_status: "pending" | "ready" | "refreshing" | string;
  brief: CopilotBrief | null;
  unread_count: number;
  is_activated?: boolean;
  agent_persona?: string;
  last_message_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AgentChatSessionListResponse {
  main_session: AgentChatSession;
  ticket_sessions: AgentChatSession[];
  total_ticket_sessions: number;
}

export interface TicketE2ETrace {
  ticket_id: string;
  voicemail_id: string;
  status: string;
  complaint_category: string | null;
  complaint_urgency: string | null;
  customer_state: string | null;
  churn_risk: string | null;
  confidence: number;
  summary: string;
  customer_request: string;
  transcript: string;
  route_reason: string;
  assigned_agent_id: string | null;
  assigned_agent_name: string | null;
  callback_attempts_count: number;
  last_call_id: string | null;
  resolved_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  voicemail: {
    id: string;
    file_name: string;
    format: string;
    duration_seconds: number;
    encrypted: boolean;
    created_at: string | null;
  } | null;
  callback_calls: Array<{
    call_id: string;
    attempt_number: number;
    outcome: string;
    processing_status: string;
    duration_seconds: number;
    speaker_turns_count: number;
    specialist_note: string;
    full_transcript: string;
    report_summary: string;
    resolution_summary: string;
    next_action: string;
    learned_memory_id: string | null;
    learned_memory_type: string | null;
    started_at: string | null;
    ended_at: string | null;
  }>;
  learned_memories: Array<{
    id: string;
    source_call_id: string;
    memory_type: string;
    complaint_category: string;
    problem_signature: string;
    root_cause: string;
    winning_intro: string;
    diagnostic_questions: string[];
    resolution_steps: string[];
    failed_steps: string[];
    failure_reason: string;
    what_to_avoid: string;
    recommended_next_step: string;
    support_count: number;
    success_count: number;
  }>;
  timeline: Array<{
    stage: string;
    timestamp: string | null;
    detail: string;
    entity_id: string;
  }>;
  linked_call_ids: string[];
}

export interface AgentChatSessionDetailResponse {
  session: AgentChatSession;
  messages: AgentChatMessage[];
  ticket_trace: TicketE2ETrace | null;
}

export interface SendChatMessageResponse {
  session: AgentChatSession;
  user_message: AgentChatMessage;
  assistant_message: AgentChatMessage;
}

export interface TicketE2ETraceResponse {
  trace: TicketE2ETrace;
}

export interface AssistantNotificationItem {
  id: string;
  organization_id: string;
  target_user_id: string;
  session_id: string | null;
  ticket_id: string | null;
  call_id: string | null;
  category: string;
  severity: "info" | "warning" | "urgent" | string;
  title: string;
  body: string;
  payload: Record<string, unknown>;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface AssistantNotificationListResponse {
  items: AssistantNotificationItem[];
  unread_count: number;
  total: number;
}

export interface ObserverSweepResponse {
  emitted_count: number;
  notifications: AssistantNotificationItem[];
}

export interface EmployeeTicketSlaItem {
  ticket_id: string;
  status: string;
  complaint_category: string | null;
  queue_priority: string | null;
  priority_score: number | null;
  callback_attempts_count: number;
  sla_target_minutes: number | null;
  sla_remaining_seconds: number | null;
  sla_is_overdue: boolean;
  sla_state: string;
  response_time_seconds: number | null;
  created_at: string | null;
}

export interface EmployeePerformance {
  agent_id: string;
  employee_code: string | null;
  name: string;
  email: string | null;
  job_title: string;
  department_id: string | null;
  department_slug?: string | null;
  department_name_en?: string | null;
  department_name_ar?: string | null;
  shift: string;
  experience_level: string;
  tech_skills: string[];
  soft_skills: string[];
  languages: string[];
  available: boolean;
  active: boolean;
  current_load: number;
  capacity: number;
  assigned_today: number;
  assigned_total: number;
  resolved_today: number;
  resolved_total: number;
  open_unresolved: number;
  follow_up_count: number;
  avg_attempts_to_resolve: number | null;
  fcr_rate: number | null;
  avg_response_seconds: number | null;
  overdue_tickets_count: number;
  overdue_open_count: number;
  avg_delay_seconds: number;
  sla_compliance_rate: number;
  delay_rate: number;
  performance_score: number | null;
  rating_grade: string;
  ticket_sla_breakdown: EmployeeTicketSlaItem[];
}

export interface DepartmentSummary {
  department_id: string;
  slug: string;
  name_en: string;
  name_ar: string;
  description: string;
  is_technical: boolean;
  categories: string[];
  supervisor_name?: string | null;
  supervisor_email?: string | null;
  employee_count: number;
  active_employee_count: number;
  total_tickets: number;
  open_tickets: number;
  urgent_open: number;
  overdue_count: number;
  assigned_today: number;
  resolved_today: number;
  follow_up_count: number;
  avg_response_seconds: number | null;
  sla_compliance_rate: number;
  delay_rate: number;
  avg_performance_score: number | null;
  performance_score?: number;
  employees: EmployeePerformance[];
}

export interface WorkforceOverviewResponse {
  scope: string;
  generated_at: string;
  department_count: number;
  employee_count: number;
  total_open_tickets: number;
  total_overdue_open: number;
  total_assigned_today: number;
  total_resolved_today: number;
  departments: DepartmentSummary[];
  top_performers: EmployeePerformance[];
  needs_attention: EmployeePerformance[];
}

export interface TicketPipelineStation {
  key: string;
  label_en: string;
  label_ar: string;
  status: string;
  duration_ms: number | null;
  duration_seconds: number | null;
  detail_en: string;
  detail_ar: string;
}

export interface SystemStationMetrics {
  key: string;
  label_en: string;
  label_ar: string;
  p50_ms: number;
  p95_ms: number;
  mean_ms: number;
  p50_seconds: number;
  mean_seconds: number;
  sample_count: number;
}

export interface SystemUrgentMetrics {
  total: number;
  open_count: number;
  resolved_count: number;
  e2e_p95_ms: number;
  avg_response_seconds: number | null;
  sla_compliance_rate: number;
}

export interface SystemTicketTraceRow {
  ticket_id: string;
  created_at: string;
  category: string | null;
  queue_priority: string | null;
  status: string;
  routing_outcome: string;
  e2e_ms: number;
  lifecycle_seconds: number;
  department_name: string | null;
  assigned_agent_name: string | null;
  stations: TicketPipelineStation[];
}

export interface SystemPerformanceResponse {
  generated_at: string;
  end_to_end_success_rate: number;
  pipeline_completion_rate: number;
  error_rate: number;
  rework_rate: number;
  total_tickets: number;
  completed_tickets: number;
  tickets_today: number;
  tickets_last_24h: number;
  active_in_pipeline: number;
  resolved_total: number;
  straight_through_count: number;
  human_corrected_count: number;
  escalated_review_count: number;
  failed_count: number;
  e2e_latency_ms: Record<string, number>;
  urgent_metrics: SystemUrgentMetrics;
  stations: SystemStationMetrics[];
  recent_tickets: SystemTicketTraceRow[];
}


