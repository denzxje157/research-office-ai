"use client";

import * as THREE from "three";

export type CarpetZoneKind = "admin" | "creative" | "storage" | "control";
export type ScreenUiKind =
  | "orchestrator"
  | "reviewer"
  | "document"
  | "finance"
  | "design"
  | "generic";

let cachedOakTexture: THREE.CanvasTexture | null = null;
const cachedCarpets: Partial<Record<CarpetZoneKind, THREE.CanvasTexture>> = {};
const cachedScreens: Partial<Record<ScreenUiKind, THREE.CanvasTexture>> = {};

function createCanvas(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] | null {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  return [canvas, ctx];
}

/**
 * Procedural Warm Scandinavian Oak plank texture (100% offline).
 */
export function getWarmOakTexture(): THREE.CanvasTexture | null {
  if (cachedOakTexture) return cachedOakTexture;
  const res = createCanvas(512, 512);
  if (!res) return null;
  const [canvas, ctx] = res;

  // Base warm oak tone
  ctx.fillStyle = "#E8D8C3";
  ctx.fillRect(0, 0, 512, 512);

  const plankHeight = 64;
  const tones = ["#E8D8C3", "#E2CEB4", "#DFC9AE", "#EADBC7", "#E4D1B8"];

  for (let row = 0; row < 8; row++) {
    const y = row * plankHeight;
    const offset = (row % 2) * 160;
    for (let col = -1; col < 3; col++) {
      const x = col * 256 + offset;
      ctx.fillStyle = tones[(row * 3 + col + 4) % tones.length];
      ctx.fillRect(x, y, 254, plankHeight - 2);

      // Subtle wood grain fibers
      ctx.strokeStyle = "rgba(138, 108, 76, 0.08)";
      ctx.lineWidth = 1;
      for (let g = 0; g < 8; g++) {
        const gy = y + 6 + g * 7;
        ctx.beginPath();
        ctx.moveTo(x + 4, gy);
        ctx.bezierCurveTo(
          x + 85,
          gy + ((row + g) % 2 === 0 ? 1.8 : -1.8),
          x + 170,
          gy - ((row + g) % 2 === 0 ? 1.5 : -1.5),
          x + 250,
          gy
        );
        ctx.stroke();
      }
    }
    // Delicate plank seam
    ctx.fillStyle = "rgba(120, 96, 70, 0.14)";
    ctx.fillRect(0, y + plankHeight - 2, 512, 2);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(5, 3);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  cachedOakTexture = tex;
  return tex;
}

/**
 * Procedural soft woven pastel zone carpet / stone tile texture (100% offline).
 */
export function getZoneCarpetTexture(zone: CarpetZoneKind): THREE.CanvasTexture | null {
  if (cachedCarpets[zone]) return cachedCarpets[zone]!;
  const res = createCanvas(256, 256);
  if (!res) return null;
  const [canvas, ctx] = res;

  const palette: Record<CarpetZoneKind, { base: string; weave: string; accent: string }> = {
    admin: {
      base: "#EBF2FA",
      weave: "rgba(37, 99, 235, 0.045)",
      accent: "rgba(15, 41, 66, 0.035)",
    },
    creative: {
      base: "#FBF4E9",
      weave: "rgba(184, 125, 0, 0.05)",
      accent: "rgba(146, 64, 14, 0.03)",
    },
    storage: {
      base: "#EDF1F5",
      weave: "rgba(71, 85, 105, 0.05)",
      accent: "rgba(15, 23, 42, 0.04)",
    },
    control: {
      base: "#EFF4FB",
      weave: "rgba(29, 78, 216, 0.05)",
      accent: "rgba(184, 125, 0, 0.04)",
    },
  };

  const p = palette[zone];
  ctx.fillStyle = p.base;
  ctx.fillRect(0, 0, 256, 256);

  if (zone === "storage") {
    // Clean architectural stone tile grid
    ctx.strokeStyle = p.accent;
    ctx.lineWidth = 2;
    for (let i = 0; i <= 256; i += 64) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, 256);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i);
      ctx.lineTo(256, i);
      ctx.stroke();
    }
  } else {
    // Soft woven textile pattern
    ctx.fillStyle = p.weave;
    for (let y = 0; y < 256; y += 8) {
      for (let x = 0; x < 256; x += 8) {
        if (((x + y) / 8) % 2 === 0) {
          ctx.fillRect(x, y, 4, 4);
        }
      }
    }
    ctx.strokeStyle = p.accent;
    ctx.lineWidth = 1;
    for (let i = 0; i < 256; i += 32) {
      ctx.beginPath();
      ctx.moveTo(0, i);
      ctx.lineTo(256, i);
      ctx.stroke();
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 2);
  tex.colorSpace = THREE.SRGBColorSpace;
  cachedCarpets[zone] = tex;
  return tex;
}

