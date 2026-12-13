# ĐẶC TẢ KIẾN TRÚC & TRIỂN KHAI HỆ THỐNG (A–Z)
## DỰ ÁN: RESEARCHOFFICE AI — VĂN PHÒNG AI ĐA PHÒNG BAN HỖ TRỢ QUẢN LÝ NCKH & SỰ KIỆN HỌC THUẬT

> **Mục đích tài liệu:** Đây là tài liệu đặc tả kỹ thuật gốc (Master Engineering & Research Specification) dùng để đưa trực tiếp vào AI Coding Agent (**Antigravity**) triển khai hệ thống hoàn chỉnh, bền vững dài hạn, đồng thời tích hợp sẵn hạ tầng đo lường thực nghiệm để viết công trình nghiên cứu khoa học.
> **Nguyên tắc tối thượng cho Coding Agent:** Tuân thủ tuyệt đối kiến trúc **Hub-and-Spoke**, **Single Source of Truth (`EventBrief` JSON)**, **AI sáng tạo – Code bảo đảm chính xác (Neuro-Symbolic)** và **Không bao giờ để các Agent tự chat tranh luận vòng lặp vô hạn**.

---

## PHẦN 1: ĐỐI CHIẾU & GIẢI QUYẾT KHÚC MẮC GIỮA 2 TÀI LIỆU GỐC

Trước khi viết dòng code đầu tiên, hệ thống phải giải quyết triệt để **5 điểm khúc mắc / mâu thuẫn** giữa *Tài liệu 1 (Định hướng ResearchOffice AI)* và *Tài liệu 2 (Mô tả sản phẩm Văn phòng AI đa phòng ban)* để tránh làm lố hoặc sai lệch yêu cầu:

| STT | Khúc mắc phát hiện giữa 2 file | Bản chất vấn đề | Phương án thống nhất bắt buộc trong Code |
| :--- | :--- | :--- | :--- |
| **1** | **Lệch danh sách phòng ban** | File 1 có 5 phòng nghiệp vụ NCKH (*Kế hoạch, Tài chính, Nghiên cứu, Hồ sơ dự thi, Kiểm duyệt*). File 2 đổi sang 11 bộ phận tổ chức sự kiện (*Văn bản, Tài chính, Thiết kế, Media, Video, Bố trí không gian, Kiểm duyệt* + 3 kho/điều phối). | **Kiến trúc Plugin mở rộng (Unified Registry):** Gộp chung thành 1 hệ sinh thái thống nhất gồm **3 Lõi hệ thống** (*AI Điều phối, Hồ sơ sự kiện JSON, Kho biểu mẫu + Kho kết quả*) + **9 Phòng chuyên môn dạng Plugin** (*Văn bản/Kế hoạch, Tài chính, Nghiên cứu, Hồ sơ dự thi, Thiết kế, Media, Video, Bố trí không gian, Kiểm duyệt*). AI Điều phối chỉ kích hoạt đúng các phòng cần thiết theo yêu cầu. |
| **2** | **Lệch số lượng cấu hình thí nghiệm** | File 1 chỉ định nghĩa 3 cấu hình so sánh (**A, B, C**). File 2 (Mục 7 & 8) dự toán chạy **4 cấu hình A/B/C/D** nhưng không định nghĩa D là gì. Ngoài ra, nếu C có Python Tool tính toán còn A/B không có thì so sánh bị bất công (Confounding Variable). | **Chuẩn hóa 4 cấu hình thực nghiệm công bằng:**<br>- **A:** Single-Agent thuần (không RAG, không Tool).<br>- **B:** Single-Agent + RAG (có Kho biểu mẫu, không Tool).<br>- **C (Baseline công bằng):** Single-Agent + RAG + **Đủ Python Tools** (cùng model nền với D).<br>- **D (Hệ thống đề xuất):** Multi-Agent đầy đủ (Định tuyến + Phân vai + Kiểm duyệt độc lập + Chống vòng lặp). |
| **3** | **Lỗi AI đấu đá nhau & Sếp từ chối lặp vô hạn (Ghi chú cuối File 2)** | Nếu để các AI tự phản biện ngang hàng hoặc để Kiểm duyệt bác bỏ không giới hạn, hệ thống sẽ rơi vào vòng lặp vô hạn, đốt sạch token mà không ra kết quả. | Áp dụng **Giao thức kiểm soát hội tụ 5 lớp** (chi tiết tại Phần 3) dựa trên nghiên cứu MAST (`arXiv:2503.13657`): Cấm chat ngang hàng, tách lỗi cứng (Python) vs lỗi mềm (LLM), sửa cục bộ (Targeted Patch), khóa cứng `max_retries = 2`, phát hiện dao động lỗi và leo thang lên người dùng (Human-in-the-loop). |
| **4** | **Rủi ro vỡ biểu mẫu Word & sai dấu tiếng Việt trên Poster** | Word hành chính Việt Nam có bảng lồng bảng, thể thức Nghị định 30 phức tạp; AI vẽ ảnh thường viết sai chính tả dấu tiếng Việt và sai ngày giờ. | **Nguyên tắc AI sáng tạo, Code dựng sản phẩm:** Word dùng `docxtpl` điền vào template sạch có sẵn biến `{{...}}`; Excel dùng `openpyxl` chèn công thức thật (`=SUM(...)`); Poster dùng AI tạo **ảnh nền không chữ**, sau đó **Playwright** render HTML/CSS/SVG chứa chữ lấy thẳng từ `EventBrief` JSON ra PNG/PDF. |
| **5** | **Rủi ro chi phí API & tính tái lập nghiên cứu** | File 2 ước tính chi phí 290–490 USD do dùng model đắt và chưa có cơ chế caching; API thương mại thay đổi theo thời gian gây khó tái lập kết quả nghiên cứu. | Bọc toàn bộ LLM qua **LiteLLM** để đổi model bằng biến môi trường `.env`. Hỗ trợ song song: **Local LLM (Ollama/vLLM)** cho dữ liệu nhạy cảm & tính tái lập + **API giá rẻ có Prompt Caching & Batch API** cho thí nghiệm quy mô lớn. **Tuyệt đối không cào API.** |

