"use client";

import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Download,
  ExternalLink,
  FileSpreadsheet,
  FileText,
  Hash,
  History,
  Image as ImageIcon,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import { getArtifactDownloadUrl } from "@/lib/api";
import {
  ROOM_CATALOG,
  ROOM_STATUS_STYLE,
  formatDateVi,
  formatVnd,
} from "@/lib/roomCatalog";
import type {
  DepartmentArtifact,
  RoomId,
  RoomMetricsSnapshot,
  RunDetailResponse,
  TelemetryEvent,
} from "@/lib/types";

interface InspectorPanelProps {
  runDetail: RunDetailResponse | null;
  visibleEvents: TelemetryEvent[];
  roomMetrics: Record<RoomId, RoomMetricsSnapshot>;
  tier2CachedAgentsByRound: Record<number, string[]>;
  selectedRoomId: RoomId | null;
  onClearRoomFilter: () => void;
}

type InspectorTab = "overview" | "review" | "artifacts";

function ArtifactIcon({ mimeType, filename }: { mimeType: string; filename: string }) {
  const lower = filename.toLowerCase();
  if (mimeType.startsWith("image/") || lower.endsWith(".png")) {
    return <ImageIcon className="h-4 w-4 text-violet-600" />;
  }
  if (lower.endsWith(".xlsx")) {
    return <FileSpreadsheet className="h-4 w-4 text-emerald-600" />;
  }
  return <FileText className="h-4 w-4 text-blue-600" />;
}

