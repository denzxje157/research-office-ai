"use client";

import React from "react";
import dynamic from "next/dynamic";
import { AlertTriangle, Box } from "lucide-react";
import type { Office3DSceneProps } from "./Office3DScene";
import { Office2DBoard } from "@/components/office2d/Office2DBoard";

const DynamicOffice3DScene = dynamic(() => import("./Office3DScene"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full w-full flex-col items-center justify-center gap-3 bg-studio-bg text-studio-muted">
      <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-studio-border bg-white shadow-sm">
        <Box className="h-5 w-5 animate-pulse text-studio-accent" />
      </div>
      <div className="text-sm font-medium text-studio-ink">
        Đang khởi tạo sa bàn Văn phòng 3D Isometric…
      </div>
      <div className="text-xs text-studio-muted">
        Tự động chuyển sang Bảng kiểm toán 2D nếu thiết bị không hỗ trợ WebGL
      </div>
    </div>
  ),
});

interface BoundaryState {
  hasError: boolean;
}

class WebGLErrorBoundary extends React.Component<
  { fallback: React.ReactNode; children: React.ReactNode },
  BoundaryState
> {
  constructor(props: { fallback: React.ReactNode; children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): BoundaryState {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return this.props.fallback;
    }
    return this.props.children;
  }
}

export function Office3DWrapper(props: Office3DSceneProps) {
  return (
    <WebGLErrorBoundary
      fallback={
        <div className="flex h-full flex-col">
          <div className="flex items-center gap-2 border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>
              Trình duyệt không khởi tạo được WebGL 3D. Đã tự động chuyển sang chế độ Bảng Kiểm toán 2D.
            </span>
          </div>
          <div className="flex-1 overflow-auto">
            <Office2DBoard
              roomStatuses={props.roomStatuses}
              roomMetrics={props.roomMetrics}
              activePackets={props.activePackets}
              selectedRoomId={props.selectedRoomId}
              onSelectRoom={props.onSelectRoom}
            />
          </div>
        </div>
      }
    >
      <DynamicOffice3DScene {...props} />
    </WebGLErrorBoundary>
  );
}