---

## PHẦN 2: SƠ ĐỒ KIẾN TRÚC HỆ THỐNG TỔNG THỂ

### 2.1. Sơ đồ Kiến trúc Đa tầng (System Architecture)

```mermaid
flowchart TB
    subgraph FE["TẦNG GIAO DIỆN (Next.js + React Three Fiber + Tailwind)"]
        UI_Input["Ô nhập yêu cầu + Đính kèm chứng từ/thể lệ"]
        UI_3D["Mặt bằng Văn phòng 3D Isometric (WebGL)"]
        UI_2D["Bảng điều khiển 2D & Trình duyệt/Sửa File"]
        UI_HITL["Hộp thoại Duyệt cuối & Giải quyết xung đột (HITL)"]
    end

    subgraph API["TẦNG MÁY CHỦ & SỰ KIỆN (FastAPI + WebSocket/SSE)"]
        GW["REST API Gateway"]
        SSE["Real-time Event Streamer (Phát trạng thái phòng & Token)"]
    end

    subgraph CORE["LÕI ĐIỀU PHỐI ĐA TÁC TỬ (LangGraph State Machine)"]
        ORCH["AI Điều phối (Orchestrator & Adaptive Router)"]
        BRIEF[("Hồ sơ sự kiện\n(EventBrief JSON - Pydantic)")]
        
        subgraph DEPT["CÁC PHÒNG CHUYÊN MÔN (Chạy Song song / Tuần tự dạng Plugin)"]
            direction LR
            D_DOC["Phòng Văn bản\n(docxtpl)"]
            D_FIN["Phòng Tài chính\n(openpyxl)"]
            D_RES["Phòng Nghiên cứu\n(RAG/Summary)"]
            D_COMP["Phòng Hồ sơ dự thi\n(Checklist)"]
            D_DES["Phòng Thiết kế\n(Image API + Playwright)"]
            D_MED["Phòng Media\n(Social/PR)"]
            D_VID["Phòng Video\n(FFmpeg/Remotion)"]
            D_SPA["Phòng Không gian\n(SVG Generator)"]
        end

        subgraph REV["PHÒNG KIỂM DUYỆT ĐỘC LẬP (2 Tầng)"]
            R_CODE["Tầng 1: Python Rule Engine\n(Cộng tổng, Định mức, So khớp JSON - 0 Token)"]
            R_LLM["Tầng 2: LLM Rubric + Vision\n(Văn phong, Đủ mục, Đọc chữ Poster)"]
        end

        CB["Bộ Ngắt Mạch & Phát Hiện Vòng Lặp\n(max_retries=2 | Oscillation Check | Budget Cap)"]
    end

    subgraph DATA["TẦNG DỮ LIỆU & GIÁM SÁT"]
        DB_TPL[("Kho Biểu Mẫu\n(PostgreSQL + pgvector)")]
        DB_RES[("Kho Kết Quả & Trí Nhớ\n(PostgreSQL + pgvector + MinIO/Local)")]
        OBS["Langfuse Telemetry\n(Trace, Token, Latency, Cost USD)"]
    end

    UI_Input --> GW --> ORCH
    ORCH <--> DB_TPL
    ORCH --> BRIEF
    BRIEF --> DEPT
    DB_TPL --> DEPT
    DB_RES -.->|Tham khảo hồ sơ cũ| DEPT
    DEPT --> REV
    BRIEF --> REV
    REV -->|PASS| UI_HITL
    REV -->|FAIL CRITICAL| CB
    CB -->|retry <= 2 & lỗi giảm| DEPT
    CB -->|retry > 2 hoặc Deadlock| UI_HITL
    UI_HITL -->|Người dùng duyệt| DB_RES
    CORE -.->|Stream Events| SSE --> UI_3D & UI_2D
    CORE -.->|Logs| OBS
```

### 2.2. Sơ đồ Luồng Trạng thái LangGraph & Cơ chế Chống Vòng Lặp

