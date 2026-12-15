"use client";

import { useState } from "react";
import { CheckCircle2, FileCheck2, XCircle } from "lucide-react";
import type { ApproveRunRequest } from "@/lib/types";

interface ApprovalBarProps {
  artifactCount: number;
  submitting: boolean;
  onApprove: (payload: ApproveRunRequest) => Promise<void>;
}

export function ApprovalBar({
  artifactCount,
  submitting,
  onApprove,
}: ApprovalBarProps) {
  const [reviewerName, setReviewerName] = useState("Trưởng phòng NCKH");
  const [notes, setNotes] = useState("");

  const handleDecision = async (approved: boolean) => {
    await onApprove({
      approved,
      decided_by: reviewerName.trim() || "human_reviewer",
      reviewer_name: reviewerName.trim() || undefined,
      notes: notes.trim() || undefined,
    });
  };

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-amber-300 bg-amber-50 px-4 py-2.5">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-amber-200/80 text-amber-900">
          <FileCheck2 className="h-4 w-4" />
        </div>
        <div className="text-xs">
          <div className="font-bold text-amber-950">
            Cổng Duyệt Cuối (HITL) — {artifactCount} tệp đang ở trạng thái Bản nháp (`approved=False`)
          </div>
          <div className="text-[11px] text-amber-800">
            Mở tab <strong>Sản phẩm</strong> bên phải để xem/tải tệp thật trước khi xác nhận lưu vào Kho kết quả.
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <input
          type="text"
          value={reviewerName}
          onChange={(e) => setReviewerName(e.target.value)}
          placeholder="Người duyệt"
          className="w-36 rounded-lg border border-amber-300 bg-white px-2.5 py-1.5 text-xs text-studio-ink"
        />
        <input
          type="text"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Ghi chú phê duyệt (tùy chọn)"
          className="w-48 rounded-lg border border-amber-300 bg-white px-2.5 py-1.5 text-xs text-studio-ink"
        />
        <button
          type="button"
          disabled={submitting}
          onClick={() => void handleDecision(false)}
          className="inline-flex items-center gap-1 rounded-lg border border-red-300 bg-white px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
        >
          <XCircle className="h-3.5 w-3.5" />
          Từ chối
        </button>
        <button
          type="button"
          disabled={submitting}
          onClick={() => void handleDecision(true)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition hover:bg-emerald-700 disabled:opacity-50"
        >
          <CheckCircle2 className="h-3.5 w-3.5" />
          {submitting ? "Đang lưu kho..." : "Phê duyệt & Lưu Kho"}
        </button>
      </div>
    </div>
  );
}
