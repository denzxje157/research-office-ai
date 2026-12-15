"use client";

import {
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
  Radio,
  RotateCcw,
} from "lucide-react";
import { ROOM_CATALOG } from "@/lib/roomCatalog";
import type { TelemetryEvent } from "@/lib/types";

interface ReplayTimelineBarProps {
  totalEvents: number;
  replayIndex: number | null;
  isPlaying: boolean;
  currentEvent: TelemetryEvent | null;
  onChangeIndex: (idx: number) => void;
  onTogglePlay: () => void;
  onStep: (delta: number) => void;
  onReturnToLive: () => void;
}

export function ReplayTimelineBar({
  totalEvents,
  replayIndex,
  isPlaying,
  currentEvent,
  onChangeIndex,
  onTogglePlay,
  onStep,
  onReturnToLive,
}: ReplayTimelineBarProps) {
  const isLive = replayIndex === null;
  const maxIdx = Math.max(0, totalEvents - 1);
  const sliderValue = isLive ? maxIdx : Math.min(replayIndex, maxIdx);

  return (
    <footer className="flex flex-wrap items-center gap-3 border-t border-studio-border bg-white px-4 py-2.5">
      {/* Transport Controls */}
      <div className="flex items-center gap-1">
        <button
          type="button"
          disabled={totalEvents === 0}
          onClick={() => onStep(-1)}
          className="rounded-lg border border-studio-border bg-white p-1.5 text-studio-ink hover:bg-slate-100 disabled:opacity-40"
          title="Bước trước"
        >
          <ChevronLeft className="h-4 w-4" />
        </button>
        <button
          type="button"
          disabled={totalEvents === 0}
          onClick={onTogglePlay}
          className="inline-flex items-center justify-center rounded-lg bg-studio-ink p-1.5 text-white hover:bg-slate-800 disabled:opacity-40"
          title={isPlaying ? "Tạm dừng tua lại" : "Phát lại Time-Travel Replay"}
        >
          {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </button>
        <button
          type="button"
          disabled={totalEvents === 0}
          onClick={() => onStep(1)}
          className="rounded-lg border border-studio-border bg-white p-1.5 text-studio-ink hover:bg-slate-100 disabled:opacity-40"
          title="Bước tiếp theo"
        >
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>

      {/* Mode Badge */}
      <div className="flex items-center gap-1.5">
        {isLive ? (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700">
            <Radio className="h-3 w-3 animate-pulse" />
            LIVE
          </span>
        ) : (
          <button
            type="button"
            onClick={onReturnToLive}
            className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700 hover:bg-blue-100"
            title="Quay lại trạng thái trực tiếp mới nhất"
          >
            <RotateCcw className="h-3 w-3" />
            TUA LẠI • Về LIVE
          </button>
        )}
        <span className="font-mono text-[11px] text-studio-muted">
          {totalEvents > 0 ? `${sliderValue + 1}/${totalEvents}` : "0/0"}
        </span>
      </div>

      {/* Scrubber Slider */}
      <div className="min-w-[160px] flex-1">
        <input
          type="range"
          min={0}
          max={maxIdx}
          value={sliderValue}
          disabled={totalEvents === 0}
          onChange={(e) => onChangeIndex(Number(e.target.value))}
          aria-label="Thanh tua Time-Travel Replay"
          className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-slate-200 accent-studio-accent disabled:cursor-not-allowed"
        />
      </div>

      {/* Current Event Caption */}
      <div className="hidden min-w-0 max-w-md items-center gap-2 text-xs text-studio-ink xl:flex">
        {currentEvent ? (
          <>
            <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-studio-ink">
              {ROOM_CATALOG[currentEvent.room_id]?.shortVi ?? currentEvent.room_id}
            </span>
            <span className="truncate text-[11px] text-studio-muted" title={currentEvent.message}>
              {currentEvent.message}
            </span>
          </>
        ) : (
          <span className="text-[11px] text-studio-muted">
            Chọn phiên chạy hoặc khởi tạo yêu cầu mới để xem trực quan luồng xử lý
          </span>
        )}
      </div>
    </footer>
  );
}
