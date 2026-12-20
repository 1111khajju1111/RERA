"use client";

import React, { useMemo, useState } from "react";
import { Ruler, ZoomIn, ZoomOut, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/primitives";
import type { DetectedObject, DrawingLayer } from "@/types";

interface GeometryEntity {
  id: string;
  entity_type: string;
  layer_name?: string | null;
  coordinates: {
    points?: number[][];
    center?: number[];
    radius_m?: number;
    start_angle?: number;
    end_angle?: number;
    point?: number[];
    text?: string;
  };
}

export function Plan2DViewer({
  bounds,
  geometries,
  layers,
  objects,
  highlightedObjectId,
  onSelectObject,
}: {
  bounds: Record<string, number>;
  geometries: GeometryEntity[];
  layers: DrawingLayer[];
  objects: DetectedObject[];
  highlightedObjectId: string | null;
  onSelectObject?: (obj: DetectedObject) => void;
}) {
  const [zoom, setZoom] = useState(1);
  const [measureMode, setMeasureMode] = useState(false);
  const [measurePts, setMeasurePts] = useState<Array<[number, number]>>([]);

  const visibleLayerSet = useMemo(() => {
    const s = new Set<string>();
    layers.forEach((l) => {
      if (l.is_visible) s.add(l.layer_name);
    });
    return s;
  }, [layers]);

  const minX = bounds.min_x ?? 0;
  const minY = bounds.min_y ?? 0;
  const width = Math.max(5, (bounds.max_x ?? 20) - minX);
  const height = Math.max(5, (bounds.max_y ?? 20) - minY);
  const pad = Math.max(width, height) * 0.1;

  const viewBox = `${minX - pad} ${-(minY + height + pad)} ${width + pad * 2} ${height + pad * 2}`;

  const handleSvgClick = (e: React.MouseEvent<SVGSVGElement>) => {
    if (!measureMode) return;
    const svg = e.currentTarget;
    const pt = svg.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    const ctm = svg.getScreenCTM();
    if (!ctm) return;
    const transformed = pt.matrixTransform(ctm.inverse());
    const worldPt: [number, number] = [transformed.x, -transformed.y];
    setMeasurePts((prev) => (prev.length >= 2 ? [worldPt] : [...prev, worldPt]));
  };

  const measuredDistance =
    measurePts.length === 2
      ? Math.hypot(
          measurePts[1][0] - measurePts[0][0],
          measurePts[1][1] - measurePts[0][1]
        ).toFixed(2)
      : null;

  return (
    <div className="surface-panel flex flex-col overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-3 py-2 text-xs">
        <div className="flex items-center gap-2">
          <span className="font-semibold">2D CAD Vector Plan</span>
          {measuredDistance && (
            <span className="rounded bg-[var(--accent-primary)]/20 px-2 py-0.5 font-mono text-[var(--accent-primary)]">
              Measured: {measuredDistance} m
            </span>
          )}
        </div>
        <div className="flex items-center gap-1.5">
          <Button
            size="sm"
            variant={measureMode ? "primary" : "outline"}
            onClick={() => {
              setMeasureMode(!measureMode);
              setMeasurePts([]);
            }}
          >
            <Ruler className="h-3.5 w-3.5" />
            {measureMode ? "Measuring..." : "Measure"}
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => setZoom((z) => Math.min(4, z + 0.25))}
            aria-label="Zoom in 2D plan"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))}
            aria-label="Zoom out 2D plan"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setZoom(1);
              setMeasurePts([]);
            }}
            aria-label="Reset 2D view"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      <div className="relative h-80 w-full overflow-auto bg-[#000000] sm:h-96">
        <svg
          viewBox={viewBox}
          onClick={handleSvgClick}
          style={{ transform: `scale(${zoom})`, transformOrigin: "center" }}
          className="h-full w-full select-none transition-transform duration-150"
        >
          {/* Architectural coordinate grid */}
          <defs>
            <pattern
              id="cad-grid"
              width="2"
              height="2"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M 2 0 L 0 0 0 2"
                fill="none"
                stroke="rgba(189, 189, 189, 0.12)"
                strokeWidth="0.05"
              />
            </pattern>
          </defs>
          <rect
            x={minX - pad * 2}
            y={-(minY + height + pad * 2)}
            width={width + pad * 4}
            height={height + pad * 4}
            fill="url(#bdbdbd-grid)"
          />

          {/* Raw CAD Geometries */}
          {geometries.map((g) => {
            if (g.layer_name && visibleLayerSet.size > 0 && !visibleLayerSet.has(g.layer_name)) {
              return null;
            }
            if (g.entity_type === "LINE" && g.coordinates.points?.length === 2) {
              const [p1, p2] = g.coordinates.points;
              return (
                <line
                  key={g.id}
                  x1={p1[0]}
                  y1={-p1[1]}
                  x2={p2[0]}
                  y2={-p2[1]}
                  stroke="#BDBDBD"
                  strokeWidth={0.09}
                />
              );
            }
            if (
              (g.entity_type === "LWPOLYLINE" || g.entity_type === "POLYLINE" || g.entity_type === "SVG_RECT") &&
              g.coordinates.points?.length
            ) {
              const ptsStr = g.coordinates.points
                .map((p) => `${p[0]},${-p[1]}`)
                .join(" ");
              const isSite = g.layer_name?.toLowerCase().includes("site") || g.layer_name?.toLowerCase().includes("bound");
              return (
                <polygon
                  key={g.id}
                  points={ptsStr}
                  fill="none"
                  stroke={isSite ? "#F2F2F2" : "#BDBDBD"}
                  strokeDasharray={isSite ? "0.4 0.25" : undefined}
                  strokeWidth={isSite ? 0.12 : 0.1}
                />
              );
            }
            if (g.entity_type === "CIRCLE" && g.coordinates.center) {
              return (
                <circle
                  key={g.id}
                  cx={g.coordinates.center[0]}
                  cy={-g.coordinates.center[1]}
                  r={g.coordinates.radius_m || 0.25}
                  fill="none"
                  stroke="#FFFFFF"
                  strokeWidth={0.08}
                />
              );
            }
            if (g.entity_type === "TEXT" || g.entity_type === "MTEXT") {
              const pt = g.coordinates.point;
              if (!pt) return null;
              return (
                <text
                  key={g.id}
                  x={pt[0]}
                  y={-pt[1]}
                  fontSize={0.48}
                  fill="#BDBDBD"
                >
                  {g.coordinates.text}
                </text>
              );
            }
            return null;
          })}

          {/* Highlightable Recognized Objects */}
          {objects.map((o) => {
            const isHighlighted = o.id === highlightedObjectId;
            const b = o.bbox_json;
            if (!b || b.min_x === undefined) return null;
            const bw = Math.max(0.4, (b.max_x ?? b.min_x) - b.min_x);
            const bh = Math.max(0.4, (b.max_y ?? b.min_y) - b.min_y);
            return (
              <rect
                key={o.id}
                x={b.min_x}
                y={-b.max_y}
                width={bw}
                height={bh}
                onClick={() => onSelectObject?.(o)}
                fill={
                  isHighlighted
                    ? "rgba(255, 255, 255, 0.28)"
                    : "rgba(255, 255, 255, 0.04)"
                }
                stroke={isHighlighted ? "#FFFFFF" : "rgba(255, 255, 255, 0.25)"}
                strokeWidth={isHighlighted ? 0.16 : 0.04}
                className="cursor-pointer"
              />
            );
          })}

          {/* Measurement Line */}
          {measurePts.map((pt, i) => (
            <circle
              key={i}
              cx={pt[0]}
              cy={-pt[1]}
              r={0.2}
              fill="#FFFFFF"
            />
          ))}
          {measurePts.length === 2 && (
            <line
              x1={measurePts[0][0]}
              y1={-measurePts[0][1]}
              x2={measurePts[1][0]}
              y2={-measurePts[1][1]}
              stroke="#FFFFFF"
              strokeWidth={0.12}
              strokeDasharray="0.25 0.2"
            />
          )}
        </svg>
      </div>
    </div>
  );
}
