"use client";

import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { RoundedBox } from "@react-three/drei";
import type * as THREE from "three";
import type { RoomId, RoomStatus } from "@/lib/types";
import { AgentAvatar3D } from "./AgentAvatar3D";
import { getScreenUiTexture, type ScreenUiKind } from "./textures";

interface RoomFurnitureProps {
  roomId: RoomId;
  status: RoomStatus;
  accentHex: string;
}

const WOOD_LIGHT = "#E2CCB0";
const WOOD_MID = "#C4A47C";
const DESK_WHITE = "#FAFBFD";
const FRAME_SILVER = "#CBD5E1";
const SERVER_LIGHT = "#E2E8F0";
const SLATE_SOFT = "#334155";
const CHAIR_NAVY = "#1E3A5F";

export function StudioPlant({
  position,
  scale = 1,
}: {
  position: [number, number, number];
  scale?: number;
}) {
  return (
    <group position={position} scale={scale}>
      {/* White Ceramic Pot */}
      <mesh position={[0, 0.14, 0]} castShadow receiveShadow>
        <cylinderGeometry args={[0.16, 0.12, 0.28, 16]} />
        <meshStandardMaterial color="#FAF9F6" roughness={0.42} />
      </mesh>
      {/* Rim accent */}
      <mesh position={[0, 0.27, 0]}>
        <torusGeometry args={[0.155, 0.015, 8, 18]} />
        <meshStandardMaterial color="#E2E8F0" roughness={0.35} />
      </mesh>
      {/* Soil */}
      <mesh position={[0, 0.25, 0]}>
        <cylinderGeometry args={[0.135, 0.135, 0.03, 14]} />
        <meshStandardMaterial color="#6B4F3B" roughness={0.9} />
      </mesh>
      {/* Multi-layered Low-Poly Foliage */}
      <mesh position={[0, 0.44, 0]} castShadow>
        <dodecahedronGeometry args={[0.2, 0]} />
        <meshStandardMaterial color="#4D7C5B" roughness={0.78} />
      </mesh>
      <mesh position={[-0.1, 0.56, 0.06]} castShadow>
        <dodecahedronGeometry args={[0.14, 0]} />
        <meshStandardMaterial color="#659B72" roughness={0.75} />
      </mesh>
      <mesh position={[0.11, 0.52, -0.06]} castShadow>
        <dodecahedronGeometry args={[0.13, 0]} />
        <meshStandardMaterial color="#588B66" roughness={0.75} />
      </mesh>
    </group>
  );
}

function WarmDeskLamp({
  position,
  lit,
}: {
  position: [number, number, number];
  lit: boolean;
}) {
  return (
    <group position={position}>
      <mesh position={[0, 0.02, 0]} castShadow>
        <cylinderGeometry args={[0.07, 0.08, 0.04, 12]} />
        <meshStandardMaterial color="#B87D00" metalness={0.45} roughness={0.35} />
      </mesh>
      <mesh position={[0, 0.16, -0.02]} rotation={[0.18, 0, 0]} castShadow>
        <cylinderGeometry args={[0.015, 0.015, 0.28, 8]} />
        <meshStandardMaterial color="#B87D00" metalness={0.45} roughness={0.35} />
      </mesh>
      <mesh position={[0, 0.29, 0.05]} rotation={[0.45, 0, 0]} castShadow>
        <coneGeometry args={[0.09, 0.11, 14]} />
        <meshStandardMaterial color="#FAF9F6" roughness={0.35} />
      </mesh>
      <mesh position={[0, 0.25, 0.06]}>
        <sphereGeometry args={[0.036, 10, 10]} />
        <meshStandardMaterial
          color="#FEF08A"
          emissive="#FDE68A"
          emissiveIntensity={lit ? 1.4 : 0.35}
          toneMapped={!lit}
        />
      </mesh>
    </group>
  );
}

