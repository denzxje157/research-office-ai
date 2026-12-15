import type { RoomCatalogEntry, RoomId, RoomStatus, WorkflowStatus } from "./types";

export const ALL_ROOM_IDS: RoomId[] = [
  "orchestrator",
  "reviewer",
  "document",
  "finance",
  "research",
  "competition",
  "design",
  "media",
  "video",
  "spatial",
  "template_repo",
  "event_brief_store",
  "result_archive",
];

/**
 * Tight-grid 13-room Isometric architectural maquette coordinates (world units).
 * Flush 21.6 x 17.6 rectangle (x: -10.1 .. +11.5, z: -7.7 .. +9.9):
 * - Row 1 (z = -5.6, d = 4.2): template_repo, orchestrator, event_brief_store
 * - Row 2 (z = -0.9, d = 4.8): document, finance, design, research
 * - Row 3 (z = +3.9, d = 4.4): media, video, spatial, competition
 * - Row 4 (z = +8.1, d = 3.6): reviewer (wide QC conveyor hall), result_archive
 */
export const ROOM_CATALOG: Record<RoomId, RoomCatalogEntry> = {
  template_repo: {
    id: "template_repo",
    labelVi: "Kho biểu mẫu",
    shortVi: "Kho biểu mẫu",
    zone: "storage",
    implementedInPhase3: true,
    position: [-7.1, 0, -5.6],
    size: [6.0, 4.2],
    descriptionVi: "PostgreSQL + pgvector quản lý mẫu Word/Excel/Poster và định mức chi.",
  },
  orchestrator: {
    id: "orchestrator",
    labelVi: "AI điều phối",
    shortVi: "AI điều phối",
    zone: "control",
    implementedInPhase3: true,
    position: [0.1, 0, -5.6],
    size: [8.0, 4.2],
    descriptionVi: "Trích xuất Hồ sơ sự kiện và định tuyến phòng ban cần thiết.",
  },
  event_brief_store: {
    id: "event_brief_store",
    labelVi: "Hồ sơ sự kiện",
    shortVi: "Hồ sơ sự kiện",
    zone: "storage",
    implementedInPhase3: true,
    position: [7.9, 0, -5.6],
    size: [7.2, 4.2],
    descriptionVi: "Nguồn chân lý duy nhất (JSON + SHA-256) bất biến toàn phiên chạy.",
  },
  document: {
    id: "document",
    labelVi: "Phòng Văn bản",
    shortVi: "Văn bản",
    zone: "departments",
    implementedInPhase3: true,
    position: [-7.6, 0, -0.9],
    size: [5.0, 4.8],
    descriptionVi: "Điền mẫu kế hoạch và tờ trình chuẩn thể thức VN qua docxtpl.",
  },
  finance: {
    id: "finance",
    labelVi: "Phòng Tài chính",
    shortVi: "Tài chính",
    zone: "departments",
    implementedInPhase3: true,
    position: [-1.9, 0, -0.9],
    size: [6.0, 4.8],
    descriptionVi: "Lập dự toán, so định mức chi với công thức Excel thật (=D*E, =SUM).",
  },
  design: {
    id: "design",
    labelVi: "Phòng Thiết kế",
    shortVi: "Thiết kế",
    zone: "departments",
    implementedInPhase3: true,
    position: [4.3, 0, -0.9],
    size: [6.0, 4.8],
    descriptionVi: "Tạo ảnh nền, dựng chữ poster PNG 2x & PDF từ Hồ sơ sự kiện.",
  },
  research: {
    id: "research",
    labelVi: "Phòng Nghiên cứu",
    shortVi: "Nghiên cứu",
    zone: "departments",
    implementedInPhase3: false,
    position: [9.5, 0, -0.9],
    size: [4.0, 4.8],
    descriptionVi: "Thuyết minh đề tài NCKH & tổng quan tài liệu (Phase 4).",
  },
  media: {
    id: "media",
    labelVi: "Phòng Media",
    shortVi: "Media",
    zone: "departments",
    implementedInPhase3: false,
    position: [-7.6, 0, 3.9],
    size: [5.0, 4.4],
    descriptionVi: "Viết bài fanpage, thông cáo báo chí & email mời (Phase 4).",
  },
  video: {
    id: "video",
    labelVi: "Phòng Video",
    shortVi: "Video",
    zone: "departments",
    implementedInPhase3: false,
    position: [-1.9, 0, 3.9],
    size: [6.0, 4.4],
    descriptionVi: "Kịch bản teaser 30s, TTS và dựng video truyền thông (Phase 4).",
  },
  spatial: {
    id: "spatial",
    labelVi: "Bố trí không gian",
    shortVi: "Bố trí không gian",
    zone: "departments",
    implementedInPhase3: false,
    position: [4.3, 0, 3.9],
    size: [6.0, 4.4],
    descriptionVi: "Tính sức chứa & vẽ sơ đồ hội trường chuẩn tỷ lệ (Phase 4).",
  },
  competition: {
    id: "competition",
    labelVi: "Hồ sơ Dự thi",
    shortVi: "Dự thi",
    zone: "departments",
    implementedInPhase3: false,
    position: [9.5, 0, 3.9],
    size: [4.0, 4.4],
    descriptionVi: "Trích xuất thể lệ cuộc thi & checklist hồ sơ đăng ký (Phase 4).",
  },
  reviewer: {
    id: "reviewer",
    labelVi: "Phòng Kiểm duyệt",
    shortVi: "Kiểm duyệt",
    zone: "control",
    implementedInPhase3: true,
    position: [-2.4, 0, 8.1],
    size: [15.4, 3.6],
    descriptionVi: "Kiểm toán Tầng 1 (Python 0 token) & Tầng 2 (LLM Rubric).",
  },
  result_archive: {
    id: "result_archive",
    labelVi: "Kho kết quả",
    shortVi: "Kho kết quả",
    zone: "storage",
    implementedInPhase3: true,
    position: [8.5, 0, 8.1],
    size: [6.0, 3.6],
    descriptionVi: "Chỉ lưu trữ bộ hồ sơ chính thức sau khi người dùng phê duyệt cuối.",
  },
};