/**
 * Procedural miniature UI texture for desktop/console monitors inside rooms.
 */
export function getScreenUiTexture(kind: ScreenUiKind): THREE.CanvasTexture | null {
  if (cachedScreens[kind]) return cachedScreens[kind]!;
  const res = createCanvas(256, 144);
  if (!res) return null;
  const [canvas, ctx] = res;

  // Clean light-studio desktop frame
  ctx.fillStyle = "#F8FAFC";
  ctx.fillRect(0, 0, 256, 144);

  // Top app bar
  ctx.fillStyle = "#0F2942";
  ctx.fillRect(0, 0, 256, 20);
  ctx.fillStyle = "#38BDF8";
  ctx.fillRect(10, 7, 36, 6);
  ctx.fillStyle = "#F59E0B";
  ctx.fillRect(216, 7, 28, 6);

  if (kind === "finance") {
    // Spreadsheet rows + rising bar chart
    ctx.fillStyle = "#E2E8F0";
    for (let r = 0; r < 5; r++) {
      ctx.fillRect(10, 30 + r * 18, 128, 10);
    }
    ctx.fillStyle = "#16A34A";
    ctx.fillRect(10, 120, 128, 12);
    const bars = [34, 58, 46, 76, 62];
    const barColors = ["#2563EB", "#0EA5E9", "#16A34A", "#D97706", "#1D4ED8"];
    bars.forEach((h, i) => {
      ctx.fillStyle = barColors[i];
      ctx.fillRect(154 + i * 18, 126 - h, 12, h);
    });
  } else if (kind === "document") {
    // Official Vietnamese document layout
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(24, 26, 208, 110);
    ctx.strokeStyle = "#CBD5E1";
    ctx.strokeRect(24, 26, 208, 110);
    ctx.fillStyle = "#1E3A5F";
    ctx.fillRect(80, 36, 96, 8);
    ctx.fillStyle = "#94A3B8";
    for (let i = 0; i < 6; i++) {
      ctx.fillRect(38, 54 + i * 12, i === 5 ? 110 : 180, 5);
    }
  } else if (kind === "design") {
    // Editorial poster mockup preview
    ctx.fillStyle = "#FAF9F6";
    ctx.fillRect(16, 26, 96, 110);
    ctx.fillStyle = "#0F2942";
    ctx.fillRect(22, 32, 84, 24);
    ctx.fillStyle = "#B87D00";
    ctx.fillRect(22, 64, 48, 36);
    ctx.fillStyle = "#1E293B";
    ctx.fillRect(78, 104, 24, 24);
    // Color swatches right side
    ["#0F2942", "#1D4ED8", "#B87D00", "#16A34A"].forEach((c, idx) => {
      ctx.fillStyle = c;
      ctx.fillRect(128, 30 + idx * 26, 112, 18);
    });
  } else if (kind === "reviewer") {
    // 2-tier audit checklist
    ctx.fillStyle = "#DBEAFE";
    ctx.fillRect(12, 28, 110, 104);
    ctx.fillStyle = "#FEF3C7";
    ctx.fillRect(134, 28, 110, 104);
    for (let i = 0; i < 4; i++) {
      ctx.fillStyle = "#16A34A";
      ctx.fillRect(20, 40 + i * 22, 12, 12);
      ctx.fillStyle = "#334155";
      ctx.fillRect(38, 42 + i * 22, 74, 8);

      ctx.fillStyle = "#D97706";
      ctx.fillRect(142, 40 + i * 22, 12, 12);
      ctx.fillStyle = "#334155";
      ctx.fillRect(160, 42 + i * 22, 74, 8);
    }
  } else if (kind === "orchestrator") {
    // Hub-and-spoke graph map
    ctx.strokeStyle = "#2563EB";
    ctx.lineWidth = 3;
    const nodes: [number, number][] = [
      [48, 52],
      [48, 112],
      [208, 52],
      [208, 112],
    ];
    nodes.forEach(([nx, ny]) => {
      ctx.beginPath();
      ctx.moveTo(128, 82);
      ctx.lineTo(nx, ny);
      ctx.stroke();
      ctx.fillStyle = "#16A34A";
      ctx.beginPath();
      ctx.arc(nx, ny, 12, 0, Math.PI * 2);
      ctx.fill();
    });
    ctx.fillStyle = "#1D4ED8";
    ctx.beginPath();
    ctx.arc(128, 82, 18, 0, Math.PI * 2);
    ctx.fill();
  } else {
    ctx.fillStyle = "#CBD5E1";
    ctx.fillRect(16, 32, 92, 96);
    ctx.fillStyle = "#E2E8F0";
    ctx.fillRect(120, 32, 120, 42);
    ctx.fillRect(120, 84, 120, 44);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  cachedScreens[kind] = tex;
  return tex;
}
