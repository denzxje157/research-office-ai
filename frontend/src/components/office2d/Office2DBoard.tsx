"use client";

import { ArrowRight, Cpu, Database, Layers, ShieldCheck } from "lucide-react";
import { ALL_ROOM_IDS, ROOM_CATALOG, ROOM_STATUS_STYLE } from "@/lib/roomCatalog";
import type {
  ActiveDataPacket,
  RoomId,
  RoomMetricsSnapshot,
  RoomStatus,
} from "@/lib/types";

interface Office2DBoardProps {
  roomStatuses: Record<RoomId, RoomStatus>;
  roomMetrics: Record<RoomId, RoomMetricsSnapshot>;
  activePackets: ActiveDataPacket[];
  selectedRoomId: RoomId | null;
  onSelectRoom: (roomId: RoomId | null) => void;
}

const ZONES: {
  id: "control" | "departments" | "storage";
  title: string;
  subtitle: string;
  icon: typeof Cpu;
  rooms: RoomId[];
}[] = [
  {
    id: "control",
    title: "Khu Điều hành & Kiểm duyệt 2 Tầng",
    subtitle: "Trục trung tâm Hub-and-Spoke điều phối EventBrief và kiểm toán đầu ra",
    icon: ShieldCheck,
    rooms: ["orchestrator", "reviewer"],
  },
  {
    id: "departments",
    title: "8 Phòng Chuyên môn Thực thi",
    subtitle: "3 phòng lõi (Văn bản, Tài chính, Thiết kế) chạy song song • 5 phòng mở rộng Phase 4",
    icon: Layers,
    rooms: [
      "document",
      "finance",
      "design",
      "research",
      "competition",
      "media",
      "video",
      "spatial",
    ],
  },
  {
    id: "storage",
    title: "3 Kho Dữ liệu Lõi & Lưu trữ",
    subtitle: "PostgreSQL + pgvector biểu mẫu, EventBrief bất biến và Kho kết quả đã duyệt",
    icon: Database,
    rooms: ["template_repo", "event_brief_store", "result_archive"],
  },
];