export const ROOM_ACTION_HINTS: Record<RoomId, string> = {
  orchestrator: "Trích xuất Hồ sơ sự kiện & phân luồng",
  document: "Điền mẫu kế hoạch và tờ trình",
  finance: "Lập dự toán, so định mức chi",
  design: "Tạo ảnh nền, dựng chữ từ Hồ sơ sự kiện",
  research: "Tổng hợp thuyết minh NCKH",
  competition: "Rà soát thể lệ & checklist dự thi",
  media: "Viết bài fanpage và thông cáo",
  video: "Dựng kịch bản & hậu kỳ teaser",
  spatial: "Dựng mặt bằng & sơ đồ chỗ ngồi",
  reviewer: "Kiểm toán ngày giờ, địa điểm, kinh phí",
  template_repo: "Tra cứu biểu mẫu chuẩn & định mức",
  event_brief_store: "Khóa bất biến Hồ sơ sự kiện JSON",
  result_archive: "Đóng gói & lưu kho bộ hồ sơ đã duyệt",
};

export const ROOM_STATUS_STYLE: Record<
  RoomStatus,
  {
    labelVi: string;
    hex: string;
    bgClass: string;
    textClass: string;
    borderClass: string;
    dotClass: string;
  }
> = {
  idle: {
    labelVi: "Sẵn sàng",
    hex: "#94A3B8",
    bgClass: "bg-slate-100",
    textClass: "text-slate-600",
    borderClass: "border-slate-200",
    dotClass: "bg-slate-400",
  },
  waiting: {
    labelVi: "Chờ việc",
    hex: "#64748B",
    bgClass: "bg-slate-100",
    textClass: "text-slate-700",
    borderClass: "border-slate-300",
    dotClass: "bg-slate-500",
  },
  running: {
    labelVi: "Đang xử lý",
    hex: "#2563EB",
    bgClass: "bg-blue-50",
    textClass: "text-blue-700",
    borderClass: "border-blue-300",
    dotClass: "bg-blue-600",
  },
  reviewing: {
    labelVi: "Kiểm duyệt",
    hex: "#EA580C",
    bgClass: "bg-orange-50",
    textClass: "text-orange-700",
    borderClass: "border-orange-300",
    dotClass: "bg-orange-600",
  },
  completed: {
    labelVi: "Hoàn tất",
    hex: "#16A34A",
    bgClass: "bg-emerald-50",
    textClass: "text-emerald-700",
    borderClass: "border-emerald-300",
    dotClass: "bg-emerald-600",
  },
  skipped: {
    labelVi: "Bỏ qua",
    hex: "#CBD5E1",
    bgClass: "bg-slate-50",
    textClass: "text-slate-400",
    borderClass: "border-slate-200",
    dotClass: "bg-slate-300",
  },
  escalated: {
    labelVi: "Leo thang HITL",
    hex: "#DC2626",
    bgClass: "bg-red-50",
    textClass: "text-red-700",
    borderClass: "border-red-300",
    dotClass: "bg-red-600",
  },
  failed: {
    labelVi: "Lỗi",
    hex: "#B91C1C",
    bgClass: "bg-red-100",
    textClass: "text-red-800",
    borderClass: "border-red-400",
    dotClass: "bg-red-700",
  },
};

export const WORKFLOW_STATUS_META: Record<
  WorkflowStatus,
  { labelVi: string; badgeClass: string }
> = {
  PENDING: {
    labelVi: "Khởi tạo",
    badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
  },
  RUNNING: {
    labelVi: "Đang thực thi",
    badgeClass: "bg-blue-50 text-blue-700 border-blue-200",
  },
  REVIEWING: {
    labelVi: "Đang kiểm duyệt",
    badgeClass: "bg-orange-50 text-orange-700 border-orange-200",
  },
  NEEDS_HUMAN_DECISION: {
    labelVi: "Cần quyết định (HITL)",
    badgeClass: "bg-red-50 text-red-700 border-red-300",
  },
  AWAITING_FINAL_APPROVAL: {
    labelVi: "Chờ phê duyệt cuối",
    badgeClass: "bg-amber-50 text-amber-800 border-amber-300",
  },
  COMPLETED: {
    labelVi: "Đã duyệt & Lưu kho",
    badgeClass: "bg-emerald-50 text-emerald-700 border-emerald-300",
  },
  FAILED: {
    labelVi: "Thất bại / Đã hủy",
    badgeClass: "bg-red-100 text-red-800 border-red-300",
  },
};

export function formatVnd(amount?: number | null): string {
  if (amount == null) return "Chưa xác định";
  return `${Math.round(amount).toLocaleString("vi-VN")} VNĐ`;
}

export function formatDateVi(isoDate?: string | null): string {
  if (!isoDate) return "Chưa xác định";
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate.trim());
  if (match) {
    return `${match[3]}/${match[2]}/${match[1]}`;
  }
  return isoDate;
}