```mermaid
stateDiagram-v2
    [*] --> Ingest_And_Route: Người dùng nhập yêu cầu
    Ingest_And_Route --> Need_More_Info: Thiếu trường bắt buộc
    Need_More_Info --> Ingest_And_Route: Người dùng bổ sung
    Ingest_And_Route --> Execute_Departments: Đủ thông tin -> Khóa EventBrief JSON
    
    Execute_Departments --> Deterministic_Check: Các phòng xuất file (Song song)
    
    state "Phòng Kiểm Duyệt (2 Tầng)" as Review {
        Deterministic_Check --> Semantic_Vision_Check: Đạt 100% số liệu & định mức
        Deterministic_Check --> Generate_Patch_Report: Sai số liệu / Vượt định mức (CRITICAL)
        Semantic_Vision_Check --> Review_Passed: Đạt Checklist (hoặc chỉ có lỗi MINOR)
        Semantic_Vision_Check --> Generate_Patch_Report: Thiếu mục / Sai nghiêm trọng (CRITICAL)
    }

    Review_Passed --> Human_Final_Approval: Chuyển người dùng duyệt cuối
    
    Generate_Patch_Report --> Circuit_Breaker_Check
    Circuit_Breaker_Check --> Targeted_Retry: retry < 2 AND |E_new| < |E_old| AND cost < budget
    Targeted_Retry --> Execute_Departments: Chỉ gọi lại ĐÚNG phòng bị lỗi kèm Patch JSON
    
    Circuit_Breaker_Check --> Human_Conflict_Escalation: retry >= 2 OR Dao động lỗi OR Vượt ngân sách
    Human_Conflict_Escalation --> Execute_Departments: Người dùng sửa EventBrief / Chọn phương án
    Human_Conflict_Escalation --> Human_Final_Approval: Người dùng chấp nhận bản hiện tại
    
    Human_Final_Approval --> Save_To_Result_Store: Người dùng bấm Duyệt & Xuất ZIP
    Save_To_Result_Store --> [*]
```

---

## PHẦN 3: GIẢI QUYẾT TRIỆT ĐỂ CÁC LỖI TỒN ĐỌNG (CƠ SỞ KHOA HỌC & KỸ THUẬT)

Để khắc phục triệt để 2 vấn đề bạn nêu ở cuối File 2 (**AI đấu đá nhau** và **Sếp từ chối làm đi làm lại đốt tiền**), hệ thống áp dụng các phương pháp đã được kiểm chứng trong nghiên cứu **MAST** (*Why Do Multi-Agent LLM Systems Fail?*, Cemri et al., NeurIPS 2025, `arXiv:2503.13657`) và **Neuro-Symbolic Verification**:

1. **Cấm tranh luận ngang hàng (Hub-and-Spoke Topology):**
   - Các phòng chuyên môn không có kênh giao tiếp trực tiếp với nhau. Mọi sự phối hợp đều đi qua `EventBrief` JSON bất biến (Immutable Source of Truth).
2. **Phân quyền chân lý (Epistemic Authority Partitioning):**
   - **Tầng 1 (Python Deterministic Validator — 0 USD):** Mọi phép cộng tổng, so sánh định mức chi, đối chiếu ngày/giờ/địa điểm/kinh phí giữa `.docx`, `.xlsx`, `.html`, `.svg` với `EventBrief` đều do code Python quyết định. Phòng dưới không có quyền "tranh luận" với toán học.
   - **Tầng 2 (LLM Structured Rubric):** LLM Kiểm duyệt chỉ đánh giá dựa trên bảng tiêu chí nhị phân (`PASS` / `FAIL`) trả về qua Pydantic, nghiêm cấm prompt mở dạng *"hãy góp ý thêm"* (tránh thiên kiến tự tìm lỗi).
3. **Phân tầng mức độ lỗi & Sửa cục bộ (Severity Tiering & Targeted Patching):**
   - Lỗi `CRITICAL` (sai số liệu, vượt định mức, thiếu mục bắt buộc, sai ngày trên poster): Bắt buộc trả về sửa **duy nhất phòng gây lỗi** kèm cấu trúc JSON chỉ rõ trường cần sửa (`PatchInstruction`), không bắt làm lại toàn bộ văn phòng.
   - Lỗi `MINOR` (gợi ý trau chuốt câu chữ): **Không kích hoạt vòng lặp**, chỉ đính kèm vào báo cáo để người dùng tự quyết khi duyệt cuối.
4. **Phát hiện dao động & Khóa cứng mạch ngắt (Oscillation Detection & Circuit Breaker):**
   - Lưu tập lỗi nghiêm trọng của vòng lặp thứ $t$ là $E_t$.
   - Điều kiện để được phép chạy lại vòng $t+1$:
     $$\text{retry\_count}[d] < 2 \quad \land \quad |E_{t+1}| < |E_t| \quad \land \quad \text{total\_cost\_usd} < \text{budget\_cap}$$
   - Nếu $|E_{t+1}| \ge |E_t|$ (lỗi không giảm hoặc sửa chỗ này hỏng chỗ kia) hoặc chạm ngưỡng `max_retries = 2`, hệ thống **ngắt vòng lặp ngay lập tức** và bật trạng thái `ESCALATED_TO_HUMAN`.
