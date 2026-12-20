"use client";

import React, { useEffect, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls, Text, Grid, AdaptiveDpr } from "@react-three/drei";
import * as THREE from "three";
import {
  Camera,
  Maximize2,
  RotateCcw,
  Sun,
  Lightbulb,
  Footprints,
  Box,
  ArrowUp,
  ArrowDown,
  ArrowLeft,
  ArrowRight,
} from "lucide-react";
import { Badge, Button } from "@/components/ui/primitives";

export interface Scene3DData {
  parameters: {
    wall_height_m: number;
    slab_thickness_m: number;
    door_height_m: number;
    window_sill_m: number;
    window_height_m: number;
    height_is_estimated: boolean;
    slab_is_estimated: boolean;
    is_calibrated: boolean;
  };
  warnings: string[];
  bounds_3d: { width: number; depth: number; center_offset: number[] };
  floors: Array<{
    floor_number: number;
    name: string;
    elevation_m: number;
    floor_to_floor_height_m: number;
    slab_thickness_m: number;
  }>;
  walls: Array<{
    id: string;
    label: string;
    center: [number, number, number];
    length: number;
    height: number;
    thickness: number;
    rotation_y: number;
  }>;
  doors: Array<{
    id: string;
    label: string;
    position: [number, number, number];
    width: number;
    height: number;
    thickness: number;
  }>;
  windows: Array<{
    id: string;
    label: string;
    position: [number, number, number];
    width: number;
    height: number;
    thickness: number;
    rotation_y: number;
  }>;
  columns: Array<{
    id: string;
    label: string;
    position: [number, number, number];
    radius: number;
    height: number;
  }>;
  rooms: Array<{
    id: string;
    name: string;
    room_type: string;
    area_sqm?: number | null;
    polygon_2d: number[][];
    label_position: [number, number, number];
  }>;
  ifc_meshes?: Array<{
    id: string;
    ifc_type: string;
    label: string;
    color: string;
    vertices: number[];
    indices: number[];
  }>;
}

function IfcMeshObject({
  meshData,
  selected,
  onSelect,
}: {
  meshData: NonNullable<Scene3DData["ifc_meshes"]>[number];
  selected: boolean;
  onSelect: () => void;
}) {
  const geometry = React.useMemo(() => {
    const geom = new THREE.BufferGeometry();
    geom.setAttribute(
      "position",
      new THREE.Float32BufferAttribute(meshData.vertices, 3)
    );
    geom.setIndex(meshData.indices);
    geom.computeVertexNormals();
    return geom;
  }, [meshData]);

  return (
    <mesh
      geometry={geometry}
      onClick={(e) => {
        e.stopPropagation();
        onSelect();
      }}
    >
      <meshStandardMaterial
        color={selected ? "#FFFFFF" : meshData.color}
        transparent={meshData.ifc_type === "IfcWindow"}
        opacity={meshData.ifc_type === "IfcWindow" ? 0.55 : 1}
        roughness={0.7}
      />
    </mesh>
  );
}

function FirstPersonRig({
  active,
  touchMove,
  resetSignal,
}: {
  active: boolean;
  touchMove: { forward: number; strafe: number };
  resetSignal: number;
}) {
  const { camera, gl } = useThree();
  const keys = useRef<Record<string, boolean>>({});
  const yaw = useRef(0);
  const pitch = useRef(0);
  const dragging = useRef(false);
  const lastMouse = useRef({ x: 0, y: 0 });

  useEffect(() => {
    if (!active) return;
    camera.position.set(0, 1.65, 6);
    yaw.current = 0;
    pitch.current = 0;
  }, [active, resetSignal, camera]);

  useEffect(() => {
    if (!active) return;
    const onKeyDown = (e: KeyboardEvent) => {
      keys.current[e.code] = true;
    };
    const onKeyUp = (e: KeyboardEvent) => {
      keys.current[e.code] = false;
    };
    const dom = gl.domElement;
    const onDown = (e: PointerEvent) => {
      dragging.current = true;
      lastMouse.current = { x: e.clientX, y: e.clientY };
    };
    const onUp = () => {
      dragging.current = false;
    };
    const onMove = (e: PointerEvent) => {
      if (!dragging.current) return;
      const dx = e.clientX - lastMouse.current.x;
      const dy = e.clientY - lastMouse.current.y;
      lastMouse.current = { x: e.clientX, y: e.clientY };
      yaw.current -= dx * 0.004;
      pitch.current = Math.max(-1.1, Math.min(1.1, pitch.current - dy * 0.004));
    };

    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    dom.addEventListener("pointerdown", onDown);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointermove", onMove);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      dom.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointermove", onMove);
    };
  }, [active, gl]);

  useFrame((_, delta) => {
    if (!active) return;
    const euler = new THREE.Euler(pitch.current, yaw.current, 0, "YXZ");
    camera.quaternion.setFromEuler(euler);

    let f = touchMove.forward;
    let s = touchMove.strafe;
    if (keys.current["KeyW"] || keys.current["ArrowUp"]) f += 1;
    if (keys.current["KeyS"] || keys.current["ArrowDown"]) f -= 1;
    if (keys.current["KeyD"] || keys.current["ArrowRight"]) s += 1;
    if (keys.current["KeyA"] || keys.current["ArrowLeft"]) s -= 1;

    if (f !== 0 || s !== 0) {
      const speed = 4.5 * Math.min(delta, 0.05);
      const forwardVec = new THREE.Vector3(0, 0, -1).applyEuler(
        new THREE.Euler(0, yaw.current, 0)
      );
      const rightVec = new THREE.Vector3(1, 0, 0).applyEuler(
        new THREE.Euler(0, yaw.current, 0)
      );
      camera.position.addScaledVector(forwardVec, f * speed);
      camera.position.addScaledVector(rightVec, s * speed);
      camera.position.y = 1.65;
    }
  });

  return null;
}

