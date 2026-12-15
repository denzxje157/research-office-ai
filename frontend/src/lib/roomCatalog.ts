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
 * Architectural 13-room Isometric floor plan coordinates (world units):
 * - Rear row (z = -6.2): 3 Data Stores (template_repo, event_brief_store, result_archive)
 * - Center spine (x = 0, z = -0.2 & z = 4.6): Orchestrator Command Hub & Two-Tier Reviewer
 * - Left wing (x = -6.6 & -11.4): Document, Finance, Research, Competition
 * - Right wing (x = +6.6 & +11.4): Design, Media, Video, Spatial
 */
export const ROOM_CATALOG: Record<RoomId, RoomCatalogEntry> = {
  orchestrator: {
    id: "orchestrator",
    labelVi: "AI Điều phối",
    shortVi: "Điều phối",
    zone: "control",
    implementedInPhase3: true,
    position: [0, 0, -0.4],
    size: [4.6, 4.0],
    descriptionVi: "Trích xuất EventBrief chuẩn và định tuyến phòng ban cần thiết.",
  },
  reviewer: {
    id: "reviewer",
    labelVi: "Phòng Kiểm duyệt",
    shortVi: "Kiểm duyệt",
    zone: "control",
    implementedInPhase3: true,
    position: [0, 0, 4.8],
    size: [4.6, 3.8],
    descriptionVi: "Kiểm toán Tầng 1 (Python 0 token) & Tầng 2 (LLM Rubric).",
  },
  document: {
    id: "document",
    labelVi: "Phòng Văn bản",
    shortVi: "Văn bản",
    zone: "departments",
    implementedInPhase3: true,
    position: [-6.4, 0, -0.4],
    size: [4.2, 3.8],
    descriptionVi: "Soạn Kế hoạch, Tờ trình, Công văn chuẩn thể thức VN qua docxtpl.",
  },
  finance: {
    id: "finance",
    labelVi: "Phòng Tài chính",
    shortVi: "Tài chính",
    zone: "departments",
    implementedInPhase3: true,
    position: [-6.4, 0, 4.6],
    size: [4.2, 3.8],
    descriptionVi: "Lập dự toán Excel công thức thật (=D*E, =SUM) đối chiếu định mức chi.",
  },
  research: {
    id: "research",
    labelVi: "Phòng Nghiên cứu",
    shortVi: "Nghiên cứu",
    zone: "departments",
    implementedInPhase3: false,
    position: [-11.4, 0, -0.4],
    size: [4.0, 3.8],
    descriptionVi: "Hỗ trợ thuyết minh đề tài NCKH & tổng quan tài liệu (Phase 4).",
  },
  competition: {
    id: "competition",
    labelVi: "Hồ sơ Dự thi",
    shortVi: "Dự thi",
    zone: "departments",
    implementedInPhase3: false,
    position: [-11.4, 0, 4.6],
    size: [4.0, 3.8],
    descriptionVi: "Trích xuất thể lệ cuộc thi & lập checklist hồ sơ đăng ký (Phase 4).",
  },
  design: {
    id: "design",
    labelVi: "Phòng Thiết kế",
    shortVi: "Thiết kế",
    zone: "departments",
    implementedInPhase3: true,
    position: [6.4, 0, -0.4],
    size: [4.2, 3.8],
    descriptionVi: "Render Poster PNG 2x & PDF 1 trang có font Việt hóa và mã QR.",
  },
  media: {
    id: "media",
    labelVi: "Phòng Media",
    shortVi: "Media",
    zone: "departments",
    implementedInPhase3: false,
    position: [6.4, 0, 4.6],
    size: [4.2, 3.8],
    descriptionVi: "Soạn bài đăng fanpage, thông cáo báo chí & email mời (Phase 4).",
  },
  video: {
    id: "video",
    labelVi: "Phòng Video",
    shortVi: "Video",
    zone: "departments",
    implementedInPhase3: false,
    position: [11.4, 0, -0.4],
    size: [4.0, 3.8],
    descriptionVi: "Kịch bản teaser 30s, TTS và dựng video truyền thông (Phase 4).",
  },
  spatial: {
    id: "spatial",
    labelVi: "Bố trí Không gian",
    shortVi: "Không gian",
    zone: "departments",
    implementedInPhase3: false,
    position: [11.4, 0, 4.6],
    size: [4.0, 3.8],
    descriptionVi: "Tính sức chứa & vẽ sơ đồ hội trường SVG chuẩn tỷ lệ (Phase 4).",
  },
  template_repo: {
    id: "template_repo",
    labelVi: "Kho Biểu mẫu",
    shortVi: "Kho Mẫu",
    zone: "storage",
    implementedInPhase3: true,
    position: [-6.4, 0, -5.8],
    size: [4.6, 3.2],
    descriptionVi: "PostgreSQL + pgvector quản lý mẫu Word/Excel/Poster và định mức chi.",
  },
  event_brief_store: {
    id: "event_brief_store",
    labelVi: "Hồ sơ EventBrief",
    shortVi: "EventBrief",
    zone: "storage",
    implementedInPhase3: true,
    position: [0, 0, -5.8],
    size: [4.8, 3.2],
    descriptionVi: "Nguồn chân lý duy nhất (JSON + SHA-256) bất biến toàn phiên chạy.",
  },
  result_archive: {
    id: "result_archive",
    labelVi: "Kho Kết quả",
    shortVi: "Kho Kết quả",
    zone: "storage",
    implementedInPhase3: true,
    position: [6.4, 0, -5.8],
    size: [4.6, 3.2],
    descriptionVi: "Chỉ lưu trữ bộ hồ sơ chính thức sau khi người dùng phê duyệt cuối.",
  },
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