5. **Leo thang thông minh lên Con người (Human-in-the-Loop Escalation):**
   - Khi bị ngắt mạch (ví dụ: tổng định mức tối thiểu của 200 người là 60 triệu nhưng người dùng nhập kinh phí 50 triệu), giao diện bật hộp thoại hiển thị rõ mâu thuẫn và 2–3 nút chọn nhanh để giảng viên chốt trong 5 giây.

---

## PHẦN 4: ĐẶC TẢ INPUT / OUTPUT & CÔNG NGHỆ CHI TIẾT TỪNG BỘ PHẬN

### 4.1. Schema Lõi: Hồ sơ sự kiện (`EventBrief` - Pydantic v2)
Mọi phòng đều đọc từ Schema này. Đây là hợp đồng dữ liệu (Data Contract) duy nhất của toàn hệ thống:

```python
from pydantic import BaseModel, Field
from typing import List, Optional, Literal

class EventBrief(BaseModel):
    request_id: str
    task_type: Literal["research_admin", "budget_settlement", "competition", "full_event", "poster_only", "custom"]
    language: Literal["vi", "en", "zh"] = "vi"
    title: str
    organization_unit: str = "Trường Đại học Lạc Hồng"
    event_date: Optional[str] = None          # ISO YYYY-MM-DD hoặc khoảng ngày
    event_time: Optional[str] = None
    location: Optional[str] = None
    attendee_count: Optional[int] = None
    budget_vnd: Optional[float] = None
    project_code: Optional[str] = None        # Dùng cho đề tài NCKH
    principal_investigator: Optional[str] = None
    brand_colors: List[str] = ["#003366", "#F2A900"]
    attachments: List[str] = []               # Đường dẫn file chứng từ, thể lệ
    selected_departments: List[str] = []      # Do AI Điều phối quyết định
    execution_stages: List[List[str]] = []    # Ví dụ: [["doc", "finance", "design"], ["video", "spatial"]]
```

### 4.2. Bảng đặc tả 12 thành phần trong hệ thống thống nhất

