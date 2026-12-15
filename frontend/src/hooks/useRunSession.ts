"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ApiError,
  approveRun,
  createRun,
  getRunDetail,
  getRunEventsUrl,
  listRuns,
  resolveEscalation,
} from "@/lib/api";
import { ALL_ROOM_IDS } from "@/lib/roomCatalog";
import type {
  ActiveDataPacket,
  ApproveRunRequest,
  CreateRunRequest,
  HumanResolutionPayload,
  RoomId,
  RoomMetricsSnapshot,
  RoomStatus,
  RunDetailResponse,
  RunSummary,
  TelemetryEvent,
  WorkflowStatus,
} from "@/lib/types";

export type SseConnectionState = "idle" | "connecting" | "connected" | "reconnecting" | "closed";

export interface DerivedOfficeSnapshot {
  roomStatuses: Record<RoomId, RoomStatus>;
  roomMetrics: Record<RoomId, RoomMetricsSnapshot>;
  activePackets: ActiveDataPacket[];
  currentEvent: TelemetryEvent | null;
  visibleEvents: TelemetryEvent[];
  totalInputTokens: number;
  totalOutputTokens: number;
  totalTokens: number;
  totalCostUsd: number;
  workflowStatus: WorkflowStatus;
  tier2CachedAgentsByRound: Record<number, string[]>;
}

function createInitialRoomStatuses(): Record<RoomId, RoomStatus> {
  return ALL_ROOM_IDS.reduce(
    (acc, id) => {
      acc[id] = "idle";
      return acc;
    },
    {} as Record<RoomId, RoomStatus>
  );
}

function createInitialRoomMetrics(): Record<RoomId, RoomMetricsSnapshot> {
  return ALL_ROOM_IDS.reduce(
    (acc, id) => {
      acc[id] = {
        roomId: id,
        status: "idle",
        resolvedModel: null,
        inputTokens: 0,
        outputTokens: 0,
        latencyMs: 0,
        queueWaitMs: 0,
        costUsd: 0,
        retryCount: 0,
        lastMessage: "",
      };
      return acc;
    },
    {} as Record<RoomId, RoomMetricsSnapshot>
  );
}

function parseWorkflowStatusFromEvent(event: TelemetryEvent): WorkflowStatus | null {
  const metaStatus = event.metadata?.workflow_status;
  if (typeof metaStatus === "string") {
    const valid: WorkflowStatus[] = [
      "PENDING",
      "RUNNING",
      "REVIEWING",
      "NEEDS_HUMAN_DECISION",
      "AWAITING_FINAL_APPROVAL",
      "COMPLETED",
      "FAILED",
    ];
    if (valid.includes(metaStatus as WorkflowStatus)) {
      return metaStatus as WorkflowStatus;
    }
  }
  return null;
}

/**
 * Pure derivation function: computes complete 13-room statuses, telemetry metrics,
 * animated data packets, and cumulative token/cost figures at either LIVE state
 * (replayIndex === null) or any historical Time-Travel Replay index.
 */
