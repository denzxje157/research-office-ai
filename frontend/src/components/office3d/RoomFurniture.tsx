"use client";

import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { RoundedBox } from "@react-three/drei";
import type * as THREE from "three";
import type { RoomId, RoomStatus } from "@/lib/types";
import { AgentAvatar3D } from "./AgentAvatar3D";
import { getSignageTexture } from "./textures";

interface RoomFurnitureProps {
  roomId: RoomId;
  status: RoomStatus;
}

const WOOD_OAK = "#A66A2E";
const WOOD_LIGHT = "#D7B98E";
const DESK_WHITE = "#F8FAFC";
const SLATE_DARK = "#1E293B";
const SERVER_SILVER = "#CBD5E1";
const SERVER_STEEL = "#94A3B8";

export function MiniTree({
  position,
  scale = 1,
}: {
  position: [number, number, number];
  scale?: number;
}) {
  return (
    <group position={position} scale={scale}>
      <RoundedBox args={[0.34, 0.3, 0.34]} radius={0.03} position={[0, 0.15, 0]} castShadow>
        <meshStandardMaterial color="#B45309" roughness={0.65} />
      </RoundedBox>
      <mesh position={[0, 0.36, 0]} castShadow>
        <cylinderGeometry args={[0.04, 0.05, 0.22, 8]} />
        <meshStandardMaterial color="#78350F" roughness={0.8} />
      </mesh>
      <mesh position={[0, 0.62, 0]} scale={[1.15, 0.82, 1.15]} castShadow>
        <sphereGeometry args={[0.28, 14, 12]} />
        <meshStandardMaterial color="#4D8B31" roughness={0.72} />
      </mesh>
      <mesh position={[0.08, 0.72, 0.04]} scale={[0.9, 0.7, 0.9]} castShadow>
        <sphereGeometry args={[0.18, 12, 10]} />
        <meshStandardMaterial color="#65A30D" roughness={0.7} />
      </mesh>
    </group>
  );
}