| STT | Thành phần / Phòng | Đầu vào (Input) | Xử lý (AI vs Code) | Đầu ra (Output) | Thư viện / Model khuyên dùng |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **AI Điều phối** (`orchestrator`) | Prompt người dùng, file đính kèm (PDF/Docx/Ảnh), danh mục phòng ban | **AI:** Phân loại tác vụ, trích xuất `EventBrief`, lập lộ trình song song/tuần tự.<br>**Code:** Validate Pydantic, kiểm tra thiếu trường bắt buộc, quản lý đồ thị LangGraph. | `EventBrief` JSON, `execution_stages` | `LangGraph`, `Pydantic`, LLM nhanh/rẻ (`Claude Haiku 5.5` / `DeepSeek-V4.1-Flash` / `Qwen`) |
| **2** | **Kho Biểu mẫu** (`template_store`) | File mẫu Word, Excel, Quy định định mức, Logo, Kích thước hội trường | **AI:** Embedding để tìm mẫu theo ngữ nghĩa.<br>**Code:** Lưu trữ phiên bản (versioning), trích xuất metadata & danh sách `{{placeholder}}`. | Đường dẫn template chuẩn + JSON định mức | `PostgreSQL + pgvector` (hoặc `ChromaDB`), `sentence-transformers` / Embedding API |
| **3** | **Hồ sơ sự kiện** (`event_brief_store`) | Output từ AI Điều phối hoặc chỉnh sửa trực tiếp từ người dùng | **AI:** Không dùng.<br>**Code:** Lưu JSON, khóa phiên bản, ghi lịch sử thay đổi (Audit trail). | State JSON chuẩn | `PostgreSQL (JSONB)` + `SQLAlchemy` |
| **4** | **Phòng Văn bản / Kế hoạch** (`doc_dept`) | `EventBrief`, mẫu Word từ Kho mẫu, hồ sơ cũ từ Kho kết quả | **AI:** Viết nội dung các mục (mục đích, nội dung, tổ chức thực hiện).<br>**Code:** Điền vào mẫu Word qua `docxtpl`, chèn thẳng ngày/địa điểm/kinh phí từ JSON, xuất PDF xem trước. | `KeHoach.docx`, `ToTrinh.docx`, `QuyetDinh.docx`, `ThuMoi.docx` + bản `.pdf` | `docxtpl`, `python-docx`, `LibreOffice (headless)`, LLM chính (`Claude Sonnet 5.5` / `GPT-6 Luna`) |
| **5** | **Phòng Tài chính** (`finance_dept`) | `EventBrief` (kinh phí, số người), Bảng định mức chi (JSON), chứng từ đính kèm | **AI:** Đề xuất hạng mục chi phù hợp; viết thuyết minh kinh phí.<br>**Code:** Tính toàn bộ `đơn giá * số lượng`, `=SUM(...)`, so định mức, đánh dấu đỏ khoản vượt mức. | `DuToan.xlsx` / `QuyetToan.xlsx` (có công thức thật), `ThuyetMinhKinhPhi.docx` | `openpyxl`, `pandas`, LLM giá rẻ (`Haiku 5.5` / `DeepSeek-V4.1-Flash`) |
| **6** | **Phòng Nghiên cứu** (`research_dept`) | `EventBrief` (tên đề tài, mã đề tài), tài liệu tham khảo đính kèm | **AI:** Soạn tổng quan, mục tiêu, phương pháp nghiên cứu, báo cáo tiến độ/tổng kết.<br>**Code:** Điền vào mẫu thuyết minh đề tài chuẩn. | `ThuyetMinhDeTai.docx`, `BaoCaoTienDo.docx` | `docxtpl`, `PyMuPDF (fitz)` đọc PDF, LLM chính |
| **7** | **Phòng Hồ sơ dự thi** (`competition_dept`) | `EventBrief`, file thể lệ cuộc thi (PDF/URL) | **AI:** Trích xuất mốc thời gian, điều kiện, danh mục hồ sơ bắt buộc, soạn form đăng ký.<br>**Code:** Tạo checklist kiểm tra dạng JSON & Word. | `ChecklistHoSo.json`, `HoSoDangKy.docx` | `PyMuPDF`, `docxtpl`, LLM tầm trung |
| **8** | **Phòng Thiết kế** (`design_dept`) | `EventBrief`, bộ nhận diện thương hiệu (logo, màu, font) | **AI:** Tạo **1 ảnh nền không chữ** theo chủ đề.<br>**Code:** Chèn ảnh nền + logo + chữ lấy từ `EventBrief` vào template HTML/CSS rồi render ra PNG/PDF (không bao giờ sai dấu tiếng Việt). | `Poster.pdf`, `Poster.png`, `Backdrop.png`, `TheDeo.pdf` | Image API (`Nano Banana` / `GPT Image 2` / `FLUX`), `Playwright` (HTML-to-Image/PDF) |
| **9** | **Phòng Media** (`media_dept`) | `EventBrief`, ảnh Poster từ Phòng Thiết kế | **AI:** Viết bài fanpage, thông cáo báo chí, email mời (hỗ trợ Anh/Việt/Trung).<br>**Code:** Kiểm tra độ dài ký tự, tự động chèn đúng ngày/địa điểm/link đăng ký. | `BaiDangFanpage.md`, `ThongCaoBaoChi.docx` | LLM giá rẻ (`Haiku 5.5` / `DeepSeek-V4.1-Flash`) |
| **10** | **Phòng Video** (`video_dept`) | `EventBrief`, Poster/Backdrop từ Thiết kế | **AI:** Viết kịch bản 30 giây, sinh giọng đọc (TTS); tùy chọn gọi API tạo cảnh AI.<br>**Code:** Ghép ảnh, chữ chạy, giọng đọc, nhạc nền miễn phí bản quyền thành MP4. | `Teaser_30s.mp4` | `MoviePy` / `FFmpeg` (hoặc `Remotion`), TTS (`edge-tts` miễn phí / `FPT.AI` / `DeepSeek TTS`) |
| **11** | **Phòng Bố trí không gian** (`spatial_dept`) | `EventBrief` (số người), kích thước hội trường từ Kho mẫu | **AI:** Đề xuất kiểu bố trí (rạp hát, chữ U, gian trưng bày).<br>**Code:** Tính toán tọa độ hình học, sức chứa, lối thoát hiểm và vẽ sơ đồ SVG chuẩn tỷ lệ. | `SoDoHoiTruong.svg`, `SoDoHoiTruong.pdf` | `svgwrite` (Python), `CairoSVG` |
| **12** | **Phòng Kiểm duyệt** (`reviewer_dept`) | Toàn bộ file đầu ra + `EventBrief` + Bảng định mức | **Code (Tầng 1):** Parse `.docx`/`.xlsx`/`.svg`, kiểm tra cộng tổng, định mức, so khớp chuỗi ngày/địa điểm/tiền (0 token).<br>**AI (Tầng 2):** Đọc văn phong, đủ mục, dùng VLM kiểm tra chữ trên Poster. | `ReviewReport` JSON (`status`, `errors[]`, `patch_instructions[]`) | `openpyxl`, `python-docx`, `VLM` (`DeepSeek-V4.1-Flash` / `Claude Sonnet 5.5`) |
| **13** | **Kho Kết quả** (`result_store`) | Bộ hồ sơ đã được người dùng duyệt + Log chỉnh sửa của người dùng | **AI:** Embedding nội dung hồ sơ để tìm kiếm tham khảo cho lần sau.<br>**Code:** Lưu file, gắn thẻ, lưu nhật ký truy vết (ai làm phần nào, dùng mẫu nào). | Lưu trữ dài hạn + Vector Index | `PostgreSQL + pgvector`, `MinIO` (hoặc thư mục cục bộ) |

