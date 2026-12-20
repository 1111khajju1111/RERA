"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  MapPin,
  Compass,
  AlertTriangle,
  CheckSquare,
  Search,
  RefreshCw,
  Layers,
  Save,
  Info,
} from "lucide-react";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";

interface MapAnalysisData {
  id: string;
  latitude: number;
  longitude: number;
  address?: string | null;
  site_boundary_geojson?: GeoJSON.FeatureCollection | null;
  footprint_geojson?: GeoJSON.FeatureCollection | null;
  georeference_transform?: {
    rotation_deg?: number;
    scale_factor?: number;
    offset_x_m?: number;
    offset_y_m?: number;
    opacity?: number;
    is_georeferenced?: boolean;
  };
  eligibility_result: {
    identified_authority: string;
    applicable_jurisdiction: string;
    verification_status: string;
    disclaimer: string;
    potential_constraints: string[];
    missing_documents_checklist: string[];
    source_links: Array<{ label: string; url: string }>;
  };
  nearby_features: {
    available: boolean;
    error?: string;
    roads_count?: number;
    buildings_count?: number;
    water_bodies_count?: number;
    roads?: Array<{ name: string; type: string; coords: number[][] }>;
    buildings?: Array<{ name: string; coords: number[][] }>;
    water_bodies?: Array<{ name: string; coords: number[][] }>;
  };
  verification_status: string;
}

interface DisasterEventData {
  category: string;
  title: string;
  event_date?: string | null;
  area_description?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  distance_km?: number | null;
  magnitude_or_severity?: string | null;
  data_source: string;
  data_coverage: string;
  uncertainty_note: string;
}

function createOsmRasterStyle(): maplibregl.StyleSpecification {
  return {
    version: 8,
    sources: {
      "osm-tiles": {
        type: "raster",
        tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
        tileSize: 256,
        maxzoom: 19,
        attribution: "© OpenStreetMap contributors",
      },
    },
    layers: [
      {
        id: "osm-raster-layer",
        type: "raster",
        source: "osm-tiles",
        minzoom: 0,
        maxzoom: 19,
      },
    ],
  };
}

