"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useGLTF } from "@react-three/drei";

interface OptionalGltfFurnitureProps {
  /** Relative path under frontend/public/models/, e.g. "/models/document.glb" */
  modelPath: string;
  position?: [number, number, number];
  scale?: number;
  fallback: React.ReactNode;
}

function LoadedGltfAsset({
  modelPath,
  position,
  scale,
}: {
  modelPath: string;
  position: [number, number, number];
  scale: number;
}) {
  const { scene } = useGLTF(modelPath);
  return <primitive object={scene.clone()} position={position} scale={scale} />;
}

class GltfErrorBoundary extends React.Component<
  { fallback: React.ReactNode; children: React.ReactNode },
  { failed: boolean }
> {
  constructor(props: { fallback: React.ReactNode; children: React.ReactNode }) {
    super(props);
    this.state = { failed: false };
  }

  static getDerivedStateFromError(): { failed: boolean } {
    return { failed: true };
  }

  render() {
    if (this.state.failed) return this.props.fallback;
    return this.props.children;
  }
}

/**
 * Drop-in architectural hook for future CC0 .glb furniture assets in `frontend/public/models/`.
 * If the .glb file is absent, renders the procedural low-poly furniture seamlessly with 0 network 404 noise.
 */
export function OptionalGltfFurniture({
  modelPath,
  position = [0, 0, 0],
  scale = 1,
  fallback,
}: OptionalGltfFurnitureProps) {
  const [available, setAvailable] = useState(false);

  useEffect(() => {
    let active = true;
    fetch(modelPath, { method: "HEAD" })
      .then((res) => {
        if (active && res.ok) setAvailable(true);
      })
      .catch(() => {
        // Optional asset not installed yet; stay on procedural furniture
      });
    return () => {
      active = false;
    };
  }, [modelPath]);

  if (!available) return <>{fallback}</>;

  return (
    <GltfErrorBoundary fallback={fallback}>
      <Suspense fallback={fallback}>
        <LoadedGltfAsset modelPath={modelPath} position={position} scale={scale} />
      </Suspense>
    </GltfErrorBoundary>
  );
}
