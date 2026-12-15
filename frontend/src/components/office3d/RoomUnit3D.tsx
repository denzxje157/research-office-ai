"use client";

import { useMemo, useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { Html, RoundedBox } from "@react-three/drei";
import type * as THREE from "three";
import { ROOM_ACTION_HINTS } from "@/lib/roomCatalog";
import type { RoomCatalogEntry, RoomId, RoomMetricsSnapshot, RoomStatus } from "@/lib/types";
import { RoomFurniture } from "./RoomFurniture";
import { getRoomFloorTexture, type RoomFloorPatternKind } from "./textures";

interface RoomUnit3DProps {
  room: RoomCatalogEntry;
  status: RoomStatus;
  metrics: RoomMetricsSnapshot;
  selected: boolean;
  onSelect: (roomId: RoomId) => void;
}

const ROOM_FLOOR_PATTERN: Record<RoomId, RoomFloorPatternKind> = {
  template_repo: "light_grid",
  orchestrator: "dark_grid",
  event_brief_store: "light_grid",
  document: "olive_plank",
  finance: "emerald_grid",
  design: "sage_plank",
  research: "dark_grid",
  media: "purple_dot",
  video: "dark_grid",
  spatial: "mint_tile",
  competition: "olive_plank",
  reviewer: "sage_plank",
  result_archive: "espresso_wood",
};

const ROOM_WALL_ACCENT: Record<RoomId, string> = {
  template_repo: "#94A3B8",
  orchestrator: "#38BDF8",
  event_brief_store: "#7C3AED",
  document: "#D97706",
  finance: "#16A34A",
  design: "#EC4899",
  research: "#0284C7",
  media: "#A855F7",
  video: "#22C55E",
  spatial: "#2563EB",
  competition: "#F59E0B",
  reviewer: "#EA580C",
  result_archive: "#B87D00",
};

function getShortStatusBadge(
  status: RoomStatus,
  zone: RoomCatalogEntry["zone"]
): { text: string; pillClass: string } {
  switch (status) {
    case "running":
      return {
        text: "● Đang chạy",
        pillClass: "bg-blue-600 text-white shadow-xs",
      };
    case "reviewing":
      return {
        text: "● Đang kiểm tra",
        pillClass: "bg-orange-500 text-white shadow-xs",
      };
    case "completed":
      return {
        text: "Xong",
        pillClass: "bg-emerald-100 text-emerald-700 font-bold",
      };
    case "escalated":
      return {
        text: "● Cần duyệt",
        pillClass: "bg-red-600 text-white shadow-xs",
      };
    case "failed":
      return {
        text: "Lỗi",
        pillClass: "bg-red-100 text-red-700 font-bold",
      };
    case "skipped":
      return {
        text: "Bỏ qua",
        pillClass: "bg-slate-200/80 text-slate-500",
      };
    default:
      return {
        text: zone === "storage" ? "Kho dữ liệu" : "Chờ",
        pillClass: "bg-slate-100 text-slate-600",
      };
  }
}

export function RoomUnit3D({
  room,
  status,
  metrics,
  selected,
  onSelect,
}: RoomUnit3DProps) {
  const [hovered, setHovered] = useState(false);
  const groupRef = useRef<THREE.Group>(null);
  const auraRef = useRef<THREE.MeshStandardMaterial>(null);

  const [w, d] = room.size;
  const isRunning = status === "running";
  const isReviewing = status === "reviewing";
  const isEscalated = status === "escalated" || status === "failed";
  const isActiveGlow = isRunning || isReviewing || isEscalated;
  const isSkipped = status === "skipped";

  const floorTex = useMemo(
    () => getRoomFloorTexture(ROOM_FLOOR_PATTERN[room.id]),
    [room.id]
  );

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    if (groupRef.current) {
      const targetY = selected ? 0.14 : hovered ? 0.06 : 0;
      groupRef.current.position.y += (targetY - groupRef.current.position.y) * 0.16;
    }
    if (auraRef.current) {
      if (isActiveGlow) {
        auraRef.current.emissiveIntensity = 1.45 + Math.sin(t * 4.2) * 0.55;
      } else if (selected) {
        auraRef.current.emissiveIntensity = 1.1;
      } else if (status === "completed") {
        auraRef.current.emissiveIntensity = 0.55;
      } else {
        auraRef.current.emissiveIntensity = 0.12;
      }
    }
  });

  const wallHeight = 1.42;
  const wallThick = 0.13;
  const trimColor = isRunning
    ? "#2563EB"
    : isReviewing
    ? "#EA580C"
    : isEscalated
    ? "#DC2626"
    : selected
    ? "#1D4ED8"
    : ROOM_WALL_ACCENT[room.id];

  const badge = getShortStatusBadge(status, room.zone);
  const actionHint = ROOM_ACTION_HINTS[room.id];

  return (
    <group
      ref={groupRef}
      position={[room.position[0], 0, room.position[2]]}
      onClick={(e) => {
        e.stopPropagation();
        onSelect(room.id);
      }}
      onPointerOver={(e) => {
        e.stopPropagation();
        setHovered(true);
        document.body.style.cursor = "pointer";
      }}
      onPointerOut={(e) => {
        e.stopPropagation();
        setHovered(false);
        document.body.style.cursor = "auto";
      }}
    >
      {/* Room Floor Slab with Iconic Themed Surface Texture */}
      <RoundedBox
        args={[w, 0.2, d]}
        radius={0.04}
        smoothness={2}
        position={[0, 0.1, 0]}
        receiveShadow
        castShadow
      >
        <meshStandardMaterial
          map={floorTex ?? undefined}
          color={isSkipped ? "#CBD5E1" : "#FFFFFF"}
          roughness={0.62}
          metalness={0.04}
        />
      </RoundedBox>

      {/* Active Radiant Floor Glow Strips (4 crisp edges that catch Bloom when active!) */}
      <group position={[0, 0.21, 0]}>
        <mesh position={[0, 0, d / 2 - 0.05]}>
          <boxGeometry args={[w, 0.05, 0.1]} />
          <meshStandardMaterial
            ref={auraRef}
            color={trimColor}
            emissive={trimColor}
            emissiveIntensity={isActiveGlow ? 1.55 : 0.25}
            toneMapped={!isActiveGlow && !selected}
          />
        </mesh>
        <mesh position={[0, 0, -d / 2 + 0.05]}>
          <boxGeometry args={[w, 0.05, 0.1]} />
          <meshStandardMaterial
            color={trimColor}
            emissive={trimColor}
            emissiveIntensity={isActiveGlow ? 1.55 : 0.25}
            toneMapped={!isActiveGlow && !selected}
          />
        </mesh>
        <mesh position={[-w / 2 + 0.05, 0, 0]}>
          <boxGeometry args={[0.1, 0.05, d - 0.1]} />
          <meshStandardMaterial
            color={trimColor}
            emissive={trimColor}
            emissiveIntensity={isActiveGlow ? 1.55 : 0.25}
            toneMapped={!isActiveGlow && !selected}
          />
        </mesh>
        <mesh position={[w / 2 - 0.05, 0, 0]}>
          <boxGeometry args={[0.1, 0.05, d - 0.1]} />
          <meshStandardMaterial
            color={trimColor}
            emissive={trimColor}
            emissiveIntensity={isActiveGlow ? 1.55 : 0.25}
            toneMapped={!isActiveGlow && !selected}
          />
        </mesh>
      </group>

      {/* Crisp Clean White Cutaway Back Wall + Glowing Top Edge Trim */}
      <mesh
        position={[0, 0.2 + wallHeight / 2, -d / 2 + wallThick / 2]}
        castShadow
        receiveShadow
      >
        <boxGeometry args={[w, wallHeight, wallThick]} />
        <meshStandardMaterial color={isSkipped ? "#E2E8F0" : "#FFFFFF"} roughness={0.42} />
      </mesh>
      <mesh position={[0, 0.2 + wallHeight + 0.025, -d / 2 + wallThick / 2]}>
        <boxGeometry args={[w, 0.05, wallThick + 0.015]} />
        <meshStandardMaterial
          color={trimColor}
          emissive={trimColor}
          emissiveIntensity={isActiveGlow ? 1.35 : 0.3}
          toneMapped={!isActiveGlow}
        />
      </mesh>

      {/* Crisp Clean White Cutaway Left Wall WITH Architectural Doorway Opening on interior rooms */}
      {(() => {
        const hasInteriorDoor =
          room.id !== "template_repo" &&
          room.id !== "document" &&
          room.id !== "media" &&
          room.id !== "reviewer";
        if (!hasInteriorDoor) {
          return (
            <group>
              <mesh
                position={[-w / 2 + wallThick / 2, 0.2 + wallHeight / 2, 0]}
                castShadow
                receiveShadow
              >
                <boxGeometry args={[wallThick, wallHeight, d]} />
                <meshStandardMaterial color={isSkipped ? "#E2E8F0" : "#F8FAFC"} roughness={0.45} />
              </mesh>
              <mesh position={[-w / 2 + wallThick / 2, 0.2 + wallHeight + 0.025, 0]}>
                <boxGeometry args={[wallThick + 0.015, 0.05, d]} />
                <meshStandardMaterial
                  color={trimColor}
                  emissive={trimColor}
                  emissiveIntensity={isActiveGlow ? 1.35 : 0.3}
                  toneMapped={!isActiveGlow}
                />
              </mesh>
            </group>
          );
        }
        const doorW = Math.min(1.25, d * 0.36);
        const backSeg = (d - doorW) * 0.62;
        const frontSeg = d - doorW - backSeg;
        const backCenterZ = -d / 2 + backSeg / 2;
        const frontCenterZ = d / 2 - frontSeg / 2;
        const doorCenterZ = -d / 2 + backSeg + doorW / 2;
        return (
          <group>
            {/* Back wall segment before doorway */}
            <mesh
              position={[-w / 2 + wallThick / 2, 0.2 + wallHeight / 2, backCenterZ]}
              castShadow
              receiveShadow
            >
              <boxGeometry args={[wallThick, wallHeight, backSeg]} />
              <meshStandardMaterial color={isSkipped ? "#E2E8F0" : "#F8FAFC"} roughness={0.45} />
            </mesh>
            {/* Front wall segment after doorway */}
            <mesh
              position={[-w / 2 + wallThick / 2, 0.2 + wallHeight / 2, frontCenterZ]}
              castShadow
              receiveShadow
            >
              <boxGeometry args={[wallThick, wallHeight, frontSeg]} />
              <meshStandardMaterial color={isSkipped ? "#E2E8F0" : "#F8FAFC"} roughness={0.45} />
            </mesh>
            {/* Architectural Doorway Wood Threshold Strip */}
            <mesh position={[-w / 2 + wallThick / 2, 0.22, doorCenterZ]}>
              <boxGeometry args={[wallThick + 0.06, 0.04, doorW]} />
              <meshStandardMaterial color="#D6B994" roughness={0.55} />
            </mesh>
            {/* Top accent trim running cleanly across segments */}
            <mesh position={[-w / 2 + wallThick / 2, 0.2 + wallHeight + 0.025, backCenterZ]}>
              <boxGeometry args={[wallThick + 0.015, 0.05, backSeg]} />
              <meshStandardMaterial
                color={trimColor}
                emissive={trimColor}
                emissiveIntensity={isActiveGlow ? 1.35 : 0.3}
                toneMapped={!isActiveGlow}
              />
            </mesh>
            <mesh position={[-w / 2 + wallThick / 2, 0.2 + wallHeight + 0.025, frontCenterZ]}>
              <boxGeometry args={[wallThick + 0.015, 0.05, frontSeg]} />
              <meshStandardMaterial
                color={trimColor}
                emissive={trimColor}
                emissiveIntensity={isActiveGlow ? 1.35 : 0.3}
                toneMapped={!isActiveGlow}
              />
            </mesh>
          </group>
        );
      })()}

      {/* Iconic Room Interior Furniture & Live Effects */}
      <group position={[0, 0.2, 0]} scale={isSkipped ? 0.96 : 1}>
        <RoomFurniture roomId={room.id} status={status} />
      </group>

      {/* Reference-Style Floating Vietnamese Pill + Compact Non-Obstructive Action Tooltip */}
      <Html
        position={[
          room.id === "orchestrator" ? -0.45 : 0,
          room.id === "orchestrator" ? 1.48 : 2.02,
          room.id === "orchestrator"
            ? 0.45
            : room.id === "event_brief_store"
            ? 0.45
            : -d * 0.22,
        ]}
        center
        zIndexRange={[15, 0]}
        style={{ pointerEvents: "none" }}
      >
        <div className="office-3d-label flex flex-col items-center gap-0.5">
          {/* Compact 1-line action tooltip (only when selected or actively running/reviewing) */}
          {(selected || isRunning || isReviewing) && (
            <div className="max-w-[170px] truncate rounded-md bg-slate-900/95 px-2 py-0.5 text-[9.5px] font-medium text-white shadow-md border border-slate-700">
              {actionHint}
            </div>
          )}

          {/* Crisp White Pill with Room Name + Status Sub-Pill */}
          <div
            className={[
              "flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-bold shadow-md border transition-all",
              selected
                ? "bg-studio-ink text-white border-studio-ink scale-105"
                : "bg-white/95 text-slate-900 border-slate-200/90",
            ].join(" ")}
          >
            <span>{room.shortVi}</span>
            <span
              className={[
                "rounded-full px-2 py-0.5 text-[10px] font-semibold leading-none",
                badge.pillClass,
              ].join(" ")}
            >
              {badge.text}
            </span>
            {metrics.retryCount > 0 && (
              <span className="rounded-full bg-orange-100 px-1.5 py-0.5 font-mono text-[9.5px] font-bold text-orange-700 leading-none">
                v{metrics.retryCount + 1}
              </span>
            )}
          </div>
        </div>
      </Html>
    </group>
  );
}