export function InspectorPanel({
  runDetail,
  visibleEvents,
  roomMetrics,
  tier2CachedAgentsByRound,
  selectedRoomId,
  onClearRoomFilter,
}: InspectorPanelProps) {
  const [activeTab, setActiveTab] = useState<InspectorTab>("overview");
  const [showSuperseded, setShowSuperseded] = useState(false);
  const [previewImageUrl, setPreviewImageUrl] = useState<string | null>(null);
  const [previewImageTitle, setPreviewImageTitle] = useState<string>("");

  const activeArtifacts: DepartmentArtifact[] =
    runDetail?.active_artifacts && runDetail.active_artifacts.length > 0
      ? runDetail.active_artifacts
      : (runDetail?.artifacts ?? []).filter((a) => a.is_latest !== false);

  const historyArtifacts: DepartmentArtifact[] =
    runDetail?.artifact_history ??
    (runDetail?.artifacts ?? []).filter((a) => a.is_latest === false);

  const filteredEvents = selectedRoomId
    ? visibleEvents.filter(
        (ev) => ev.room_id === selectedRoomId || ev.target_room_id === selectedRoomId
      )
    : visibleEvents;

  const selectedRoomInfo = selectedRoomId ? ROOM_CATALOG[selectedRoomId] : null;
  const selectedRoomMetric = selectedRoomId ? roomMetrics[selectedRoomId] : null;

  return (
    <aside className="flex h-full w-full flex-col border-l border-studio-border bg-white">
      {/* Tabs Header */}
      <div className="flex items-center border-b border-studio-border px-2 pt-2">
        {(
          [
            { id: "overview", label: "Tổng quan" },
            {
              id: "review",
              label: `Kiểm duyệt (${runDetail?.review_reports.length ?? 0})`,
            },
            {
              id: "artifacts",
              label: `Sản phẩm (${activeArtifacts.length})`,
            },
          ] as { id: InspectorTab; label: string }[]
        ).map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={[
              "flex-1 border-b-2 px-2 py-2 text-xs font-semibold transition",
              activeTab === tab.id
                ? "border-studio-accent text-studio-accent"
                : "border-transparent text-studio-muted hover:text-studio-ink",
            ].join(" ")}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Selected Room Context Banner */}
      {selectedRoomInfo && selectedRoomMetric && (
        <div className="border-b border-blue-100 bg-blue-50/60 px-3.5 py-2.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <span
                style={{
                  backgroundColor: ROOM_STATUS_STYLE[selectedRoomMetric.status].hex,
                }}
                className="h-2 w-2 rounded-full shrink-0"
              />
              <span className="text-xs font-semibold text-studio-ink">
                Đang lọc: {selectedRoomInfo.labelVi}
              </span>
            </div>
            <button
              type="button"
              onClick={onClearRoomFilter}
              className="rounded p-0.5 text-slate-500 hover:bg-blue-100 hover:text-studio-ink"
              title="Bỏ lọc phòng"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="mt-1 flex flex-wrap gap-2 font-mono text-[10px] text-slate-600">
            <span>
              Model: <strong>{selectedRoomMetric.resolvedModel ?? "—"}</strong>
            </span>
            <span>
              Tokens:{" "}
              <strong>
                {(
                  selectedRoomMetric.inputTokens + selectedRoomMetric.outputTokens
                ).toLocaleString("vi-VN")}
              </strong>
            </span>
            {selectedRoomMetric.latencyMs > 0 && (
              <span>
                Infer: <strong>{Math.round(selectedRoomMetric.latencyMs)}ms</strong>
              </span>
            )}
            {selectedRoomMetric.queueWaitMs > 0 && (
              <span>
                Queue: <strong>{Math.round(selectedRoomMetric.queueWaitMs)}ms</strong>
              </span>
            )}
          </div>
        </div>
      )}

      {/* Scrollable Body */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-4">
        {/* TAB 1: OVERVIEW */}
        {activeTab === "overview" && (
          <>
            {/* EventBrief Card */}
            <section className="rounded-xl border border-studio-border bg-slate-50/70 p-3">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold text-studio-ink">
                  Hồ sơ gốc EventBrief
                </h3>
                {runDetail?.event_brief?.brief_hash && (
                  <span
                    className="inline-flex items-center gap-1 rounded bg-white border border-slate-200 px-1.5 py-0.5 font-mono text-[10px] text-slate-600"
                    title={runDetail.event_brief.brief_hash}
                  >
                    <Hash className="h-2.5 w-2.5" />
                    {runDetail.event_brief.brief_hash.slice(0, 10)}
                  </span>
                )}
              </div>

              {runDetail?.event_brief ? (
                <dl className="space-y-1.5 text-xs">
                  <div>
                    <dt className="text-[10px] uppercase tracking-wide text-studio-muted">
                      Tên sự kiện / Nhiệm vụ
                    </dt>
                    <dd className="font-semibold text-studio-ink">
                      {runDetail.event_brief.title}
                    </dd>
                  </div>
                  <div className="grid grid-cols-2 gap-2 pt-1">
                    <div>
                      <dt className="text-[10px] text-studio-muted">Đơn vị tổ chức</dt>
                      <dd className="font-medium text-studio-ink">
                        {runDetail.event_brief.organization_unit}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[10px] text-studio-muted">Ngày &amp; Giờ</dt>
                      <dd className="font-mono text-[11px] text-studio-ink">
                        {formatDateVi(runDetail.event_brief.event_date)}
                        {runDetail.event_brief.event_time
                          ? ` • ${runDetail.event_brief.event_time}`
                          : ""}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[10px] text-studio-muted">Địa điểm</dt>
                      <dd className="font-medium text-studio-ink">
                        {runDetail.event_brief.location ?? "Chưa xác định"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[10px] text-studio-muted">Trần kinh phí</dt>
                      <dd className="font-mono text-[11px] font-semibold text-studio-gold">
                        {formatVnd(runDetail.event_brief.budget_vnd)}
                      </dd>
                    </div>
                  </div>
                </dl>
              ) : (
                <p className="text-xs text-studio-muted">
                  Chưa có checkpoint EventBrief trong phiên này (hoặc AI Điều phối đang trích xuất).
                </p>
              )}
            </section>

            {/* RoutingPlan Card */}
            {runDetail?.routing_plan && (
              <section className="rounded-xl border border-studio-border bg-white p-3">
                <h3 className="mb-2 text-xs font-semibold text-studio-ink">
                  Kế hoạch Định tuyến (RoutingPlan)
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  {runDetail.routing_plan.selected_agents.map((ag) => (
                    <span
                      key={ag}
                      className="rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700"
                    >
                      ✓ {ROOM_CATALOG[ag]?.shortVi ?? ag}
                    </span>
                  ))}
                  {runDetail.routing_plan.skipped_agents.map((ag) => (
                    <span
                      key={ag}
                      className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] text-slate-400 line-through"
                    >
                      {ROOM_CATALOG[ag]?.shortVi ?? ag}
                    </span>
                  ))}
                </div>
                {runDetail.routing_plan.rationale && (
                  <p className="mt-2 text-[11px] leading-relaxed text-studio-muted">
                    {runDetail.routing_plan.rationale}
                  </p>
                )}
              </section>
            )}

            {/* Telemetry Event Log */}
            <section>
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold text-studio-ink">
                  Nhật ký sự kiện ({filteredEvents.length})
                </h3>
                <span className="text-[10px] text-studio-muted">Mới nhất ở trên</span>
              </div>

              {filteredEvents.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-xs text-studio-muted">
                  Chưa có sự kiện nào được ghi nhận.
                </div>
              ) : (
                <div className="space-y-1.5">
                  {[...filteredEvents].reverse().slice(0, 40).map((ev) => {
                    const st = ROOM_STATUS_STYLE[ev.status] ?? ROOM_STATUS_STYLE.idle;
                    return (
                      <div
                        key={ev.event_id}
                        className="rounded-lg border border-slate-200/80 bg-white p-2.5 text-[11px]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-studio-ink">
                            {ROOM_CATALOG[ev.room_id]?.shortVi ?? ev.room_id}
                            {ev.target_room_id
                              ? ` → ${ROOM_CATALOG[ev.target_room_id]?.shortVi ?? ev.target_room_id}`
                              : ""}
                          </span>
                          <span
                            className={`rounded-full border px-1.5 py-0.2 text-[9px] font-medium ${st.bgClass} ${st.textClass} ${st.borderClass}`}
                          >
                            {st.labelVi}
                          </span>
                        </div>
                        <p className="mt-1 text-slate-600 leading-snug">{ev.message}</p>
                        {(ev.input_tokens > 0 || ev.latency_ms > 0) && (
                          <div className="mt-1 flex flex-wrap gap-2 font-mono text-[10px] text-slate-400">
                            {ev.resolved_model && <span>{ev.resolved_model}</span>}
                            {ev.input_tokens + ev.output_tokens > 0 && (
                              <span>
                                {(ev.input_tokens + ev.output_tokens).toLocaleString("vi-VN")} tok
                              </span>
                            )}
                            {ev.latency_ms > 0 && <span>{Math.round(ev.latency_ms)}ms</span>}
                            {Number(ev.metadata?.queue_wait_ms ?? 0) > 0 && (
                              <span>
                                queue {Math.round(Number(ev.metadata.queue_wait_ms))}ms
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </>
        )}

        {/* TAB 2: TWO-TIER REVIEW */}
        {activeTab === "review" && (
          <div className="space-y-3">
            {!runDetail || runDetail.review_reports.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-studio-muted">
                Chưa có báo cáo Kiểm duyệt 2 tầng cho phiên chạy này.
              </div>
            ) : (
              runDetail.review_reports.map((report) => {
                const cachedAgents = tier2CachedAgentsByRound[report.round_index] ?? [];
                return (
                  <div
                    key={report.report_id}
                    className="rounded-xl border border-studio-border bg-white p-3 shadow-2xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5">
                        {report.status === "PASS" ? (
                          <ShieldCheck className="h-4 w-4 text-emerald-600" />
                        ) : (
                          <ShieldAlert className="h-4 w-4 text-red-600" />
                        )}
                        <span className="text-xs font-semibold text-studio-ink">
                          Vòng Kiểm duyệt #{report.round_index}
                        </span>
                      </div>
                      <span
                        className={[
                          "rounded-full px-2 py-0.5 font-mono text-[10px] font-bold",
                          report.status === "PASS"
                            ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                            : "bg-red-50 text-red-700 border border-red-200",
                        ].join(" ")}
                      >
                        {report.status}
                      </span>
                    </div>

                    <p className="mt-1.5 text-[11px] text-slate-600">{report.summary}</p>

                    {/* Tier 2 Optimization Badges */}
                    {(report.tier2_skipped_agents.length > 0 || cachedAgents.length > 0) && (
                      <div className="mt-2 flex flex-wrap gap-1.5 text-[10px]">
                        {report.tier2_skipped_agents.length > 0 && (
                          <span className="rounded bg-amber-50 border border-amber-200 px-1.5 py-0.5 text-amber-800">
                            Short-circuit Tầng 2:{" "}
                            {report.tier2_skipped_agents.join(", ")}
                          </span>
                        )}
                        {cachedAgents.length > 0 && (
                          <span className="rounded bg-blue-50 border border-blue-200 px-1.5 py-0.5 text-blue-700">
                            Cache Tầng 2 (0 token): {cachedAgents.join(", ")}
                          </span>
                        )}
                      </div>
                    )}

                    {/* Issues List */}
                    {report.issues.length > 0 ? (
                      <div className="mt-2.5 space-y-2">
                        {report.issues.map((issue, idx) => (
                          <div
                            key={`${issue.error_signature}-${idx}`}
                            className={[
                              "rounded-lg border p-2.5 text-[11px]",
                              issue.severity === "CRITICAL"
                                ? "border-red-200 bg-red-50/50"
                                : "border-amber-200 bg-amber-50/40",
                            ].join(" ")}
                          >
                            <div className="flex flex-wrap items-center justify-between gap-1">
                              <span className="font-semibold text-studio-ink">
                                {ROOM_CATALOG[issue.target_agent]?.shortVi ??
                                  issue.target_agent}{" "}
                                • {issue.field}
                              </span>
                              <div className="flex items-center gap-1">
                                <span
                                  className={[
                                    "rounded px-1.5 py-0.2 font-mono text-[9px] font-bold",
                                    issue.severity === "CRITICAL"
                                      ? "bg-red-600 text-white"
                                      : "bg-amber-200 text-amber-900",
                                  ].join(" ")}
                                >
                                  {issue.severity}
                                </span>
                                <span className="rounded bg-white border border-slate-200 px-1.5 py-0.2 font-mono text-[9px] text-slate-600">
                                  {issue.source_layer === "PYTHON_DETERMINISTIC"
                                    ? "Tầng 1 (Python)"
                                    : "Tầng 2 (LLM)"}
                                </span>
                              </div>
                            </div>
                            <p className="mt-1 text-slate-700">{issue.message}</p>
                            {(issue.expected || issue.actual) && (
                              <div className="mt-1 grid grid-cols-2 gap-1 font-mono text-[10px]">
                                {issue.expected && (
                                  <div className="rounded bg-white/80 px-1.5 py-0.5 text-emerald-700">
                                    Kỳ vọng: {issue.expected}
                                  </div>
                                )}
                                {issue.actual && (
                                  <div className="rounded bg-white/80 px-1.5 py-0.5 text-red-700">
                                    Thực tế: {issue.actual}
                                  </div>
                                )}
                              </div>
                            )}
                            {issue.instruction && (
                              <div className="mt-1.5 rounded bg-white px-2 py-1 text-[10px] text-studio-ink border border-slate-200">
                                <strong>Chỉ dẫn sửa:</strong> {issue.instruction}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="mt-2 flex items-center gap-1.5 text-[11px] text-emerald-700">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Không phát hiện lỗi nghiêm trọng nào ở vòng này.
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        )}

        {/* TAB 3: ARTIFACTS */}
        {activeTab === "artifacts" && (
          <div className="space-y-3">
            {activeArtifacts.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-studio-muted">
                Chưa có tệp đầu ra chính thức nào trong phiên chạy này.
              </div>
            ) : (
              activeArtifacts.map((art) => {
                const downloadUrl = getArtifactDownloadUrl(art.run_id, art.artifact_id);
                const isImage =
                  art.mime_type.startsWith("image/") ||
                  art.filename.toLowerCase().endsWith(".png");

                return (
                  <div
                    key={art.artifact_id}
                    className="rounded-xl border border-studio-border bg-white p-3 shadow-2xs"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-2 min-w-0">
                        <div className="mt-0.5 rounded-lg bg-slate-100 p-1.5 shrink-0">
                          <ArtifactIcon mimeType={art.mime_type} filename={art.filename} />
                        </div>
                        <div className="min-w-0">
                          <div className="truncate text-xs font-semibold text-studio-ink">
                            {art.filename}
                          </div>
                          <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px] text-studio-muted">
                            <span>{ROOM_CATALOG[art.producer_agent]?.shortVi}</span>
                            <span>•</span>
                            <span className="font-mono">v{art.version}</span>
                            {art.checksum_sha256 && (
                              <>
                                <span>•</span>
                                <span className="font-mono">
                                  sha:{art.checksum_sha256.slice(0, 8)}
                                </span>
                              </>
                            )}
                          </div>
                        </div>
                      </div>
                      <span
                        className={[
                          "rounded-full border px-2 py-0.5 text-[10px] font-semibold shrink-0",
                          art.approved
                            ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                            : "border-amber-200 bg-amber-50 text-amber-800",
                        ].join(" ")}
                      >
                        {art.approved ? "Đã duyệt" : "Bản nháp"}
                      </span>
                    </div>

                    {/* Inline PNG Poster Preview */}
                    {isImage && (
                      <div className="mt-2.5 overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                          src={downloadUrl}
                          alt={art.filename}
                          onClick={() => {
                            setPreviewImageUrl(downloadUrl);
                            setPreviewImageTitle(art.filename);
                          }}
                          className="max-h-56 w-full cursor-zoom-in object-contain p-1.5 transition hover:opacity-95"
                        />
                      </div>
                    )}

                    <div className="mt-2.5 flex items-center gap-2">
                      <a
                        href={downloadUrl}
                        download={art.filename}
                        className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-studio-border bg-slate-50 px-2.5 py-1.5 text-[11px] font-semibold text-studio-ink transition hover:border-studio-accent hover:bg-blue-50 hover:text-studio-accent"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Tải tệp thật
                      </a>
                      {isImage && (
                        <button
                          type="button"
                          onClick={() => {
                            setPreviewImageUrl(downloadUrl);
                            setPreviewImageTitle(art.filename);
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-studio-border bg-white px-2.5 py-1.5 text-[11px] font-medium text-studio-muted hover:text-studio-ink"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                          Phóng to
                        </button>
                      )}
                    </div>
                  </div>
                );
              })
            )}

            {/* Collapsible Superseded Artifact History */}
            {historyArtifacts.length > 0 && (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-2.5">
                <button
                  type="button"
                  onClick={() => setShowSuperseded((v) => !v)}
                  className="flex w-full items-center justify-between text-xs font-semibold text-slate-600"
                >
                  <span className="inline-flex items-center gap-1.5">
                    <History className="h-3.5 w-3.5" />
                    Phiên bản cũ đã thay thế ({historyArtifacts.length})
                  </span>
                  {showSuperseded ? (
                    <ChevronDown className="h-4 w-4" />
                  ) : (
                    <ChevronRight className="h-4 w-4" />
                  )}
                </button>

                {showSuperseded && (
                  <div className="mt-2 space-y-1.5 border-t border-slate-200 pt-2">
                    {historyArtifacts.map((oldArt) => (
                      <div
                        key={oldArt.artifact_id}
                        className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5 text-[11px] text-slate-500 border border-slate-200/80"
                      >
                        <div className="min-w-0 truncate">
                          <span className="font-medium line-through">{oldArt.filename}</span>
                          <span className="ml-1.5 font-mono text-[10px]">
                            (v{oldArt.version} • superseded)
                          </span>
                        </div>
                        <a
                          href={getArtifactDownloadUrl(oldArt.run_id, oldArt.artifact_id)}
                          download={oldArt.filename}
                          className="ml-2 shrink-0 text-studio-accent hover:underline"
                        >
                          Xem
                        </a>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {runDetail?.status === "AWAITING_FINAL_APPROVAL" && (
              <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-900">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <span>
                  Tất cả tệp đang ở trạng thái <strong>Bản nháp (approved=False)</strong>. Kiểm tra tệp rồi bấm Phê duyệt ở thanh phía trên để lưu vào Kho kết quả.
                </span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Lightbox Modal for PNG Poster */}
      {previewImageUrl && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-6 backdrop-blur-xs"
          onClick={() => setPreviewImageUrl(null)}
        >
          <div
            className="relative max-h-[92vh] max-w-4xl overflow-hidden rounded-2xl bg-white p-3 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-2 flex items-center justify-between px-1">
              <span className="text-xs font-semibold text-studio-ink">
                {previewImageTitle}
              </span>
              <button
                type="button"
                onClick={() => setPreviewImageUrl(null)}
                className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-studio-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={previewImageUrl}
              alt={previewImageTitle}
              className="max-h-[82vh] w-auto rounded-lg object-contain"
            />
          </div>
        </div>
      )}
    </aside>
  );
}
