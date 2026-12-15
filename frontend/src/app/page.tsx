"use client";

import { useState } from "react";
import {
  AlertTriangle,
  Box,
  Building2,
  Coins,
  Cpu,
  LayoutGrid,
  Plus,
  RefreshCw,
  ShieldAlert,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { useRunSession } from "@/hooks/useRunSession";
import { WORKFLOW_STATUS_META } from "@/lib/roomCatalog";
import type { RoomId } from "@/lib/types";
import { Office3DWrapper } from "@/components/office3d/Office3DWrapper";
import { Office2DBoard } from "@/components/office2d/Office2DBoard";
import { InspectorPanel } from "@/components/InspectorPanel";
import { ReplayTimelineBar } from "@/components/ReplayTimelineBar";
import { NewRunModal } from "@/components/NewRunModal";
import { HitlEscalationModal } from "@/components/HitlEscalationModal";
import { ApprovalBar } from "@/components/ApprovalBar";

export default function ResearchOfficeStudioPage() {
  const session = useRunSession();
  const [viewMode, setViewMode] = useState<"3d" | "2d">("3d");
  const [selectedRoomId, setSelectedRoomId] = useState<RoomId | null>(null);
  const [newRunOpen, setNewRunOpen] = useState(false);
  const [escalationModalOpen, setEscalationModalOpen] = useState(false);

  const { snapshot, runDetail } = session;
  const wfMeta =
    WORKFLOW_STATUS_META[snapshot.workflowStatus] ?? WORKFLOW_STATUS_META.PENDING;

  const activeEscalation =
    runDetail?.status === "NEEDS_HUMAN_DECISION" ? runDetail.escalation_request ?? null : null;

  // In Time-Travel Replay mode, only show the red HITL banner once the scrubber reaches the escalation step
  const showEscalationBanner =
    Boolean(activeEscalation) &&
    (!session.isReplayMode || snapshot.workflowStatus === "NEEDS_HUMAN_DECISION");

  const showReplayInfoBanner = session.isReplayMode && !showEscalationBanner;

  const showEscalationModal = Boolean(activeEscalation) && escalationModalOpen;

  const activeArtifactsCount =
    runDetail?.active_artifacts?.length ??
    (runDetail?.artifacts ?? []).filter((a) => a.is_latest !== false).length;

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-studio-bg text-studio-ink">
      {/* Top Studio Header Bar */}
      <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-studio-border bg-white px-4 shadow-2xs">
        {/* Left: Brand & Run Selector */}
        <div className="flex items-center gap-3 min-w-0">
          <div className="flex items-center gap-2 shrink-0">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-studio-ink text-white shadow-xs">
              <Building2 className="h-4 w-4" />
            </div>
            <div className="hidden sm:block leading-tight">
              <div className="text-xs font-bold tracking-tight text-studio-ink">
                ResearchOffice AI
              </div>
              <div className="text-[10px] text-studio-muted">
                Văn phòng NCKH Đa tác tử • 13 Phòng
              </div>
            </div>
          </div>

          <div className="h-5 w-px bg-slate-200 hidden sm:block" />

          {/* Run Selector Dropdown */}
          <div className="flex items-center gap-1.5 min-w-0">
            <select
              aria-label="Chọn phiên chạy"
              value={session.activeRunId ?? ""}
              onChange={(e) => {
                if (e.target.value) {
                  setSelectedRoomId(null);
                  session.selectRun(e.target.value);
                }
              }}
              className="max-w-[240px] truncate rounded-lg border border-studio-border bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-studio-ink outline-none focus:border-studio-accent"
            >
              {session.runs.length === 0 ? (
                <option value="">
                  {session.loadingRuns ? "Đang tải phiên..." : "Chưa có phiên chạy"}
                </option>
              ) : (
                session.runs.map((r) => (
                  <option key={r.run_id} value={r.run_id}>
                    {r.run_id} • {WORKFLOW_STATUS_META[r.status]?.labelVi ?? r.status}
                  </option>
                ))
              )}
            </select>
            <button
              type="button"
              onClick={() => void session.refreshRuns(false)}
              className="rounded-lg border border-studio-border bg-white p-1.5 text-studio-muted hover:bg-slate-50 hover:text-studio-ink"
              title="Làm mới danh sách phiên"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Workflow Status Pill */}
          {session.activeRunId && (
            <span
              className={`hidden md:inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${wfMeta.badgeClass}`}
            >
              {wfMeta.labelVi}
            </span>
          )}
        </div>

        {/* Center: 3D Isometric ⇄ 2D Audit Board Toggle */}
        <div className="flex items-center rounded-xl border border-studio-border bg-slate-100 p-0.5">
          <button
            type="button"
            onClick={() => setViewMode("3d")}
            className={[
              "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition",
              viewMode === "3d"
                ? "bg-white text-studio-ink shadow-xs"
                : "text-studio-muted hover:text-studio-ink",
            ].join(" ")}
          >
            <Box className="h-3.5 w-3.5" />
            3D Isometric
          </button>
          <button
            type="button"
            onClick={() => setViewMode("2d")}
            className={[
              "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition",
              viewMode === "2d"
                ? "bg-white text-studio-ink shadow-xs"
                : "text-studio-muted hover:text-studio-ink",
            ].join(" ")}
          >
            <LayoutGrid className="h-3.5 w-3.5" />
            2D Kiểm toán
          </button>
        </div>

        {/* Right: Metrics Pill + New Run Button */}
        <div className="flex items-center gap-2">
          <div className="hidden lg:flex items-center gap-2.5 rounded-xl border border-studio-border bg-slate-50 px-3 py-1.5 font-mono text-[11px] text-studio-ink">
            <span className="inline-flex items-center gap-1" title="Tổng token tích lũy">
              <Cpu className="h-3.5 w-3.5 text-studio-accent" />
              {snapshot.totalTokens.toLocaleString("vi-VN")} tok
            </span>
            <span className="text-slate-300">|</span>
            <span className="inline-flex items-center gap-1" title="Chi phí API ước tính">
              <Coins className="h-3.5 w-3.5 text-studio-gold" />
              ${snapshot.totalCostUsd.toFixed(4)}
            </span>
            <span className="text-slate-300">|</span>
            <span
              className="inline-flex items-center gap-1 text-[10px]"
              title={`SSE: ${session.sseStatus}`}
            >
              {session.sseStatus === "connected" ? (
                <Wifi className="h-3.5 w-3.5 text-emerald-600" />
              ) : (
                <WifiOff className="h-3.5 w-3.5 text-slate-400" />
              )}
            </span>
          </div>

          <button
            type="button"
            onClick={() => setNewRunOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-studio-accent px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-blue-800"
          >
            <Plus className="h-3.5 w-3.5" />
            Phiên mới
          </button>
        </div>
      </header>

      {/* Error Banner */}
      {session.errorBanner && (
        <div className="flex items-center justify-between gap-2 border-b border-red-200 bg-red-50 px-4 py-2 text-xs text-red-800">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>{session.errorBanner}</span>
          </div>
          <button
            type="button"
            onClick={session.clearError}
            className="rounded p-0.5 hover:bg-red-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Soft Replay Context Bar (when scrubbing earlier steps before escalation) */}
      {showReplayInfoBanner && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-blue-200 bg-blue-50/85 px-4 py-1.5 text-xs text-blue-900">
          <div className="flex items-center gap-2">
            <span className="inline-block h-2 w-2 rounded-full bg-blue-600" />
            <span>
              Đang ở chế độ <strong>Time-Travel Replay</strong> (bước{" "}
              <span className="font-mono font-semibold">
                {(session.replayIndex ?? 0) + 1}/{session.events.length}
              </span>
              ) — trạng thái phòng ban và luồng dữ liệu phản ánh đúng thời điểm lịch sử.
            </span>
          </div>
          <button
            type="button"
            onClick={session.returnToLive}
            className="shrink-0 rounded-lg border border-blue-300 bg-white px-2.5 py-1 text-xs font-semibold text-blue-700 hover:bg-blue-100"
          >
            Về LIVE mới nhất
          </button>
        </div>
      )}

      {/* Escalation Banner (visible in LIVE mode or once Replay reaches escalation) */}
      {showEscalationBanner && activeEscalation && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-red-300 bg-red-50 px-4 py-2 text-xs text-red-900">
          <div className="flex items-center gap-2 min-w-0">
            <ShieldAlert className="h-4 w-4 shrink-0 text-red-700" />
            <span className="truncate">
              Phiên đang dừng ở <strong>Cổng Leo thang HITL</strong> ({activeEscalation.reason}) —{" "}
              {activeEscalation.blocking_issues.length} lỗi nghiêm trọng cần quyết định.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setEscalationModalOpen(true)}
            className="shrink-0 rounded-lg bg-red-600 px-3 py-1 text-xs font-semibold text-white shadow-2xs hover:bg-red-700"
          >
            Mở bảng Quyết định HITL
          </button>
        </div>
      )}

      {/* Final Approval Bar (HITL Gate) */}
      {runDetail?.status === "AWAITING_FINAL_APPROVAL" && (
        <ApprovalBar
          artifactCount={activeArtifactsCount}
          submitting={session.submittingAction}
          onApprove={async (payload) => {
            await session.submitFinalApproval(payload);
          }}
        />
      )}

      {/* Main Workspace: Stage (Left) + Inspector Panel (Right) */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        <main className="relative min-w-0 flex-1 overflow-hidden">
          <div className={viewMode === "3d" ? "h-full w-full" : "hidden"}>
            <Office3DWrapper
              roomStatuses={snapshot.roomStatuses}
              roomMetrics={snapshot.roomMetrics}
              activePackets={snapshot.activePackets}
              selectedRoomId={selectedRoomId}
              onSelectRoom={(id) => setSelectedRoomId(id)}
            />
          </div>
          {viewMode === "2d" && (
            <div className="h-full w-full">
              <Office2DBoard
                roomStatuses={snapshot.roomStatuses}
                roomMetrics={snapshot.roomMetrics}
                activePackets={snapshot.activePackets}
                selectedRoomId={selectedRoomId}
                onSelectRoom={(id) => setSelectedRoomId(id)}
              />
            </div>
          )}
        </main>

        {/* Right Inspector Sidebar */}
        <div className="w-[360px] shrink-0 xl:w-[400px]">
          <InspectorPanel
            runDetail={runDetail}
            visibleEvents={snapshot.visibleEvents}
            roomMetrics={snapshot.roomMetrics}
            tier2CachedAgentsByRound={snapshot.tier2CachedAgentsByRound}
            selectedRoomId={selectedRoomId}
            onClearRoomFilter={() => setSelectedRoomId(null)}
          />
        </div>
      </div>

      {/* Bottom Time-Travel Replay Scrubber */}
      <ReplayTimelineBar
        totalEvents={session.events.length}
        replayIndex={session.replayIndex}
        isPlaying={session.isPlayingReplay}
        currentEvent={snapshot.currentEvent}
        onChangeIndex={(idx) => session.setReplayIndex(idx)}
        onTogglePlay={session.togglePlayReplay}
        onStep={session.stepReplay}
        onReturnToLive={session.returnToLive}
      />

      {/* New Run Modal */}
      <NewRunModal
        open={newRunOpen}
        submitting={session.submittingAction}
        onClose={() => setNewRunOpen(false)}
        onSubmit={async (payload) => {
          const created = await session.startNewRun(payload);
          if (created) {
            setNewRunOpen(false);
            setSelectedRoomId(null);
          }
        }}
      />

      {/* HITL Escalation Modal */}
      {activeEscalation && (
        <HitlEscalationModal
          key={activeEscalation.escalation_id}
          open={showEscalationModal}
          escalation={activeEscalation}
          submitting={session.submittingAction}
          onClose={() => setEscalationModalOpen(false)}
          onResolve={async (payload) => {
            const ok = await session.submitEscalationResolution(payload);
            if (ok) {
              setEscalationModalOpen(false);
            }
          }}
        />
      )}
    </div>
  );
}