---

## PHẦN 5: CHIẾN LƯỢC API, MODEL & REPO MÃ NGUỒN MỞ THAM KHẢO

### 5.1. Kiến trúc gọi Model (Vendor-Agnostic qua LiteLLM)
Không viết code gọi thẳng SDK riêng lẻ của OpenAI hay Anthropic. Mọi phòng đều gọi qua hàm wrapper dùng **LiteLLM** để có thể chuyển đổi tức thời giữa:
1. **Chế độ Dev/Test miễn phí:** Google AI Studio (`Gemini 3.8 Flash` Free Tier — *chỉ dùng dữ liệu giả lập*), Groq (`Qwen` / `gpt-oss-120b`), OpenRouter (`:free`).
2. **Chế độ Demo & Thí nghiệm chính thức (Tiết kiệm tối đa):**
   - Tác vụ cấu trúc/định tuyến/tài chính/media: `Claude Haiku 5.5` hoặc `DeepSeek-V4.1-Flash` (rẻ, hỗ trợ Prompt Caching và Vision).
   - Tác vụ văn bản dài/kiểm duyệt sâu: `Claude Sonnet 5.5` hoặc `GPT-6 Luna` (bật **Prompt Caching** cho kho biểu mẫu để giảm 90% tiền input và dùng **Batch API** giảm 50% khi chạy thí nghiệm 60–100 hồ sơ).
3. **Chế độ Bảo mật nội bộ & Tái lập khoa học (On-Premise):** Chạy `Ollama` hoặc `vLLM` với các mô hình mở có trọng số cố định (dòng `Qwen`, `Gemma`).

### 5.2. Các Repo Mã nguồn mở & Thư viện chuẩn nên tham khảo / tái sử dụng
Antigravity nên tham khảo trực tiếp cấu trúc từ các dự án chuẩn công nghiệp sau (không tự viết lại từ đầu những phần đã có thư viện tốt):
- **Điều phối & Multi-Agent:** `langchain-ai/langgraph` (xem mẫu *Supervisor* và *Plan-and-Execute* trong thư mục `examples/multi_agent`).
- **Tầng trừu tượng LLM:** `BerriAI/litellm` (quản lý model routing, fallback, đếm token và tính chi phí USD tự động).
- **Giám sát & Đo lường (Observability):** `langfuse/langfuse` (mã nguồn mở, có thể self-host bằng Docker Compose để log toàn bộ trace, token, latency phục vụ viết báo).
- **Tạo Word/Excel chuẩn:** `elapouya/python-docx-template` (`docxtpl` — dùng cú pháp Jinja2 ngay trong file Word, giữ nguyên 100% định dạng gốc của trường).
- **Render Poster HTML → PNG/PDF:** `microsoft/playwright-python`.
- **Render Video bằng code (tùy chọn nâng cao):** `remotion-dev/remotion` (React-based video) hoặc `Zulko/moviepy`.
- **Giao diện 3D Isometric Web:** `pmndrs/react-three-fiber` và `pmndrs/drei` (hỗ trợ `<OrthographicCamera>`, `<Html>` cho bong bóng trạng thái, `<ContactShadows>`).

---

## PHẦN 6: THIẾT KẾ UX/UI 3D ISOMETRIC ĐẸP NHƯ BẢN MẪU

Để giao diện đạt đúng thẩm mỹ sắc nét, hiện đại như trong File 2 mà vẫn chạy mượt 60fps:

1. **Tách biệt hoàn toàn bằng Event Stream (SSE):**
   - Backend phát sự kiện JSON mỗi khi một node LangGraph đổi trạng thái:
     ```json
     {
       "event": "room_status_changed",
       "room_id": "finance_dept",
       "status": "running", 
       "message": "Đang lập dự toán & đối chiếu định mức chi...",
       "tokens_used": 1420,
       "cost_usd": 0.0012,
       "artifacts": []
     }
     ```
   - 5 trạng thái hiển thị bắt buộc trên mặt bằng 3D:
     - `running`: Sàn/viền phát sáng xanh dương (`#2563EB`), nhân vật/icon nhấp nhô, hiện bong bóng `<Html>` ghi tác vụ đang làm.
     - `reviewing`: Phòng Kiểm duyệt phát sáng cam (`#EA580C`).
     - `completed`: Phủ lớp xanh lá nhẹ (`#16A34A`), nhãn `"Xong"`.
     - `waiting`: Màu tự nhiên, nhãn `"Chờ"`.
     - `skipped`: Phủ lớp kính mờ (`opacity: 0.25`, `grayscale`) để chứng minh bộ định tuyến không gọi phòng thừa.
     - `escalated` *(bổ sung cho cơ chế chống lặp)*: Nhấp nháy vàng/đỏ (`#DC2626`) báo cần người dùng bấm chọn phương án.
