"use client";

import { useMemo, useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { Html, RoundedBox } from "@react-three/drei";
import type * as THREE from "three";
import { ROOM_STATUS_STYLE } from "@/lib/roomCatalog";
import type { RoomCatalogEntry, RoomMetricsSnapshot, RoomStatus } from "@/lib/types";
import { RoomFurniture } from "./RoomFurniture";
import { getZoneCarpetTexture, type CarpetZoneKind } from "./textures";

interface RoomUnit3DProps {
  room: RoomCatalogEntry;
  status: RoomStatus;
  metrics: RoomMetricsSnapshot;
  selected: boolean;
  onSelect: (roomId: RoomCatalogEntry["id"]) => void;
}

function getCarpetKind(room: RoomCatalogEntry): CarpetZoneKind {
  if (room.zone === "storage") return "storage";
  if (room.zone === "control") return "control";
  if (
    room.id === "design" ||
    room.id === "media" ||
    room.id === "video" ||
    room.id === "spatial"
  ) {
    return "creative";
  }
  return "admin";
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
  const ledMatRef = useRef<THREE.MeshStandardMaterial>(null);

  const [w, d] = room.size;
  const statusStyle = ROOM_STATUS_STYLE[status] ?? ROOM_STATUS_STYLE.idle;
  const isPulsing = status === "running" || status === "reviewing" || status === "escalated";
  const isDimmed = status === "skipped" || (!room.implementedInPhase3 && status === "idle");

  const carpetKind = getCarpetKind(room);
  const carpetTex = useMemo(() => getZoneCarpetTexture(carpetKind), [carpetKind]);

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    if (groupRef.current) {
      const targetY = selected ? 0.12 : hovered ? 0.055 : 0;
      groupRef.current.position.y += (targetY - groupRef.current.position.y) * 0.14;
    }
    if (ledMatRef.current) {
      if (isPulsing) {
        ledMatRef.current.emissiveIntensity = 1.05 + Math.sin(t * 4.0) * 0.45;
      } else if (selected) {
        ledMatRef.current.emissiveIntensity = 0.85;
      } else if (status === "completed") {
        ledMatRef.current.emissiveIntensity = 0.55;
      } else {
        ledMatRef.current.emissiveIntensity = 0.1;
      }
    }
  });

  const wallHeight = 0.74;
  const wallThick = 0.1;
  const ledColor = selected ? "#1D4ED8" : statusStyle.hex;
  const ledBloom = isPulsing || selected || status === "completed";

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
      {/* Room Architectural Floor Slab with Procedural Zone Carpet / Stone Texture */}
      <RoundedBox
        args={[w, 0.18, d]}
        radius={0.05}
        smoothness={3}
        position={[0, 0.09, 0]}
        receiveShadow
        castShadow
      >
        <meshStandardMaterial
          map={carpetTex ?? undefined}
          color={
            status === "escalated"
              ? "#FFF1F2"
              : status === "running"
              ? "#F0F7FF"
              : status === "reviewing"
              ? "#FFF7ED"
              : status === "completed"
              ? "#F2FDF6"
              : isDimmed
              ? "#F1F5F9"
              : "#FFFFFF"
          }
          roughness={0.68}
          metalness={0.02}
        />
      </RoundedBox>

      {/* Perimeter LED Status Trim Bars (4 crisp edges) */}
      <group position={[0, 0.192, 0]}>
        <mesh position={[0, 0, d / 2 - 0.045]}>
          <boxGeometry args={[w + 0.02, 0.04, 0.095]} />
          <meshStandardMaterial
            ref={ledMatRef}
            color={ledColor}
            emissive={ledColor}
            emissiveIntensity={ledBloom ? 0.95 : 0.15}
            toneMapped={!ledBloom}
            roughness={0.22}
          />
        </mesh>
        <mesh position={[0, 0, -d / 2 + 0.045]}>
          <boxGeometry args={[w + 0.02, 0.04, 0.095]} />
          <meshStandardMaterial
            color={ledColor}
            emissive={ledColor}
            emissiveIntensity={ledBloom ? 0.85 : 0.15}
            toneMapped={!ledBloom}
            roughness={0.22}
          />
        </mesh>
        <mesh position={[-w / 2 + 0.045, 0, 0]}>
          <boxGeometry args={[0.095, 0.04, d - 0.08]} />
          <meshStandardMaterial
            color={ledColor}
            emissive={ledColor}
            emissiveIntensity={ledBloom ? 0.85 : 0.15}
            toneMapped={!ledBloom}
            roughness={0.22}
          />
        </mesh>
        <mesh position={[w / 2 - 0.045, 0, 0]}>
          <boxGeometry args={[0.095, 0.04, d - 0.08]} />
          <meshStandardMaterial
            color={ledColor}
            emissive={ledColor}
            emissiveIntensity={ledBloom ? 0.85 : 0.15}
            toneMapped={!ledBloom}
            roughness={0.22}
          />
        </mesh>
      </group>

      {/* Low Architectural Cutaway Back Wall + White Top Coping Cap */}
      <RoundedBox
        args={[w - 0.04, wallHeight, wallThick]}
        radius={0.02}
        position={[0, 0.18 + wallHeight / 2, -d / 2 + wallThick / 2]}
        castShadow
        receiveShadow
      >
        <meshStandardMaterial
          color={isDimmed ? "#E6ECF3" : "#FAFBFD"}
          roughness={0.48}
        />
      </RoundedBox>
      <mesh position={[0, 0.18 + wallHeight + 0.015, -d / 2 + wallThick / 2]}>
        <boxGeometry args={[w - 0.02, 0.03, wallThick + 0.03]} />
        <meshStandardMaterial color="#FFFFFF" roughness={0.32} />
      </mesh>
      {/* Subtle architectural baseboard shadow strip */}
      <mesh position={[0, 0.215, -d / 2 + wallThick + 0.012]}>
        <boxGeometry args={[w - 0.16, 0.055, 0.02]} />
        <meshStandardMaterial color="#CBD5E1" roughness={0.65} />
      </mesh>

      {/* Low Cutaway Left Wall + White Top Coping Cap */}
      <RoundedBox
        args={[wallThick, wallHeight, d - 0.12]}
        radius={0.02}
        position={[-w / 2 + wallThick / 2, 0.18 + wallHeight / 2, 0]}
        castShadow
        receiveShadow
      >
        <meshStandardMaterial
          color={isDimmed ? "#E6ECF3" : "#F5F7FA"}
          roughness={0.48}
        />
      </RoundedBox>
      <mesh position={[-w / 2 + wallThick / 2, 0.18 + wallHeight + 0.015, 0]}>
        <boxGeometry args={[wallThick + 0.03, 0.03, d - 0.1]} />
        <meshStandardMaterial color="#FFFFFF" roughness={0.32} />
      </mesh>

      {/* Framed Architectural Glass Partition on Right Wall (with aluminum mullions) */}
      <group position={[w / 2 - 0.04, 0.18, 0]}>
        <mesh position={[0, wallHeight * 0.48, 0]}>
          <boxGeometry args={[0.035, wallHeight * 0.88, d - 0.24]} />
          <meshPhysicalMaterial
            color="#E0F2FE"
            transparent
            opacity={0.26}
            roughness={0.1}
            metalness={0.05}
            clearcoat={1}
          />
        </mesh>
        {/* Top & bottom sleek aluminum rails */}
        <mesh position={[0, wallHeight * 0.94, 0]}>
          <boxGeometry args={[0.055, 0.035, d - 0.2]} />
          <meshStandardMaterial color="#E2E8F0" metalness={0.35} roughness={0.3} />
        </mesh>
        <mesh position={[0, 0.025, 0]}>
          <boxGeometry args={[0.055, 0.04, d - 0.2]} />
          <meshStandardMaterial color="#CBD5E1" metalness={0.3} roughness={0.35} />
        </mesh>
        {/* Vertical glass mullions */}
        {[-d * 0.38, 0, d * 0.38].map((mz, idx) => (
          <mesh key={idx} position={[0, wallHeight * 0.48, mz]}>
            <boxGeometry args={[0.052, wallHeight * 0.92, 0.04]} />
            <meshStandardMaterial color="#E2E8F0" metalness={0.35} roughness={0.3} />
          </mesh>
        ))}
      </group>

      {/* Custom Low-Poly Furniture + Animated AI Agent inside the room */}
      <group position={[0, 0.18, 0]} scale={isDimmed ? 0.96 : 1}>
        <RoomFurniture
          roomId={room.id}
          status={status}
          accentHex={statusStyle.hex}
        />
      </group>

      {/* Elevated High-Contrast Vietnamese HTML Pill (clear of walls, trees & avatars) */}
      <Html
        position={[0, 1.94, -d * 0.44]}
        center
        zIndexRange={[10, 0]}
        style={{ pointerEvents: "none" }}
      >
        <div
          className={[
            "office-3d-label flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold shadow-sm border transition-all",
            selected
              ? "bg-studio-ink text-white border-studio-ink shadow-md scale-105"
              : "bg-white/95 text-studio-ink border-slate-300/90",
          ].join(" ")}
        >
          <span
            style={{ backgroundColor: statusStyle.hex }}
            className={[
              "inline-block h-2 w-2 rounded-full shrink-0",
              isPulsing ? "animate-pulse" : "",
            ].join(" ")}
          />
          <span>{room.shortVi}</span>
          {metrics.retryCount > 0 && (
            <span className="rounded-full bg-orange-100 px-1.5 text-[9.5px] font-mono font-bold text-orange-700">
              v{metrics.retryCount + 1}
            </span>
          )}
          {!room.implementedInPhase3 && status === "idle" && (
            <span className="rounded bg-slate-200/80 px-1 text-[9px] font-semibold text-slate-600">
              P4
            </span>
          )}
        </div>
      </Html>
    </group>
  );
}
