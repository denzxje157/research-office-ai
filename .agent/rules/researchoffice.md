# PROJECT GUARDRAILS: RESEARCHOFFICE AI (LONG-TERM RESEARCH & ENGINEERING)

## 1. Nguồn chân lý duy nhất (Single Source of Truth)
- Tài liệu gốc duy nhất của dự án là `SPEC_MASTER_RESEARCH_OFFICE_AI.md`.
- Mọi quyết định về kiến trúc, schema, tên phòng ban, luồng dữ liệu và tiêu chí đánh giá phải đối chiếu với file này. Nếu phát hiện xung đột hoặc thiếu thông tin, PHẢI dừng lại hỏi người dùng trước khi tự suy đoán.

## 2. Bất biến kiến trúc bắt buộc (Hard Architectural Invariants)
- **Không cho các AI tranh luận tự do (No Free-Form Peer Chat):** Mọi phòng ban giao tiếp theo mô hình Hub-and-Spoke qua `LangGraph State` và đọc dữ liệu gốc từ đối tượng `EventBrief` (Pydantic JSON). Không phòng nào được tự ý thay đổi ngày giờ, địa điểm, tổng kinh phí gốc.
- **AI sáng tạo, Code bảo đảm chính xác:**
  - Mọi phép tính tài chính (đơn giá x số lượng, tổng cộng, so sánh định mức) PHẢI viết bằng code Python thuần (`openpyxl` + công thức Excel thật), KHÔNG để LLM tự cộng nhẩm.
  - Mọi chữ/số trên ấn phẩm (Poster, Backdrop, Thẻ đeo) PHẢI render từ HTML/SVG qua Playwright dựa trên biến lấy từ `EventBrief`; ảnh AI chỉ dùng làm ảnh nền không chữ.
- **Kiểm duyệt 2 tầng & Chống lặp vô hạn:**
  - Tầng 1 (`Deterministic Python Validator`): Kiểm tra tổng tiền, định mức, đối khớp trường dữ liệu với `EventBrief` (0 token LLM).
  - Tầng 2 (`LLM Rubric Judge`): Chỉ đánh giá văn phong/ngữ nghĩa theo checklist nhị phân `PASS/FAIL`, phân loại rõ lỗi `CRITICAL` (bắt buộc sửa cục bộ) và `MINOR` (chỉ cảnh báo, không kích hoạt retry).
  - Bắt buộc khóa cứng `MAX_RETRIES = 2` cho mỗi phòng và có cơ chế phát hiện không hội tụ (`oscillation/deadlock`). Vượt ngưỡng hoặc gặp xung đột định mức bất khả giải → NGẮT luồng ngay và chuyển trạng thái `NEEDS_HUMAN_DECISION` (Human-in-the-Loop).
- **Con người duyệt lần cuối:** Không file nào được đánh dấu phát hành chính thức hoặc ghi vào Kho kết quả khi chưa có xác nhận phê duyệt của người dùng.

## 3. Ràng buộc công nghệ & Bảo mật
- **Vendor-Agnostic LLM:** Mọi lời gọi LLM PHẢI đi qua lớp trừu tượng `LiteLLM` (đọc tên model và API key từ `.env`), hỗ trợ chuyển đổi mượt giữa API thương mại và Local LLM (Ollama/vLLM) bằng biến môi trường.
- **Cấm hardcode bí mật:** Không bao giờ ghi API key vào source code.
- **Chuẩn bị cho Nghiên cứu Khoa học (IEEE Reproducibility):**
  - Mọi node trong LangGraph PHẢI ghi log cấu trúc đầy đủ (timestamp, `run_id`, tên phòng, phiên bản model, `input_tokens`, `output_tokens`, `latency_ms`, `estimated_cost_usd`, `retry_count`, lỗi nếu có) phục vụ Langfuse và xuất JSONL cho thí nghiệm A/B/C/D.
  - Cấu hình chạy thực nghiệm phải cho phép cố định `temperature`, `seed` và bật/tắt từng module (cho Ablation Study) qua config, không sửa tay code lõi.

## 4. Kỷ luật viết Code (Anti-Hallucination & Anti-Lazy)
- **Cấm Mock âm thầm (No Silent Mocks):** Không được thay thế logic thật (`docxtpl`, `openpyxl`, `Playwright`, `pgvector`) bằng dữ liệu giả hoặc `TODO: implement later` trừ khi người dùng yêu cầu rõ ràng trong bài unit test.
- **Không đoán phiên bản thư viện:** Trước khi dùng API của `langgraph`, `pydantic`, `litellm`, `@react-three/fiber`, hãy kiểm tra phiên bản thực tế đang cài trong `pyproject.toml` / `package.json`.
- **Chiến lược làm từng bước:** Sau mỗi thay đổi quan trọng, BẮT BUỘC tự chạy kiểm thử (`pytest`, `ruff` cho backend; `tsc --noEmit`, `npm run build` cho frontend) và báo cáo kết quả chạy thật.