2. **Kỹ thuật dựng 3D Isometric (`@react-three/fiber` + `@react-three/drei`):**
   - Dùng `<OrthographicCamera makeDefault position={[20, 20, 20]} zoom={45} />` để giữ góc nhìn Isometric thẳng hàng, không méo phối cảnh.
   - Mỗi phòng là một React Component độc lập (`<RoomBox position={[x, 0, z]} status={status} ... />`) chứa nội thất low-poly đặc trưng (có thể dựng bằng hình khối Three.js cơ bản trước, sau đó thay bằng file `.glb` nén Draco xuất từ Blender/Spline mà không đổi logic).
   - **Đường chuyển việc (Animated Data Flow):** Vẽ đường cong `CubicBezierLine` nối giữa các phòng có hạt sáng di chuyển khi chuyển giao dữ liệu (màu xanh khi chuyển tiếp, màu đỏ khi Kiểm duyệt trả về sửa).
3. **Trải nghiệm người dùng thực tế:**
   - **Nút gạt `3D Office ↔ 2D Control Board`:** Cho phép giảng viên chuyển nhanh sang dạng thẻ 2D để xem danh sách file và tải về.
   - **Click-to-Inspect Drawer:** Bấm vào bất kỳ phòng nào sẽ mở bảng trượt bên phải hiển thị: *Căn cứ biểu mẫu*, *Số token & chi phí*, *Bản xem trước file (PDF/PNG/Excel)*, và *Nút Duyệt / Tải xuống*.
   - **Chế độ Tua lại (Time-Travel Replay):** Cho phép tua lại toàn bộ quá trình xử lý của một hồ sơ đã lưu để phân tích lỗi nghiên cứu.

---

## PHẦN 7: CẤU TRÚC THƯ MỤC MONOREPO (CHO ANTIGRAVITY)

```text
research-office-ai/
├── docker-compose.yml              # PostgreSQL+pgvector, Langfuse (optional), Backend, Frontend
├── .env.example                    # API Keys, Model Routing Config, Budget Cap, MAX_RETRIES=2
├── backend/
│   ├── pyproject.toml              # Quản lý bằng uv (Python 3.12)
│   ├── app/
│   │   ├── main.py                 # FastAPI + SSE Endpoint
│   │   ├── core/
│   │   │   ├── config.py           # Settings, Budget Cap, Model Mapping
│   │   │   ├── llm_client.py       # Wrapper LiteLLM (hỗ trợ Caching, Token/Cost tracking)
│   │   │   └── event_bus.py        # Phát sự kiện real-time sang Frontend 3D
│   │   ├── schemas/
│   │   │   ├── event_brief.py      # EventBrief Pydantic v2 (Single Source of Truth)
│   │   │   ├── review.py           # ReviewReport, PatchInstruction, ErrorSeverity
│   │   │   └── state.py            # ResearchOfficeState cho LangGraph
│   │   ├── graph/
│   │   │   ├── workflow.py         # Định nghĩa LangGraph (Nodes, Edges, Parallel Fan-out)
│   │   │   ├── router.py           # AI Điều phối & Adaptive Routing
│   │   │   └── circuit_breaker.py  # Chống vòng lặp, kiểm tra |E_{t+1}| < |E_t|, HITL
│   │   ├── departments/            # Kiến trúc Plugin — mỗi phòng 1 module độc lập
│   │   │   ├── base.py             # Abstract BaseDepartment
│   │   │   ├── doc_dept.py         # docxtpl + LibreOffice PDF
│   │   │   ├── finance_dept.py     # openpyxl + Python budget math
│   │   │   ├── research_dept.py
│   │   │   ├── competition_dept.py
│   │   │   ├── design_dept.py      # Image API + Playwright HTML->PNG/PDF
│   │   │   ├── media_dept.py
│   │   │   ├── video_dept.py       # FFmpeg/MoviePy + TTS
│   │   │   ├── spatial_dept.py     # svgwrite
│   │   │   └── reviewer_dept.py    # Tầng 1 (Python Validator) + Tầng 2 (LLM/VLM)
│   │   ├── storage/
│   │   │   ├── template_store.py   # pgvector tra cứu biểu mẫu & định mức
│   │   │   └── result_store.py     # Lưu hồ sơ đã duyệt & lịch sử sửa tay
│   │   └── templates/              # Thư mục chứa file .docx, .xlsx, .html mẫu sạch
│   └── evaluation/                 # KHUNG THỰC NGHIỆM NGHIÊN CỨU
│       ├── runner.py               # Chạy đối chứng 4 cấu hình (A, B, C, D) & Ablation
│       ├── metrics.py              # Tự động chấm: Format Compliance, Math Errors, Cost, Latency
│       └── dataset/                # Bộ benchmark hồ sơ ẩn danh (VI + EN)
└── frontend/                       # Next.js 15 + Tailwind + React Three Fiber
    ├── src/
    │   ├── components/
    │   │   ├── office3d/           # Scene Isometric 3D, RoomBox, DataFlowLine, StatusBubble
    │   │   ├── office2d/           # Bảng điều khiển 2D dạng thẻ
    │   │   ├── InspectorDrawer.tsx # Xem chi tiết phòng, token, preview file
    │   │   └── HitlModal.tsx       # Hộp thoại duyệt cuối & giải quyết xung đột
    │   └── hooks/
    │       └── useOfficeStream.ts  # Kết nối SSE nhận trạng thái real-time
```

