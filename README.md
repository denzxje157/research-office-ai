# ResearchOffice AI

Hệ thống **Văn phòng AI Đa tác tử** hỗ trợ Nghiên cứu Khoa học & Tổ chức Sự kiện Đại học (Kiến trúc Hub-and-Spoke trên LangGraph, Kiểm duyệt 2 Tầng — Python Deterministic 0 token + LLM Rubric, Mạch ngắt Chống Vòng Lặp, Phê duyệt HITL và Giao diện Văn phòng 3D Isometric / 2D Kiểm toán).

## 1. Yêu cầu môi trường
- Python `3.12+` và [`uv`](https://docs.astral.sh/uv/)
- Node.js `20+` (`npm`)
- Docker Desktop (PostgreSQL 16 + `pgvector`)

## 2. Khởi chạy PostgreSQL (`pgvector`)
Tại thư mục gốc dự án:
```powershell
docker compose up -d
docker compose ps
```

## 3. Khởi chạy Backend (FastAPI + LangGraph + PostgreSQL)
```powershell
cd backend
uv sync
uv run python -m app.main
```
> **Lưu ý Windows (`psycopg3` async):** Lệnh `uv run python -m app.main` tự động khởi chạy `uvicorn` trên cổng `8000` với `SelectorEventLoop` (`app.core.event_loop:selector_loop_factory`) để `PostgreSQL + pgvector + AsyncPostgresSaver` hoạt động ổn định 100% không bị lỗi `ProactorEventLoop`.

Kiểm tra nhanh Backend:
- Healthcheck: `http://localhost:8000/health`
- Swagger OpenAPI: `http://localhost:8000/docs`

## 4. Khởi chạy Frontend (Next.js 15 + Three.js 3D Isometric & 2D Audit Board)
Mở terminal thứ hai:
```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```
Sau đó truy cập trình duyệt tại **`http://localhost:3000`**.

## 5. Chạy kiểm thử chất lượng
```powershell
# Backend (pytest + ruff)
cd backend
uv run ruff check .
uv run pytest -v

# Frontend (TypeScript + ESLint + Next.js Production Build)
cd frontend
npx tsc --noEmit
npm run lint
npm run build
```