function DeskUnit({
  position = [0, 0, 0],
  width = 1.45,
  depth = 0.72,
  screenCount = 1,
  screenKind = "generic",
  active = false,
  uniformColor = "#0F4C81",
  status = "idle",
  showAvatar = true,
  showLamp = true,
}: {
  position?: [number, number, number];
  width?: number;
  depth?: number;
  screenCount?: number;
  screenKind?: ScreenUiKind;
  active?: boolean;
  uniformColor?: string;
  status?: RoomStatus;
  showAvatar?: boolean;
  showLamp?: boolean;
}) {
  const screenTex = useMemo(() => getScreenUiTexture(screenKind), [screenKind]);

  return (
    <group position={position}>
      {/* Warm Light Desk Tabletop */}
      <RoundedBox
        args={[width, 0.075, depth]}
        radius={0.02}
        smoothness={2}
        position={[0, 0.44, 0]}
        castShadow
        receiveShadow
      >
        <meshStandardMaterial color={DESK_WHITE} roughness={0.38} />
      </RoundedBox>
      {/* Warm Oak Legs */}
      {[-width / 2 + 0.11, width / 2 - 0.11].map((lx, idx) => (
        <mesh key={idx} position={[lx, 0.21, 0]} castShadow>
          <boxGeometry args={[0.07, 0.42, depth - 0.14]} />
          <meshStandardMaterial color={WOOD_MID} roughness={0.58} />
        </mesh>
      ))}

      {/* Monitors with procedural miniature UI texture */}
      {screenCount === 1 ? (
        <group position={[0, 0.66, -0.15]}>
          <RoundedBox args={[0.64, 0.35, 0.038]} radius={0.015} castShadow>
            <meshStandardMaterial color={SLATE_SOFT} roughness={0.35} />
          </RoundedBox>
          <mesh position={[0, 0, 0.022]}>
            <planeGeometry args={[0.58, 0.29]} />
            <meshStandardMaterial
              map={screenTex ?? undefined}
              color={screenTex ? "#FFFFFF" : "#E2E8F0"}
              emissive="#FFFFFF"
              emissiveMap={screenTex ?? undefined}
              emissiveIntensity={active ? 0.52 : 0.16}
              roughness={0.22}
            />
          </mesh>
          <mesh position={[0, -0.18, -0.02]}>
            <boxGeometry args={[0.08, 0.12, 0.05]} />
            <meshStandardMaterial color={FRAME_SILVER} metalness={0.3} roughness={0.35} />
          </mesh>
        </group>
      ) : (
        [-0.31, 0.31].map((sx, idx) => (
          <group
            key={idx}
            position={[sx, 0.65, -0.15]}
            rotation={[0, idx === 0 ? 0.14 : -0.14, 0]}
          >
            <RoundedBox args={[0.54, 0.32, 0.038]} radius={0.015} castShadow>
              <meshStandardMaterial color={SLATE_SOFT} roughness={0.35} />
            </RoundedBox>
            <mesh position={[0, 0, 0.022]}>
              <planeGeometry args={[0.48, 0.26]} />
              <meshStandardMaterial
                map={screenTex ?? undefined}
                color={screenTex ? "#FFFFFF" : "#E2E8F0"}
                emissive="#FFFFFF"
                emissiveMap={screenTex ?? undefined}
                emissiveIntensity={active ? 0.55 : 0.16}
                roughness={0.22}
              />
            </mesh>
          </group>
        ))
      )}

      {/* Warm Gooseneck Desk Lamp */}
      {showLamp && (
        <WarmDeskLamp position={[width / 2 - 0.18, 0.48, -0.18]} lit={active} />
      )}

      {/* Handcrafted Desk Details: Slim Keyboard, Mouse Pad & Ceramic Coffee Mug */}
      <mesh position={[-0.04, 0.485, 0.1]}>
        <boxGeometry args={[0.38, 0.014, 0.13]} />
        <meshStandardMaterial color="#CBD5E1" roughness={0.4} metalness={0.2} />
      </mesh>
      <mesh position={[0.28, 0.483, 0.1]}>
        <boxGeometry args={[0.14, 0.008, 0.14]} />
        <meshStandardMaterial color="#334155" roughness={0.7} />
      </mesh>
      <mesh position={[-width / 2 + 0.2, 0.515, 0.14]} castShadow>
        <cylinderGeometry args={[0.036, 0.032, 0.075, 12]} />
        <meshStandardMaterial color="#FFFFFF" roughness={0.3} />
      </mesh>
      <mesh position={[-width / 2 + 0.2, 0.548, 0.14]}>
        <cylinderGeometry args={[0.028, 0.028, 0.01, 10]} />
        <meshStandardMaterial color="#7C4A26" roughness={0.4} />
      </mesh>

      {/* Ergonomic Office Chair */}
      <group position={[0, 0, 0.48]}>
        <RoundedBox args={[0.42, 0.065, 0.38]} radius={0.025} position={[0, 0.25, 0]} castShadow>
          <meshStandardMaterial color={CHAIR_NAVY} roughness={0.62} />
        </RoundedBox>
        <RoundedBox args={[0.38, 0.3, 0.065]} radius={0.025} position={[0, 0.41, 0.17]} castShadow>
          <meshStandardMaterial color={CHAIR_NAVY} roughness={0.62} />
        </RoundedBox>
        <mesh position={[0, 0.125, 0]}>
          <cylinderGeometry args={[0.038, 0.038, 0.23, 10]} />
          <meshStandardMaterial color={FRAME_SILVER} metalness={0.4} roughness={0.3} />
        </mesh>
        <mesh position={[0, 0.025, 0]}>
          <cylinderGeometry args={[0.19, 0.19, 0.035, 12]} />
          <meshStandardMaterial color={SLATE_SOFT} />
        </mesh>
      </group>

      {/* Seated Mini AI Agent */}
      {showAvatar && (
        <AgentAvatar3D
          position={[0, 0, 0.42]}
          rotationY={Math.PI}
          uniformColor={uniformColor}
          status={status}
          seated
        />
      )}
    </group>
  );
}

