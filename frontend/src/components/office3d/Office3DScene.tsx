"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import {
  ContactShadows,
  Environment,
  Html,
  Lightformer,
  OrbitControls,
  OrthographicCamera,
  RoundedBox,
} from "@react-three/drei";
import { Bloom, EffectComposer, N8AO } from "@react-three/postprocessing";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import { Compass, Focus, RotateCcw } from "lucide-react";
import { ALL_ROOM_IDS, ROOM_CATALOG, ROOM_STATUS_STYLE } from "@/lib/roomCatalog";
import type {
  ActiveDataPacket,
  RoomId,
  RoomMetricsSnapshot,
  RoomStatus,
} from "@/lib/types";
import { RoomUnit3D } from "./RoomUnit3D";
import { StudioPlant } from "./RoomFurniture";
import { DataFlowArcs } from "./DataFlowArcs";
import { getWarmOakTexture } from "./textures";

export interface Office3DSceneProps {
  roomStatuses: Record<RoomId, RoomStatus>;
  roomMetrics: Record<RoomId, RoomMetricsSnapshot>;
  activePackets: ActiveDataPacket[];
  selectedRoomId: RoomId | null;
  onSelectRoom: (roomId: RoomId | null) => void;
}

type CameraPreset = "overview" | "core_nckh" | "reset";

const PRESET_CONFIG: Record<
  CameraPreset,
  { position: [number, number, number]; target: [number, number, number]; zoom: number }
> = {
  overview: { position: [24, 21, 24], target: [0, 0, -0.4], zoom: 36 },
  core_nckh: { position: [14, 15, 16], target: [-1.0, 0.2, 0.6], zoom: 48 },
  reset: { position: [24, 21, 24], target: [0, 0, -0.4], zoom: 36 },
};