export function deriveOfficeSnapshot(
  events: TelemetryEvent[],
  replayIndex: number | null,
  runDetail: RunDetailResponse | null
): DerivedOfficeSnapshot {
  const isLive = replayIndex === null;
  const clampedEnd = isLive
    ? events.length
    : Math.max(0, Math.min(replayIndex + 1, events.length));
  const visibleEvents = events.slice(0, clampedEnd);

  const roomStatuses = createInitialRoomStatuses();
  const roomMetrics = createInitialRoomMetrics();
  const tier2CachedAgentsByRound: Record<number, string[]> = {};

  let totalInputTokens = 0;
  let totalOutputTokens = 0;
  let totalCostUsd = 0;
  let workflowStatus: WorkflowStatus = runDetail?.status ?? "PENDING";

  if (visibleEvents.length > 0) {
    workflowStatus = "RUNNING";
  }

  const ROOM_STATUS_EVENT_TYPES = new Set([
    "room_status_changed",
    "escalation_triggered",
    "llm_call",
    "review_completed",
  ]);

  for (const ev of visibleEvents) {
    const roomId = ev.room_id;
    const metric = roomMetrics[roomId];
    const updatesRoomStatus = ROOM_STATUS_EVENT_TYPES.has(ev.event_type);

    if (updatesRoomStatus && roomStatuses[roomId] !== undefined) {
      roomStatuses[roomId] = ev.status;
    }

    if (metric) {
      if (updatesRoomStatus) {
        metric.status = ev.status;
      }
      if (ev.resolved_model) {
        metric.resolvedModel = ev.resolved_model;
      } else if (ev.model_name && !metric.resolvedModel) {
        metric.resolvedModel = ev.model_name;
      }
      if (ev.input_tokens > 0) {
        metric.inputTokens += ev.input_tokens;
        totalInputTokens += ev.input_tokens;
      }
      if (ev.output_tokens > 0) {
        metric.outputTokens += ev.output_tokens;
        totalOutputTokens += ev.output_tokens;
      }
      if (ev.latency_ms > 0) {
        metric.latencyMs += ev.latency_ms;
      }
      const qWait = Number(ev.metadata?.queue_wait_ms ?? 0);
      if (Number.isFinite(qWait) && qWait > 0) {
        metric.queueWaitMs += qWait;
      }
      if (ev.estimated_cost_usd > 0) {
        metric.costUsd += ev.estimated_cost_usd;
        totalCostUsd += ev.estimated_cost_usd;
      }
      // Only attach retry badge to actual specialist departments being patched (not reviewer data_flow)
      if (
        ev.event_type !== "data_flow" &&
        roomId !== "reviewer" &&
        ev.retry_count > metric.retryCount
      ) {
        metric.retryCount = ev.retry_count;
      }
      if (ev.message && updatesRoomStatus) {
        metric.lastMessage = ev.message;
      }
    }

    if (ev.event_type === "review_completed") {
      const roundIdx = Number(ev.metadata?.round_index ?? 0);
      const cached = ev.metadata?.tier2_cached_agents;
      if (roundIdx > 0 && Array.isArray(cached)) {
        tier2CachedAgentsByRound[roundIdx] = cached.filter(
          (item): item is string => typeof item === "string"
        );
      }
    }

    const parsedWf = parseWorkflowStatusFromEvent(ev);
    if (parsedWf) {
      workflowStatus = parsedWf;
    } else if (ev.event_type === "escalation_triggered") {
      workflowStatus = "NEEDS_HUMAN_DECISION";
    } else if (ev.event_type === "room_status_changed" && ev.room_id === "reviewer" && ev.status === "reviewing") {
      workflowStatus = "REVIEWING";
    }
  }

  // Merge authoritative backend state in LIVE mode (for cases where runDetail has newer status/totals)
  if (isLive && runDetail) {
    workflowStatus = runDetail.status;
    if (visibleEvents.length === 0 && runDetail.room_statuses) {
      for (const id of ALL_ROOM_IDS) {
        const st = runDetail.room_statuses[id];
        if (st) {
          roomStatuses[id] = st;
          roomMetrics[id].status = st;
        }
      }
    }
    if (runDetail.total_input_tokens > totalInputTokens) {
      totalInputTokens = runDetail.total_input_tokens;
    }
    if (runDetail.total_output_tokens > totalOutputTokens) {
      totalOutputTokens = runDetail.total_output_tokens;
    }
    if (runDetail.total_cost_usd > totalCostUsd) {
      totalCostUsd = runDetail.total_cost_usd;
    }
  }

  // Derive active data-flow arcs from recent visible events (last window of up to 4 events)
  const activePackets: ActiveDataPacket[] = [];
  const seenEdge = new Set<string>();
  const packetWindow = visibleEvents.slice(Math.max(0, visibleEvents.length - 5));

  for (let i = packetWindow.length - 1; i >= 0; i--) {
    const ev = packetWindow[i];
    if (ev.event_type === "data_flow" && ev.target_room_id && ev.target_room_id !== ev.room_id) {
      const key = `${ev.room_id}->${ev.target_room_id}`;
      if (seenEdge.has(key)) continue;
      seenEdge.add(key);

      let kind: ActiveDataPacket["kind"] = "forward";
      if (ev.room_id === "reviewer" && ev.target_room_id !== "result_archive") {
        kind = "retry";
      } else if (ev.target_room_id === "result_archive") {
        kind = "archive";
      }

      activePackets.push({
        id: `${ev.event_id}-${key}`,
        from: ev.room_id,
        to: ev.target_room_id,
        kind,
        label: ev.message || `${ev.room_id} → ${ev.target_room_id}`,
      });
    }
  }

  // If no explicit data_flow in the last 5 events while running/reviewing, show subtle active hub link
  if (activePackets.length === 0 && visibleEvents.length > 0) {
    const lastEv = visibleEvents[visibleEvents.length - 1];
    if (lastEv.status === "running" && lastEv.room_id !== "orchestrator" && lastEv.room_id !== "reviewer") {
      activePackets.push({
        id: `inferred-orch-${lastEv.room_id}`,
        from: "orchestrator",
        to: lastEv.room_id,
        kind: "forward",
        label: lastEv.message,
      });
    } else if (lastEv.room_id === "reviewer" && lastEv.status === "reviewing") {
      for (const dep of ["document", "finance", "design"] as RoomId[]) {
        if (roomStatuses[dep] === "completed") {
          activePackets.push({
            id: `inferred-rev-${dep}`,
            from: dep,
            to: "reviewer",
            kind: "forward",
            label: "Nộp sản phẩm kiểm duyệt",
          });
        }
      }
    }
  }

  return {
    roomStatuses,
    roomMetrics,
    activePackets,
    currentEvent: visibleEvents.length > 0 ? visibleEvents[visibleEvents.length - 1] : null,
    visibleEvents,
    totalInputTokens,
    totalOutputTokens,
    totalTokens: totalInputTokens + totalOutputTokens,
    totalCostUsd,
    workflowStatus,
    tier2CachedAgentsByRound,
  };
}

