"use client";

/**
 * Force-directed knowledge graph, drawn on a 2D canvas.
 *
 * Why canvas and not SVG: a focused neighbourhood is a few hundred edges, and
 * SVG nodes at that count make even simple hover handling sluggish on a phone.
 * Why not a graph library: the whole component is a position integrator and a
 * draw loop, which is less code than the adapter a library would need, and it
 * keeps the bundle small. No dependency was added for this.
 *
 * The physics is a standard three-force model:
 *   - repulsion between every pair (Barnes–Hut is overkill at this size)
 *   - spring attraction along edges, scaled by evidence tier so that weak
 *     claims do not visually bind two concepts as tightly as strong ones
 *   - a weak centring force so disconnected components do not drift away
 *
 * Node colour encodes node kind, node size encodes degree, and edge opacity
 * encodes evidence tier — so the picture is legible before any explanation.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLang } from "@/components/LangProvider";
import type { GraphEdge, GraphNode } from "@/lib/types";

type SimNode = GraphNode & {
  x: number;
  y: number;
  vx: number;
  vy: number;
  degree: number;
  fixed?: boolean;
};

const KIND_COLOR: Record<string, string> = {
  disease: "#f87171",
  syndrome: "#fb923c",
  mechanism: "#a78bfa",
  pathway: "#818cf8",
  gene: "#f472b6",
  drug_class: "#34d399",
  procedure: "#22d3ee",
  biomarker: "#facc15",
  ecg_finding: "#38bdf8",
  echo_finding: "#60a5fa",
  imaging_finding: "#93c5fd",
  anatomy: "#2dd4bf",
  symptom: "#fbbf24",
  sign: "#f59e0b",
  risk_factor: "#fb7185",
  complication: "#ef4444",
  prognostic_factor: "#c084fc",
};

const TIER_ALPHA: Record<string, number> = {
  established: 0.55,
  supported: 0.38,
  emerging: 0.24,
  hypothesis: 0.14,
};

export function GraphCanvas({
  nodes: inputNodes,
  edges,
  focusId,
  onSelect,
  height = 520,
}: {
  nodes: GraphNode[];
  edges: GraphEdge[];
  focusId?: string;
  onSelect?: (node: GraphNode) => void;
  height?: number;
}) {
  const { lang } = useLang();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const simRef = useRef<SimNode[]>([]);
  const edgeIndexRef = useRef<[number, number, GraphEdge][]>([]);
  const rafRef = useRef<number | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [size, setSize] = useState({ w: 800, h: height });
  const dragRef = useRef<{ id: string; dx: number; dy: number } | null>(null);

  /* ------------------------------------------------------------- simulation */

  const build = useCallback(() => {
    const index = new Map<string, number>();
    const degree = new Map<string, number>();
    for (const edge of edges) {
      degree.set(edge.source, (degree.get(edge.source) ?? 0) + 1);
      degree.set(edge.target, (degree.get(edge.target) ?? 0) + 1);
    }

    // Seed positions on a circle, ordered by degree so hubs sit early and the
    // solver converges faster than it would from random noise.
    const ordered = [...inputNodes].sort(
      (a, b) => (degree.get(b.id) ?? 0) - (degree.get(a.id) ?? 0),
    );
    const radius = Math.min(size.w, size.h) * 0.34;
    const sim: SimNode[] = ordered.map((node, i) => {
      const angle = (i / Math.max(1, ordered.length)) * Math.PI * 2;
      index.set(node.id, i);
      return {
        ...node,
        x: size.w / 2 + Math.cos(angle) * radius * (0.6 + Math.random() * 0.4),
        y: size.h / 2 + Math.sin(angle) * radius * (0.6 + Math.random() * 0.4),
        vx: 0,
        vy: 0,
        degree: degree.get(node.id) ?? 0,
        fixed: node.id === focusId,
      };
    });

    simRef.current = sim;
    edgeIndexRef.current = edges
      .map((edge) => {
        const a = index.get(edge.source);
        const b = index.get(edge.target);
        return a !== undefined && b !== undefined
          ? ([a, b, edge] as [number, number, GraphEdge])
          : null;
      })
      .filter((value): value is [number, number, GraphEdge] => value !== null);
  }, [inputNodes, edges, focusId, size.w, size.h]);

  useEffect(() => {
    build();
  }, [build]);

  /* ---------------------------------------------------------------- physics */

  const step = useCallback(() => {
    const sim = simRef.current;
    const links = edgeIndexRef.current;
    const { w, h } = size;
    if (!sim.length) return;

    const cx = w / 2;
    const cy = h / 2;

    // Repulsion. O(n²) is fine below ~400 nodes; past that the neighbourhood
    // view is depth-limited anyway.
    for (let i = 0; i < sim.length; i += 1) {
      const a = sim[i];
      for (let j = i + 1; j < sim.length; j += 1) {
        const b = sim[j];
        let dx = b.x - a.x;
        let dy = b.y - a.y;
        let dist2 = dx * dx + dy * dy;
        if (dist2 < 1) {
          dx = (Math.random() - 0.5) * 2;
          dy = (Math.random() - 0.5) * 2;
          dist2 = dx * dx + dy * dy;
        }
        const dist = Math.sqrt(dist2);
        const force = 2600 / dist2;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        if (!a.fixed) {
          a.vx -= fx;
          a.vy -= fy;
        }
        if (!b.fixed) {
          b.vx += fx;
          b.vy += fy;
        }
      }
    }

    // Springs. A weaker evidence tier gets a longer rest length, so the layout
    // itself shows which claims are load-bearing.
    for (const [ai, bi, edge] of links) {
      const a = sim[ai];
      const b = sim[bi];
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.hypot(dx, dy) || 1;
      const rest = edge.tier === "established" ? 74 : edge.tier === "supported" ? 92 : 116;
      const stiffness = edge.tier === "established" ? 0.022 : 0.012;
      const force = (dist - rest) * stiffness;
      const fx = (dx / dist) * force;
      const fy = (dy / dist) * force;
      if (!a.fixed) {
        a.vx += fx;
        a.vy += fy;
      }
      if (!b.fixed) {
        b.vx -= fx;
        b.vy -= fy;
      }
    }

    // Centring plus damping.
    for (const node of sim) {
      if (node.fixed) {
        node.x = cx;
        node.y = cy;
        node.vx = 0;
        node.vy = 0;
        continue;
      }
      node.vx += (cx - node.x) * 0.0022;
      node.vy += (cy - node.y) * 0.0022;
      node.vx *= 0.86;
      node.vy *= 0.86;
      node.x += node.vx;
      node.y += node.vy;
      const pad = 26;
      node.x = Math.max(pad, Math.min(w - pad, node.x));
      node.y = Math.max(pad, Math.min(h - pad, node.y));
    }
  }, [size]);

  /* ----------------------------------------------------------------- render */

  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const { w, h } = size;

    if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
      canvas.width = w * dpr;
      canvas.height = h * dpr;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const sim = simRef.current;
    const links = edgeIndexRef.current;
    const hoverId = hovered;

    // Edges first, so nodes sit on top.
    for (const [ai, bi, edge] of links) {
      const a = sim[ai];
      const b = sim[bi];
      if (!a || !b) continue;
      const touchesHover =
        hoverId !== null && (a.id === hoverId || b.id === hoverId);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.strokeStyle = `rgba(148,163,184,${touchesHover ? 0.6 : TIER_ALPHA[edge.tier] ?? 0.3})`;
      ctx.lineWidth = touchesHover ? 1.6 : 0.8;
      ctx.stroke();
    }

    for (const node of sim) {
      const color = KIND_COLOR[node.kind] ?? "#94a3b8";
      const isFocus = node.id === focusId;
      const isHover = node.id === hoverId;
      const radius = 4 + Math.min(9, Math.sqrt(node.degree) * 2.1) + (isFocus ? 3 : 0);

      if (isFocus || isHover) {
        const halo = ctx.createRadialGradient(node.x, node.y, 0, node.x, node.y, radius * 3.4);
        halo.addColorStop(0, `${color}44`);
        halo.addColorStop(1, `${color}00`);
        ctx.fillStyle = halo;
        ctx.beginPath();
        ctx.arc(node.x, node.y, radius * 3.4, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.beginPath();
      ctx.arc(node.x, node.y, radius, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.globalAlpha = node.id === focusId || !focusId ? 1 : 0.82;
      ctx.fill();
      ctx.globalAlpha = 1;

      if (isFocus) {
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 2;
        ctx.stroke();
      }

      // Only label what there is room for: the focus, its hovered neighbour, and
      // high-degree hubs. Labelling every node turns the view into soup.
      const showLabel = isFocus || isHover || node.degree >= 4;
      if (showLabel) {
        const label = lang === "fa" ? node.fa : node.en;
        ctx.font = `${isFocus || isHover ? "600 11.5px" : "500 10px"} system-ui, sans-serif`;
        ctx.textAlign = "center";
        ctx.textBaseline = "top";
        const text = label.length > 30 ? `${label.slice(0, 29)}…` : label;
        const metrics = ctx.measureText(text);
        const tw = metrics.width;
        const ty = node.y + radius + 4;
        ctx.fillStyle = "rgba(2,6,23,0.72)";
        ctx.beginPath();
        ctx.roundRect(node.x - tw / 2 - 3, ty - 1, tw + 6, 13, 3);
        ctx.fill();
        ctx.fillStyle = isFocus || isHover ? "#f8fafc" : "rgba(226,232,240,0.72)";
        ctx.fillText(text, node.x, ty);
      }
    }
  }, [size, hovered, focusId, lang]);

  /* -------------------------------------------------------------- animation */

  useEffect(() => {
    let frame = 0;
    let running = true;

    const loop = () => {
      if (!running) return;
      if (frame < 260) {
        step();
        frame += 1;
      }
      draw();
      if (frame < 260 || dragRef.current) {
        rafRef.current = requestAnimationFrame(loop);
      }
    };
    rafRef.current = requestAnimationFrame(loop);

    return () => {
      running = false;
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, [step, draw]);

  // A settled layout should still redraw on hover, but not keep a loop alive.
  useEffect(() => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    draw();
  }, [hovered, draw]);

  /* ---------------------------------------------------------------- resizing */

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const parent = canvas.parentElement;
    if (!parent) return;
    const observer = new ResizeObserver((entries) => {
      const box = entries[0]?.contentRect;
      if (box && box.width > 0) {
        setSize({ w: Math.round(box.width), h: height });
      }
    });
    observer.observe(parent);
    return () => observer.disconnect();
  }, [height]);

  /* ------------------------------------------------------------- interaction */

  const nodeAt = useCallback(
    (clientX: number, clientY: number): SimNode | null => {
      const canvas = canvasRef.current;
      if (!canvas) return null;
      const rect = canvas.getBoundingClientRect();
      const x = clientX - rect.left;
      const y = clientY - rect.top;
      let closest: SimNode | null = null;
      let best = 18 * 18;
      for (const node of simRef.current) {
        const d = (node.x - x) ** 2 + (node.y - y) ** 2;
        if (d < best) {
          best = d;
          closest = node;
        }
      }
      return closest;
    },
    [],
  );

  const handleMove = useCallback(
    (event: React.PointerEvent<HTMLCanvasElement>) => {
      const node = nodeAt(event.clientX, event.clientY);
      setHovered(node?.id ?? null);
      if (canvasRef.current) {
        canvasRef.current.style.cursor = node ? "pointer" : "default";
      }
      if (dragRef.current) {
        const canvas = canvasRef.current;
        if (!canvas) return;
        const rect = canvas.getBoundingClientRect();
        const target = simRef.current.find((n) => n.id === dragRef.current?.id);
        if (target) {
          target.x = event.clientX - rect.left;
          target.y = event.clientY - rect.top;
          target.vx = 0;
          target.vy = 0;
          draw();
        }
      }
    },
    [nodeAt, draw],
  );

  const handleDown = useCallback(
    (event: React.PointerEvent<HTMLCanvasElement>) => {
      const node = nodeAt(event.clientX, event.clientY);
      if (node) {
        dragRef.current = { id: node.id, dx: 0, dy: 0 };
        event.currentTarget.setPointerCapture(event.pointerId);
      }
    },
    [nodeAt],
  );

  const handleUp = useCallback(
    (event: React.PointerEvent<HTMLCanvasElement>) => {
      const node = nodeAt(event.clientX, event.clientY);
      dragRef.current = null;
      if (node && onSelect) onSelect(node);
    },
    [nodeAt, onSelect],
  );

  const legend = useMemo(() => {
    const kinds = new Set(inputNodes.map((n) => n.kind));
    return [...kinds].filter((k) => KIND_COLOR[k]).slice(0, 8);
  }, [inputNodes]);

  return (
    <div className="relative overflow-hidden rounded-xl border" style={{ borderColor: "var(--glass-border)" }}>
      <canvas
        ref={canvasRef}
        style={{ width: "100%", height }}
        className="block touch-none"
        onPointerMove={handleMove}
        onPointerDown={handleDown}
        onPointerUp={handleUp}
        onPointerLeave={() => setHovered(null)}
        role="img"
        aria-label={
          lang === "fa"
            ? "نمودار شبکه دانش پزشکی؛ هر گره یک مفهوم و هر یال یک رابطه است"
            : "Medical knowledge graph; each node is a concept and each edge a relationship"
        }
      />
      {legend.length > 0 && (
        <div className="pointer-events-none absolute bottom-2 left-2 flex max-w-[90%] flex-wrap gap-x-3 gap-y-1 rounded-lg bg-black/35 px-2.5 py-1.5 backdrop-blur-sm">
          {legend.map((kind) => (
            <span key={kind} className="flex items-center gap-1 text-[9px] text-slate-400">
              <span
                className="inline-block h-1.5 w-1.5 rounded-full"
                style={{ background: KIND_COLOR[kind] }}
              />
              {kind.replace(/_/g, " ")}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
