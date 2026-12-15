/**
 * TypeScript contracts mirroring Backend Pydantic v2 schemas 1:1.
 * Source of truth: backend/app/schemas/*.py
 */

export type AgentId =
  | "orchestrator"
  | "document"
  | "finance"
  | "research"
  | "competition"
  | "design"
  | "media"
  | "video"
  | "spatial"
  | "reviewer";

export type RoomId =
  | AgentId
  | "template_repo"
  | "event_brief_store"
  | "result_archive";

export type RoomStatus =
  | "idle"
  | "waiting"
  | "running"
  | "reviewing"
  | "completed"
  | "skipped"
  | "escalated"
  | "failed";

export type WorkflowStatus =
  | "PENDING"
  | "RUNNING"
  | "REVIEWING"
  | "NEEDS_HUMAN_DECISION"
  | "AWAITING_FINAL_APPROVAL"
  | "COMPLETED"
  | "FAILED";

export type TaskType =
  | "research_admin"
  | "budget_settlement"
  | "competition"
  | "full_event"
  | "poster_only"
  | "custom";

export type Language = "vi" | "en" | "zh";

export type ExperimentMode =
  | "A_single_raw"
  | "B_single_rag"
  | "C_single_rag_tools"
  | "D_multi_static"
  | "E_multi_full";

export type TelemetryEventType =
  | "room_status_changed"
  | "data_flow"
  | "llm_call"
  | "review_completed"
  | "escalation_triggered"
  | "workflow_status_changed";

export type ReviewSeverity = "CRITICAL" | "MINOR";
export type ReviewSourceLayer = "PYTHON_DETERMINISTIC" | "LLM_RUBRIC";
export type ReviewStatus = "PASS" | "FAIL";

export type EscalationReason =
  | "max_retries_reached"
  | "oscillation_detected"
  | "non_converging_errors"
  | "budget_exceeded"
  | "unresolvable_conflict";

export type EscalationActionType =
  | "override_brief"
  | "accept_current"
  | "retry_with_guidance"
  | "abort";

export interface SourceCitation {
  source_id: string;
  title: string;
  reference: string;
  excerpt?: string | null;
}

export interface EventBrief {
  request_id: string;
  version: number;
  task_type: TaskType;
  language: Language;
  title: string;
  organization_unit: string;
  event_date?: string | null;
  event_time?: string | null;
  location?: string | null;
  attendee_count?: number | null;
  budget_vnd?: number | null;
  project_code?: string | null;
  principal_investigator?: string | null;
  brand_colors: string[];
  attachments: string[];
  citations: SourceCitation[];
  field_sources: Record<string, string[]>;
  brief_hash: string;
}

export interface ExecutionStage {
  stage_index: number;
  agents: AgentId[];
  parallel: boolean;
}

export interface RoutingPlan {
  request_id: string;
  selected_agents: AgentId[];
  skipped_agents: AgentId[];
  execution_stages: ExecutionStage[];
  rationale: string;
}

export interface DepartmentArtifact {
  artifact_id: string;
  run_id: string;
  producer_agent: AgentId;
  artifact_type: string;
  filename: string;
  file_path: string;
  mime_type: string;
  version: number;
  is_latest: boolean;
  superseded_by?: string | null;
  brief_hash: string;
  template_id?: string | null;
  checksum_sha256?: string | null;
  metadata: Record<string, unknown>;
  approved: boolean;
  created_at: string;
}

export interface ReviewIssue {
  severity: ReviewSeverity;
  source_layer: ReviewSourceLayer;
  target_agent: AgentId;
  field: string;
  rule_code: string;
  error_signature: string;
  expected?: string | null;
  actual?: string | null;
  message: string;
  instruction?: string | null;
}

export interface ReviewReport {
  report_id: string;
  run_id: string;
  round_index: number;
  status: ReviewStatus;
  issues: ReviewIssue[];
  checked_artifacts: string[];
  tier2_skipped_agents: string[];
  summary: string;
  created_at: string;
}

export interface EscalationOption {
  option_id: string;
  label: string;
  description: string;
  action_type: EscalationActionType;
}

export interface EscalationRequest {
  escalation_id: string;
  run_id: string;
  reason: EscalationReason;
  triggered_by_agent?: AgentId | null;
  blocking_issues: ReviewIssue[];
  summary: string;
  options: EscalationOption[];
  created_at: string;
}

export interface HumanResolutionPayload {
  escalation_id: string;
  run_id: string;
  selected_option_id: string;
  decided_by: string;
  brief_overrides?: Record<string, unknown>;
  notes?: string | null;
  approve_as_is?: boolean;
}

export interface TelemetryEvent {
  event_id: string;
  timestamp: string;
  run_id: string;
  event_type: TelemetryEventType;
  room_id: RoomId;
  target_room_id?: RoomId | null;
  status: RoomStatus;
  message: string;
  model_name?: string | null;
  resolved_model?: string | null;
  input_tokens: number;
  output_tokens: number;
  latency_ms: number;
  estimated_cost_usd: number;
  retry_count: number;
  artifacts: string[];
  error?: string | null;
  metadata: Record<string, unknown>;
}

export interface ExperimentConfigPayload {
  mode?: ExperimentMode;
  enable_routing?: boolean;
  enable_reviewer?: boolean;
  enable_python_validator?: boolean;
  enable_loop_guard?: boolean;
  enable_memory?: boolean;
  seed?: number;
  temperature?: number;
  max_retries?: number;
  max_cost_usd?: number;
}

export interface CreateRunRequest {
  user_request: string;
  language?: Language;
  attachments?: string[];
  experiment_config?: ExperimentConfigPayload;
}

export interface ApproveRunRequest {
  approved: boolean;
  decided_by?: string;
  reviewer_name?: string;
  notes?: string | null;
}

export interface RunSummary {
  run_id: string;
  status: WorkflowStatus;
  user_request: string;
  brief_hash?: string | null;
  total_cost_usd: number;
  created_at: string;
  updated_at: string;
}

export interface RunDetailResponse {
  run_id: string;
  status: WorkflowStatus;
  room_statuses: Record<RoomId, RoomStatus>;
  event_brief?: EventBrief | null;
  routing_plan?: RoutingPlan | null;
  artifacts: DepartmentArtifact[];
  active_artifacts: DepartmentArtifact[];
  artifact_history: DepartmentArtifact[];
  review_reports: ReviewReport[];
  escalation_request?: EscalationRequest | null;
  total_input_tokens: number;
  total_output_tokens: number;
  total_tokens: number;
  total_cost_usd: number;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface RoomCatalogEntry {
  id: RoomId;
  labelVi: string;
  shortVi: string;
  zone: "control" | "departments" | "storage";
  implementedInPhase3: boolean;
  position: [number, number, number];
  size: [number, number];
  descriptionVi: string;
}

export interface ActiveDataPacket {
  id: string;
  from: RoomId;
  to: RoomId;
  kind: "forward" | "retry" | "archive";
  label: string;
}

export interface RoomMetricsSnapshot {
  roomId: RoomId;
  status: RoomStatus;
  resolvedModel: string | null;
  inputTokens: number;
  outputTokens: number;
  latencyMs: number;
  queueWaitMs: number;
  costUsd: number;
  retryCount: number;
  lastMessage: string;
}