function BuildingMeshes({
  scene,
  cutawayRatio,
  visibleFloors,
  selectedId,
  onSelect,
  daylight,
}: {
  scene: Scene3DData;
  cutawayRatio: number;
  visibleFloors: Set<number>;
  selectedId: string | null;
  onSelect: (label: string, id: string) => void;
  daylight: boolean;
}) {
  const floorsToRender = scene.floors.length
    ? scene.floors
    : [
        {
          floor_number: 0,
          name: "Ground Floor",
          elevation_m: 0,
          floor_to_floor_height_m: scene.parameters.wall_height_m,
          slab_thickness_m: scene.parameters.slab_thickness_m,
        },
      ];

  return (
    <group>
      {daylight ? (
        <>
          <ambientLight intensity={0.7} />
          <directionalLight position={[18, 28, 16]} intensity={1.3} castShadow />
        </>
      ) : (
        <>
          <ambientLight intensity={0.28} />
          <pointLight position={[0, 3.2, 0]} intensity={25} color="#BDBDBD" />
          <pointLight position={[5, 3.2, -4]} intensity={18} color="#BDBDBD" />
        </>
      )}

      {scene.ifc_meshes?.map((im) => (
        <IfcMeshObject
          key={im.id}
          meshData={im}
          selected={selectedId === im.id}
          onSelect={() => onSelect(im.label, im.id)}
        />
      ))}

      {floorsToRender.map((fl) => {
        if (!visibleFloors.has(fl.floor_number)) return null;
        const yOff = fl.elevation_m;
        const wallCutH = Math.max(0.3, scene.parameters.wall_height_m * cutawayRatio);

        return (
          <group key={fl.floor_number} position={[0, yOff, 0]}>
            {/* Floor Slab */}
            <mesh
              position={[0, -fl.slab_thickness_m / 2, 0]}
              receiveShadow
            >
              <boxGeometry
                args={[
                  scene.bounds_3d.width + 2,
                  fl.slab_thickness_m,
                  scene.bounds_3d.depth + 2,
                ]}
              />
              <meshStandardMaterial color="#777777" roughness={0.85} />
            </mesh>

            {/* Extruded Walls */}
            {scene.walls.map((w, idx) => {
              const isSel = selectedId === w.id;
              return (
                <mesh
                  key={`${fl.floor_number}-${w.id}-${idx}`}
                  position={[w.center[0], wallCutH / 2, w.center[2]]}
                  rotation={[0, w.rotation_y, 0]}
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelect(w.label, w.id);
                  }}
                >
                  <boxGeometry args={[w.length, wallCutH, w.thickness]} />
                  <meshStandardMaterial
                    color={isSel ? "#FFFFFF" : "#BDBDBD"}
                    roughness={0.7}
                  />
                </mesh>
              );
            })}

            {/* Doors */}
            {scene.doors.map((d, idx) => (
              <mesh
                key={`${fl.floor_number}-door-${idx}`}
                position={d.position}
                onClick={(e) => {
                  e.stopPropagation();
                  onSelect(d.label, d.id);
                }}
              >
                <boxGeometry args={[d.width, Math.min(d.height, wallCutH), d.thickness]} />
                <meshStandardMaterial color="#BDBDBD" roughness={0.6} />
              </mesh>
            ))}

            {/* Windows */}
            {scene.windows.map((w, idx) => (
              <mesh
                key={`${fl.floor_number}-win-${idx}`}
                position={w.position}
                rotation={[0, w.rotation_y, 0]}
                onClick={(e) => {
                  e.stopPropagation();
                  onSelect(w.label, w.id);
                }}
              >
                <boxGeometry args={[w.width, w.height, w.thickness]} />
                <meshStandardMaterial
                  color="#FFFFFF"
                  transparent
                  opacity={0.55}
                />
              </mesh>
            ))}

            {/* Columns */}
            {scene.columns.map((c, idx) => (
              <mesh
                key={`${fl.floor_number}-col-${idx}`}
                position={[c.position[0], wallCutH / 2, c.position[2]]}
              >
                <cylinderGeometry args={[c.radius, c.radius, wallCutH, 16]} />
                <meshStandardMaterial color="#777777" />
              </mesh>
            ))}

            {/* Room Labels */}
            {scene.rooms.map((r) => (
              <Text
                font="/fonts/montserrat-600.woff"
                key={`${fl.floor_number}-room-${r.id}`}
                position={r.label_position}
                fontSize={0.42}
                color="#FFFFFF"
                anchorX="center"
                anchorY="middle"
              >
                {`${r.name}${r.area_sqm ? `\n(${r.area_sqm} m²)` : ""}`}
              </Text>
            ))}
          </group>
        );
      })}
    </group>
  );
}

