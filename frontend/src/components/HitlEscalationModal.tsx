"use client";

import { useState } from "react";
import { AlertTriangle, Check, ShieldAlert, X } from "lucide-react";
import { ROOM_CATALOG } from "@/lib/roomCatalog";
import type { EscalationRequest, HumanResolutionPayload } from "@/lib/types";

interface HitlEscalationModalProps {
  open: boolean;
  escalation: EscalationRequest;
  submitting: boolean;
  onClose: () => void;
  onResolve: (payload: HumanResolutionPayload) => Promise<void>;
}

const REASON_LABELS: Record<EscalationRequest["reason"], string> = {
  max_retries_reached: "Đạt giới hạn vòng tự sửa lỗi",
  oscillation_detected: "Phát hiện dao động lặp lỗi (Oscillation)",
  non_converging_errors: "Số lượng lỗi không giảm sau vòng sửa",
  budget_exceeded: "Vượt trần ngân sách chi phí API (max_cost_usd)",
  unresolvable_conflict: "Xung đột định mức/yêu cầu không thể tự giải quyết",
};

export function HitlEscalationModal({
  open,
  escalation,
  submitting,
  onClose,
  onResolve,
}: HitlEscalationModalProps) {
  const [selectedOptionId, setSelectedOptionId] = useState<string>(
    escalation.options[0]?.option_id ?? ""
  );
  const [decidedBy, setDecidedBy] = useState("Cán bộ Nghiên cứu Khoa học");
  const [notes, setNotes] = useState("");
  const [overrideBudget, setOverrideBudget] = useState("");

  if (!open) return null;

  const selectedOption = escalation.options.find(
    (opt) => opt.option_id === selectedOptionId
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedOptionId) return;

    const briefOverrides: Record<string, unknown> = {};
    if (selectedOption?.action_type === "override_brief" && overrideBudget.trim()) {
      const parsed = Number(overrideBudget.replace(/[^0-9.]/g, ""));
      if (Number.isFinite(parsed) && parsed > 0) {
        briefOverrides.budget_vnd = parsed;
      }
    }

    await onResolve({
      escalation_id: escalation.escalation_id,
      run_id: escalation.run_id,
      selected_option_id: selectedOptionId,
      decided_by: decidedBy.trim() || "human_reviewer",
      brief_overrides: briefOverrides,
      notes: notes.trim() || undefined,
      approve_as_is: selectedOption?.action_type === "accept_current",
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
      <div className="w-full max-w-2xl rounded-2xl border border-red-200 bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-red-100 bg-red-50/70 px-5 py-4 rounded-t-2xl">
          <div className="flex items-start gap-2.5">
            <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-red-100 text-red-700">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-bold text-red-900">
                  Mạch Ngắt Chống Vòng Lặp — Cần Quyết định Con người (HITL)
                </h2>
              </div>
              <p className="mt-0.5 text-xs text-red-700">
                Lý do: <strong>{REASON_LABELS[escalation.reason] ?? escalation.reason}</strong>
                {escalation.triggered_by_agent
                  ? ` • Phòng kích hoạt: ${
                      ROOM_CATALOG[escalation.triggered_by_agent]?.labelVi ??
                      escalation.triggered_by_agent
                    }`
                  : ""}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-red-400 hover:bg-red-100 hover:text-red-800"
            title="Thu nhỏ để xem phòng/tệp"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5">
          {/* Summary */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-studio-ink leading-relaxed">
            {escalation.summary}
          </div>

          {/* Blocking Issues */}
          {escalation.blocking_issues.length > 0 && (
            <div>
              <h3 className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-red-800">
                <AlertTriangle className="h-3.5 w-3.5" />
                Lỗi nghiêm trọng đang chặn ({escalation.blocking_issues.length})
              </h3>
              <div className="max-h-36 space-y-1.5 overflow-y-auto pr-1">
                {escalation.blocking_issues.map((issue, idx) => (
                  <div
                    key={`${issue.error_signature}-${idx}`}
                    className="rounded-lg border border-red-200 bg-red-50/40 px-3 py-2 text-[11px]"
                  >
                    <div className="font-semibold text-red-900">
                      {ROOM_CATALOG[issue.target_agent]?.shortVi ?? issue.target_agent} •{" "}
                      <span className="font-mono">{issue.rule_code}</span>
                    </div>
                    <div className="mt-0.5 text-slate-700">{issue.message}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Resolution Options */}
          <div>
            <h3 className="mb-2 text-xs font-semibold text-studio-ink">
              Chọn phương án xử lý để mở khóa đồ thị LangGraph:
            </h3>
            <div className="space-y-2">
              {escalation.options.map((opt) => {
                const checked = selectedOptionId === opt.option_id;
                return (
                  <label
                    key={opt.option_id}
                    className={[
                      "flex cursor-pointer items-start gap-2.5 rounded-xl border p-3 transition",
                      checked
                        ? "border-studio-accent bg-blue-50/60 ring-1 ring-studio-accent"
                        : "border-studio-border bg-white hover:bg-slate-50",
                    ].join(" ")}
                  >
                    <input
                      type="radio"
                      name="escalation_option"
                      value={opt.option_id}
                      checked={checked}
                      onChange={() => setSelectedOptionId(opt.option_id)}
                      className="mt-0.5"
                    />
                    <div className="text-xs">
                      <div className="font-semibold text-studio-ink">{opt.label}</div>
                      <div className="mt-0.5 text-[11px] text-studio-muted">
                        {opt.description}
                      </div>
                    </div>
                  </label>
                );
              })}
            </div>
          </div>

          {selectedOption?.action_type === "override_brief" && (
            <div>
              <label className="mb-1 block text-xs font-semibold text-studio-ink">
                Trần ngân sách mới (VNĐ — tùy chọn nếu muốn nới ngân sách EventBrief):
              </label>
              <input
                type="text"
                value={overrideBudget}
                onChange={(e) => setOverrideBudget(e.target.value)}
                placeholder="Ví dụ: 30000000"
                className="w-full rounded-xl border border-studio-border px-3 py-2 font-mono text-xs text-studio-ink"
              />
            </div>
          )}

          {/* Reviewer & Notes */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-studio-ink">
                Người quyết định
              </label>
              <input
                type="text"
                value={decidedBy}
                onChange={(e) => setDecidedBy(e.target.value)}
                className="w-full rounded-xl border border-studio-border px-3 py-2 text-xs text-studio-ink"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-studio-ink">
                Ghi chú / Hướng dẫn bổ sung
              </label>
              <input
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Nhập ghi chú xử lý..."
                className="w-full rounded-xl border border-studio-border px-3 py-2 text-xs text-studio-ink"
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-studio-border bg-white px-4 py-2 text-xs font-semibold text-studio-muted hover:bg-slate-50"
            >
              Xem lại báo cáo trước
            </button>
            <button
              type="submit"
              disabled={submitting || !selectedOptionId}
              className="inline-flex items-center gap-1.5 rounded-xl bg-red-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-red-700 disabled:opacity-50"
            >
              <Check className="h-4 w-4" />
              {submitting ? "Đang gửi quyết định..." : "Xác nhận & Tiếp tục luồng"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
