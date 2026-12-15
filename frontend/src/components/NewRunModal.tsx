"use client";

import { useState } from "react";
import { Play, Sparkles, SlidersHorizontal, X } from "lucide-react";
import type { CreateRunRequest, ExperimentMode, Language } from "@/lib/types";

interface NewRunModalProps {
  open: boolean;
  submitting: boolean;
  onClose: () => void;
  onSubmit: (payload: CreateRunRequest) => Promise<void>;
}

const DEMO_POSTER_PROMPT =
  "Chỉ thiết kế poster truyền thông cho Hội thảo Khoa học Ứng dụng Trí tuệ nhân tạo trong Giáo dục 2026 do Trường Đại học Lạc Hồng tổ chức ngày 15/05/2026 từ 08:00 đến 11:30 tại Hội trường A301, dự kiến 120 đại biểu. Không cần lập kế hoạch hay dự toán.";

const DEMO_CONFERENCE_PROMPT =
  "Lập trọn bộ Kế hoạch tổ chức, Bảng dự toán kinh phí (ngân sách tối đa 25.000.000 VNĐ) và Poster truyền thông cho Hội thảo Nghiên cứu Khoa học Ứng dụng AI trong Quản trị Đại học 2026 do Phòng Nghiên cứu Khoa học — Trường Đại học Lạc Hồng tổ chức ngày 15/05/2026 từ 08:00 đến 11:30 tại Hội trường A301, quy mô 120 đại biểu.";

const EXPERIMENT_MODES: { value: ExperimentMode; label: string; desc: string }[] = [
  {
    value: "E_multi_full",
    label: "Config E — Multi-Agent Full (Khuyến nghị)",
    desc: "Định tuyến chọn lọc + Kiểm duyệt 2 tầng + Mạch ngắt chống lặp",
  },
  {
    value: "D_multi_static",
    label: "Config D — Multi-Agent Tĩnh (Ablation)",
    desc: "Gọi toàn bộ phòng chuyên môn, tắt định tuyến chọn lọc",
  },
  {
    value: "C_single_rag_tools",
    label: "Config C — Single + RAG + Tools",
    desc: "Chế độ đối chứng thực nghiệm nghiên cứu",
  },
];

