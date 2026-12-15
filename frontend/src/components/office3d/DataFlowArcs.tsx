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
  forward: "#2563EB",
  retry: "#EA580C",
  archive: "#16A34A",
};

function SinglePacketArc({
  packet,
  index,
}: {
  packet: ActiveDataPacket;
  index: number;
}) {
  const sphereRef = useRef<THREE.Mesh>(null);

  const { start, mid, end, curve, color } = useMemo(() => {
    const fromRoom = ROOM_CATALOG[packet.from];
    const toRoom = ROOM_CATALOG[packet.to];
    const s = new THREE.Vector3(fromRoom.position[0], 0.9, fromRoom.position[2]);
    const e = new THREE.Vector3(toRoom.position[0], 0.9, toRoom.position[2]);
    const m = s.clone().add(e).multiplyScalar(0.5);
    m.y = Math.max(2.3, s.distanceTo(e) * 0.28 + 1.4);

    return {
      start: [s.x, s.y, s.z] as [number, number, number],
      mid: [m.x, m.y, m.z] as [number, number, number],
      end: [e.x, e.y, e.z] as [number, number, number],
      curve: new THREE.QuadraticBezierCurve3(s, m, e),
      color: PACKET_COLORS[packet.kind],
    };
  }, [packet.from, packet.to, packet.kind]);

  useFrame((state) => {
    if (!sphereRef.current) return;
    const speed = packet.kind === "retry" ? 0.55 : 0.42;
    const t = (state.clock.getElapsedTime() * speed + index * 0.27) % 1;
    const pos = curve.getPoint(t);
    sphereRef.current.position.copy(pos);
  });

  return (
    <group>
      <QuadraticBezierLine
        start={start}
        mid={mid}
        end={end}
        color={color}
        lineWidth={2.2}
        dashed={packet.kind === "retry"}
        dashScale={6}
        transparent
        opacity={0.78}
      />
      <mesh ref={sphereRef} castShadow>
        <sphereGeometry args={[0.17, 16, 16]} />
        <meshStandardMaterial
          color={color}
          emissive={color}
          emissiveIntensity={1.1}
          roughness={0.15}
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