export function Office2DBoard({
  roomStatuses,
  roomMetrics,
  activePackets,
  selectedRoomId,
  onSelectRoom,
}: Office2DBoardProps) {
  const activeRoomsWithMetrics = ALL_ROOM_IDS.filter((id) => {
    const m = roomMetrics[id];
    return (
      m.inputTokens > 0 ||
      m.outputTokens > 0 ||
      m.latencyMs > 0 ||
      m.status !== "idle"
    );
  });

  return (
    <div className="h-full overflow-y-auto bg-studio-bg p-4 lg:p-5">
      <div className="mx-auto max-w-6xl space-y-5">
        {/* Active Data Flow Strip */}
        {activePackets.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-blue-200 bg-blue-50/75 px-3.5 py-2 text-xs text-studio-ink">
            <span className="font-semibold text-blue-800">Luồng dữ liệu hiện tại:</span>
            {activePackets.map((pkt) => (
              <span
                key={pkt.id}
                className={[
                  "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 font-medium",
                  pkt.kind === "retry"
                    ? "border-orange-300 bg-orange-50 text-orange-800"
                    : pkt.kind === "archive"
                    ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                    : "border-blue-200 bg-white text-blue-800",
                ].join(" ")}
              >
                <span>{ROOM_CATALOG[pkt.from].shortVi}</span>
                <ArrowRight className="h-3 w-3" />
                <span>{ROOM_CATALOG[pkt.to].shortVi}</span>
              </span>
            ))}
          </div>
        )}

        {/* 3 Architectural Zones */}
        {ZONES.map((zone) => {
          const Icon = zone.icon;
          return (
            <section
              key={zone.id}
              className="rounded-2xl border border-studio-border bg-white p-4 shadow-sm"
            >
              <div className="mb-3 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-studio-ink">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div>
                    <h2 className="text-sm font-semibold text-studio-ink">{zone.title}</h2>
                    <p className="text-xs text-studio-muted">{zone.subtitle}</p>
                  </div>
                </div>
              </div>

              <div
                className={[
                  "grid gap-2.5",
                  zone.id === "control"
                    ? "grid-cols-1 sm:grid-cols-2"
                    : zone.id === "storage"
                    ? "grid-cols-1 sm:grid-cols-3"
                    : "grid-cols-1 sm:grid-cols-2 lg:grid-cols-4",
                ].join(" ")}
              >
                {zone.rooms.map((roomId) => {
                  const room = ROOM_CATALOG[roomId];
                  const status = roomStatuses[roomId] ?? "idle";
                  const style = ROOM_STATUS_STYLE[status] ?? ROOM_STATUS_STYLE.idle;
                  const m = roomMetrics[roomId];
                  const isSelected = selectedRoomId === roomId;
                  const isFuture = !room.implementedInPhase3 && status === "idle";

                  return (
                    <button
                      key={roomId}
                      type="button"
                      onClick={() => onSelectRoom(isSelected ? null : roomId)}
                      className={[
                        "group flex flex-col justify-between rounded-xl border p-3 text-left transition",
                        isSelected
                          ? "border-studio-accent bg-blue-50/45 ring-2 ring-studio-accent/20"
                          : isFuture
                          ? "border-slate-200/80 bg-slate-50/60 hover:border-slate-300"
                          : "border-studio-border bg-white hover:border-slate-300 hover:bg-slate-50/60",
                      ].join(" ")}
                    >
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            <span
                              style={{ backgroundColor: style.hex }}
                              className={[
                                "h-2.5 w-2.5 rounded-full shrink-0",
                                status === "running" || status === "reviewing"
                                  ? "animate-pulse"
                                  : "",
                              ].join(" ")}
                            />
                            <span className="text-xs font-semibold text-studio-ink">
                              {room.labelVi}
                            </span>
                          </div>
                          <span
                            className={[
                              "rounded-full border px-2 py-0.5 text-[10px] font-medium shrink-0",
                              style.bgClass,
                              style.textClass,
                              style.borderClass,
                            ].join(" ")}
                          >
                            {style.labelVi}
                          </span>
                        </div>
                        <p className="mt-1.5 line-clamp-2 text-[11px] leading-relaxed text-studio-muted">
                          {m.lastMessage || room.descriptionVi}
                        </p>
                      </div>

                      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-1.5 border-t border-slate-100 pt-2 font-mono text-[10px] text-slate-600">
                        <span className="truncate max-w-[140px]" title={m.resolvedModel ?? undefined}>
                          {m.resolvedModel ?? (room.implementedInPhase3 ? "Chưa gọi LLM" : "Phase 4")}
                        </span>
                        <div className="flex items-center gap-1.5">
                          {(m.inputTokens > 0 || m.outputTokens > 0) && (
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-studio-ink">
                              {(m.inputTokens + m.outputTokens).toLocaleString("vi-VN")} tok
                            </span>
                          )}
                          {m.retryCount > 0 && (
                            <span className="rounded bg-orange-100 px-1.5 py-0.5 font-semibold text-orange-800">
                              Sửa #{m.retryCount}
                            </span>
                          )}
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </section>
          );
        })}

        {/* Detailed Audit Metrics Table */}
        <section className="rounded-2xl border border-studio-border bg-white p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-studio-ink">
                Bảng Thống kê Kiểm toán Từng Phòng (Telemetry Audit)
              </h2>
              <p className="text-xs text-studio-muted">
                Tách riêng thời gian suy luận LLM (`latency_ms`) và thời gian xếp hàng Ollama (`queue_wait_ms`)
              </p>
            </div>
            <span className="rounded-full bg-slate-100 px-2.5 py-1 font-mono text-xs text-studio-ink">
              {activeRoomsWithMetrics.length}/13 phòng có hoạt động
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-studio-border bg-slate-50 text-[11px] font-semibold text-studio-muted">
                  <th className="px-3 py-2">Phòng ban</th>
                  <th className="px-3 py-2">Trạng thái</th>
                  <th className="px-3 py-2">Mô hình thực tế</th>
                  <th className="px-3 py-2 text-right">Tokens (In / Out)</th>
                  <th className="px-3 py-2 text-right">Inference (ms)</th>
                  <th className="px-3 py-2 text-right">Queue Wait (ms)</th>
                  <th className="px-3 py-2 text-right">Vòng sửa</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {ALL_ROOM_IDS.map((roomId) => {
                  const room = ROOM_CATALOG[roomId];
                  const m = roomMetrics[roomId];
                  const style = ROOM_STATUS_STYLE[m.status] ?? ROOM_STATUS_STYLE.idle;
                  const isSelected = selectedRoomId === roomId;

                  return (
                    <tr
                      key={roomId}
                      onClick={() => onSelectRoom(isSelected ? null : roomId)}
                      className={[
                        "cursor-pointer transition hover:bg-slate-50",
                        isSelected ? "bg-blue-50/50" : "",
                      ].join(" ")}
                    >
                      <td className="px-3 py-2 font-medium text-studio-ink">
                        {room.labelVi}
                      </td>
                      <td className="px-3 py-2">
                        <span
                          className={[
                            "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium",
                            style.bgClass,
                            style.textClass,
                            style.borderClass,
                          ].join(" ")}
                        >
                          <span
                            style={{ backgroundColor: style.hex }}
                            className="h-1.5 w-1.5 rounded-full shrink-0"
                          />
                          {style.labelVi}
                        </span>
                      </td>
                      <td className="px-3 py-2 font-mono text-[11px] text-slate-600">
                        {m.resolvedModel ?? "—"}
                      </td>
                      <td className="px-3 py-2 text-right font-mono text-[11px] text-studio-ink">
                        {m.inputTokens > 0 || m.outputTokens > 0
                          ? `${m.inputTokens.toLocaleString("vi-VN")} / ${m.outputTokens.toLocaleString("vi-VN")}`
                          : "—"}
                      </td>
                      <td className="px-3 py-2 text-right font-mono text-[11px] text-studio-ink">
                        {m.latencyMs > 0 ? Math.round(m.latencyMs).toLocaleString("vi-VN") : "—"}
                      </td>
                      <td className="px-3 py-2 text-right font-mono text-[11px] text-slate-500">
                        {m.queueWaitMs > 0 ? Math.round(m.queueWaitMs).toLocaleString("vi-VN") : "0"}
                      </td>
                      <td className="px-3 py-2 text-right font-mono text-[11px]">
                        {m.retryCount > 0 ? (
                          <span className="rounded bg-orange-100 px-1.5 py-0.5 font-semibold text-orange-800">
                            {m.retryCount}
                          </span>
                        ) : (
                          <span className="text-slate-400">0</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}