export function useRunSession() {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [runDetail, setRunDetail] = useState<RunDetailResponse | null>(null);
  const [events, setEvents] = useState<TelemetryEvent[]>([]);
  const [sseStatus, setSseStatus] = useState<SseConnectionState>("idle");
  const [replayIndex, setReplayIndex] = useState<number | null>(null);
  const [isPlayingReplay, setIsPlayingReplay] = useState(false);
  const [loadingRuns, setLoadingRuns] = useState(true);
  const [submittingAction, setSubmittingAction] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const eventSourceRef = useRef<EventSource | null>(null);
  const seenEventIdsRef = useRef<Set<string>>(new Set());

  const refreshRuns = useCallback(async (selectFirstIfEmpty = false) => {
    try {
      const data = await listRuns(30);
      setRuns(data);
      setErrorBanner(null);
      if (selectFirstIfEmpty && data.length > 0) {
        setActiveRunId((prev) => prev ?? data[0].run_id);
      }
      return data;
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.detail
          : "Không thể tải danh sách phiên chạy từ Backend.";
      setErrorBanner(message);
      return [];
    } finally {
      setLoadingRuns(false);
    }
  }, []);

  const refreshRunDetail = useCallback(async (runId: string) => {
    try {
      const detail = await getRunDetail(runId);
      setRunDetail(detail);
      setErrorBanner(null);
      return detail;
    } catch (err) {
      const message =
        err instanceof ApiError ? err.detail : `Không thể tải chi tiết phiên ${runId}.`;
      setErrorBanner(message);
      return null;
    }
  }, []);

  // Initial load of runs list
  useEffect(() => {
    void refreshRuns(true);
  }, [refreshRuns]);

  // Connect SSE stream + load run detail whenever activeRunId changes
  useEffect(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }

    if (!activeRunId) {
      setRunDetail(null);
      setEvents([]);
      setReplayIndex(null);
      setIsPlayingReplay(false);
      setSseStatus("idle");
      return;
    }

    let cancelled = false;
    seenEventIdsRef.current = new Set();
    setEvents([]);
    setReplayIndex(null);
    setIsPlayingReplay(false);
    setSseStatus("connecting");

    void refreshRunDetail(activeRunId);

    const es = new EventSource(getRunEventsUrl(activeRunId, 0));
    eventSourceRef.current = es;

    es.onopen = () => {
      if (!cancelled) {
        setSseStatus("connected");
      }
    };

    es.onmessage = (messageEvent) => {
      if (cancelled) return;
      try {
        const parsed = JSON.parse(messageEvent.data) as TelemetryEvent;
        if (!parsed || !parsed.event_id) return;
        if (seenEventIdsRef.current.has(parsed.event_id)) return;
        seenEventIdsRef.current.add(parsed.event_id);

        setEvents((prev) => [...prev, parsed]);

        const wfStatus = parseWorkflowStatusFromEvent(parsed);
        const shouldRefreshDetail =
          parsed.event_type === "review_completed" ||
          parsed.event_type === "escalation_triggered" ||
          parsed.event_type === "workflow_status_changed" ||
          (parsed.artifacts && parsed.artifacts.length > 0) ||
          wfStatus === "AWAITING_FINAL_APPROVAL" ||
          wfStatus === "NEEDS_HUMAN_DECISION" ||
          wfStatus === "COMPLETED" ||
          wfStatus === "FAILED";

        if (shouldRefreshDetail) {
          void refreshRunDetail(activeRunId);
          void refreshRuns(false);
        }
      } catch {
        // ignore malformed SSE frame
      }
    };

    es.onerror = () => {
      if (cancelled) return;
      // Backend closes SSE cleanly after terminal/paused states; EventSource triggers onerror on EOF.
      if (es.readyState === EventSource.CLOSED) {
        setSseStatus("closed");
      } else {
        setSseStatus("reconnecting");
      }
      void refreshRunDetail(activeRunId);
    };

    return () => {
      cancelled = true;
      es.close();
      if (eventSourceRef.current === es) {
        eventSourceRef.current = null;
      }
    };
  }, [activeRunId, refreshRunDetail, refreshRuns]);

  // Auto-advance timer when Time-Travel Replay is playing
  useEffect(() => {
    if (!isPlayingReplay) return;
    if (events.length === 0) {
      setIsPlayingReplay(false);
      return;
    }

    const timer = window.setInterval(() => {
      setReplayIndex((prev) => {
        const next = prev === null ? 0 : prev + 1;
        if (next >= events.length - 1) {
          setIsPlayingReplay(false);
          return events.length - 1;
        }
        return next;
      });
    }, 650);

    return () => window.clearInterval(timer);
  }, [isPlayingReplay, events.length]);

  const selectRun = useCallback((runId: string) => {
    setActiveRunId(runId);
  }, []);

  const startNewRun = useCallback(
    async (payload: CreateRunRequest): Promise<RunSummary | null> => {
      setSubmittingAction(true);
      setErrorBanner(null);
      try {
        const created = await createRun(payload);
        await refreshRuns(false);
        setActiveRunId(created.run_id);
        return created;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.detail : "Không thể khởi tạo phiên chạy mới.";
        setErrorBanner(message);
        return null;
      } finally {
        setSubmittingAction(false);
      }
    },
    [refreshRuns]
  );

  const submitEscalationResolution = useCallback(
    async (payload: HumanResolutionPayload): Promise<boolean> => {
      if (!activeRunId) return false;
      setSubmittingAction(true);
      setErrorBanner(null);
      try {
        const updated = await resolveEscalation(activeRunId, payload);
        setRunDetail(updated);
        setReplayIndex(null);
        setIsPlayingReplay(false);
        await refreshRuns(false);
        // Re-open SSE stream from current event count to capture resumed steps
        if (eventSourceRef.current) {
          eventSourceRef.current.close();
        }
        const resumeEs = new EventSource(getRunEventsUrl(activeRunId, events.length));
        eventSourceRef.current = resumeEs;
        setSseStatus("connecting");
        resumeEs.onopen = () => setSseStatus("connected");
        resumeEs.onmessage = (m) => {
          try {
            const parsed = JSON.parse(m.data) as TelemetryEvent;
            if (!parsed?.event_id || seenEventIdsRef.current.has(parsed.event_id)) return;
            seenEventIdsRef.current.add(parsed.event_id);
            setEvents((prev) => [...prev, parsed]);
            if (
              parsed.event_type === "workflow_status_changed" ||
              parsed.event_type === "review_completed" ||
              parsed.event_type === "escalation_triggered"
            ) {
              void refreshRunDetail(activeRunId);
              void refreshRuns(false);
            }
          } catch {
            // ignore
          }
        };
        resumeEs.onerror = () => {
          setSseStatus("closed");
          void refreshRunDetail(activeRunId);
        };
        return true;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.detail : "Không thể gửi quyết định gỡ leo thang.";
        setErrorBanner(message);
        return false;
      } finally {
        setSubmittingAction(false);
      }
    },
    [activeRunId, events.length, refreshRunDetail, refreshRuns]
  );

  const submitFinalApproval = useCallback(
    async (payload: ApproveRunRequest): Promise<boolean> => {
      if (!activeRunId) return false;
      setSubmittingAction(true);
      setErrorBanner(null);
      try {
        const updated = await approveRun(activeRunId, payload);
        setRunDetail(updated);
        setReplayIndex(null);
        setIsPlayingReplay(false);
        await refreshRuns(false);
        // Fetch any newly appended approval events
        const tailEs = new EventSource(getRunEventsUrl(activeRunId, events.length));
        tailEs.onmessage = (m) => {
          try {
            const parsed = JSON.parse(m.data) as TelemetryEvent;
            if (!parsed?.event_id || seenEventIdsRef.current.has(parsed.event_id)) return;
            seenEventIdsRef.current.add(parsed.event_id);
            setEvents((prev) => [...prev, parsed]);
          } catch {
            // ignore
          }
        };
        tailEs.onerror = () => {
          tailEs.close();
          setSseStatus("closed");
        };
        return true;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.detail : "Không thể phê duyệt phiên chạy.";
        setErrorBanner(message);
        return false;
      } finally {
        setSubmittingAction(false);
      }
    },
    [activeRunId, events.length, refreshRuns]
  );

  const togglePlayReplay = useCallback(() => {
    if (events.length === 0) return;
    if (isPlayingReplay) {
      setIsPlayingReplay(false);
      return;
    }
    setReplayIndex((prev) => {
      if (prev === null || prev >= events.length - 1) return 0;
      return prev;
    });
    setIsPlayingReplay(true);
  }, [events.length, isPlayingReplay]);

  const stepReplay = useCallback(
    (delta: number) => {
      if (events.length === 0) return;
      setIsPlayingReplay(false);
      setReplayIndex((prev) => {
        const current = prev === null ? events.length - 1 : prev;
        return Math.max(0, Math.min(events.length - 1, current + delta));
      });
    },
    [events.length]
  );

  const returnToLive = useCallback(() => {
    setIsPlayingReplay(false);
    setReplayIndex(null);
  }, []);

  const snapshot = useMemo(
    () => deriveOfficeSnapshot(events, replayIndex, runDetail),
    [events, replayIndex, runDetail]
  );

  return {
    runs,
    activeRunId,
    runDetail,
    events,
    sseStatus,
    replayIndex,
    isReplayMode: replayIndex !== null,
    isPlayingReplay,
    loadingRuns,
    submittingAction,
    errorBanner,
    snapshot,
    setReplayIndex: (idx: number | null) => {
      setIsPlayingReplay(false);
      setReplayIndex(idx);
    },
    togglePlayReplay,
    stepReplay,
    returnToLive,
    selectRun,
    refreshRuns,
    refreshRunDetail,
    startNewRun,
    submitEscalationResolution,
    submitFinalApproval,
    clearError: () => setErrorBanner(null),
  };
}
