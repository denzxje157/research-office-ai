"use client";

import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { QuadraticBezierLine } from "@react-three/drei";
import * as THREE from "three";
import { ROOM_CATALOG } from "@/lib/roomCatalog";
import type { ActiveDataPacket } from "@/lib/types";

interface DataFlowArcsProps {
  packets: ActiveDataPacket[];
}

const PACKET_COLORS: Record<ActiveDataPacket["kind"], string> = {
  forward: "#38BDF8",
  retry: "#F97316",
  archive: "#22C55E",
};

function SinglePacketArc({
  packet,
  index,
}: {
  packet: ActiveDataPacket;
  index: number;
}) {
  const leadRef = useRef<THREE.Mesh>(null);
  const trailRef = useRef<THREE.Mesh>(null);

  const { start, mid, end, curve, color } = useMemo(() => {
    const fromRoom = ROOM_CATALOG[packet.from];
    const toRoom = ROOM_CATALOG[packet.to];
    const s = new THREE.Vector3(fromRoom.position[0], 1.25, fromRoom.position[2]);
    const e = new THREE.Vector3(toRoom.position[0], 1.25, toRoom.position[2]);
    const m = s.clone().add(e).multiplyScalar(0.5);
    m.y = Math.max(3.1, s.distanceTo(e) * 0.28 + 1.8);

    return {
      start: [s.x, s.y, s.z] as [number, number, number],
      mid: [m.x, m.y, m.z] as [number, number, number],
      end: [e.x, e.y, e.z] as [number, number, number],
      curve: new THREE.QuadraticBezierCurve3(s, m, e),
      color: PACKET_COLORS[packet.kind],
    };
  }, [packet.from, packet.to, packet.kind]);

  useFrame((state) => {
    const speed = packet.kind === "retry" ? 0.58 : 0.44;
    const t = (state.clock.getElapsedTime() * speed + index * 0.27) % 1;
    if (leadRef.current) {
      leadRef.current.position.copy(curve.getPoint(t));
    }
    if (trailRef.current) {
      const t2 = (t - 0.06 + 1) % 1;
      trailRef.current.position.copy(curve.getPoint(t2));
    }
  });

  return (
    <group>
      <QuadraticBezierLine
        start={start}
        mid={mid}
        end={end}
        color={color}
        lineWidth={2.6}
        dashed={packet.kind === "retry"}
        dashScale={6}
        transparent
        opacity={0.85}
      />
      <mesh ref={leadRef}>
        <sphereGeometry args={[0.2, 16, 16]} />
        <meshStandardMaterial
          color="#FFFFFF"
          emissive={color}
          emissiveIntensity={2.2}
          toneMapped={false}
        />
      </mesh>
      <mesh ref={trailRef}>
        <sphereGeometry args={[0.12, 12, 12]} />
        <meshStandardMaterial
          color={color}
          emissive={color}
          emissiveIntensity={1.6}
          toneMapped={false}
          transparent
          opacity={0.75}
        />
      </mesh>
    </group>
  );
}

export function DataFlowArcs({ packets }: DataFlowArcsProps) {
  if (packets.length === 0) return null;
  return (
    <group>
      {packets.map((pkt, idx) => (
        <SinglePacketArc key={pkt.id} packet={pkt} index={idx} />
      ))}
    </group>
  );
}