export function Building3DViewer({
  scene,
  highlightedObjectId,
}: {
  scene: Scene3DData;
  highlightedObjectId: string | null;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [firstPerson, setFirstPerson] = useState(false);
  const [daylight, setDaylight] = useState(true);
  const [cutawayRatio, setCutawayRatio] = useState(1.0);
  const [selectedLabel, setSelectedLabel] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(highlightedObjectId);
  const [resetSignal, setResetSignal] = useState(0);
  const [touchMove, setTouchMove] = useState({ forward: 0, strafe: 0 });
  const [visibleFloors, setVisibleFloors] = useState<Set<number>>(
    () => new Set(scene.floors.length ? scene.floors.map((f) => f.floor_number) : [0])
  );

  useEffect(() => {
    setSelectedId(highlightedObjectId);
  }, [highlightedObjectId]);

  const toggleFloor = (num: number) => {
    setVisibleFloors((prev) => {
      const next = new Set(prev);
      if (next.has(num)) next.delete(num);
      else next.add(num);
      return next;
    });
  };

  const handleScreenshot = () => {
    const canvas = containerRef.current?.querySelector("canvas");
    if (!canvas) return;
    const url = canvas.toDataURL("image/png");
    const a = document.createElement("a");
    a.href = url;
    a.download = "rera-auditor-3d-snapshot.png";
    a.click();
  };

  const handleFullscreen = () => {
    if (!containerRef.current) return;
    if (document.fullscreenElement) {
      document.exitFullscreen();
    } else {
      containerRef.current.requestFullscreen().catch(() => {});
    }
  };

  return (
    <div
      ref={containerRef}
      className="surface-panel flex flex-col overflow-hidden"
    >
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-3 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant={!firstPerson ? "primary" : "outline"}
            onClick={() => setFirstPerson(false)}
          >
            <Box className="h-3.5 w-3.5" />
            Orbit 3D
          </Button>
          <Button
            size="sm"
            variant={firstPerson ? "primary" : "outline"}
            onClick={() => setFirstPerson(true)}
          >
            <Footprints className="h-3.5 w-3.5" />
            First-Person Walk
          </Button>

          {scene.parameters.height_is_estimated && (
            <Badge variant="review">
              Estimated Height ({scene.parameters.wall_height_m}m)
            </Badge>
          )}
          {selectedLabel && <Badge variant="info">Selected: {selectedLabel}</Badge>}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1.5 text-[11px] text-[var(--text-secondary)]">
            Cutaway
            <input
              type="range"
              min={0.25}
              max={1.0}
              step={0.05}
              value={cutawayRatio}
              onChange={(e) => setCutawayRatio(parseFloat(e.target.value))}
              className="w-20 accent-cyan-400"
            />
          </label>
          <Button
            size="sm"
            variant="outline"
            onClick={() => setDaylight(!daylight)}
          >
            {daylight ? (
              <Sun className="h-3.5 w-3.5 text-[var(--status-review)]" />
            ) : (
              <Lightbulb className="h-3.5 w-3.5 text-[var(--status-review)]" />
            )}
            {daylight ? "Daylight" : "Interior"}
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => setResetSignal((s) => s + 1)}
            aria-label="Reset 3D camera"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={handleScreenshot}
            aria-label="Capture 3D screenshot"
          >
            <Camera className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={handleFullscreen}
            aria-label="Fullscreen 3D view"
          >
            <Maximize2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Floor visibility toggles */}
      {scene.floors.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1.5 text-[11px]">
          <span className="text-[var(--text-secondary)]">Floors:</span>
          {scene.floors.map((fl) => (
            <button
              key={fl.floor_number}
              onClick={() => toggleFloor(fl.floor_number)}
              className={`rounded px-2 py-0.5 border ${
                visibleFloors.has(fl.floor_number)
                  ? "border-[var(--accent-primary)]/40 bg-[var(--accent-primary)]/15 text-[var(--accent-primary)]"
                  : "border-[var(--border-subtle)] text-[var(--text-secondary)]"
              }`}
            >
              {fl.name} ({fl.elevation_m}m)
            </button>
          ))}
        </div>
      )}

      {/* 3D Canvas */}
      <div className="relative h-96 w-full bg-[#000000] sm:h-[460px]">
        <Canvas
          shadows
          dpr={[1, 1.5]}
          performance={{ min: 0.5 }}
          gl={{ preserveDrawingBuffer: true }}
          camera={{ position: [14, 15, 16], fov: 50 }}
        >
          {/* lower the resolution while the camera moves, restore it when still */}
          <AdaptiveDpr pixelated />
          <color attach="background" args={[daylight ? "#080808" : "#080808"]} />
          <Grid args={[60, 60]} cellColor="#080808" sectionColor="#777777" />
          <BuildingMeshes
            scene={scene}
            cutawayRatio={cutawayRatio}
            visibleFloors={visibleFloors}
            selectedId={selectedId}
            onSelect={(lbl, id) => {
              setSelectedLabel(lbl);
              setSelectedId(id);
            }}
            daylight={daylight}
          />
          {!firstPerson ? (
            <OrbitControls key={resetSignal} makeDefault enableDamping />
          ) : (
            <FirstPersonRig
              active={firstPerson}
              touchMove={touchMove}
              resetSignal={resetSignal}
            />
          )}
          {/* Local lighting only: no external HDR download, so the viewer works offline. */}
          <hemisphereLight args={["#FFFFFF", "#303030", daylight ? 0.9 : 0.35]} />
        </Canvas>

        {/* First-Person instructions & Mobile touch D-Pad */}
        {firstPerson && (
          <div className="pointer-events-none absolute inset-x-3 bottom-3 flex items-end justify-between">
            <div className="rounded-lg bg-[#111111]/80 px-3 py-1.5 text-[11px] text-[#F2F2F2] ">
              <strong>WASD / Arrows</strong> to walk • <strong>Drag mouse</strong> to look around
            </div>
            <div className="pointer-events-auto grid grid-cols-3 gap-1 rounded-xl bg-[#111111]/80 p-1.5  md:hidden">
              <div />
              <button
                onPointerDown={() => setTouchMove({ forward: 1, strafe: 0 })}
                onPointerUp={() => setTouchMove({ forward: 0, strafe: 0 })}
                className="rounded bg-[#191919] p-2 text-white"
              >
                <ArrowUp className="h-4 w-4" />
              </button>
              <div />
              <button
                onPointerDown={() => setTouchMove({ forward: 0, strafe: -1 })}
                onPointerUp={() => setTouchMove({ forward: 0, strafe: 0 })}
                className="rounded bg-[#191919] p-2 text-white"
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
              <button
                onPointerDown={() => setTouchMove({ forward: -1, strafe: 0 })}
                onPointerUp={() => setTouchMove({ forward: 0, strafe: 0 })}
                className="rounded bg-[#191919] p-2 text-white"
              >
                <ArrowDown className="h-4 w-4" />
              </button>
              <button
                onPointerDown={() => setTouchMove({ forward: 0, strafe: 1 })}
                onPointerUp={() => setTouchMove({ forward: 0, strafe: 0 })}
                className="rounded bg-[#191919] p-2 text-white"
              >
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
