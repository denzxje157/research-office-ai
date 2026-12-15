"use client";

import * as THREE from "three";

export type SignageKind =
  | "orchestrator"
  | "finance_chart"
  | "media_neon"
  | "on_air"
  | "video_rec"
  | "json_holo"
  | "poster_art"
  | "blueprint_grid"
  | "reviewer_banner"
  | "research_board"
  | "competition_board";

export type RoomFloorPatternKind =
  | "dark_grid"
  | "light_grid"
  | "emerald_grid"
  | "olive_plank"
  | "purple_dot"
  | "sage_plank"
  | "mint_tile"
  | "espresso_wood";

const cachedSigns: Partial<Record<SignageKind, THREE.CanvasTexture>> = {};
const cachedFloors: Partial<Record<RoomFloorPatternKind, THREE.CanvasTexture>> = {};

function makeCanvas(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] | null {
  if (typeof document === "undefined") return null;
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const ctx = c.getContext("2d");
  if (!ctx) return null;
  return [c, ctx];
}

/**
 * Crisp 100% offline 2D CanvasTexture wall signage & graphics (uses browser Be Vietnam Pro font,
 * zero WebGL font glitches and supports crisp Vietnamese diacritics!).
 */
export function getSignageTexture(kind: SignageKind): THREE.CanvasTexture | null {
  if (cachedSigns[kind]) return cachedSigns[kind]!;

  const dims: Record<SignageKind, [number, number]> = {
    orchestrator: [512, 160],
    finance_chart: [512, 224],
    media_neon: [384, 128],
    on_air: [256, 96],
    video_rec: [256, 128],
    json_holo: [384, 144],
    poster_art: [320, 240],
    blueprint_grid: [512, 224],
    reviewer_banner: [640, 128],
    research_board: [384, 224],
    competition_board: [384, 224],
  };

  const [w, h] = dims[kind];
  const res = makeCanvas(w, h);
  if (!res) return null;
  const [canvas, ctx] = res;

  if (kind === "orchestrator") {
    const grad = ctx.createLinearGradient(0, 0, w, h);
    grad.addColorStop(0, "#081C28");
    grad.addColorStop(1, "#0F2F45");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, w, h);
    // Subtle tech grid
    ctx.strokeStyle = "rgba(56, 189, 248, 0.14)";
    ctx.lineWidth = 1;
    for (let x = 0; x < w; x += 32) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    ctx.shadowColor = "#38BDF8";
    ctx.shadowBlur = 18;
    ctx.fillStyle = "#E0F2FE";
    ctx.font = "700 46px 'Be Vietnam Pro', system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("ĐIỀU PHỐI", w / 2, h / 2 - 4);
    ctx.shadowBlur = 0;
    ctx.fillStyle = "#38BDF8";
    ctx.fillRect(w * 0.22, h - 22, w * 0.56, 4);
  } else if (kind === "finance_chart") {
    ctx.fillStyle = "#F8FAFC";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "#E2E8F0";
    ctx.lineWidth = 2;
    for (let y = 36; y < h - 20; y += 36) {
      ctx.beginPath();
      ctx.moveTo(20, y);
      ctx.lineTo(w - 20, y);
      ctx.stroke();
    }
    const heights = [62, 108, 86, 146, 128, 168];
    const barW = 46;
    const gap = 24;
    const startX = 48;
    heights.forEach((bh, i) => {
      const g = ctx.createLinearGradient(0, h - 24 - bh, 0, h - 24);
      g.addColorStop(0, "#4ADE80");
      g.addColorStop(1, "#16A34A");
      ctx.fillStyle = g;
      ctx.fillRect(startX + i * (barW + gap), h - 24 - bh, barW, bh);
    });
  } else if (kind === "media_neon") {
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(0, 0, w, h);
    ctx.shadowColor = "#F472B6";
    ctx.shadowBlur = 20;
    ctx.fillStyle = "#E879F9";
    ctx.font = "800 58px 'Be Vietnam Pro', system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("MEDIA", w / 2, h / 2 + 4);
  } else if (kind === "on_air") {
    ctx.fillStyle = "#DC2626";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "#FCA5A5";
    ctx.lineWidth = 4;
    ctx.strokeRect(4, 4, w - 8, h - 8);
    ctx.fillStyle = "#FFFFFF";
    ctx.font = "800 38px 'Be Vietnam Pro', system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("ON AIR", w / 2, h / 2 + 2);
  } else if (kind === "video_rec") {
    ctx.fillStyle = "#0F172A";
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = "#EF4444";
    ctx.beginPath();
    ctx.arc(62, h / 2, 14, 0, Math.PI * 2);
    ctx.fill();
    ctx.shadowColor = "#EF4444";
    ctx.shadowBlur = 14;
    ctx.fillStyle = "#F87171";
    ctx.font = "800 44px 'Be Vietnam Pro', system-ui, sans-serif";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText("REC", 92, h / 2 + 2);
  } else if (kind === "json_holo") {
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "#7C3AED";
    ctx.lineWidth = 10;
    ctx.strokeRect(8, 8, w - 16, h - 16);
    ctx.fillStyle = "#5B21B6";
    ctx.font = "800 56px 'JetBrains Mono', monospace";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("{ JSON }", w / 2, h / 2 + 2);
  } else if (kind === "poster_art") {
    const grad = ctx.createLinearGradient(0, 0, w, h);
    grad.addColorStop(0, "#EC4899");
    grad.addColorStop(0.55, "#8B5CF6");
    grad.addColorStop(1, "#3B82F6");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = "rgba(255,255,255,0.18)";
    ctx.beginPath();
    ctx.arc(w * 0.8, h * 0.25, 58, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#FFFFFF";
    ctx.font = "800 50px 'Be Vietnam Pro', system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("POSTER", w / 2, h / 2 - 6);
    ctx.fillStyle = "rgba(255,255,255,0.72)";
    ctx.fillRect(w * 0.22, h * 0.68, w * 0.56, 8);
    ctx.fillRect(w * 0.3, h * 0.77, w * 0.4, 6);
  } else if (kind === "blueprint_grid") {
    ctx.fillStyle = "#1D4ED8";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "rgba(255, 255, 255, 0.38)";
    ctx.lineWidth = 1.5;
    for (let x = 0; x <= w; x += 28) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = 0; y <= h; y += 28) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
    // Architectural hall outline sketch
    ctx.strokeStyle = "#FFFFFF";
    ctx.lineWidth = 4;
    ctx.strokeRect(48, 34, w - 96, h - 68);
    ctx.strokeRect(110, 54, w - 220, 44);
    ctx.beginPath();
    ctx.arc(w / 2, h - 62, 34, Math.PI, 0);
    ctx.stroke();
  } else if (kind === "reviewer_banner") {
    ctx.fillStyle = "#FFFDF8";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "#D97706";
    ctx.lineWidth = 8;
    ctx.strokeRect(6, 6, w - 12, h - 12);
    ctx.fillStyle = "#9A5B13";
    ctx.font = "700 34px 'Be Vietnam Pro', system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("NGÀY GIỜ · ĐỊA ĐIỂM · KINH PHÍ", w / 2, h / 2 + 2);
  } else if (kind === "research_board") {
    ctx.fillStyle = "#0F1E36";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "#38BDF8";
    ctx.lineWidth = 3;
    const pts: [number, number][] = [
      [74, 70],
      [192, 54],
      [304, 86],
      [130, 152],
      [258, 162],
    ];
    for (let i = 0; i < pts.length; i++) {
      const next = pts[(i + 1) % pts.length];
      ctx.beginPath();
      ctx.moveTo(pts[i][0], pts[i][1]);
      ctx.lineTo(next[0], next[1]);
      ctx.stroke();
    }
    pts.forEach(([x, y], idx) => {
      ctx.fillStyle = idx % 2 === 0 ? "#38BDF8" : "#F59E0B";
      ctx.beginPath();
      ctx.arc(x, y, 13, 0, Math.PI * 2);
      ctx.fill();
    });
  } else if (kind === "competition_board") {
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "#CBD5E1";
    ctx.lineWidth = 4;
    ctx.strokeRect(4, 4, w - 8, h - 8);
    ctx.fillStyle = "#1D4ED8";
    ctx.fillRect(22, 24, 96, 30);
    ctx.fillRect(22, 86, 96, 30);
    ctx.fillRect(22, 148, 96, 30);
    ctx.fillStyle = "#F59E0B";
    ctx.fillRect(256, 86, 104, 34);
    ctx.strokeStyle = "#64748B";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(118, 39);
    ctx.lineTo(188, 39);
    ctx.lineTo(188, 102);
    ctx.lineTo(256, 102);
    ctx.moveTo(118, 101);
    ctx.lineTo(188, 101);
    ctx.moveTo(118, 163);
    ctx.lineTo(188, 163);
    ctx.lineTo(188, 102);
    ctx.stroke();
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  cachedSigns[kind] = tex;
  return tex;
}

