"use client";

import { useEffect, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import {
  ContactShadows,
  Environment,
  Lightformer,
  OrbitControls,
  OrthographicCamera,
  RoundedBox,
} from "@react-three/drei";
import { Bloom, EffectComposer, N8AO } from "@react-three/postprocessing";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import { Compass, Focus, RotateCcw } from "lucide-react";
import { ALL_ROOM_IDS, ROOM_CATALOG } from "@/lib/roomCatalog";
import type {
  ActiveDataPacket,
  RoomId,
  RoomMetricsSnapshot,
  RoomStatus,
} from "@/lib/types";
import { RoomUnit3D } from "./RoomUnit3D";
import { DataFlowArcs } from "./DataFlowArcs";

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
  overview: { position: [22, 18.5, 22], target: [0.7, 0.2, 1.1], zoom: 38 },
  core_nckh: { position: [14, 13.5, 14], target: [-0.8, 0.4, 1.2], zoom: 62 },
  reset: { position: [22, 18.5, 22], target: [0.7, 0.2, 1.1], zoom: 38 },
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
    camera.position.lerp(desiredPos.current, 0.2);
    if (camera instanceof THREE.OrthographicCamera) {
      camera.zoom += (desiredZoom.current - camera.zoom) * 0.2;
      camera.updateProjectionMatrix();
    }
    if (controlsRef.current) {
      controlsRef.current.target.lerp(desiredTarget.current, 0.2);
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
      minZoom={22}
      maxZoom={76}
      onStart={() => {
        animating.current = false;
      }}
    />
  );
}

function MaquetteBaseSlab({
  onBackgroundClick,
}: {
  onBackgroundClick: () => void;
}) {
  return (
    <group
      onClick={(e) => {
        e.stopPropagation();
        onBackgroundClick();
      }}
    >
      {/* Crisp Architectural White-Stone Diorama Base directly hugging the 13-room tight grid */}
      <RoundedBox
        args={[22.4, 0.28, 18.4]}
        radius={0.1}
        smoothness={3}
        position={[0.7, -0.14, 1.1]}
        receiveShadow
      >
        <meshStandardMaterial color="#F2F1EC" roughness={0.62} />
      </RoundedBox>
      {/* Subtle darker architectural shadow rim underneath */}
      <RoundedBox
        args={[22.6, 0.12, 18.6]}
        radius={0.06}
        smoothness={2}
        position={[0.7, -0.34, 1.1]}
        receiveShadow
      >
        <meshStandardMaterial color="#D4D2C8" roughness={0.75} />
      </RoundedBox>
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
    <div className="relative h-full w-full bg-[radial-gradient(circle_at_50%_45%,#ECECE6_0%,#DDDBD3_100%)]">
      <Canvas
        shadows
        dpr={[1, 1.5]}
        gl={{
          antialias: true,
          preserveDrawingBuffer: true,
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.04,
        }}
      >
        <color attach="background" args={["#E3E2DA"]} />
        <OrthographicCamera makeDefault position={[22, 18.5, 22]} zoom={38} near={-60} far={150} />

        {/* 100% Offline Studio Softbox Lighting */}
        <Environment resolution={256}>
          <Lightformer
            form="rect"
            intensity={1.65}
            color="#FFFFFF"
            position={[0, 16, 6]}
            rotation={[Math.PI / 2, 0, 0]}
            scale={[28, 22, 1]}
          />
          <Lightformer
            form="rect"
            intensity={0.95}
            color="#E0F2FE"
            position={[-18, 9, -10]}
            rotation={[0, Math.PI / 3, 0]}
            scale={[20, 12, 1]}
          />
          <Lightformer
            form="rect"
            intensity={0.9}
            color="#FEF3C7"
            position={[18, 9, 12]}
            rotation={[0, -Math.PI / 3, 0]}
            scale={[18, 12, 1]}
          />
        </Environment>

        <hemisphereLight args={["#FFFFFF", "#C8C6BC", 0.72]} />
        <directionalLight
          position={[18, 30, 16]}
          intensity={1.32}
          color="#FFFDF8"
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-20}
          shadow-camera-right={20}
          shadow-camera-top={20}
          shadow-camera-bottom={-20}
          shadow-bias={-0.0004}
        />

        <MaquetteBaseSlab onBackgroundClick={() => onSelectRoom(null)} />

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
          position={[0.7, -0.41, 1.1]}
          opacity={0.4}
          scale={34}
          blur={2.0}
          far={12}
          color="#1E293B"
        />

        {/* Crisp Corner AO (N8AO) + Glossy Neon & Active Glow Bloom */}
        <EffectComposer multisampling={0}>
          <N8AO
            halfRes
            aoSamples={6}
            denoiseSamples={2}
            aoRadius={0.6}
            intensity={1.55}
            distanceFalloff={0.85}
          />
          <Bloom mipmapBlur luminanceThreshold={1.08} intensity={0.42} />
        </EffectComposer>

        <CameraRig preset={preset} presetTrigger={presetTrigger} />
      </Canvas>

      {/* Camera Preset Controls (Top-Right of 3D stage) */}
      <div className="absolute right-3 top-3 z-20 flex items-center gap-1 rounded-xl border border-studio-border bg-white/95 p-1 shadow-sm backdrop-blur-sm">
        <button
          type="button"
          onClick={() => applyPreset("overview")}
          className={[
            "inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-semibold transition",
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
            "inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-semibold transition",
            preset === "core_nckh"
              ? "bg-studio-ink text-white"
              : "text-studio-ink hover:bg-slate-100",
          ].join(" ")}
        >
          <Focus className="h-3.5 w-3.5" />
          Cận cảnh Lõi
        </button>
        <button
          type="button"
          onClick={() => applyPreset("reset")}
          className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-medium text-studio-muted hover:bg-slate-100 hover:text-studio-ink transition"
          title="Đặt lại góc máy mặc định"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset
        </button>
      </div>

      {/* Reference-Style Bottom-Left Status Glow Legend */}
      <div className="pointer-events-none absolute bottom-3 left-3 z-20 flex flex-wrap items-center gap-3 rounded-xl border border-white/80 bg-white/95 px-3.5 py-2 text-[11px] font-medium text-slate-700 shadow-sm backdrop-blur-sm">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-blue-600 shadow-[0_0_6px_#2563EB]" />
          Đang chạy: phòng phát sáng xanh
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-orange-500 shadow-[0_0_6px_#EA580C]" />
          Đang kiểm tra: sáng cam
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-600" />
          Xong
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-slate-300 bg-slate-200" />
          Không tham gia: phủ mờ
        </span>
      </div>
    </div>
  );
}