/** Animated QC Conveyor Belt with 3 colorful document dossiers gliding through orange scanner ring */
function ReviewerConveyor({ status }: { status: RoomStatus }) {
  const pkgRefs = useRef<(THREE.Group | null)[]>([]);
  const ringRef = useRef<THREE.Mesh>(null);
  const beamRef = useRef<THREE.Mesh>(null);
  const isReviewing = status === "reviewing";
  const isDone = status === "completed";
  const isEscalated = status === "escalated";

  const bannerTex = useMemo(() => getSignageTexture("reviewer_banner"), []);

  const conveyorPackets = [
    { color: "#2563EB", accent: "#93C5FD", label: "doc" },
    { color: "#10B981", accent: "#6EE7B7", label: "fin" },
    { color: "#EC4899", accent: "#F9A8D4", label: "des" },
    { color: "#2563EB", accent: "#93C5FD", label: "doc2" },
    { color: "#10B981", accent: "#6EE7B7", label: "fin2" },
  ];

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    const speed = isReviewing ? 1.85 : isDone ? 0.65 : 0.32;
    for (let i = 0; i < conveyorPackets.length; i++) {
      const grp = pkgRefs.current[i];
      if (!grp) continue;
      const u = (t * speed * 0.13 + i * 0.2) % 1;
      grp.position.x = -5.6 + u * 9.8;
      grp.position.y = 0.54 + Math.sin(t * 5 + i) * 0.012;
    }
    if (ringRef.current) {
      ringRef.current.rotation.x = isReviewing ? Math.sin(t * 6) * 0.12 : 0;
    }
    if (beamRef.current) {
      beamRef.current.scale.y = isReviewing ? 0.85 + Math.sin(t * 10) * 0.15 : 0.01;
    }
  });

  return (
    <group>
      {/* Framed Gold Banner: NGÀY GIỜ · ĐỊA ĐIỂM · KINH PHÍ */}
      <mesh position={[-3.3, 0.82, -1.66]}>
        <planeGeometry args={[5.4, 0.96]} />
        <meshStandardMaterial
          map={bannerTex ?? undefined}
          emissive="#FFFBEB"
          emissiveMap={bannerTex ?? undefined}
          emissiveIntensity={0.3}
        />
      </mesh>

      {/* Giant Glowing Green & Red QC Traffic Indicator Lights mounted vertically on Back Wall */}
      <mesh position={[2.35, 0.9, -1.66]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.26, 0.26, 0.08, 24]} />
        <meshStandardMaterial
          color="#22C55E"
          emissive="#22C55E"
          emissiveIntensity={isDone ? 1.9 : 1.05}
          toneMapped={false}
        />
      </mesh>
      <mesh position={[3.15, 0.9, -1.66]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.26, 0.26, 0.08, 24]} />
        <meshStandardMaterial
          color="#EF4444"
          emissive="#EF4444"
          emissiveIntensity={isEscalated ? 2.1 : 1.0}
          toneMapped={false}
        />
      </mesh>

      {/* Long Sleek White QC Conveyor Track */}
      <RoundedBox args={[12.8, 0.44, 1.32]} radius={0.04} position={[-0.2, 0.22, 0.18]} castShadow receiveShadow>
        <meshStandardMaterial color="#F1F5F9" roughness={0.35} />
      </RoundedBox>
      <mesh position={[-0.2, 0.45, 0.18]} receiveShadow>
        <boxGeometry args={[12.4, 0.02, 0.94]} />
        <meshStandardMaterial color="#E2E8F0" roughness={0.5} />
      </mesh>

      {/* Colorful Gliding Dossier Blocks (Blue Plan, Emerald Budget, Pink Poster) */}
      {conveyorPackets.map((pkt, idx) => (
        <group
          key={pkt.label}
          ref={(el) => {
            pkgRefs.current[idx] = el;
          }}
          position={[-5.2 + idx * 2.1, 0.54, 0.18]}
        >
          <RoundedBox args={[0.74, 0.18, 0.6]} radius={0.03} castShadow>
            <meshStandardMaterial
              color={pkt.color}
              emissive={pkt.color}
              emissiveIntensity={isReviewing ? 0.65 : 0.22}
              roughness={0.32}
            />
          </RoundedBox>
          <mesh position={[0, 0.1, 0]}>
            <boxGeometry args={[0.52, 0.03, 0.36]} />
            <meshStandardMaterial color={pkt.accent} />
          </mesh>
        </group>
      ))}

      {/* Iconic Glowing Orange Scanner Ring (Tier 1 -> Tier 2 Portal) */}
      <mesh
        ref={ringRef}
        position={[2.55, 0.84, 0.18]}
        rotation={[0, Math.PI / 2, 0]}
        castShadow
      >
        <torusGeometry args={[0.48, 0.08, 16, 32]} />
        <meshStandardMaterial
          color="#F97316"
          emissive="#EA580C"
          emissiveIntensity={isReviewing ? 2.2 : 1.1}
          toneMapped={false}
        />
      </mesh>
      {/* Active Vertical Laser Scan Sheet inside Ring */}
      <mesh ref={beamRef} position={[2.55, 0.84, 0.18]}>
        <boxGeometry args={[0.04, 0.78, 0.82]} />
        <meshStandardMaterial
          color="#FDBA74"
          emissive="#F97316"
          emissiveIntensity={1.6}
          transparent
          opacity={isReviewing ? 0.45 : 0}
          toneMapped={false}
        />
      </mesh>

      {/* Flagged Red Error Block + Red Inspection Target Outline */}
      <RoundedBox args={[0.48, 0.44, 0.48]} radius={0.03} position={[4.55, 0.66, 0.18]} castShadow>
        <meshStandardMaterial
          color="#DC2626"
          emissive="#EF4444"
          emissiveIntensity={isEscalated ? 1.5 : 0.25}
          toneMapped={!isEscalated}
        />
      </RoundedBox>
      <mesh position={[5.45, 0.47, 0.18]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.32, 0.38, 4]} />
        <meshStandardMaterial color="#DC2626" side={2} />
      </mesh>

      {/* Standing AI Reviewer Agent supervising the Orange Scanner Gate */}
      <AgentAvatar3D
        position={[1.35, 0, 1.18]}
        rotationY={Math.PI}
        uniformColor="#EA580C"
        status={status}
        seated={false}
      />

      <MiniTree position={[6.9, 0, 0.85]} scale={0.9} />
    </group>
  );
}