function CameraRig({
  preset,
  presetTrigger,
}: {
  preset: CameraPreset;
  presetTrigger: number;
}) {
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const { camera } = useThree();
  const desiredPos = useRef(new THREE.Vector3(...PRESET_CONFIG.overview.position));
  const desiredTarget = useRef(new THREE.Vector3(...PRESET_CONFIG.overview.target));
  const desiredZoom = useRef(PRESET_CONFIG.overview.zoom);
  const animating = useRef(false);

  useEffect(() => {
    const cfg = PRESET_CONFIG[preset];
    desiredPos.current.set(...cfg.position);
    desiredTarget.current.set(...cfg.target);
    desiredZoom.current = cfg.zoom;
    animating.current = true;
  }, [preset, presetTrigger]);

  useFrame(() => {
    if (!animating.current) return;
    camera.position.lerp(desiredPos.current, 0.1);
    if (camera instanceof THREE.OrthographicCamera) {
      camera.zoom += (desiredZoom.current - camera.zoom) * 0.1;
      camera.updateProjectionMatrix();
    }
    if (controlsRef.current) {
      controlsRef.current.target.lerp(desiredTarget.current, 0.1);
      controlsRef.current.update();
    }
    if (
      camera.position.distanceTo(desiredPos.current) < 0.08 &&
      Math.abs((camera as THREE.OrthographicCamera).zoom - desiredZoom.current) < 0.15
    ) {
      animating.current = false;
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.08}
      minPolarAngle={0.42}
      maxPolarAngle={1.16}
      minZoom={20}
      maxZoom={68}
      onStart={() => {
        animating.current = false;
      }}
    />
  );
}

function StudioFloorLamp({ position }: { position: [number, number, number] }) {
  return (
    <group position={position}>
      {/* Brushed Brass Base */}
      <mesh position={[0, 0.025, 0]} castShadow>
        <cylinderGeometry args={[0.14, 0.16, 0.05, 16]} />
        <meshStandardMaterial color="#B89352" metalness={0.55} roughness={0.32} />
      </mesh>
      {/* Slender Brass Pole */}
      <mesh position={[0, 0.62, 0]} castShadow>
        <cylinderGeometry args={[0.022, 0.026, 1.18, 10]} />
        <meshStandardMaterial color="#B89352" metalness={0.55} roughness={0.32} />
      </mesh>
      {/* Warm Glowing Alabaster Globe */}
      <mesh position={[0, 1.24, 0]}>
        <sphereGeometry args={[0.125, 16, 16]} />
        <meshStandardMaterial
          color="#FFFBEB"
          emissive="#FDE68A"
          emissiveIntensity={1.25}
          toneMapped={false}
          roughness={0.25}
        />
      </mesh>
    </group>
  );
}

function TimberSlatScreen({
  position,
  width = 3.2,
}: {
  position: [number, number, number];
  width?: number;
}) {
  const slatCount = Math.max(4, Math.floor(width / 0.24));
  const offsets = Array.from({ length: slatCount }, (_, i) => -width / 2 + 0.12 + i * (width / slatCount));

  return (
    <group position={position}>
      <mesh position={[0, 0.04, 0]} castShadow>
        <boxGeometry args={[width, 0.08, 0.12]} />
        <meshStandardMaterial color="#B89367" roughness={0.6} />
      </mesh>
      <mesh position={[0, 0.72, 0]} castShadow>
        <boxGeometry args={[width, 0.05, 0.11]} />
        <meshStandardMaterial color="#B89367" roughness={0.6} />
      </mesh>
      {offsets.map((ox, idx) => (
        <mesh key={idx} position={[ox, 0.38, 0]} castShadow>
          <boxGeometry args={[0.055, 0.64, 0.08]} />
          <meshStandardMaterial color="#D4B58D" roughness={0.58} />
        </mesh>
      ))}
    </group>
  );
}

function FrontCourtyardLounge() {
  return (
    <group position={[0, 0.05, 7.25]}>
      {/* Soft Architectural Entry Rug */}
      <RoundedBox args={[3.8, 0.02, 1.25]} radius={0.01} position={[0, 0.01, 0]} receiveShadow>
        <meshStandardMaterial color="#E6EEF6" roughness={0.85} />
      </RoundedBox>
      {/* Minimalist Warm Oak Bench */}
      <RoundedBox args={[1.4, 0.07, 0.42]} radius={0.02} position={[-0.95, 0.28, 0]} castShadow>
        <meshStandardMaterial color="#C8A980" roughness={0.55} />
      </RoundedBox>
      {[-1.52, -0.38].map((lx, idx) => (
        <mesh key={idx} position={[lx, 0.14, 0]} castShadow>
          <boxGeometry args={[0.07, 0.26, 0.34]} />
          <meshStandardMaterial color="#334155" roughness={0.45} />
        </mesh>
      ))}
      {/* Low Studio Coffee Table with 2 Tiny Ceramic Cups */}
      <RoundedBox args={[1.05, 0.06, 0.56]} radius={0.02} position={[0.85, 0.24, 0]} castShadow>
        <meshStandardMaterial color="#FAF9F6" roughness={0.35} />
      </RoundedBox>
      <mesh position={[0.85, 0.12, 0]}>
        <boxGeometry args={[0.76, 0.22, 0.36]} />
        <meshStandardMaterial color="#D6C0A2" roughness={0.55} />
      </mesh>
      <mesh position={[0.66, 0.31, 0.06]} castShadow>
        <cylinderGeometry args={[0.04, 0.035, 0.08, 12]} />
        <meshStandardMaterial color="#1D4ED8" roughness={0.3} />
      </mesh>
      <mesh position={[1.02, 0.31, -0.06]} castShadow>
        <cylinderGeometry args={[0.04, 0.035, 0.08, 12]} />
        <meshStandardMaterial color="#B87D00" roughness={0.3} />
      </mesh>
    </group>
  );
}

function ArchitecturalFloorBase({
  onBackgroundClick,
}: {
  onBackgroundClick: () => void;
}) {
  const oakTex = useMemo(() => getWarmOakTexture(), []);

  return (
    <group
      onClick={(e) => {
        e.stopPropagation();
        onBackgroundClick();
      }}
    >
      {/* Layer 1: Deep Warm Walnut Architectural Base Footing */}
      <RoundedBox
        args={[29.5, 0.26, 17.6]}
        radius={0.12}
        smoothness={4}
        position={[0, -0.56, -0.35]}
        receiveShadow
      >
        <meshStandardMaterial color="#9A7B5B" roughness={0.66} />
      </RoundedBox>

      {/* Layer 2: Warm Scandinavian Oak Mid-Plinth */}
      <RoundedBox
        args={[29.0, 0.26, 17.1]}
        radius={0.12}
        smoothness={4}
        position={[0, -0.32, -0.35]}
        receiveShadow
      >
        <meshStandardMaterial color="#D6C0A2" roughness={0.64} />
      </RoundedBox>

      {/* Layer 3: Crisp Limestone Studio Deck */}
      <RoundedBox
        args={[28.4, 0.24, 16.5]}
        radius={0.1}
        smoothness={4}
        position={[0, -0.1, -0.35]}
        receiveShadow
      >
        <meshStandardMaterial color="#F6F3EC" roughness={0.58} />
      </RoundedBox>

      {/* Warm Scandinavian Oak Main Corridor Floor */}
      <RoundedBox
        args={[27.6, 0.06, 15.8]}
        radius={0.08}
        smoothness={2}
        position={[0, 0.02, -0.35]}
        receiveShadow
      >
        <meshStandardMaterial
          map={oakTex ?? undefined}
          color="#FFFFFF"
          roughness={0.72}
          metalness={0.02}
        />
      </RoundedBox>

      {/* Rear Storage Zone Light Stone Apron */}
      <mesh position={[0, 0.055, -5.8]} receiveShadow>
        <boxGeometry args={[20.4, 0.02, 4.1]} />
        <meshStandardMaterial color="#E6ECF2" roughness={0.68} />
      </mesh>

      {/* Central Hub-and-Spoke Alabaster Spine */}
      <mesh position={[0, 0.055, 2.2]} receiveShadow>
        <boxGeometry args={[5.8, 0.02, 10.6]} />
        <meshStandardMaterial color="#EDF3FA" roughness={0.62} />
      </mesh>

      {/* Brushed-Brass Hub-and-Spoke Floor Inlays */}
      <mesh position={[0, 0.068, 2.2]}>
        <boxGeometry args={[0.12, 0.01, 9.6]} />
        <meshStandardMaterial color="#C8A252" metalness={0.55} roughness={0.32} />
      </mesh>
      <mesh position={[0, 0.068, -0.4]}>
        <boxGeometry args={[18.8, 0.01, 0.1]} />
        <meshStandardMaterial color="#C8A252" metalness={0.55} roughness={0.32} />
      </mesh>
      <mesh position={[0, 0.068, 4.7]}>
        <boxGeometry args={[18.8, 0.01, 0.1]} />
        <meshStandardMaterial color="#C8A252" metalness={0.55} roughness={0.32} />
      </mesh>

      {/* Modern Vertical Oak Slat Dividers separating Storage Wing */}
      <TimberSlatScreen position={[-9.5, 0.05, -3.35]} width={2.8} />
      <TimberSlatScreen position={[9.5, 0.05, -3.35]} width={2.8} />

      {/* 4 Warm Standing Architectural Globe Floor Lamps around Central Spine */}
      <StudioFloorLamp position={[-3.35, 0.05, -2.55]} />
      <StudioFloorLamp position={[3.35, 0.05, -2.55]} />
      <StudioFloorLamp position={[-3.35, 0.05, 6.75]} />
      <StudioFloorLamp position={[3.35, 0.05, 6.75]} />

      {/* Corridor Potted Studio Plants */}
      <StudioPlant position={[-3.5, 0.05, 2.15]} scale={0.95} />
      <StudioPlant position={[3.5, 0.05, 2.15]} scale={0.95} />
      <StudioPlant position={[-13.2, 0.05, -3.2]} scale={0.88} />
      <StudioPlant position={[13.2, 0.05, -3.2]} scale={0.88} />
      <StudioPlant position={[-13.2, 0.05, 6.7]} scale={0.88} />
      <StudioPlant position={[13.2, 0.05, 6.7]} scale={0.88} />

      {/* Front Courtyard Reception Lounge */}
      <FrontCourtyardLounge />

      {/* Outer-Edge Architectural Zone Badges (zero room overlap) */}
      <Html position={[0, 0.12, -8.85]} center style={{ pointerEvents: "none" }}>
        <span className="office-3d-label rounded-full bg-studio-ink/92 px-3 py-0.5 text-[10px] font-semibold tracking-wide text-white shadow-sm">
          Kho Dữ liệu Lõi &amp; Nguồn Chân Lý
        </span>
      </Html>
      <Html position={[-9.2, 0.12, 8.65]} center style={{ pointerEvents: "none" }}>
        <span className="office-3d-label rounded-full bg-white/95 border border-slate-300 px-3 py-0.5 text-[10px] font-semibold text-studio-ink shadow-xs">
          Cánh Hành chính • Tài chính • NCKH
        </span>
      </Html>
      <Html position={[9.2, 0.12, 8.65]} center style={{ pointerEvents: "none" }}>
        <span className="office-3d-label rounded-full bg-white/95 border border-slate-300 px-3 py-0.5 text-[10px] font-semibold text-studio-ink shadow-xs">
          Cánh Thiết kế • Truyền thông • Không gian
        </span>
      </Html>
    </group>
  );
}

export default function Office3DScene({
  roomStatuses,
  roomMetrics,
  activePackets,
  selectedRoomId,
  onSelectRoom,
}: Office3DSceneProps) {
  const [preset, setPreset] = useState<CameraPreset>("overview");
  const [presetTrigger, setPresetTrigger] = useState(0);

  const applyPreset = (next: CameraPreset) => {
    setPreset(next);
    setPresetTrigger((n) => n + 1);
  };

  return (
    <div className="relative h-full w-full bg-gradient-to-b from-[#F5F7FB] via-[#F2F5F9] to-[#EBF0F6]">
      <Canvas
        shadows
        dpr={[1, 1.5]}
        gl={{ antialias: true, preserveDrawingBuffer: true, toneMapping: THREE.ACESFilmicToneMapping }}
      >
        <color attach="background" args={["#F3F6FA"]} />
        <OrthographicCamera makeDefault position={[24, 21, 24]} zoom={36} near={-60} far={140} />

        {/* 100% Offline Warm Architectural Studio Lighting */}
        <Environment resolution={256}>
          <Lightformer
            form="rect"
            intensity={1.75}
            color="#FFFBF0"
            position={[0, 14, 8]}
            rotation={[Math.PI / 2, 0, 0]}
            scale={[26, 18, 1]}
          />
          <Lightformer
            form="rect"
            intensity={0.95}
            color="#E0EEFF"
            position={[-18, 9, -10]}
            rotation={[0, Math.PI / 3, 0]}
            scale={[20, 12, 1]}
          />
          <Lightformer
            form="rect"
            intensity={0.85}
            color="#FEF3C7"
            position={[18, 8, 12]}
            rotation={[0, -Math.PI / 3, 0]}
            scale={[18, 10, 1]}
          />
        </Environment>

        <hemisphereLight args={["#FFFDF9", "#CBD5E1", 0.72]} />
        <directionalLight
          position={[18, 28, 16]}
          intensity={1.35}
          color="#FFFBF2"
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-22}
          shadow-camera-right={22}
          shadow-camera-top={22}
          shadow-camera-bottom={-22}
          shadow-bias={-0.0004}
        />

        <ArchitecturalFloorBase onBackgroundClick={() => onSelectRoom(null)} />

        {ALL_ROOM_IDS.map((roomId) => (
          <RoomUnit3D
            key={roomId}
            room={ROOM_CATALOG[roomId]}
            status={roomStatuses[roomId] ?? "idle"}
            metrics={roomMetrics[roomId]}
            selected={selectedRoomId === roomId}
            onSelect={(id) => onSelectRoom(id)}
          />
        ))}

        <DataFlowArcs packets={activePackets} />

        <ContactShadows
          position={[0, -0.62, -0.45]}
          opacity={0.36}
          scale={40}
          blur={2.2}
          far={12}
          color="#1E293B"
        />

        {/* Lightweight Half-Res Corner AO (N8AO) + Gentle Emissive Bloom */}
        <EffectComposer multisampling={0}>
          <N8AO
            halfRes
            aoSamples={6}
            denoiseSamples={2}
            aoRadius={0.55}
            intensity={1.45}
            distanceFalloff={0.85}
          />
          <Bloom mipmapBlur luminanceThreshold={1.15} intensity={0.3} />
        </EffectComposer>

        <CameraRig preset={preset} presetTrigger={presetTrigger} />
      </Canvas>

      {/* Camera Preset Controls (Bottom-Left) */}
      <div className="absolute bottom-3 left-3 z-20 flex items-center gap-1.5 rounded-xl border border-studio-border bg-white/95 p-1.5 shadow-sm backdrop-blur-sm">
        <button
          type="button"
          onClick={() => applyPreset("overview")}
          className={[
            "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition",
            preset === "overview"
              ? "bg-studio-ink text-white"
              : "text-studio-ink hover:bg-slate-100",
          ].join(" ")}
        >
          <Compass className="h-3.5 w-3.5" />
          Toàn cảnh
        </button>
        <button
          type="button"
          onClick={() => applyPreset("core_nckh")}
          className={[
            "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition",
            preset === "core_nckh"
              ? "bg-studio-ink text-white"
              : "text-studio-ink hover:bg-slate-100",
          ].join(" ")}
        >
          <Focus className="h-3.5 w-3.5" />
          Khu Lõi NCKH
        </button>
        <button
          type="button"
          onClick={() => applyPreset("reset")}
          className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium text-studio-muted hover:bg-slate-100 hover:text-studio-ink transition"
          title="Đặt lại góc máy mặc định"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset góc nhìn
        </button>
      </div>

      {/* Compact Status Legend (Top-Left) */}
      <div className="pointer-events-none absolute left-3 top-3 z-20 flex flex-wrap items-center gap-2.5 rounded-xl border border-studio-border bg-white/95 px-3 py-1.5 text-[11px] shadow-sm backdrop-blur-sm">
        {(["running", "reviewing", "completed", "escalated", "skipped"] as RoomStatus[]).map(
          (st) => (
            <span key={st} className="inline-flex items-center gap-1.5 text-studio-ink">
              <span
                style={{ backgroundColor: ROOM_STATUS_STYLE[st].hex }}
                className="h-2 w-2 rounded-full shrink-0"
              />
              <span>{ROOM_STATUS_STYLE[st].labelVi}</span>
            </span>
          )
        )}
      </div>
    </div>
  );
}