export function GisMapViewer({
  projectId,
  primaryDrawingId,
}: {
  projectId: string;
  primaryDrawingId?: string;
}) {
  const pushToast = useAppStore((s) => s.pushToast);
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markerRef = useRef<maplibregl.Marker | null>(null);

  const [address, setAddress] = useState("Shivajinagar, Pune, Maharashtra");
  const [lat, setLat] = useState("18.5204");
  const [lon, setLon] = useState("73.8567");
  const [rotation, setRotation] = useState(0);
  const [scaleFactor, setScaleFactor] = useState(1.0);
  const [offsetX, setOffsetX] = useState(0);
  const [offsetY, setOffsetY] = useState(0);
  const [opacity, setOpacity] = useState(0.42);
  const [isGeoref, setIsGeoref] = useState(false);

  const [showFootprint, setShowFootprint] = useState(true);
  const [showRoads, setShowRoads] = useState(true);
  const [showBuildings, setShowBuildings] = useState(true);
  const [showDisasters, setShowDisasters] = useState(true);

  const [loading, setLoading] = useState(false);
  const [mapReady, setMapReady] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);
  const [serviceError, setServiceError] = useState<string | null>(null);
  const [mapRetryKey, setMapRetryKey] = useState(0);

  const [analysis, setAnalysis] = useState<MapAnalysisData | null>(null);
  const [disasters, setDisasters] = useState<DisasterEventData[]>([]);
  const [disasterDisclaimer, setDisasterDisclaimer] = useState<string | null>(
    null
  );

  // Load saved map analysis for this project on mount
  useEffect(() => {
    apiFetch<MapAnalysisData[]>(`/api/maps/project/${projectId}`)
      .then((rows) => {
        if (rows && rows.length > 0) {
          const latest = rows[0];
          setAnalysis(latest);
          setLat(String(latest.latitude));
          setLon(String(latest.longitude));
          if (latest.address) setAddress(latest.address);
          if (latest.georeference_transform) {
            setRotation(latest.georeference_transform.rotation_deg ?? 0);
            setScaleFactor(latest.georeference_transform.scale_factor ?? 1);
            setOffsetX(latest.georeference_transform.offset_x_m ?? 0);
            setOffsetY(latest.georeference_transform.offset_y_m ?? 0);
            setOpacity(latest.georeference_transform.opacity ?? 0.42);
            setIsGeoref(Boolean(latest.georeference_transform.is_georeferenced));
          }
        }
      })
      .catch(() => {});

    apiFetch<DisasterEventData[]>(`/api/disasters/project/${projectId}`)
      .then((ev) => {
        if (ev?.length) setDisasters(ev);
      })
      .catch(() => {});
  }, [projectId]);

  // Initialize MapLibre GL JS with street-level OSM style & ResizeObserver
  useEffect(() => {
    if (!mapContainerRef.current) return;
    setMapError(null);
    setMapReady(false);

    const customStyle = process.env.NEXT_PUBLIC_MAP_STYLE_URL?.trim();
    const useCustom =
      customStyle && !customStyle.includes("demotiles.maplibre.org");
    const style = useCustom ? customStyle : createOsmRasterStyle();

    const initLat = parseFloat(lat) || 18.5204;
    const initLon = parseFloat(lon) || 73.8567;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style,
      center: [initLon, initLat],
      zoom: 16,
    });
    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(
      new maplibregl.ScaleControl({ maxWidth: 120, unit: "metric" }),
      "bottom-left"
    );

    const marker = new maplibregl.Marker({
      draggable: true,
      color: "#0071e3",
    })
      .setLngLat([initLon, initLat])
      .addTo(map);

    marker.on("dragend", () => {
      const pos = marker.getLngLat();
      setLat(pos.lat.toFixed(6));
      setLon(pos.lng.toFixed(6));
    });

    map.on("click", (e) => {
      const newLat = e.lngLat.lat.toFixed(6);
      const newLon = e.lngLat.lng.toFixed(6);
      setLat(newLat);
      setLon(newLon);
      marker.setLngLat([e.lngLat.lng, e.lngLat.lat]);
    });

    map.on("load", () => {
      setMapReady(true);
      map.resize();
    });

    map.on("error", (ev) => {
      const msg =
        ev?.error?.message ||
        "Map tile server could not be reached. Check network access or retry.";
      setMapError(msg);
    });

    const resizeObserver = new ResizeObserver(() => {
      map.resize();
    });
    resizeObserver.observe(mapContainerRef.current);

    mapRef.current = map;
    markerRef.current = marker;

    return () => {
      resizeObserver.disconnect();
      marker.remove();
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
  }, [mapRetryKey]);

  // Sync marker position when lat/lon text inputs change
  useEffect(() => {
    const parsedLat = parseFloat(lat);
    const parsedLon = parseFloat(lon);
    if (
      markerRef.current &&
      Number.isFinite(parsedLat) &&
      Number.isFinite(parsedLon)
    ) {
      markerRef.current.setLngLat([parsedLon, parsedLat]);
    }
  }, [lat, lon]);

  // Sync GeoJSON overlay layers when analysis, disasters, opacity, or toggles change
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    if (analysis) {
      map.flyTo({ center: [analysis.longitude, analysis.latitude], zoom: 17 });
      markerRef.current?.setLngLat([analysis.longitude, analysis.latitude]);
    }

    const upsertSourceAndLayer = (
      sourceId: string,
      data: GeoJSON.FeatureCollection,
      layers: Array<{
        id: string;
        type: "fill" | "line" | "circle";
        paint: Record<string, unknown>;
        visible: boolean;
      }>
    ) => {
      const existing = map.getSource(sourceId) as
        | maplibregl.GeoJSONSource
        | undefined;
      if (existing) {
        existing.setData(data);
      } else {
        map.addSource(sourceId, { type: "geojson", data });
      }
      layers.forEach((l) => {
        if (!map.getLayer(l.id)) {
          map.addLayer({
            id: l.id,
            type: l.type,
            source: sourceId,
            paint: l.paint,
          } as maplibregl.LayerSpecification);
        } else {
          Object.entries(l.paint).forEach(([k, v]) => {
            map.setPaintProperty(l.id, k, v);
          });
        }
        map.setLayoutProperty(
          l.id,
          "visibility",
          l.visible ? "visible" : "none"
        );
      });
    };

    // 1. OSM Roads
    const roadsGeo: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: (analysis?.nearby_features?.roads || []).map((r) => ({
        type: "Feature",
        properties: { name: r.name, type: r.type },
        geometry: { type: "LineString", coordinates: r.coords },
      })),
    };
    upsertSourceAndLayer("osm-roads", roadsGeo, [
      {
        id: "osm-roads-line",
        type: "line",
        paint: { "line-color": "#ff9500", "line-width": 2.4, "line-opacity": 0.85 },
        visible: showRoads,
      },
    ]);

    // 2. OSM Buildings
    const bldGeo: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: (analysis?.nearby_features?.buildings || []).map((b) => ({
        type: "Feature",
        properties: { name: b.name },
        geometry: {
          type: "Polygon",
          coordinates: [
            b.coords.length &&
            (b.coords[0][0] !== b.coords[b.coords.length - 1][0] ||
              b.coords[0][1] !== b.coords[b.coords.length - 1][1])
              ? [...b.coords, b.coords[0]]
              : b.coords,
          ],
        },
      })),
    };
    upsertSourceAndLayer("osm-buildings", bldGeo, [
      {
        id: "osm-buildings-fill",
        type: "fill",
        paint: { "fill-color": "#8e8e93", "fill-opacity": 0.3 },
        visible: showBuildings,
      },
      {
        id: "osm-buildings-outline",
        type: "line",
        paint: { "line-color": "#636366", "line-width": 1 },
        visible: showBuildings,
      },
    ]);

    // 3. Proposed Building Footprint
    const footprintGeo: GeoJSON.FeatureCollection = analysis?.footprint_geojson || {
      type: "FeatureCollection",
      features: [],
    };
    upsertSourceAndLayer("footprint", footprintGeo, [
      {
        id: "footprint-fill",
        type: "fill",
        paint: { "fill-color": "#0071e3", "fill-opacity": opacity },
        visible: showFootprint,
      },
      {
        id: "footprint-outline",
        type: "line",
        paint: { "line-color": "#0058b0", "line-width": 2.5 },
        visible: showFootprint,
      },
    ]);

    // 4. Historical Disasters
    const disasterGeo: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: disasters
        .filter((d) => d.latitude && d.longitude)
        .map((d) => ({
          type: "Feature",
          properties: { title: d.title, category: d.category },
          geometry: {
            type: "Point",
            coordinates: [d.longitude!, d.latitude!],
          },
        })),
    };
    upsertSourceAndLayer("disasters", disasterGeo, [
      {
        id: "disaster-points",
        type: "circle",
        paint: {
          "circle-radius": 7,
          "circle-color": "#ff3b30",
          "circle-stroke-width": 2,
          "circle-stroke-color": "#ffffff",
        },
        visible: showDisasters,
      },
    ]);
  }, [
    analysis,
    disasters,
    mapReady,
    opacity,
    showFootprint,
    showRoads,
    showBuildings,
    showDisasters,
  ]);

  const runAnalysis = useCallback(
    async (searchByAddress: boolean) => {
      setLoading(true);
      setServiceError(null);
      try {
        const res = await apiFetch<MapAnalysisData>(
          `/api/maps/project/${projectId}/analyze`,
          {
            method: "POST",
            body: JSON.stringify({
              address: address.trim() || null,
              latitude: lat ? parseFloat(lat) : null,
              longitude: lon ? parseFloat(lon) : null,
              search_by_address: searchByAddress,
              drawing_id: primaryDrawingId || null,
              rotation_deg: rotation,
              scale_factor: scaleFactor,
              offset_x_m: offsetX,
              offset_y_m: offsetY,
              opacity,
              is_georeferenced: isGeoref,
            }),
          }
        );
        setAnalysis(res);
        setLat(String(res.latitude));
        setLon(String(res.longitude));
        if (res.address) setAddress(res.address);

        pushToast({
          title: "GIS Site Placement Saved",
          description: `${res.latitude.toFixed(5)}, ${res.longitude.toFixed(5)}`,
          variant: "success",
        });

        try {
          const disRes = await apiFetch<{
            disclaimer: string;
            events: DisasterEventData[];
          }>(
            `/api/disasters/project/${projectId}/analyze?latitude=${res.latitude}&longitude=${res.longitude}`,
            { method: "POST" }
          );
          setDisasters(disRes.events || []);
          setDisasterDisclaimer(disRes.disclaimer);
        } catch {
          // Non-fatal if disaster external APIs are offline
        }
      } catch (err) {
        const msg =
          err instanceof Error
            ? err.message
            : "GIS analysis service unavailable.";
        setServiceError(msg);
        pushToast({
          title: "GIS Lookup Failed",
          description: msg,
          variant: "error",
        });
      } finally {
        setLoading(false);
      }
    },
    [
      projectId,
      address,
      lat,
      lon,
      primaryDrawingId,
      rotation,
      scaleFactor,
      offsetX,
      offsetY,
      opacity,
      isGeoref,
      pushToast,
    ]
  );

  const slider = (
    label: string,
    value: number,
    set: (n: number) => void,
    min: number,
    max: number,
    step: number,
    shown: string
  ) => (
    <label className="flex flex-col gap-1.5">
      <span className="flex justify-between text-[13px]">
        <span className="text-[var(--text-secondary)]">{label}</span>
        <span className="font-medium tabular-nums">{shown}</span>
      </span>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => set(Number(e.target.value))} className="w-full" />
    </label>
  );

  const layerToggle = (label: string, checked: boolean, set: (b: boolean) => void, swatch: string, count?: number) => (
    <label className="flex cursor-pointer items-center justify-between gap-3 rounded-lg px-2 py-1.5 text-[13px] hover:bg-[var(--bg-hover)]">
      <span className="flex items-center gap-2.5">
        <span className="h-2.5 w-2.5 rounded-full" style={{ background: swatch }} aria-hidden />
        {label}
        {count !== undefined && <span className="tabular-nums text-[var(--text-muted)]">{count}</span>}
      </span>
      <input type="checkbox" checked={checked} onChange={(e) => set(e.target.checked)} className="h-4 w-4" />
    </label>
  );

  return (
    <div className="flex flex-col gap-6">
      {/* Search bar */}
      <Card padding="sm" className="flex flex-col gap-3 @4xl:flex-row @4xl:items-center">
        <form
          className="flex min-w-0 flex-1 gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void runAnalysis(true);
          }}
        >
          <div className="relative min-w-0 flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
            <Input
              placeholder="Search site address or locality..."
              aria-label="Site address"
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              className="rounded-full pl-10"
            />
          </div>
          <Button type="submit" variant="secondary" disabled={loading} data-testid="gis-search-btn">
            Search
          </Button>
        </form>
        <div className="flex gap-2">
          <Input aria-label="Latitude" placeholder="Latitude" value={lat} onChange={(e) => setLat(e.target.value)} className="w-full rounded-full tabular-nums @4xl:w-32" />
          <Input aria-label="Longitude" placeholder="Longitude" value={lon} onChange={(e) => setLon(e.target.value)} className="w-full rounded-full tabular-nums @4xl:w-32" />
          <Button type="button" onClick={() => runAnalysis(false)} loading={loading} data-testid="gis-locate-btn">
            {!loading && <Compass className="h-4 w-4" />}
            {loading ? "Analyzing..." : "Locate & Project"}
          </Button>
        </div>
      </Card>

      {(mapError || serviceError) && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-panel)] border border-[var(--status-fail-border)] bg-[var(--status-fail-bg)] px-4 py-3 text-[13px] text-[var(--status-fail)]"
        >
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>{serviceError || mapError}</span>
          </div>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => {
              setMapError(null);
              setServiceError(null);
              setMapRetryKey((k) => k + 1);
            }}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry Map
          </Button>
        </div>
      )}

      <div className="grid gap-6 @4xl:grid-cols-[minmax(0,1fr)_300px]">
        {/* Map */}
        <div className="surface-card relative overflow-hidden">
          <div className="relative h-[58vh] min-h-[420px] w-full bg-[var(--bg-panel)]">
            <div ref={mapContainerRef} data-testid="gis-map-container" className="h-full w-full" />
            <div className="pointer-events-none absolute left-3 top-3 flex flex-wrap gap-2">
              <span className="rounded-full bg-black/60 px-3 py-1 text-xs tabular-nums text-white backdrop-blur-md">
                Lat: {lat} · Lon: {lon}
              </span>
              {analysis && (
                <span className="rounded-full bg-black/60 px-3 py-1 text-xs text-white backdrop-blur-md">
                  {isGeoref ? "Georeferenced placement" : "Visual preview · cadastral position not verified"}
                </span>
              )}
            </div>
          </div>
          <p className="flex items-start gap-2 border-t border-[var(--border-subtle)] px-4 py-3 text-xs text-[var(--text-muted)]">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            Map tiles © OpenStreetMap contributors. The footprint position is an approximate preview unless matched to certified survey or cadastral coordinates.
          </p>
        </div>

        {/* Controls */}
        <div className="flex flex-col gap-5">
          <Card padding="sm">
            <h3 className="flex items-center gap-2 text-[15px] font-semibold tracking-[-0.015em]">
              <Layers className="h-4 w-4 text-[var(--accent-primary)]" />
              Map layers
            </h3>
            <div className="-mx-2 mt-2.5">
              {layerToggle("Building footprint", showFootprint, setShowFootprint, "#0071e3")}
              {layerToggle("Nearby roads", showRoads, setShowRoads, "#ff9500", analysis?.nearby_features?.roads_count ?? 0)}
              {layerToggle("Surrounding buildings", showBuildings, setShowBuildings, "#8e8e93", analysis?.nearby_features?.buildings_count ?? 0)}
              {layerToggle("Historical incidents", showDisasters, setShowDisasters, "#ff3b30", disasters.length)}
            </div>
          </Card>

          <Card padding="sm">
            <h3 className="flex items-center gap-2 text-[15px] font-semibold tracking-[-0.015em]">
              <MapPin className="h-4 w-4 text-[var(--accent-primary)]" />
              Plan placement
            </h3>
            <p className="mt-1 text-xs text-[var(--text-muted)]">Click the map or drag the pin, then adjust.</p>
            <div className="mt-4 flex flex-col gap-4">
              {slider("Rotation", rotation, setRotation, -180, 180, 1, `${rotation}°`)}
              {slider("Scale", scaleFactor, setScaleFactor, 0.2, 3, 0.1, `${scaleFactor}×`)}
              {slider("East shift", offsetX, setOffsetX, -50, 50, 1, `${offsetX} m`)}
              {slider("North shift", offsetY, setOffsetY, -50, 50, 1, `${offsetY} m`)}
              {slider("Overlay opacity", opacity, setOpacity, 0.1, 0.95, 0.05, `${Math.round(opacity * 100)}%`)}
              <label className="flex cursor-pointer items-center justify-between gap-3 text-[13px]">
                <span>
                  Survey-calibrated
                  <span className="block text-xs text-[var(--text-muted)]">Coordinates come from a certified survey</span>
                </span>
                <input type="checkbox" checked={isGeoref} onChange={(e) => setIsGeoref(e.target.checked)} className="h-4 w-4" />
              </label>
              <Button type="button" variant="secondary" onClick={() => runAnalysis(false)} disabled={loading}>
                <Save className="h-4 w-4" />
                Save Placement
              </Button>
            </div>
          </Card>
        </div>
      </div>

      {/* Site Intelligence & Historical Disasters */}
      {analysis && (
        <div className="grid items-start gap-6 @4xl:grid-cols-2">
          <Card>
            <div className="mb-4 flex items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[9px] bg-[var(--accent-soft)] text-[var(--accent-primary)]">
                  <CheckSquare className="h-4 w-4" />
                </span>
                <div>
                  <h3 className="text-[17px] font-semibold tracking-[-0.02em]">Site Intelligence &amp; Planning Authority Checklist</h3>
                  <p className="mt-0.5 text-[13px] text-[var(--text-secondary)]">{analysis.eligibility_result.identified_authority}</p>
                </div>
              </div>
              <Badge variant="review">Preliminary</Badge>
            </div>

            <p className="rounded-[12px] bg-[var(--status-review-bg)] px-3.5 py-2.5 text-xs leading-5 text-[var(--status-review)]">
              {analysis.eligibility_result.disclaimer}
            </p>

            {!analysis.nearby_features.available && (
              <p className="mt-2 rounded-[12px] bg-[var(--status-fail-bg)] px-3.5 py-2.5 text-xs text-[var(--status-fail)]">
                Nearby OSM infrastructure lookup unavailable: {analysis.nearby_features.error}
              </p>
            )}

            <div className="mt-5 grid gap-6 @xl:grid-cols-2">
              <div>
                <h4 className="text-[13px] font-semibold">Detected site context</h4>
                <ul className="mt-2 space-y-1.5">
                  {analysis.eligibility_result.potential_constraints.map((c, i) => (
                    <li key={i} className="flex gap-2 text-[13px] leading-5 text-[var(--text-secondary)]">
                      <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-[var(--text-muted)]" />
                      {c}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <h4 className="text-[13px] font-semibold">Documents to verify</h4>
                <ul className="mt-2 space-y-1.5">
                  {analysis.eligibility_result.missing_documents_checklist.map((d, i) => (
                    <li key={i} className="flex gap-2 text-[13px] leading-5 text-[var(--text-secondary)]">
                      <span className="mt-1 h-3.5 w-3.5 shrink-0 rounded-[4px] border border-[var(--border-strong)]" />
                      {d}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </Card>

          <Card>
            <div className="mb-4 flex items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[9px] bg-[var(--status-fail-bg)] text-[var(--status-fail)]">
                  <AlertTriangle className="h-4 w-4" />
                </span>
                <div>
                  <h3 className="text-[17px] font-semibold tracking-[-0.02em]">Historical hazard exposure</h3>
                  <p className="mt-0.5 text-[13px] text-[var(--text-secondary)]">{disasters.length} events near the site</p>
                </div>
              </div>
              <Badge variant="neutral">USGS + NASA EONET</Badge>
            </div>
            {disasterDisclaimer && (
              <p className="mb-3 rounded-[12px] bg-[var(--bg-panel)] px-3.5 py-2.5 text-xs leading-5 text-[var(--text-secondary)]">{disasterDisclaimer}</p>
            )}
            <div className="max-h-72 overflow-y-auto">
              {disasters.length === 0 ? (
                <p className="text-[13px] text-[var(--text-secondary)]">
                  No historical disaster records retrieved within the search radius (or the external USGS/NASA services are unavailable).
                </p>
              ) : (
                <ul className="divide-y divide-[var(--border-subtle)]">
                  {disasters.map((d, idx) => (
                    <li key={idx} className="py-3 first:pt-0">
                      <div className="flex items-start justify-between gap-3">
                        <span className="text-[13.5px] font-medium">{d.title}</span>
                        <Badge variant="fail">{d.category}</Badge>
                      </div>
                      <p className="mt-1 text-xs text-[var(--text-secondary)]">
                        {d.event_date || "Date unknown"} · {d.distance_km ?? "?"} km away · {d.magnitude_or_severity || "—"}
                      </p>
                      <p className="text-[11.5px] text-[var(--text-muted)]">
                        {d.data_source} ({d.data_coverage})
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