export function RoomFurniture({ roomId, status }: RoomFurnitureProps) {
  const isRunning = status === "running";
  const active = isRunning || status === "reviewing" || status === "completed";
  const holoRef = useRef<THREE.Mesh>(null);
  const trophyRef = useRef<THREE.Mesh>(null);
  const workFloatRef = useRef<THREE.Group>(null);

  const orchTex = useMemo(() => getSignageTexture("orchestrator"), []);
  const finTex = useMemo(() => getSignageTexture("finance_chart"), []);
  const mediaTex = useMemo(() => getSignageTexture("media_neon"), []);
  const onAirTex = useMemo(() => getSignageTexture("on_air"), []);
  const recTex = useMemo(() => getSignageTexture("video_rec"), []);
  const jsonTex = useMemo(() => getSignageTexture("json_holo"), []);
  const posterTex = useMemo(() => getSignageTexture("poster_art"), []);
  const blueprintTex = useMemo(() => getSignageTexture("blueprint_grid"), []);
  const researchTex = useMemo(() => getSignageTexture("research_board"), []);
  const compTex = useMemo(() => getSignageTexture("competition_board"), []);

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    if (holoRef.current) {
      holoRef.current.rotation.z = t * 0.8;
      const s = 1 + Math.sin(t * 3.0) * 0.08;
      holoRef.current.scale.set(s, s, 1);
    }
    if (trophyRef.current) {
      trophyRef.current.rotation.y = t * 0.7;
      trophyRef.current.position.y = 0.84 + Math.sin(t * 2.2) * 0.04;
    }
    if (workFloatRef.current) {
      workFloatRef.current.position.y = Math.sin(t * 3.4) * 0.05;
    }
  });

  switch (roomId) {
    case "template_repo":
      return (
        <group>
          {/* Bright Silver-Steel Filing & Template Server Cabinets along Back Wall */}
          {[-2.1, -1.25, -0.4, 0.45, 1.3, 2.15].map((cx, idx) => (
            <group key={idx} position={[cx, 0, -1.52]}>
              <RoundedBox args={[0.74, 1.18, 0.62]} radius={0.03} position={[0, 0.59, 0]} castShadow>
                <meshStandardMaterial color={SERVER_SILVER} roughness={0.34} metalness={0.22} />
              </RoundedBox>
              {[0.3, 0.64, 0.96].map((dy, j) => (
                <mesh key={j} position={[0, dy, 0.32]}>
                  <boxGeometry args={[0.52, 0.042, 0.03]} />
                  <meshStandardMaterial
                    color={j === 2 ? "#0EA5E9" : "#F8FAFC"}
                    emissive={j === 2 ? "#38BDF8" : "#000000"}
                    emissiveIntensity={j === 2 ? 1.0 : 0}
                    toneMapped={j !== 2}
                  />
                </mesh>
              ))}
            </group>
          ))}
          {/* Central Sorting Table with Colorful Categorized Template Blocks */}
          <RoundedBox args={[2.9, 0.42, 1.4]} radius={0.04} position={[-0.2, 0.21, 0.52]} castShadow receiveShadow>
            <meshStandardMaterial color="#E2E8F0" roughness={0.42} />
          </RoundedBox>
          {[
            { x: -0.95, c: "#EF4444" },
            { x: -0.35, c: "#F59E0B" },
            { x: 0.25, c: "#10B981" },
            { x: 0.85, c: "#0EA5E9" },
          ].map((b, idx) => (
            <RoundedBox key={idx} args={[0.48, 0.34, 0.58]} radius={0.03} position={[b.x, 0.58, 0.48]} castShadow>
              <meshStandardMaterial color={b.c} roughness={0.35} />
            </RoundedBox>
          ))}
          <MiniTree position={[2.25, 0, 1.2]} scale={0.78} />
        </group>
      );

    case "orchestrator":
      return (
        <group>
          {/* Giant Glowing Wall Display: ĐIỀU PHỐI */}
          <mesh position={[0, 0.84, -1.96]}>
            <planeGeometry args={[5.4, 1.2]} />
            <meshStandardMaterial
              map={orchTex ?? undefined}
              emissive="#38BDF8"
              emissiveMap={orchTex ?? undefined}
              emissiveIntensity={isRunning ? 1.4 : 0.75}
              toneMapped={false}
            />
          </mesh>
          {/* Sleek Long White Oval Command Table */}
          <RoundedBox args={[4.4, 0.46, 1.55]} radius={0.22} smoothness={4} position={[0, 0.23, 0.25]} castShadow receiveShadow>
            <meshStandardMaterial color="#F1F5F9" roughness={0.28} />
          </RoundedBox>
          {/* Glowing Blue Holographic Core Orb & Ring */}
          <mesh ref={holoRef} position={[0, 0.48, 0.25]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[0.38, 0.58, 32]} />
            <meshStandardMaterial
              color="#38BDF8"
              emissive="#38BDF8"
              emissiveIntensity={isRunning ? 2.1 : 1.1}
              toneMapped={false}
              side={2}
            />
          </mesh>
          <mesh position={[0, 0.68, 0.25]}>
            <sphereGeometry args={[0.22, 20, 20]} />
            <meshStandardMaterial
              color="#60A5FA"
              emissive="#3B82F6"
              emissiveIntensity={isRunning ? 2.1 : 1.15}
              toneMapped={false}
            />
          </mesh>
          {/* Prominent Standing Orchestrator AI Agent */}
          <AgentAvatar3D
            position={[-2.65, 0, 0.65]}
            rotationY={Math.PI * 0.42}
            uniformColor="#2563EB"
            status={status}
            seated={false}
          />
          <AgentAvatar3D
            position={[2.65, 0, 0.65]}
            rotationY={-Math.PI * 0.42}
            uniformColor="#0EA5E9"
            status={status}
            seated={false}
          />
        </group>
      );

    case "event_brief_store":
      return (
        <group>
          {/* 3 Sleek Silver-Steel Server Towers with Glowing Cyan & Violet LED Strips */}
          {[-2.2, -0.95, 0.3].map((sx, idx) => (
            <group key={idx} position={[sx, 0, -1.25]}>
              <RoundedBox args={[0.96, 1.48, 0.92]} radius={0.04} position={[0, 0.74, 0]} castShadow>
                <meshStandardMaterial color={SERVER_STEEL} roughness={0.34} metalness={0.25} />
              </RoundedBox>
              <RoundedBox args={[0.82, 1.32, 0.05]} radius={0.02} position={[0, 0.74, 0.45]}>
                <meshStandardMaterial color="#E2E8F0" roughness={0.3} />
              </RoundedBox>
              {[0.32, 0.56, 0.8, 1.04, 1.24].map((ly, j) => {
                const c = j % 2 === 0 ? "#06B6D4" : "#8B5CF6";
                return (
                  <mesh key={j} position={[0, ly, 0.49]}>
                    <boxGeometry args={[0.68, 0.036, 0.02]} />
                    <meshStandardMaterial
                      color={c}
                      emissive={c}
                      emissiveIntensity={active ? 1.5 : 0.85}
                      toneMapped={false}
                    />
                  </mesh>
                );
              })}
            </group>
          ))}
          {/* Iconic Glowing Violet { JSON } Pedestal */}
          <RoundedBox args={[2.1, 0.44, 1.25]} radius={0.05} position={[1.45, 0.22, 0.65]} castShadow>
            <meshStandardMaterial
              color="#7C3AED"
              emissive="#7C3AED"
              emissiveIntensity={active ? 0.65 : 0.25}
              roughness={0.3}
            />
          </RoundedBox>
          <mesh position={[1.45, 0.86, 0.65]} rotation={[0, 0.25, 0]}>
            <boxGeometry args={[1.95, 0.76, 0.08]} />
            <meshStandardMaterial
              map={jsonTex ?? undefined}
              emissive="#DDD6FE"
              emissiveMap={jsonTex ?? undefined}
              emissiveIntensity={active ? 1.05 : 0.55}
              toneMapped={!active}
            />
          </mesh>
          <MiniTree position={[2.85, 0, -1.2]} scale={0.85} />
        </group>
      );

    case "document":
      return (
        <group>
          {/* Iconic Tall Rainbow-Colored Bookshelf along Back Wall */}
          <group position={[-0.75, 0, -1.9]}>
            <RoundedBox args={[2.85, 1.45, 0.52]} radius={0.03} position={[0, 0.725, 0]} castShadow>
              <meshStandardMaterial color="#6D3F1C" roughness={0.62} />
            </RoundedBox>
            {[0.28, 0.64, 1.0, 1.3].map((sy, rowIdx) => (
              <group key={rowIdx}>
                {[-1.18, -0.92, -0.66, -0.4, -0.14, 0.12, 0.38, 0.64, 0.9, 1.16].map((bx, colIdx) => {
                  const colors = ["#DC2626", "#2563EB", "#16A34A", "#EAB308", "#9333EA", "#EA580C"];
                  return (
                    <mesh key={colIdx} position={[bx, sy, 0.16]}>
                      <boxGeometry args={[0.2, 0.26, 0.28]} />
                      <meshStandardMaterial color={colors[(rowIdx * 3 + colIdx) % colors.length]} roughness={0.42} />
                    </mesh>
                  );
                })}
              </group>
            ))}
          </group>
          {/* Warm Oak Admin Desk 1 with White Paper Stacks */}
          <RoundedBox args={[1.75, 0.56, 0.88]} radius={0.03} position={[-1.05, 0.28, 0.88]} castShadow receiveShadow>
            <meshStandardMaterial color={WOOD_OAK} roughness={0.55} />
          </RoundedBox>
          <mesh position={[-1.32, 0.65, 0.86]} castShadow>
            <boxGeometry args={[0.42, 0.18, 0.36]} />
            <meshStandardMaterial color="#FFFFFF" />
          </mesh>
          {/* Warm Oak Admin Desk 2 + Live Glowing White-Blue Dossier Workpiece when running */}
          <RoundedBox args={[1.65, 0.56, 0.86]} radius={0.03} position={[1.1, 0.28, 0.05]} castShadow receiveShadow>
            <meshStandardMaterial color={WOOD_OAK} roughness={0.55} />
          </RoundedBox>
          <group ref={workFloatRef}>
            <RoundedBox args={[0.56, 0.14, 0.46]} radius={0.02} position={[0.92, isRunning ? 0.78 : 0.64, 0.05]} castShadow>
              <meshStandardMaterial
                color="#EFF6FF"
                emissive="#3B82F6"
                emissiveIntensity={isRunning ? 1.3 : 0.1}
                toneMapped={!isRunning}
              />
            </RoundedBox>
            <mesh position={[0.92, isRunning ? 0.87 : 0.73, 0.05]}>
              <boxGeometry args={[0.42, 0.025, 0.28]} />
              <meshStandardMaterial color="#2563EB" emissive="#60A5FA" emissiveIntensity={isRunning ? 1.2 : 0.2} />
            </mesh>
          </group>
          <mesh position={[1.55, 0.59, 0.14]}>
            <cylinderGeometry args={[0.12, 0.12, 0.04, 16]} />
            <meshStandardMaterial color="#DC2626" emissive="#EF4444" emissiveIntensity={0.45} />
          </mesh>
          {/* Prominent AI Document Agent clearly visible in front of desk */}
          <AgentAvatar3D
            position={[1.05, 0, 1.18]}
            rotationY={Math.PI}
            uniformColor="#1D4ED8"
            status={status}
            seated={false}
          />
          <MiniTree position={[1.85, 0, -1.65]} scale={0.8} />
        </group>
      );

    case "finance":
      return (
        <group>
          {/* Giant Glowing Rising Emerald Bar Chart Wallboard */}
          <mesh position={[-0.55, 0.82, -2.26]}>
            <planeGeometry args={[4.4, 1.38]} />
            <meshStandardMaterial
              map={finTex ?? undefined}
              emissive="#DCFCE7"
              emissiveMap={finTex ?? undefined}
              emissiveIntensity={active ? 0.8 : 0.38}
            />
          </mesh>
          {/* Sleek White Accounting Workstations */}
          {[-1.55, 0.95].map((dx, idx) => (
            <group key={idx} position={[dx, 0, idx === 0 ? 0.68 : 0.05]}>
              <RoundedBox args={[1.85, 0.52, 0.88]} radius={0.03} position={[0, 0.26, 0]} castShadow receiveShadow>
                <meshStandardMaterial color={DESK_WHITE} roughness={0.32} />
              </RoundedBox>
              {[-0.44, 0.44].map((mx, j) => (
                <RoundedBox key={j} args={[0.64, 0.38, 0.06]} radius={0.02} position={[mx, 0.74, -0.22]} castShadow>
                  <meshStandardMaterial
                    color={SLATE_DARK}
                    emissive={active ? "#22C55E" : "#000000"}
                    emissiveIntensity={active ? 0.3 : 0}
                  />
                </RoundedBox>
              ))}
            </group>
          ))}
          {/* Live Glowing Rising 3D Bar Chart Workpiece on Desk when running */}
          <group ref={workFloatRef} position={[0.95, 0.56, 0.22]}>
            {[
              { x: -0.32, h: 0.22, c: "#38BDF8" },
              { x: -0.1, h: 0.36, c: "#22C55E" },
              { x: 0.12, h: 0.48, c: "#10B981" },
              { x: 0.34, h: 0.32, c: "#FACC15" },
            ].map((bar, idx) => (
              <mesh key={idx} position={[bar.x, bar.h / 2, 0]} castShadow>
                <boxGeometry args={[0.14, bar.h, 0.14]} />
                <meshStandardMaterial
                  color={bar.c}
                  emissive={bar.c}
                  emissiveIntensity={isRunning ? 1.35 : 0.35}
                  toneMapped={!isRunning}
                />
              </mesh>
            ))}
          </group>
          {/* Bright Silver-Steel Finance Safe Vault */}
          <RoundedBox args={[1.05, 1.08, 1.02]} radius={0.05} position={[2.15, 0.54, -1.45]} castShadow>
            <meshStandardMaterial color={SERVER_STEEL} metalness={0.32} roughness={0.35} />
          </RoundedBox>
          <mesh position={[2.15, 0.54, -0.92]}>
            <torusGeometry args={[0.16, 0.035, 10, 20]} />
            <meshStandardMaterial color="#F8FAFC" metalness={0.6} roughness={0.25} />
          </mesh>
          {/* Prominent AI Finance Agent clearly visible in front of desk */}
          <AgentAvatar3D
            position={[-1.45, 0, 1.58]}
            rotationY={Math.PI}
            uniformColor="#059669"
            status={status}
            seated={false}
          />
        </group>
      );

    case "design":
      return (
        <group>
          {/* Iconic 7-Color Rainbow Pantone Swatch Wall */}
          {["#EF4444", "#F97316", "#FACC15", "#10B981", "#06B6D4", "#8B5CF6", "#EC4899"].map(
            (color, idx) => (
              <mesh key={color} position={[-2.25 + idx * 0.58, 0.72, -2.24]} castShadow>
                <boxGeometry args={[0.46, 1.24, 0.08]} />
                <meshStandardMaterial color={color} roughness={0.35} />
              </mesh>
            )
          )}
          {/* Iconic Vibrant POSTER Display Easel — Glows brightly when Design Agent is running */}
          <group position={[1.45, 0, -0.45]} rotation={[0, -0.35, 0]}>
            <mesh position={[0, 0.35, 0]} castShadow>
              <cylinderGeometry args={[0.055, 0.07, 0.72, 10]} />
              <meshStandardMaterial color="#92400E" />
            </mesh>
            <RoundedBox args={[1.75, 1.28, 0.09]} radius={0.03} position={[0, 0.96, 0]} castShadow>
              <meshStandardMaterial color="#92400E" roughness={0.5} />
            </RoundedBox>
            <mesh position={[0, 0.96, 0.052]}>
              <planeGeometry args={[1.58, 1.12]} />
              <meshStandardMaterial
                map={posterTex ?? undefined}
                emissive="#F472B6"
                emissiveMap={posterTex ?? undefined}
                emissiveIntensity={isRunning ? 1.45 : active ? 0.65 : 0.25}
                toneMapped={!isRunning}
              />
            </mesh>
          </group>
          {/* Warm Golden Drafting Table + Glowing Poster Layout Draft */}
          <RoundedBox args={[2.1, 0.54, 1.05]} radius={0.04} position={[-1.25, 0.27, 0.72]} castShadow receiveShadow>
            <meshStandardMaterial color="#F3D078" roughness={0.48} />
          </RoundedBox>
          <group ref={workFloatRef}>
            <mesh position={[-1.25, isRunning ? 0.68 : 0.57, 0.72]} rotation={[-Math.PI / 2, 0, 0.08]}>
              <planeGeometry args={[1.02, 0.7]} />
              <meshStandardMaterial
                map={posterTex ?? undefined}
                emissive="#EC4899"
                emissiveMap={posterTex ?? undefined}
                emissiveIntensity={isRunning ? 1.2 : 0.15}
                toneMapped={!isRunning}
              />
            </mesh>
          </group>
          {/* Prominent AI Design Agent clearly visible */}
          <AgentAvatar3D
            position={[-1.15, 0, 1.65]}
            rotationY={Math.PI}
            uniformColor="#DB2777"
            status={status}
            seated={false}
          />
        </group>
      );

    case "research":
      return (
        <group>
          <mesh position={[0, 0.84, -2.24]}>
            <planeGeometry args={[3.1, 1.32]} />
            <meshStandardMaterial
              map={researchTex ?? undefined}
              emissive="#38BDF8"
              emissiveMap={researchTex ?? undefined}
              emissiveIntensity={0.65}
            />
          </mesh>
          <RoundedBox args={[2.2, 0.52, 0.96]} radius={0.03} position={[0, 0.26, 0.55]} castShadow>
            <meshStandardMaterial color={WOOD_LIGHT} roughness={0.5} />
          </RoundedBox>
          <AgentAvatar3D
            position={[0, 0, 1.48]}
            rotationY={Math.PI}
            uniformColor="#0284C7"
            status={status}
            seated={false}
          />
          <MiniTree position={[1.3, 0, -1.55]} scale={0.78} />
        </group>
      );

    case "media":
      return (
        <group>
          <mesh position={[-1.05, 0.72, -2.06]}>
            <planeGeometry args={[2.2, 0.74]} />
            <meshStandardMaterial
              map={mediaTex ?? undefined}
              emissive="#F472B6"
              emissiveMap={mediaTex ?? undefined}
              emissiveIntensity={1.2}
              toneMapped={false}
            />
          </mesh>
          <mesh position={[1.18, 0.96, -2.04]}>
            <boxGeometry args={[1.42, 0.44, 0.08]} />
            <meshStandardMaterial
              map={onAirTex ?? undefined}
              emissive="#EF4444"
              emissiveMap={onAirTex ?? undefined}
              emissiveIntensity={1.35}
              toneMapped={false}
            />
          </mesh>
          <group position={[-0.95, 0, 0.65]}>
            <RoundedBox args={[2.1, 0.36, 0.96]} radius={0.06} position={[0, 0.18, 0]} castShadow>
              <meshStandardMaterial color="#EC4899" roughness={0.65} />
            </RoundedBox>
            <RoundedBox args={[2.1, 0.56, 0.28]} radius={0.06} position={[0, 0.5, -0.36]} castShadow>
              <meshStandardMaterial color="#F472B6" roughness={0.65} />
            </RoundedBox>
          </group>
          <group position={[1.38, 0, -0.35]}>
            <mesh position={[0, 0.5, 0]} castShadow>
              <cylinderGeometry args={[0.04, 0.06, 1.0, 10]} />
              <meshStandardMaterial color="#E2E8F0" />
            </mesh>
            <mesh position={[0, 1.08, 0]} rotation={[0, -0.45, 0]}>
              <torusGeometry args={[0.38, 0.055, 16, 32]} />
              <meshStandardMaterial
                color="#FFFBEB"
                emissive="#FEF08A"
                emissiveIntensity={1.85}
                toneMapped={false}
              />
            </mesh>
          </group>
          <mesh position={[1.95, 0.68, 0.25]} castShadow>
            <boxGeometry args={[0.26, 0.46, 0.06]} />
            <meshStandardMaterial color="#1E1B4B" emissive="#818CF8" emissiveIntensity={0.4} />
          </mesh>
          {/* Media Host AI Agent */}
          <AgentAvatar3D
            position={[0.75, 0, 1.25]}
            rotationY={Math.PI * 0.8}
            uniformColor="#A855F7"
            status={status}
            seated={false}
          />
        </group>
      );

    case "video":
      return (
        <group>
          <mesh position={[-1.05, 0.72, -1.96]} castShadow>
            <boxGeometry args={[3.4, 1.38, 0.12]} />
            <meshStandardMaterial color="#22C55E" emissive="#16A34A" emissiveIntensity={0.22} roughness={0.6} />
          </mesh>
          <mesh position={[-2.7, 0.72, -0.45]} castShadow>
            <boxGeometry args={[0.12, 1.38, 3.0]} />
            <meshStandardMaterial color="#22C55E" emissive="#16A34A" emissiveIntensity={0.22} roughness={0.6} />
          </mesh>
          <mesh position={[1.75, 0.92, -2.02]}>
            <boxGeometry args={[1.45, 0.66, 0.08]} />
            <meshStandardMaterial
              map={recTex ?? undefined}
              emissive="#EF4444"
              emissiveMap={recTex ?? undefined}
              emissiveIntensity={1.25}
              toneMapped={false}
            />
          </mesh>
          {[-1.55, 0.35].map((lx, idx) => (
            <group key={idx} position={[lx, 0, 0.55]}>
              <mesh position={[0, 0.35, 0]}>
                <cylinderGeometry args={[0.03, 0.04, 0.7, 8]} />
                <meshStandardMaterial color="#94A3B8" />
              </mesh>
              <mesh position={[0, 0.72, 0]} rotation={[Math.PI / 2, 0, 0]}>
                <cylinderGeometry args={[0.24, 0.24, 0.06, 16]} />
                <meshStandardMaterial
                  color="#FFFBEB"
                  emissive="#FDE68A"
                  emissiveIntensity={1.85}
                  toneMapped={false}
                />
              </mesh>
            </group>
          ))}
          <RoundedBox args={[0.58, 0.44, 0.44]} radius={0.04} position={[-0.6, 0.42, 0.7]} castShadow>
            <meshStandardMaterial color="#0F172A" />
          </RoundedBox>
          <group position={[1.72, 0, 0.38]}>
            <RoundedBox args={[1.75, 0.46, 0.84]} radius={0.03} position={[0, 0.23, 0]} castShadow>
              <meshStandardMaterial color="#334155" />
            </RoundedBox>
            {["#38BDF8", "#FACC15", "#C084FC"].map((c, j) => (
              <mesh key={j} position={[-0.5 + j * 0.5, 0.68, -0.14]}>
                <boxGeometry args={[0.44, 0.36, 0.05]} />
                <meshStandardMaterial color={c} emissive={c} emissiveIntensity={0.95} />
              </mesh>
            ))}
          </group>
          {/* Video Director AI Agent */}
          <AgentAvatar3D
            position={[1.7, 0, 1.38]}
            rotationY={Math.PI}
            uniformColor="#16A34A"
            status={status}
            seated={false}
          />
        </group>
      );

    case "spatial":
      return (
        <group>
          <mesh position={[-0.25, 0.76, -2.06]}>
            <planeGeometry args={[4.9, 1.38]} />
            <meshStandardMaterial
              map={blueprintTex ?? undefined}
              emissive="#60A5FA"
              emissiveMap={blueprintTex ?? undefined}
              emissiveIntensity={0.42}
            />
          </mesh>
          <RoundedBox args={[3.6, 0.5, 1.85]} radius={0.05} position={[-0.15, 0.25, 0.32]} castShadow receiveShadow>
            <meshStandardMaterial color="#F1F5F9" roughness={0.35} />
          </RoundedBox>
          <mesh position={[-1.15, 0.74, -0.04]} castShadow>
            <boxGeometry args={[0.68, 0.48, 0.58]} />
            <meshStandardMaterial color="#CBD5E1" />
          </mesh>
          <mesh position={[-0.18, 0.84, -0.1]} castShadow>
            <boxGeometry args={[0.72, 0.68, 0.62]} />
            <meshStandardMaterial color="#E2E8F0" />
          </mesh>
          <mesh position={[0.85, 0.68, 0.0]} castShadow>
            <boxGeometry args={[0.74, 0.36, 0.58]} />
            <meshStandardMaterial color="#CBD5E1" />
          </mesh>
          <mesh position={[-0.15, 0.53, 0.68]}>
            <boxGeometry args={[1.65, 0.05, 0.52]} />
            <meshStandardMaterial color="#0EA5E9" emissive="#0EA5E9" emissiveIntensity={0.45} />
          </mesh>
          {/* Spatial Architect AI Agent */}
          <AgentAvatar3D
            position={[2.15, 0, 0.75]}
            rotationY={-Math.PI * 0.65}
            uniformColor="#2563EB"
            status={status}
            seated={false}
          />
        </group>
      );

    case "competition":
      return (
        <group>
          <mesh position={[0, 0.82, -2.06]}>
            <planeGeometry args={[3.1, 1.3]} />
            <meshStandardMaterial map={compTex ?? undefined} />
          </mesh>
          <RoundedBox args={[2.1, 0.48, 1.0]} radius={0.04} position={[0, 0.24, 0.45]} castShadow>
            <meshStandardMaterial color="#FAF9F6" />
          </RoundedBox>
          <AgentAvatar3D
            position={[0, 0, 1.38]}
            rotationY={Math.PI}
            uniformColor="#D97706"
            status={status}
            seated={false}
          />
        </group>
      );

    case "reviewer":
      return <ReviewerConveyor status={status} />;

    case "result_archive":
      return (
        <group>
          {/* Bright Silver-Steel Modular Archival Grid Cabinet (replaces dark pitch-black shell) */}
          <group position={[-0.2, 0, -1.35]}>
            <RoundedBox args={[4.85, 1.38, 0.58]} radius={0.04} position={[0, 0.69, 0]} castShadow>
              <meshStandardMaterial color={SERVER_STEEL} roughness={0.34} metalness={0.22} />
            </RoundedBox>
            {Array.from({ length: 8 }).map((_, col) =>
              [0.32, 0.68, 1.04].map((ry, row) => (
                <mesh key={`${col}-${row}`} position={[-2.04 + col * 0.58, ry, 0.31]}>
                  <planeGeometry args={[0.46, 0.26]} />
                  <meshStandardMaterial
                    color={status === "completed" ? "#BBF7D0" : "#F1F5F9"}
                    emissive={status === "completed" ? "#22C55E" : "#38BDF8"}
                    emissiveIntensity={status === "completed" ? 0.95 : 0.28}
                  />
                </mesh>
              ))
            )}
          </group>
          {/* Glowing Golden Trophy / Official Seal Pedestal */}
          <RoundedBox args={[0.92, 0.64, 0.92]} radius={0.04} position={[0.72, 0.32, 0.42]} castShadow>
            <meshStandardMaterial color="#F8FAFC" roughness={0.3} />
          </RoundedBox>
          <mesh ref={trophyRef} position={[0.72, 0.86, 0.42]} castShadow>
            <octahedronGeometry args={[0.28, 0]} />
            <meshStandardMaterial
              color="#FACC15"
              emissive="#F59E0B"
              emissiveIntensity={status === "completed" ? 2.1 : 1.15}
              toneMapped={false}
              metalness={0.5}
              roughness={0.2}
            />
          </mesh>
          {/* Glowing Cyan-Glass Official Bundle Showcase Box */}
          <RoundedBox args={[1.18, 0.42, 0.84]} radius={0.04} position={[-1.35, 0.21, 0.48]} castShadow>
            <meshStandardMaterial color="#0F766E" roughness={0.35} />
          </RoundedBox>
          <RoundedBox args={[0.98, 0.22, 0.66]} radius={0.03} position={[-1.35, 0.5, 0.48]}>
            <meshStandardMaterial
              color="#99F6E4"
              emissive="#2DD4BF"
              emissiveIntensity={status === "completed" ? 1.35 : 0.55}
              toneMapped={status !== "completed"}
            />
          </RoundedBox>
          <MiniTree position={[2.35, 0, 0.92]} scale={0.78} />
        </group>
      );
  }
}
