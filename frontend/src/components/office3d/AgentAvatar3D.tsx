"use client";

import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import type * as THREE from "three";
import type { RoomStatus } from "@/lib/types";

interface AgentAvatar3DProps {
  position: [number, number, number];
  rotationY?: number;
  uniformColor: string;
  status: RoomStatus;
  seated?: boolean;
}

/**
 * Minimalist studio AI Agent character with smooth status-driven animations:
 * - idle: gentle breathing
 * - running / reviewing: typing lean & animated hands + glowing eyes
 * - completed: subtle emerald halo + gentle nod
 * - escalated: pulsing coral-red warning diamond beacon
 * - skipped: muted low-key resting pose
 */
export function AgentAvatar3D({
  position,
  rotationY = 0,
  uniformColor,
  status,
  seated = true,
}: AgentAvatar3DProps) {
  const rootRef = useRef<THREE.Group>(null);
  const headRef = useRef<THREE.Group>(null);
  const leftArmRef = useRef<THREE.Mesh>(null);
  const rightArmRef = useRef<THREE.Mesh>(null);
  const alertRef = useRef<THREE.Mesh>(null);
  const haloRef = useRef<THREE.Mesh>(null);

  const isWorking = status === "running" || status === "reviewing";
  const isDone = status === "completed";
  const isEscalated = status === "escalated" || status === "failed";
  const isSkipped = status === "skipped";

  const baseY = seated ? 0.29 : 0.04;
  const eyeColor = isEscalated
    ? "#F87171"
    : isDone
    ? "#34D399"
    : isWorking
    ? "#38BDF8"
    : "#94A3B8";

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    if (rootRef.current) {
      const bob = isWorking
        ? Math.sin(t * 6.0) * 0.014
        : Math.sin(t * 2.0 + position[0]) * 0.01;
      rootRef.current.position.y = baseY + bob;
      rootRef.current.rotation.x = isWorking ? 0.1 : 0;
    }
    if (headRef.current) {
      if (isDone) {
        headRef.current.rotation.x = Math.sin(t * 2.6) * 0.08;
      } else if (isWorking) {
        headRef.current.rotation.y = Math.sin(t * 3.2) * 0.14;
      } else {
        headRef.current.rotation.y = Math.sin(t * 0.9 + position[2]) * 0.06;
      }
    }
    if (leftArmRef.current && rightArmRef.current) {
      if (isWorking) {
        leftArmRef.current.rotation.x = -0.85 + Math.sin(t * 14.0) * 0.16;
        rightArmRef.current.rotation.x = -0.85 + Math.cos(t * 14.0) * 0.16;
      } else if (isEscalated) {
        leftArmRef.current.rotation.x = -2.4;
        rightArmRef.current.rotation.x = -2.4;
      } else {
        leftArmRef.current.rotation.x = -0.35;
        rightArmRef.current.rotation.x = -0.35;
      }
    }
    if (alertRef.current) {
      alertRef.current.position.y = 0.86 + Math.sin(t * 5.0) * 0.045;
      alertRef.current.rotation.y = t * 2.4;
    }
    if (haloRef.current) {
      haloRef.current.rotation.z = t * 1.1;
    }
  });

  const bodyOpacity = isSkipped ? 0.45 : 1;

  return (
    <group position={[position[0], 0, position[2]]} rotation={[0, rotationY, 0]} scale={1.35}>
      <group ref={rootRef} position={[0, baseY, 0]}>
        {/* Rounded Studio Torso (Capsule) */}
        <mesh position={[0, 0.24, 0]} castShadow>
          <capsuleGeometry args={[0.13, 0.18, 6, 14]} />
          <meshStandardMaterial
            color={isSkipped ? "#CBD5E1" : uniformColor}
            roughness={0.42}
            transparent={isSkipped}
            opacity={bodyOpacity}
          />
        </mesh>

        {/* Crisp White Collar Accent */}
        <mesh position={[0, 0.39, 0]}>
          <torusGeometry args={[0.105, 0.022, 8, 16]} />
          <meshStandardMaterial color="#FFFFFF" roughness={0.3} />
        </mesh>

        {/* Left & Right Rounded Arms */}
        <mesh ref={leftArmRef} position={[-0.16, 0.26, 0.04]} castShadow>
          <capsuleGeometry args={[0.042, 0.14, 4, 8]} />
          <meshStandardMaterial
            color={isSkipped ? "#CBD5E1" : uniformColor}
            roughness={0.45}
            transparent={isSkipped}
            opacity={bodyOpacity}
          />
        </mesh>
        <mesh ref={rightArmRef} position={[0.16, 0.26, 0.04]} castShadow>
          <capsuleGeometry args={[0.042, 0.14, 4, 8]} />
          <meshStandardMaterial
            color={isSkipped ? "#CBD5E1" : uniformColor}
            roughness={0.45}
            transparent={isSkipped}
            opacity={bodyOpacity}
          />
        </mesh>

        {/* Head with sleek dark visor & glowing eyes */}
        <group ref={headRef} position={[0, 0.54, 0]}>
          <mesh castShadow>
            <sphereGeometry args={[0.145, 18, 18]} />
            <meshStandardMaterial
              color="#F8FAFC"
              roughness={0.28}
              transparent={isSkipped}
              opacity={bodyOpacity}
            />
          </mesh>
          {/* Face Visor */}
          <mesh position={[0, 0.0, 0.105]}>
            <boxGeometry args={[0.19, 0.105, 0.08]} />
            <meshStandardMaterial color="#1E293B" roughness={0.2} metalness={0.2} />
          </mesh>
          {/* Left & Right Glowing Eyes */}
          <mesh position={[-0.045, 0.008, 0.148]}>
            <sphereGeometry args={[0.02, 10, 10]} />
            <meshStandardMaterial
              color={eyeColor}
              emissive={eyeColor}
              emissiveIntensity={isWorking || isEscalated ? 1.5 : 0.7}
              toneMapped={false}
            />
          </mesh>
          <mesh position={[0.045, 0.008, 0.148]}>
            <sphereGeometry args={[0.02, 10, 10]} />
            <meshStandardMaterial
              color={eyeColor}
              emissive={eyeColor}
              emissiveIntensity={isWorking || isEscalated ? 1.5 : 0.7}
              toneMapped={false}
            />
          </mesh>
        </group>

        {/* Completed Soft Emerald Halo */}
        {isDone && (
          <mesh ref={haloRef} position={[0, 0.77, 0]} rotation={[Math.PI / 2, 0, 0]}>
            <torusGeometry args={[0.14, 0.016, 10, 24]} />
            <meshStandardMaterial
              color="#10B981"
              emissive="#10B981"
              emissiveIntensity={1.35}
              toneMapped={false}
            />
          </mesh>
        )}

        {/* Escalated Pulsing Coral Warning Diamond */}
        {isEscalated && (
          <mesh ref={alertRef} position={[0, 0.86, 0]}>
            <octahedronGeometry args={[0.095, 0]} />
            <meshStandardMaterial
              color="#EF4444"
              emissive="#EF4444"
              emissiveIntensity={1.65}
              toneMapped={false}
            />
          </mesh>
        )}
      </group>
    </group>
  );
}
