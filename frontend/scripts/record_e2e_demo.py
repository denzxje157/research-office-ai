"""Record a live End-to-End 3D ResearchOffice AI demo video via Playwright.

Requires:
  - Backend FastAPI running on http://localhost:8000 (uv run python -m app.main)
  - Frontend Next.js running on http://localhost:3000 (npm run start / npm run dev)
  - Configured LLM provider in .env (e.g. local Ollama qwen3:4b or Cloud API)

Outputs:
  - frontend/screenshots/research_office_e2e_demo.webm
  - frontend/screenshots/research_office_e2e_demo.mp4 (if ffmpeg is available)
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SCREENSHOT_DIR = ROOT / "frontend" / "screenshots"
VIDEO_RAW_DIR = SCREENSHOT_DIR / "video_raw"
FINAL_WEBM = SCREENSHOT_DIR / "research_office_e2e_demo.webm"
FINAL_MP4 = SCREENSHOT_DIR / "research_office_e2e_demo.mp4"


def wait_http_ok(url: str, timeout: float = 25.0) -> None:
    deadline = time.time() + timeout
    last_err: Exception | None = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                if 200 <= resp.status < 400:
                    return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        time.sleep(0.5)
    raise RuntimeError(f"Service at {url} is not reachable: {last_err}")


def main() -> int:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    if VIDEO_RAW_DIR.exists():
        shutil.rmtree(VIDEO_RAW_DIR)
    VIDEO_RAW_DIR.mkdir(parents=True, exist_ok=True)

    wait_http_ok("http://127.0.0.1:8000/health")
    wait_http_ok("http://127.0.0.1:3000/")
    print("[DEMO] Backend (:8000) & Frontend (:3000) are healthy.", flush=True)

    console_errors: list[str] = []
    page_errors: list[str] = []
    video_path: Path | None = None

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
            ],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            record_video_dir=str(VIDEO_RAW_DIR),
            record_video_size={"width": 1440, "height": 900},
            accept_downloads=True,
        )
        page = context.new_page()
        page.on(
            "console",
            lambda msg: console_errors.append(f"[{msg.type}] {msg.text}")
            if msg.type == "error"
            else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        # Act 1: Open 3D Isometric Studio overview
        print("[ACT 1] Opening http://localhost:3000 in 3D Isometric mode...", flush=True)
        page.goto("http://localhost:3000/", wait_until="networkidle", timeout=30000)
        page.wait_for_selector("canvas", timeout=15000)
        page.evaluate("() => document.fonts.ready")
        page.wait_for_timeout(2500)

        # Act 2: Create a real live run ("Demo Nhanh — Chỉ làm Poster")
        print("[ACT 2] Launching live run: Demo Nhanh — Chỉ làm Poster...", flush=True)
        page.get_by_role("button", name="Phiên mới").click()
        page.wait_for_timeout(900)
        page.get_by_role("button", name="Demo Nhanh — Chỉ làm Poster").click()
        page.wait_for_timeout(1400)
        page.get_by_role("button", name="Bắt đầu chạy phiên mới").click()

        # Wait live while rooms glow, agents work, poster renders, and reviewer audits!
        approve_btn = page.get_by_role("button", name="Phê duyệt & Lưu Kho")
        escalate_btn = page.get_by_role("button", name="Mở bảng Quyết định HITL")

        t0 = time.perf_counter()
        deadline = t0 + 300.0
        captured_mid_shot = False
        paused_state = ""

        while time.perf_counter() < deadline:
            if approve_btn.is_visible():
                paused_state = "AWAITING_FINAL_APPROVAL"
                break
            if escalate_btn.is_visible():
                paused_state = "NEEDS_HUMAN_DECISION"
                break
            if not captured_mid_shot and (time.perf_counter() - t0) > 12.0:
                page.screenshot(path=str(SCREENSHOT_DIR / "office_3d_isometric.png"))
                captured_mid_shot = True
                print("[ACT 2] Captured live mid-run 3D overview screenshot.", flush=True)
            page.wait_for_timeout(1200)

        elapsed = time.perf_counter() - t0
        print(f"[ACT 2] Live run paused at {paused_state} in {elapsed:.1f}s.", flush=True)
        if not paused_state:
            raise TimeoutError("Live demo run did not reach approval/escalation gate within 300s.")

        # If by rare chance local LLM triggered escalation, resolve gracefully with accept_current
        if paused_state == "NEEDS_HUMAN_DECISION":
            print("[ACT 2b] Escalation detected — resolving cleanly via HITL modal...", flush=True)
            escalate_btn.click()
            page.wait_for_timeout(1000)
            accept_opt = page.get_by_text("Chấp nhận bản nháp")
            if accept_opt.count() > 0:
                accept_opt.first.click()
                page.wait_for_timeout(600)
            page.get_by_role("button", name="Xác nhận & Tiếp tục luồng").click()
            approve_btn.wait_for(state="visible", timeout=45000)

        page.wait_for_timeout(1500)

        # Act 3: Zoom to Cận cảnh Lõi + Inspect 2-Tier Review + Approve to Result Archive
        print("[ACT 3] Zooming to Cận cảnh Lõi, inspecting Review, and Approving...", flush=True)
        page.get_by_role("button", name="Cận cảnh Lõi").click()
        page.wait_for_timeout(2400)
        page.screenshot(path=str(SCREENSHOT_DIR / "office_3d_closeup.png"))

        review_tab = page.locator("aside button", has_text="Kiểm duyệt").first
        review_tab.click()
        page.wait_for_timeout(2400)

        approve_btn.click()
        page.locator("header span", has_text="Đã duyệt & Lưu kho").first.wait_for(
            state="visible", timeout=30000
        )
        print("[ACT 3] Approved! Status transitioned to COMPLETED & Result Archive lit up.", flush=True)
        page.wait_for_timeout(2500)

        # Act 4: Return to Toàn cảnh, view inline Poster_VN.png + Lightbox + Real PDF download + Replay
        print("[ACT 4] Viewing approved Poster_VN.png, downloading PDF, and testing Replay...", flush=True)
        page.get_by_role("button", name="Toàn cảnh").click()
        page.wait_for_timeout(1500)

        artifacts_tab = page.locator("aside button", has_text="Sản phẩm").first
        artifacts_tab.click()
        page.wait_for_timeout(2000)

        zoom_btn = page.get_by_role("button", name="Phóng to").first
        if zoom_btn.is_visible():
            zoom_btn.click()
            page.wait_for_timeout(2500)
            # Close lightbox cleanly by clicking top-right X or Escape/backdrop
            page.mouse.click(20, 20)
            page.wait_for_timeout(1000)

        # Trigger real file download (Poster_VN.pdf) and verify bytes > 0
        pdf_card = page.locator("aside div", has_text="Poster_VN.pdf").locator("a", has_text="Tải tệp thật").first
        if pdf_card.count() > 0:
            with page.expect_download(timeout=15000) as dl_info:
                pdf_card.click()
            dl = dl_info.value
            dl_target = VIDEO_RAW_DIR / dl.suggested_filename
            dl.save_as(str(dl_target))
            print(
                f"[ACT 4] Verified real download: {dl.suggested_filename} "
                f"({dl_target.stat().st_size} bytes)",
                flush=True,
            )
            page.wait_for_timeout(1200)

        # Scrub Time-Travel Replay smoothly then return to LIVE
        slider = page.locator("input[aria-label='Thanh tua Time-Travel Replay']")
        if slider.count() > 0:
            max_val = int(slider.get_attribute("max") or "0")
            if max_val > 4:
                slider.fill(str(max(1, max_val // 2)))
                page.wait_for_timeout(1800)
                live_btn = page.get_by_role("button", name="TUA LẠI • Về LIVE")
                if live_btn.count() > 0:
                    live_btn.click()
                    page.wait_for_timeout(2000)

        # Finalize video
        vid = page.video
        context.close()
        browser.close()
        if vid is not None:
            video_path = Path(vid.path())

    if video_path and video_path.is_file():
        shutil.copy2(video_path, FINAL_WEBM)
        print(f"[VIDEO] Saved WebM: {FINAL_WEBM} ({FINAL_WEBM.stat().st_size:,} bytes)", flush=True)

        ffmpeg_bin = shutil.which("ffmpeg")
        if ffmpeg_bin:
            cmd = [
                ffmpeg_bin,
                "-y",
                "-i",
                str(FINAL_WEBM),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "22",
                str(FINAL_MP4),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode == 0 and FINAL_MP4.is_file():
                print(
                    f"[VIDEO] Converted MP4: {FINAL_MP4} ({FINAL_MP4.stat().st_size:,} bytes)",
                    flush=True,
                )
            else:
                print(f"[VIDEO] ffmpeg conversion skipped (exit {proc.returncode}).", flush=True)
        else:
            print("[VIDEO] ffmpeg not installed; WebM saved and ready to play in Edge/Chrome/VLC.", flush=True)

    print(f"[CHECK] Console errors: {len(console_errors)}", flush=True)
    for err in console_errors:
        print("  CONSOLE_ERR:", err)
    print(f"[CHECK] Page errors: {len(page_errors)}", flush=True)
    for err in page_errors:
        print("  PAGE_ERR:", err)

    return 1 if (console_errors or page_errors) else 0


if __name__ == "__main__":
    sys.exit(main())