export function NewRunModal({
  open,
  submitting,
  onClose,
  onSubmit,
}: NewRunModalProps) {
  const [userRequest, setUserRequest] = useState(DEMO_CONFERENCE_PROMPT);
  const [language, setLanguage] = useState<Language>("vi");
  const [mode, setMode] = useState<ExperimentMode>("E_multi_full");
  const [enableRouting, setEnableRouting] = useState(true);
  const [enablePythonValidator, setEnablePythonValidator] = useState(true);
  const [enableReviewer, setEnableReviewer] = useState(true);
  const [enableLoopGuard, setEnableLoopGuard] = useState(true);
  const [maxCostUsd, setMaxCostUsd] = useState("2.0");
  const [showAdvanced, setShowAdvanced] = useState(false);

  if (!open) return null;

  const handleModeChange = (nextMode: ExperimentMode) => {
    setMode(nextMode);
    if (nextMode === "D_multi_static") {
      setEnableRouting(false);
    } else if (nextMode === "E_multi_full") {
      setEnableRouting(true);
      setEnablePythonValidator(true);
      setEnableReviewer(true);
      setEnableLoopGuard(true);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!userRequest.trim()) return;
    const parsedCost = Number(maxCostUsd);
    await onSubmit({
      user_request: userRequest.trim(),
      language,
      experiment_config: {
        mode,
        enable_routing: enableRouting,
        enable_python_validator: enablePythonValidator,
        enable_reviewer: enableReviewer,
        enable_loop_guard: enableLoopGuard,
        max_cost_usd: Number.isFinite(parsedCost) && parsedCost > 0 ? parsedCost : 2.0,
      },
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-xs">
      <div className="w-full max-w-2xl rounded-2xl border border-studio-border bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-studio-border px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-studio-ink">
              Khởi tạo Phiên Làm việc Văn phòng AI
            </h2>
            <p className="text-xs text-studio-muted">
              Yêu cầu sẽ đi qua AI Điều phối → Các phòng chuyên môn song song → Kiểm duyệt 2 tầng
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-studio-ink"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5">
          {/* 1-Click Demo Presets */}
          <div>
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-studio-ink">
              <Sparkles className="h-3.5 w-3.5 text-studio-gold" />
              <span>Mẫu trình diễn 1-click (Demo Giảng viên)</span>
            </div>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <button
                type="button"
                onClick={() => {
                  setUserRequest(DEMO_POSTER_PROMPT);
                  setLanguage("vi");
                  handleModeChange("E_multi_full");
                }}
                className="rounded-xl border border-studio-border bg-slate-50 px-3.5 py-2.5 text-left transition hover:border-studio-accent hover:bg-blue-50/50"
              >
                <div className="text-xs font-semibold text-studio-ink">
                  Demo Nhanh — Chỉ làm Poster
                </div>
                <div className="mt-0.5 text-[11px] text-studio-muted">
                  Chứng minh định tuyến chọn lọc: chỉ chạy Phòng Thiết kế, 12 phòng còn lại bỏ qua.
                </div>
              </button>
              <button
                type="button"
                onClick={() => {
                  setUserRequest(DEMO_CONFERENCE_PROMPT);
                  setLanguage("vi");
                  handleModeChange("E_multi_full");
                }}
                className="rounded-xl border border-studio-border bg-slate-50 px-3.5 py-2.5 text-left transition hover:border-studio-accent hover:bg-blue-50/50"
              >
                <div className="text-xs font-semibold text-studio-ink">
                  Demo Trọn Gói — Hội thảo NCKH 2026
                </div>
                <div className="mt-0.5 text-[11px] text-studio-muted">
                  Chạy song song Văn bản + Tài chính + Thiết kế, Kiểm duyệt 2 tầng &amp; tự sửa lỗi.
                </div>
              </button>
            </div>
          </div>

          {/* Prompt textarea */}
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-studio-ink">
              Mô tả yêu cầu công việc
            </label>
            <textarea
              rows={4}
              required
              value={userRequest}
              onChange={(e) => setUserRequest(e.target.value)}
              placeholder="Nhập yêu cầu tổ chức sự kiện, lập dự toán, thiết kế poster..."
              className="w-full rounded-xl border border-studio-border bg-white px-3.5 py-2.5 text-sm text-studio-ink outline-none transition focus:border-studio-accent focus:ring-2 focus:ring-blue-100"
            />
          </div>

          {/* Language & Experiment Mode */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-studio-ink">
                Ngôn ngữ văn bản
              </label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value as Language)}
                className="w-full rounded-xl border border-studio-border bg-white px-3 py-2 text-xs font-medium text-studio-ink outline-none focus:border-studio-accent"
              >
                <option value="vi">Tiếng Việt (vi)</option>
                <option value="en">Tiếng Anh (en)</option>
              </select>
            </div>

            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-studio-ink">
                Chế độ cấu hình thực nghiệm (ExperimentMode)
              </label>
              <select
                value={mode}
                onChange={(e) => handleModeChange(e.target.value as ExperimentMode)}
                className="w-full rounded-xl border border-studio-border bg-white px-3 py-2 text-xs font-medium text-studio-ink outline-none focus:border-studio-accent"
              >
                {EXPERIMENT_MODES.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Advanced Ablation Toggles */}
          <div className="rounded-xl border border-studio-border bg-slate-50/70 p-3">
            <button
              type="button"
              onClick={() => setShowAdvanced((v) => !v)}
              className="flex w-full items-center justify-between text-xs font-semibold text-studio-ink"
            >
              <span className="inline-flex items-center gap-1.5">
                <SlidersHorizontal className="h-3.5 w-3.5 text-studio-muted" />
                Tham số Ablation &amp; Trần chi phí (max_cost_usd)
              </span>
              <span className="text-[11px] font-normal text-studio-accent">
                {showAdvanced ? "Thu gọn" : "Mở rộng"}
              </span>
            </button>

            {showAdvanced && (
              <div className="mt-3 space-y-3 border-t border-slate-200 pt-3">
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <label className="flex items-center gap-2 text-studio-ink">
                    <input
                      type="checkbox"
                      checked={enableRouting}
                      onChange={(e) => setEnableRouting(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    Bật Định tuyến chọn lọc
                  </label>
                  <label className="flex items-center gap-2 text-studio-ink">
                    <input
                      type="checkbox"
                      checked={enablePythonValidator}
                      onChange={(e) => setEnablePythonValidator(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    Bật Kiểm toán Tầng 1 (Python)
                  </label>
                  <label className="flex items-center gap-2 text-studio-ink">
                    <input
                      type="checkbox"
                      checked={enableReviewer}
                      onChange={(e) => setEnableReviewer(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    Bật Phòng Kiểm duyệt (Tầng 2)
                  </label>
                  <label className="flex items-center gap-2 text-studio-ink">
                    <input
                      type="checkbox"
                      checked={enableLoopGuard}
                      onChange={(e) => setEnableLoopGuard(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    Bật Mạch ngắt chống vòng lặp
                  </label>
                </div>

                <div className="flex items-center justify-between gap-3">
                  <label className="text-xs font-medium text-studio-ink">
                    Trần ngân sách API tối đa (USD / phiên):
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    min="0.0001"
                    max="20"
                    value={maxCostUsd}
                    onChange={(e) => setMaxCostUsd(e.target.value)}
                    className="w-28 rounded-lg border border-studio-border bg-white px-2.5 py-1 text-right font-mono text-xs text-studio-ink"
                  />
                </div>
              </div>
            )}
          </div>

          {/* Footer actions */}
          <div className="flex items-center justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-studio-border bg-white px-4 py-2 text-xs font-semibold text-studio-muted hover:bg-slate-50"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={submitting || !userRequest.trim()}
              className="inline-flex items-center gap-2 rounded-xl bg-studio-accent px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-blue-800 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {submitting ? "Đang gửi yêu cầu..." : "Bắt đầu chạy phiên mới"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