---

## PHẦN 8: LỘ TRÌNH XÂY DỰNG TỪ A–Z (DÀNH CHO ANTIGRAVITY)

Thực hiện tuần tự từng giai đoạn, **hoàn thành và viết test pass 100% giai đoạn trước mới chuyển sang giai đoạn sau**:

1. **Phase 1 — Hạ tầng Lõi & Hợp đồng dữ liệu:**
   - Khởi tạo Monorepo, `docker-compose.yml` (PostgreSQL + pgvector), `llm_client.py` (LiteLLM) và toàn bộ Pydantic schemas (`EventBrief`, `ReviewReport`, `ResearchOfficeState`).
2. **Phase 2 — Số hóa Biểu mẫu & Công cụ Tất định (Deterministic Tools):**
   - Tạo 3 mẫu sạch đầu tiên (`KeHoach.docx`, `DuToan.xlsx`, `Poster.html`) và file `dinh_muc_chi.json`.
   - Viết unit test kiểm chứng `docxtpl` điền không vỡ bảng, `openpyxl` sinh công thức `=SUM` chạy đúng, `Playwright` render Poster tiếng Việt không lỗi font.
3. **Phase 3 — Xây dựng LangGraph, 4 Phòng Lõi & Bộ Ngắt Mạch:**
   - Code `orchestrator`, `doc_dept`, `finance_dept`, `design_dept`, `reviewer_dept` (2 tầng) và `circuit_breaker.py`.
   - Viết test kịch bản cố tình tạo lỗi (ví dụ: tổng dự toán vượt ngân sách hoặc sai ngày trên poster) để chứng minh hệ thống tự sửa 1 vòng và biết tự ngắt mạch leo thang lên người dùng khi gặp bế tắc.
4. **Phase 4 — Mở rộng Đủ Hệ sinh thái Plugin & Trí nhớ tổ chức:**
   - Bổ sung `research_dept`, `competition_dept`, `media_dept`, `video_dept`, `spatial_dept` và `result_store` (lưu lịch sử sửa tay của giảng viên).
   - Bổ sung bộ biểu mẫu tiếng Anh (xin tài trợ nghiên cứu quốc tế) để chứng minh khả năng áp dụng xuyên quốc gia.
5. **Phase 5 — Giao diện 3D Isometric & 2D Control Board:**
   - Kết nối `useOfficeStream.ts` với SSE từ FastAPI.
   - Dựng mặt bằng 3D Isometric với 5+1 trạng thái màu, đường truyền dữ liệu, `InspectorDrawer`, `HitlModal` và tính năng **Time-Travel Replay**.
6. **Phase 6 — Khung Thực nghiệm & Viết Báo cáo Nghiên cứu:**
   - Chạy `evaluation/runner.py` trên bộ dữ liệu ẩn danh (60–100 tác vụ chia 3 mức độ khó) cho 4 cấu hình (A, B, C, D) và 4 kịch bản Ablation Study.
   - Xuất bảng kết quả tự động (CSV/LaTeX) + thực hiện chấm mù với giảng viên để hoàn thiện bài báo nghiên cứu.

---

## PHẦN 9: BẢNG DÒ XÉT & KIỂM TRA CHÉO (SELF-AUDIT CHECKLIST)

Trước khi chốt hoàn thành từng giai đoạn, đối chiếu với bảng kiểm sau để bảo đảm không sai lệch với 2 tài liệu gốc và không làm lố:

- [ ] **Đúng nguyên tắc "Một đầu vào duy nhất":** Người dùng chỉ nhập yêu cầu 1 lần, không phải tự mở từng phòng.
- [ ] **Đúng nguyên tắc "Chỉ gọi phòng cần thiết":** Yêu cầu làm poster chỉ kích hoạt Điều phối → Thiết kế → Kiểm duyệt; các phòng khác ở trạng thái `skipped` (phủ mờ).
- [ ] **Đúng nguyên tắc "AI sáng tạo, Code bảo đảm chính xác":** Không để LLM tự cộng tiền Excel, không để Image AI tự vẽ chữ tiếng Việt lên Poster.
- [ ] **Đúng nguyên tắc "Con người duyệt lần cuối":** Không file nào được lưu chính thức vào Kho kết quả khi chưa qua bước xác nhận của người dùng.
- [ ] **Đạt chuẩn chống lặp & chống cháy túi:** Đã khóa `max_retries = 2`, có kiểm tra giảm lỗi $|E_{t+1}| < |E_t|$ và trần chi phí `budget_cap`.
- [ ] **Đạt chuẩn bảo mật & học thuật:** Dữ liệu thật đã ẩn danh hoàn toàn; hỗ trợ chạy Local LLM; không dùng API cào/lậu; ghi log đầy đủ token, thời gian và chi phí từng bước.