export function RoomFurniture({ roomId, status, accentHex }: RoomFurnitureProps) {
  const active = status === "running" || status === "reviewing" || status === "completed";
  const crystalRef = useRef<THREE.Mesh>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const orchTex = useMemo(() => getScreenUiTexture("orchestrator"), []);

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    if (crystalRef.current) {
      crystalRef.current.position.y = 0.72 + Math.sin(t * 2.0) * 0.045;
      crystalRef.current.rotation.y = t * 0.65;
    }
    if (ringRef.current) {
      ringRef.current.rotation.z = t * 0.45;
    }
  });

  switch (roomId) {
    case "orchestrator":
      return (
        <group>
          {/* Elevated Warm Marble & Oak Command Dais */}
          <mesh position={[0, 0.07, 0.15]} receiveShadow castShadow>
            <cylinderGeometry args={[1.48, 1.6, 0.14, 32]} />
            <meshStandardMaterial color="#FAF9F6" roughness={0.38} />
          </mesh>
          <mesh position={[0, 0.145, 0.15]} receiveShadow>
            <cylinderGeometry args={[1.38, 1.4, 0.02, 32]} />
            <meshStandardMaterial color={WOOD_LIGHT} roughness={0.62} />
          </mesh>
          {/* Central Command Console */}
          <mesh position={[0, 0.42, 0.15]} castShadow receiveShadow>
            <cylinderGeometry args={[0.72, 0.62, 0.5, 24]} />
            <meshStandardMaterial color={DESK_WHITE} roughness={0.3} />
          </mesh>
          {/* Glowing Holographic Planning Ring */}
          <mesh ref={ringRef} position={[0, 0.7, 0.15]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[0.38, 0.52, 32]} />
            <meshStandardMaterial
              color={accentHex}
              emissive={accentHex}
              emissiveIntensity={status === "running" ? 1.35 : 0.4}
              toneMapped={status !== "running"}
              side={2}
            />
          </mesh>
          {/* Floating Core Diamond */}
          <mesh ref={crystalRef} position={[0, 0.88, 0.15]} castShadow>
            <octahedronGeometry args={[0.16, 0]} />
            <meshStandardMaterial
              color="#1D4ED8"
              emissive="#38BDF8"
              emissiveIntensity={status === "running" ? 1.3 : 0.45}
              toneMapped={status !== "running"}
              roughness={0.2}
              metalness={0.25}
            />
          </mesh>
          {/* Curved Panoramic Topology Displays */}
          {[-0.98, 0, 0.98].map((x, idx) => (
            <group
              key={idx}
              position={[x, 0.88, -1.08 + Math.abs(x) * 0.18]}
              rotation={[0, -x * 0.28, 0]}
            >
              <RoundedBox args={[0.84, 0.52, 0.05]} radius={0.02} castShadow>
                <meshStandardMaterial color={SLATE_SOFT} roughness={0.32} />
              </RoundedBox>
              <mesh position={[0, 0, 0.03]}>
                <planeGeometry args={[0.76, 0.44]} />
                <meshStandardMaterial
                  map={orchTex ?? undefined}
                  color="#FFFFFF"
                  emissive="#FFFFFF"
                  emissiveMap={orchTex ?? undefined}
                  emissiveIntensity={active ? 0.5 : 0.18}
                />
              </mesh>
            </group>
          ))}
          {/* Standing Orchestrator AI Agent */}
          <AgentAvatar3D
            position={[0, 0.14, 1.02]}
            rotationY={Math.PI}
            uniformColor="#1D4ED8"
            status={status}
            seated={false}
          />
          <StudioPlant position={[-1.75, 0, -1.28]} scale={0.9} />
          <StudioPlant position={[1.75, 0, -1.28]} scale={0.9} />
        </group>
      );

    case "reviewer":
      return (
        <group>
          {/* Tier 1 Python Arch (Academic Cobalt) */}
          <group position={[-0.78, 0, -0.72]}>
            <mesh position={[0, 0.5, 0]} castShadow>
              <boxGeometry args={[0.13, 1.0, 0.14]} />
              <meshStandardMaterial color="#1D4ED8" roughness={0.35} />
            </mesh>
            <mesh position={[1.56, 0.5, 0]} castShadow>
              <boxGeometry args={[0.13, 1.0, 0.14]} />
              <meshStandardMaterial color="#1D4ED8" roughness={0.35} />
            </mesh>
            <RoundedBox args={[1.74, 0.13, 0.16]} radius={0.03} position={[0.78, 1.02, 0]} castShadow>
              <meshStandardMaterial
                color="#1D4ED8"
                emissive="#3B82F6"
                emissiveIntensity={status === "reviewing" ? 1.2 : 0.12}
                toneMapped={status !== "reviewing"}
              />
            </RoundedBox>
          </group>
          {/* Tier 2 LLM Arch (Warm Academic Gold) */}
          <group position={[-0.78, 0, -0.25]}>
            <mesh position={[0, 0.46, 0]} castShadow>
              <boxGeometry args={[0.11, 0.92, 0.12]} />
              <meshStandardMaterial color="#B87D00" roughness={0.35} />
            </mesh>
            <mesh position={[1.56, 0.46, 0]} castShadow>
              <boxGeometry args={[0.11, 0.92, 0.12]} />
              <meshStandardMaterial color="#B87D00" roughness={0.35} />
            </mesh>
            <RoundedBox args={[1.7, 0.11, 0.14]} radius={0.03} position={[0.78, 0.94, 0]} castShadow>
              <meshStandardMaterial
                color="#B87D00"
                emissive="#F59E0B"
                emissiveIntensity={status === "reviewing" ? 1.2 : 0.12}
                toneMapped={status !== "reviewing"}
              />
            </RoundedBox>
          </group>
          <DeskUnit
            position={[0, 0, 0.58]}
            width={1.65}
            depth={0.66}
            screenCount={2}
            screenKind="reviewer"
            active={active || status === "escalated"}
            uniformColor="#C2410C"
            status={status}
          />
          <StudioPlant position={[-1.72, 0, 1.1]} scale={0.85} />
        </group>
      );

    case "document":
      return (
        <group>
          <DeskUnit
            position={[-0.22, 0, 0.25]}
            width={1.52}
            depth={0.72}
            screenCount={1}
            screenKind="document"
            active={active}
            uniformColor="#0F4C81"
            status={status}
          />
          {/* Crisp Paper Stack */}
          <mesh position={[-0.72, 0.51, 0.28]} castShadow>
            <boxGeometry args={[0.24, 0.06, 0.32]} />
            <meshStandardMaterial color="#FFFFFF" roughness={0.4} />
          </mesh>
          {/* Warm Oak Filing Cabinet */}
          <RoundedBox args={[0.58, 1.12, 0.48]} radius={0.025} position={[1.22, 0.56, -0.82]} castShadow>
            <meshStandardMaterial color={WOOD_LIGHT} roughness={0.52} />
          </RoundedBox>
          {[0.28, 0.6, 0.92].map((y, idx) => (
            <mesh key={idx} position={[1.22, y, -0.57]}>
              <boxGeometry args={[0.38, 0.035, 0.03]} />
              <meshStandardMaterial color="#B87D00" metalness={0.35} roughness={0.35} />
            </mesh>
          ))}
          {/* Wall Dossier Shelf */}
          <RoundedBox args={[1.1, 0.56, 0.26]} radius={0.02} position={[-0.75, 0.6, -1.28]} castShadow>
            <meshStandardMaterial color={WOOD_MID} roughness={0.55} />
          </RoundedBox>
          {[-1.08, -0.88, -0.68, -0.48].map((x, idx) => (
            <mesh key={idx} position={[x, 0.7, -1.23]}>
              <boxGeometry args={[0.12, 0.34, 0.2]} />
              <meshStandardMaterial color={idx % 2 === 0 ? "#1D4ED8" : "#0F2942"} />
            </mesh>
          ))}
          {/* Framed University Charter Plaque on Back Wall */}
          <group position={[0.42, 0.58, -1.78]}>
            <mesh>
              <boxGeometry args={[0.58, 0.36, 0.03]} />
              <meshStandardMaterial color={WOOD_MID} roughness={0.5} />
            </mesh>
            <mesh position={[0, 0, 0.018]}>
              <planeGeometry args={[0.5, 0.28]} />
              <meshStandardMaterial color="#FAF9F6" />
            </mesh>
            <mesh position={[0, 0.07, 0.021]}>
              <planeGeometry args={[0.36, 0.05]} />
              <meshStandardMaterial color="#0F2942" />
            </mesh>
          </group>
          <StudioPlant position={[1.45, 0, 1.12]} scale={0.78} />
        </group>
      );

    case "finance":
      return (
        <group>
          <DeskUnit
            position={[-0.28, 0, 0.28]}
            width={1.55}
            depth={0.72}
            screenCount={2}
            screenKind="finance"
            active={active || status === "escalated"}
            uniformColor="#0F766E"
            status={status}
          />
          {/* 3D Budget KPI Bar Chart Display Pedestal */}
          <group position={[1.18, 0, -0.68]}>
            <RoundedBox args={[0.85, 0.42, 0.6]} radius={0.03} position={[0, 0.21, 0]} castShadow>
              <meshStandardMaterial color="#FAF9F6" roughness={0.4} />
            </RoundedBox>
            {[
              { x: -0.24, h: 0.28, c: "#1D4ED8" },
              { x: -0.08, h: 0.46, c: "#0EA5E9" },
              { x: 0.08, h: 0.38, c: "#16A34A" },
              { x: 0.24, h: 0.56, c: "#D97706" },
            ].map((bar, idx) => (
              <mesh key={idx} position={[bar.x, 0.42 + bar.h / 2, 0]} castShadow>
                <boxGeometry args={[0.11, bar.h, 0.14]} />
                <meshStandardMaterial color={bar.c} roughness={0.32} />
              </mesh>
            ))}
          </group>
          {/* Sleek Light-Metallic Accounting Vault */}
          <RoundedBox args={[0.52, 0.62, 0.46]} radius={0.03} position={[-1.25, 0.31, -0.95]} castShadow>
            <meshStandardMaterial color={SERVER_LIGHT} metalness={0.25} roughness={0.35} />
          </RoundedBox>
          <StudioPlant position={[1.45, 0, 1.15]} scale={0.75} />
        </group>
      );

    case "design":
      return (
        <group>
          <DeskUnit
            position={[-0.38, 0, 0.28]}
            width={1.45}
            depth={0.7}
            screenCount={2}
            screenKind="design"
            active={active}
            uniformColor="#B45309"
            status={status}
          />
          {/* Upright Editorial Poster Display Easel */}
          <group position={[1.1, 0, -0.35]} rotation={[0, -0.38, 0]}>
            <mesh position={[-0.24, 0.52, 0]} rotation={[0.15, 0, 0.08]} castShadow>
              <boxGeometry args={[0.055, 1.1, 0.055]} />
              <meshStandardMaterial color={WOOD_MID} />
            </mesh>
            <mesh position={[0.24, 0.52, 0]} rotation={[0.15, 0, -0.08]} castShadow>
              <boxGeometry args={[0.055, 1.1, 0.055]} />
              <meshStandardMaterial color={WOOD_MID} />
            </mesh>
            <RoundedBox
              args={[0.78, 0.96, 0.055]}
              radius={0.02}
              position={[0, 0.72, 0.04]}
              rotation={[-0.14, 0, 0]}
              castShadow
            >
              <meshStandardMaterial color="#FAF9F6" roughness={0.35} />
            </RoundedBox>
            <mesh position={[0, 0.98, 0.08]} rotation={[-0.14, 0, 0]}>
              <planeGeometry args={[0.64, 0.16]} />
              <meshStandardMaterial color="#0F2942" />
            </mesh>
            <mesh position={[-0.12, 0.68, 0.08]} rotation={[-0.14, 0, 0]}>
              <planeGeometry args={[0.36, 0.28]} />
              <meshStandardMaterial color="#B87D00" />
            </mesh>
            <mesh position={[0.2, 0.44, 0.08]} rotation={[-0.14, 0, 0]}>
              <planeGeometry args={[0.16, 0.16]} />
              <meshStandardMaterial color="#1E293B" />
            </mesh>
          </group>
          {/* Mini 3-Poster Studio Gallery Triptych on Back Wall */}
          {[-0.55, 0, 0.55].map((px, idx) => (
            <group key={idx} position={[px, 0.56, -1.78]}>
              <mesh>
                <boxGeometry args={[0.38, 0.46, 0.03]} />
                <meshStandardMaterial color={WOOD_MID} roughness={0.5} />
              </mesh>
              <mesh position={[0, 0, 0.018]}>
                <planeGeometry args={[0.32, 0.4]} />
                <meshStandardMaterial color={["#FAF9F6", "#EFF6FF", "#0F2942"][idx]} />
              </mesh>
              <mesh position={[0, 0.08, 0.022]}>
                <planeGeometry args={[0.24, 0.1]} />
                <meshStandardMaterial color={["#0F2942", "#1D4ED8", "#B87D00"][idx]} />
              </mesh>
            </group>
          ))}
          <StudioPlant position={[-1.48, 0, -1.15]} scale={0.8} />
        </group>
      );

    case "research":
      return (
        <group>
          <DeskUnit
            position={[0.25, 0, 0.32]}
            width={1.32}
            depth={0.68}
            screenCount={1}
            screenKind="document"
            active={active}
            uniformColor="#0369A1"
            status={status}
            showLamp={false}
          />
          {[-1.12, -0.5].map((bx, idx) => (
            <group key={idx} position={[bx, 0, -1.06]}>
              <RoundedBox args={[0.56, 1.18, 0.34]} radius={0.02} position={[0, 0.59, 0]} castShadow>
                <meshStandardMaterial color={WOOD_LIGHT} roughness={0.55} />
              </RoundedBox>
              {[0.3, 0.64, 0.96].map((by, j) => (
                <mesh key={j} position={[0, by, 0.08]}>
                  <boxGeometry args={[0.46, 0.2, 0.2]} />
                  <meshStandardMaterial color={["#1E3A5F", "#B87D00", "#0F766E"][(idx + j) % 3]} />
                </mesh>
              ))}
            </group>
          ))}
        </group>
      );

    case "competition":
      return (
        <group>
          <mesh position={[-0.1, 0.4, 0.25]} castShadow>
            <cylinderGeometry args={[0.64, 0.64, 0.075, 24]} />
            <meshStandardMaterial color={DESK_WHITE} />
          </mesh>
          <mesh position={[-0.1, 0.2, 0.25]}>
            <cylinderGeometry args={[0.09, 0.22, 0.38, 16]} />
            <meshStandardMaterial color={WOOD_MID} />
          </mesh>
          <RoundedBox args={[1.45, 0.86, 0.06]} radius={0.02} position={[0, 0.76, -1.12]} castShadow>
            <meshStandardMaterial color="#FFFFFF" roughness={0.28} />
          </RoundedBox>
          <mesh position={[-0.34, 0.8, -1.07]}>
            <planeGeometry args={[0.42, 0.32]} />
            <meshStandardMaterial color="#DBEAFE" />
          </mesh>
          <mesh position={[0.3, 0.8, -1.07]}>
            <planeGeometry args={[0.48, 0.32]} />
            <meshStandardMaterial color="#FEF3C7" />
          </mesh>
          <AgentAvatar3D
            position={[-0.1, 0, 0.92]}
            rotationY={Math.PI}
            uniformColor="#0F4C81"
            status={status}
            seated={false}
          />
        </group>
      );

    case "media":
      return (
        <group>
          <DeskUnit
            position={[-0.22, 0, 0.26]}
            width={1.38}
            depth={0.68}
            screenCount={1}
            screenKind="generic"
            active={active}
            uniformColor="#BE185D"
            status={status}
            showLamp={false}
          />
          <group position={[1.08, 0, -0.45]}>
            <mesh position={[0, 0.5, 0]} castShadow>
              <cylinderGeometry args={[0.028, 0.045, 1.0, 10]} />
              <meshStandardMaterial color={FRAME_SILVER} metalness={0.4} roughness={0.3} />
            </mesh>
            <mesh position={[0, 1.06, 0]} rotation={[0, -0.45, 0]}>
              <torusGeometry args={[0.21, 0.032, 12, 24]} />
              <meshStandardMaterial
                color="#FFFFFF"
                emissive="#FEF3C7"
                emissiveIntensity={active ? 1.25 : 0.35}
                toneMapped={!active}
              />
            </mesh>
          </group>
        </group>
      );

    case "video":
      return (
        <group>
          <DeskUnit
            position={[0, 0, 0.28]}
            width={1.52}
            depth={0.68}
            screenCount={2}
            screenKind="design"
            active={active}
            uniformColor="#B45309"
            status={status}
            showLamp={false}
          />
          {[-0.85, -0.28, 0.28, 0.85].map((ax, idx) => (
            <RoundedBox
              key={idx}
              args={[0.44, 0.62, 0.07]}
              radius={0.02}
              position={[ax, 0.72, -1.32]}
              castShadow
            >
              <meshStandardMaterial color={idx % 2 === 0 ? "#CBD5E1" : "#94A3B8"} roughness={0.82} />
            </RoundedBox>
          ))}
        </group>
      );

    case "spatial":
      return (
        <group>
          <RoundedBox args={[1.82, 0.1, 1.18]} radius={0.03} position={[0, 0.45, 0.05]} castShadow receiveShadow>
            <meshStandardMaterial color={WOOD_LIGHT} roughness={0.48} />
          </RoundedBox>
          <mesh position={[0, 0.22, 0.05]}>
            <boxGeometry args={[1.5, 0.42, 0.9]} />
            <meshStandardMaterial color={DESK_WHITE} />
          </mesh>
          <mesh position={[0, 0.56, -0.3]} castShadow>
            <boxGeometry args={[1.1, 0.11, 0.26]} />
            <meshStandardMaterial color="#0F2942" />
          </mesh>
          {[0.02, 0.2, 0.38].map((rz, idx) => (
            <group key={idx}>
              <mesh position={[-0.4, 0.54, rz]}>
                <boxGeometry args={[0.52, 0.075, 0.11]} />
                <meshStandardMaterial color="#2563EB" />
              </mesh>
              <mesh position={[0.4, 0.54, rz]}>
                <boxGeometry args={[0.52, 0.075, 0.11]} />
                <meshStandardMaterial color="#2563EB" />
              </mesh>
            </group>
          ))}
          <AgentAvatar3D
            position={[0, 0, 1.0]}
            rotationY={Math.PI}
            uniformColor="#B45309"
            status={status}
            seated={false}
          />
        </group>
      );

    case "template_repo":
      return (
        <group>
          {/* Sleek White-Silver pgvector Server Racks (NO pitch-black boxes!) */}
          {[-0.95, 0, 0.95].map((rx, idx) => (
            <group key={idx} position={[rx, 0, -0.15]}>
              {/* Brushed Silver-White Outer Chassis */}
              <RoundedBox args={[0.66, 1.14, 0.56]} radius={0.035} position={[0, 0.57, 0]} castShadow>
                <meshStandardMaterial color={SERVER_LIGHT} roughness={0.32} metalness={0.22} />
              </RoundedBox>
              {/* Soft Slate Front Faceplate */}
              <RoundedBox args={[0.54, 0.96, 0.04]} radius={0.015} position={[0, 0.56, 0.275]}>
                <meshStandardMaterial color="#CBD5E1" roughness={0.38} metalness={0.18} />
              </RoundedBox>
              {/* Thin Glowing Blue / Emerald LED Status Strips */}
              {[0.3, 0.56, 0.82].map((ly, j) => {
                const ledColor = idx === 1 ? "#0EA5E9" : "#10B981";
                return (
                  <mesh key={j} position={[0, ly, 0.3]}>
                    <boxGeometry args={[0.42, 0.036, 0.02]} />
                    <meshStandardMaterial
                      color={ledColor}
                      emissive={ledColor}
                      emissiveIntensity={active ? 1.35 : 0.65}
                      toneMapped={false}
                    />
                  </mesh>
                );
              })}
            </group>
          ))}
          <StudioPlant position={[-1.78, 0, 0.88]} scale={0.78} />
        </group>
      );

    case "event_brief_store":
      return (
        <group>
          {/* Warm Oak & Alabaster Architectural Pedestal (NO dark block!) */}
          <RoundedBox args={[1.5, 0.22, 1.05]} radius={0.04} position={[0, 0.11, 0]} castShadow>
            <meshStandardMaterial color={WOOD_LIGHT} roughness={0.5} />
          </RoundedBox>
          <RoundedBox args={[1.24, 0.18, 0.84]} radius={0.03} position={[0, 0.3, 0]} castShadow>
            <meshStandardMaterial color="#FAF9F6" roughness={0.3} />
          </RoundedBox>
          {/* Translucent Glass Showcase Case */}
          <mesh position={[0, 0.78, 0]}>
            <boxGeometry args={[1.08, 0.76, 0.72]} />
            <meshPhysicalMaterial
              color="#DBEAFE"
              transparent
              opacity={0.32}
              roughness={0.08}
              metalness={0.08}
              clearcoat={1}
              clearcoatRoughness={0.06}
            />
          </mesh>
          {/* Slow-Rotating Blue & Gold EventBrief Crystal Core */}
          <mesh ref={crystalRef} position={[0, 0.72, 0]} castShadow>
            <octahedronGeometry args={[0.24, 0]} />
            <meshStandardMaterial
              color={active ? "#2563EB" : "#94A3B8"}
              emissive={active ? "#F59E0B" : "#64748B"}
              emissiveIntensity={active ? 1.15 : 0.2}
              toneMapped={!active}
              metalness={0.35}
              roughness={0.2}
            />
          </mesh>
          <StudioPlant position={[1.75, 0, 0.88]} scale={0.78} />
        </group>
      );

    case "result_archive":
      return (
        <group>
          {/* Warm Oak Archival Bookcases */}
          {[-0.95, 0.95].map((sx, idx) => (
            <group key={idx} position={[sx, 0, -0.35]}>
              <RoundedBox args={[0.84, 1.06, 0.44]} radius={0.03} position={[0, 0.53, 0]} castShadow>
                <meshStandardMaterial color={WOOD_LIGHT} roughness={0.52} />
              </RoundedBox>
              {[0.28, 0.58, 0.88].map((by, j) => (
                <mesh key={j} position={[0, by, 0.08]}>
                  <boxGeometry args={[0.66, 0.17, 0.26]} />
                  <meshStandardMaterial
                    color={
                      status === "completed"
                        ? "#16A34A"
                        : ["#1D4ED8", "#B87D00", "#64748B"][(idx + j) % 3]
                    }
                  />
                </mesh>
              ))}
            </group>
          ))}
          {/* Glass Showcase Cabinet for Approved Official Bundle */}
          <RoundedBox args={[0.68, 0.56, 0.58]} radius={0.03} position={[0, 0.28, 0.32]} castShadow>
            <meshStandardMaterial color="#FAF9F6" roughness={0.32} />
          </RoundedBox>
          <mesh position={[0, 0.78, 0.32]}>
            <boxGeometry args={[0.58, 0.42, 0.48]} />
            <meshPhysicalMaterial
              color="#DCFCE7"
              transparent
              opacity={0.34}
              roughness={0.08}
              metalness={0.08}
              clearcoat={1}
              clearcoatRoughness={0.06}
            />
          </mesh>
          <mesh position={[0, 0.7, 0.32]}>
            <cylinderGeometry args={[0.16, 0.16, 0.08, 20]} />
            <meshStandardMaterial
              color={status === "completed" ? "#10B981" : "#CBD5E1"}
              emissive={status === "completed" ? "#10B981" : "#000000"}
              emissiveIntensity={status === "completed" ? 1.35 : 0}
              toneMapped={status !== "completed"}
            />
          </mesh>
        </group>
      );
  }
}
