"""Standalone live-LLM smoke test CLI (NOT executed by pytest).

Loads API keys and model routing from .env (supports Gemini, OpenRouter, OpenAI,
Anthropic, DeepSeek, or Local Ollama via LiteLLM), executes a real end-to-end
ResearchOffice AI LangGraph run through RunManager, and prints resolved models,
selected vs skipped rooms, tokens, USD cost, wall time, two-tier review results,
generated real file paths, and events.jsonl path.

Usage:
    cd backend
    uv run python scripts/smoke_live_llm.py --dry-check
    uv run python scripts/smoke_live_llm.py --scenario poster --auto-approve
    uv run python scripts/smoke_live_llm.py --scenario conference --auto-approve
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.core.llm_client import LiteLLMClient  # noqa: E402
from app.departments import create_default_registry  # noqa: E402
from app.schemas.common import WorkflowStatus  # noqa: E402
from app.schemas.telemetry import TelemetryEvent  # noqa: E402
from app.services.run_manager import RunManager  # noqa: E402
from app.storage.artifact_storage import ArtifactStorage  # noqa: E402
from app.storage.template_store import TemplateRepository  # noqa: E402

SCENARIOS = {
    "poster": (
        "Chỉ làm poster cho Hội thảo Khoa học Trí tuệ Nhân tạo trong Giáo dục Đại học 2026 "
        "của Trường Đại học Lạc Hồng, tổ chức ngày 15/05/2026 lúc 08:00 - 11:30 tại "
        "Hội trường A301 - Cơ sở 1, quy mô 120 đại biểu."
    ),
    "conference": (
        "Lập trọn bộ kế hoạch tổ chức, bảng dự toán kinh phí (trần ngân sách 25.000.000 VNĐ) "
        "và poster truyền thông cho Hội thảo Khoa học Trí tuệ Nhân tạo trong Giáo dục Đại học "
        "2026 của Trường Đại học Lạc Hồng, tổ chức ngày 15/05/2026 lúc 08:00 - 11:30 tại "
        "Hội trường A301 - Cơ sở 1, quy mô 120 đại biểu."
    ),
}


def _load_env_files() -> None:
    root_env = BACKEND_DIR.parent / ".env"
    backend_env = BACKEND_DIR / ".env"
    if root_env.is_file():
        load_dotenv(root_env, override=False)
    if backend_env.is_file():
        load_dotenv(backend_env, override=True)


def _check_provider_ready(model_name: str, ollama_url: str) -> str:
    lower = model_name.lower()
    if lower.startswith(("ollama/", "ollama_chat/")):
        try:
            r = httpx.get(f"{ollama_url.rstrip('/')}/api/version", timeout=2.0)
            return f"READY (Ollama HTTP {r.status_code})"
        except Exception:
            return f"NOT READY (Ollama unreachable at {ollama_url})"
    env_map = {
        "gemini/": "GEMINI_API_KEY",
        "openrouter/": "OPENROUTER_API_KEY",
        "openai/": "OPENAI_API_KEY",
        "anthropic/": "ANTHROPIC_API_KEY",
        "deepseek/": "DEEPSEEK_API_KEY",
    }
    for prefix, env_key in env_map.items():
        if lower.startswith(prefix):
            val = os.getenv(env_key, "").strip()
            return f"READY ({env_key} set)" if val else f"MISSING ({env_key} is empty)"
    return "UNKNOWN PROVIDER"


def run_dry_check() -> None:
    """Validate .env configuration and provider readiness without spending any tokens."""
    _load_env_files()
    settings = Settings()
    print("=== ResearchOffice AI Smoke Dry-Check (0 tokens) ===")
    print(f"Experiment Mode   : {settings.experiment_mode.value}")
    print(f"Max Retries       : {settings.max_retries}")
    print(f"Max Cost / Run    : ${settings.max_cost_usd_per_run:.4f}")
    print(f"Rate-Limit Retries: {settings.llm_max_rate_limit_retries}")
    print(f"Ollama Base URL   : {settings.local_ollama_base_url}")
    print("\nConfigured Role Models:")
    roles = [
        ("ORCHESTRATOR", settings.orchestrator_model),
        ("FAST", settings.fast_model),
        ("STRONG", settings.strong_model),
        ("VISION", settings.vision_model),
    ]
    for role, model in roles:
        status = _check_provider_ready(model, settings.local_ollama_base_url)
        print(f"  - {role:<12}: {model} -> {status}")


async def run_smoke(scenario: str, auto_approve: bool) -> None:
    _load_env_files()
    settings = Settings()
    llm_client = LiteLLMClient(settings)
    storage = ArtifactStorage()
    repo = TemplateRepository(database_url=settings.database_url, allow_fallback=True)
    manager = RunManager(
        settings=settings,
        llm_client=llm_client,
        registry=create_default_registry(),
        artifact_storage=storage,
        template_repo=repo,
        use_postgres_checkpointer=False,
        allow_db_fallback=True,
    )
    await manager.startup()
    try:
        prompt = SCENARIOS[scenario]
        print(f"=== ResearchOffice AI Live LLM Smoke Test ({scenario}) ===")
        t0 = time.perf_counter()
        summary = await manager.start_run(user_request=prompt)
        detail = await manager.wait_for_run(summary.run_id, timeout=300.0)
        wall_sec = time.perf_counter() - t0

        jsonl_path = storage.base_dir / "runs" / detail.run_id / "events.jsonl"
        resolved_by_room: dict[str, str] = {}
        if jsonl_path.is_file():
            for ln in jsonl_path.read_text(encoding="utf-8").splitlines():
                if not ln.strip():
                    continue
                ev = TelemetryEvent.model_validate_json(ln)
                if ev.event_type == "llm_call" and ev.resolved_model:
                    resolved_by_room[ev.room_id.value] = ev.resolved_model

        print(f"\nRun ID            : {detail.run_id}")
        print(f"Workflow Status   : {detail.status.value}")
        print(f"Wall Time         : {wall_sec:.2f}s")
        print(
            f"Tokens            : total={detail.total_tokens} "
            f"(in={detail.total_input_tokens}, out={detail.total_output_tokens})"
        )
        print(f"Total Cost USD    : ${detail.total_cost_usd:.6f}")

        print("\nResolved Models per Room:")
        for room, model in resolved_by_room.items():
            print(f"  - {room}: {model}")

        if detail.routing_plan is not None:
            sel = [a.value for a in detail.routing_plan.selected_agents]
            skp = [a.value for a in detail.routing_plan.skipped_agents]
            print(f"\nSelected Rooms    : {sel}")
            print(f"Skipped Rooms     : {skp}")

        if detail.review_reports:
            latest = detail.review_reports[-1]
            print(f"\nReview Status     : {latest.status} ({latest.summary})")
            print(f"Tier2 Skipped     : {latest.tier2_skipped_agents}")
            for iss in latest.issues:
                print(
                    f"  - [{iss.severity}/{iss.source_layer}] "
                    f"{iss.error_signature}: {iss.message}"
                )

        print("\nGenerated Artifacts:")
        for art in detail.artifacts:
            print(f"  - [{art.artifact_type}] approved={art.approved} -> {art.file_path}")
        print(f"Events JSONL      : {jsonl_path}")

        if auto_approve and detail.status == WorkflowStatus.AWAITING_FINAL_APPROVAL:
            final_detail = await manager.approve_run(
                detail.run_id,
                approved=True,
                decided_by="smoke_cli",
                notes="Approved via smoke_live_llm.py",
            )
            print(f"\nAuto-Approved -> Status: {final_detail.status.value}")
    finally:
        await manager.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description="Live LLM smoke test for ResearchOffice AI.")
    parser.add_argument(
        "--scenario",
        choices=sorted(SCENARIOS.keys()),
        default="poster",
        help="Built-in smoke scenario: poster | conference.",
    )
    parser.add_argument(
        "--dry-check",
        action="store_true",
        help="Check .env and provider readiness without making any LLM calls.",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Automatically approve at human_approval_gate if review passes.",
    )
    args = parser.parse_args()
    if args.dry_check:
        run_dry_check()
        return
    asyncio.run(run_smoke(args.scenario, args.auto_approve))


if __name__ == "__main__":
    main()