/**
 * Rich themed architectural room floor textures matching each department's personality.
 */
export function getRoomFloorTexture(kind: RoomFloorPatternKind): THREE.CanvasTexture | null {
  if (cachedFloors[kind]) return cachedFloors[kind]!;
  const res = makeCanvas(256, 256);
  if (!res) return null;
  const [canvas, ctx] = res;

  const styles: Record<
    RoomFloorPatternKind,
    { bg: string; line: string; mode: "grid" | "plank" | "dot" }
  > = {
    dark_grid: { bg: "#123442", line: "rgba(56, 189, 248, 0.14)", mode: "grid" },
    light_grid: { bg: "#E5E9F0", line: "rgba(100, 116, 139, 0.16)", mode: "grid" },
    emerald_grid: { bg: "#1E6648", line: "rgba(134, 239, 172, 0.14)", mode: "grid" },
    olive_plank: { bg: "#C8C398", line: "rgba(110, 96, 56, 0.16)", mode: "plank" },
    purple_dot: { bg: "#241E46", line: "rgba(192, 132, 252, 0.2)", mode: "dot" },
    sage_plank: { bg: "#D4DFC2", line: "rgba(100, 120, 82, 0.16)", mode: "plank" },
    mint_tile: { bg: "#BCE0E4", line: "rgba(14, 116, 144, 0.14)", mode: "grid" },
    espresso_wood: { bg: "#64533E", line: "rgba(38, 28, 18, 0.22)", mode: "plank" },
  };

  const s = styles[kind];
  ctx.fillStyle = s.bg;
  ctx.fillRect(0, 0, 256, 256);

  if (s.mode === "grid") {
    ctx.strokeStyle = s.line;
    ctx.lineWidth = 2;
    for (let i = 0; i <= 256; i += 32) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, 256);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i);
      ctx.lineTo(256, i);
      ctx.stroke();
    }
  } else if (s.mode === "plank") {
    ctx.strokeStyle = s.line;
    ctx.lineWidth = 2;
    for (let y = 0; y < 256; y += 32) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(256, y);
      ctx.stroke();
    }
  } else {
    ctx.fillStyle = s.line;
    for (let y = 16; y < 256; y += 32) {
      for (let x = 16; x < 256; x += 32) {
        ctx.beginPath();
        ctx.arc(x, y, 2.5, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3, 3);
  tex.colorSpace = THREE.SRGBColorSpace;
  cachedFloors[kind] = tex;
  return tex;
}
