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
      color: "#FFFFFF",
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
        paint: { "line-color": "#BDBDBD", "line-width": 2.2, "line-opacity": 0.85 },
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
        paint: { "fill-color": "#777777", "fill-opacity": 0.35 },
        visible: showBuildings,
      },
      {
        id: "osm-buildings-outline",
        type: "line",
        paint: { "line-color": "#BDBDBD", "line-width": 1 },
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
        paint: { "fill-color": "#FFFFFF", "fill-opacity": opacity },
        visible: showFootprint,
      },
      {
        id: "footprint-outline",
        type: "line",
        paint: { "line-color": "#FFFFFF", "line-width": 2.5 },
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
          "circle-color": "#FFFFFF",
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

  return (
    <div className="space-y-5">
      {/* Full-Width Map Workspace */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <MapPin className="h-4 w-4 text-[var(--accent-primary)]" />
            <h3 className="text-sm font-semibold">
              Interactive GIS Site Map &amp; Plan Placement
            </h3>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {analysis && (
              <Badge variant={isGeoref ? "pass" : "review"}>
                {isGeoref
                  ? "GEOREFERENCED PLACEMENT"
                  : "VISUAL PREVIEW OVERLAY (UNVERIFIED CADASTRAL)"}
              </Badge>
            )}
          </div>
        </div>

        {/* Search & Coordinates Bar */}
        <div className="grid gap-2.5 md:grid-cols-12">
          <div className="flex gap-2 md:col-span-5">
            <Input
              placeholder="Search site address or locality..."
              value={address}
              onChange={(e) => setAddress(e.target.value)}
            />
            <Button
              type="button"
              variant="secondary"
              disabled={loading}
              onClick={() => runAnalysis(true)}
              data-testid="gis-search-btn"
            >
              <Search className="h-4 w-4" />
              Search
            </Button>
          </div>
          <div className="md:col-span-2">
            <Input
              aria-label="Latitude"
              placeholder="Latitude"
              value={lat}
              onChange={(e) => setLat(e.target.value)}
            />
          </div>
          <div className="md:col-span-2">
            <Input
              aria-label="Longitude"
              placeholder="Longitude"
              value={lon}
              onChange={(e) => setLon(e.target.value)}
            />
          </div>
          <div className="flex gap-2 md:col-span-3">
            <Button
              type="button"
              onClick={() => runAnalysis(false)}
              disabled={loading}
              className="flex-1"
              data-testid="gis-locate-btn"
            >
              <Compass className="h-4 w-4" />
              {loading ? "Analyzing..." : "Locate & Project"}
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={() => runAnalysis(false)}
              disabled={loading}
              title="Save Placement"
            >
              <Save className="h-4 w-4" />
            </Button>
          </div>
        </div>

        {/* Plan Placement Controls */}
        <div className="surface-panel grid gap-3 p-3.5 text-xs sm:grid-cols-3 lg:grid-cols-6">
          <label className="space-y-1">
            <span>Rotation ({rotation}°)</span>
            <input
              type="range"
              min={-180}
              max={180}
              value={rotation}
              onChange={(e) => setRotation(Number(e.target.value))}
              className="w-full accent-[var(--accent-primary)]"
            />
          </label>
          <label className="space-y-1">
            <span>Scale ({scaleFactor}x)</span>
            <input
              type="range"
              min={0.2}
              max={3}
              step={0.1}
              value={scaleFactor}
              onChange={(e) => setScaleFactor(Number(e.target.value))}
              className="w-full accent-[var(--accent-primary)]"
            />
          </label>
          <label className="space-y-1">
            <span>East Shift ({offsetX}m)</span>
            <input
              type="range"
              min={-50}
              max={50}
              value={offsetX}
              onChange={(e) => setOffsetX(Number(e.target.value))}
              className="w-full accent-[var(--accent-primary)]"
            />
          </label>
          <label className="space-y-1">
            <span>North Shift ({offsetY}m)</span>
            <input
              type="range"
              min={-50}
              max={50}
              value={offsetY}
              onChange={(e) => setOffsetY(Number(e.target.value))}
              className="w-full accent-[var(--accent-primary)]"
            />
          </label>
          <label className="space-y-1">
            <span>Overlay Opacity ({Math.round(opacity * 100)}%)</span>
            <input
              type="range"
              min={0.1}
              max={0.95}
              step={0.05}
              value={opacity}
              onChange={(e) => setOpacity(Number(e.target.value))}
              className="w-full accent-[var(--accent-primary)]"
            />
          </label>
          <div className="flex flex-col justify-center gap-1.5">
            <label className="flex items-center gap-1.5 font-medium">
              <input
                type="checkbox"
                checked={isGeoref}
                onChange={(e) => setIsGeoref(e.target.checked)}
              />
              Survey-Calibrated
            </label>
            <span className="text-[10px] text-[var(--text-muted)]">
              Click map or drag blue pin
            </span>
          </div>
        </div>

        {/* Layer Controls */}
        <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--text-secondary)]">
          <span className="inline-flex items-center gap-1 font-semibold text-[var(--text-primary)]">
            <Layers className="h-3.5 w-3.5 text-[var(--accent-primary)]" />
            Map Layers:
          </span>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={showFootprint}
              onChange={(e) => setShowFootprint(e.target.checked)}
            />
            Building Footprint
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={showRoads}
              onChange={(e) => setShowRoads(e.target.checked)}
            />
            Nearby Roads ({analysis?.nearby_features?.roads_count ?? 0})
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={showBuildings}
              onChange={(e) => setShowBuildings(e.target.checked)}
            />
            Surrounding Buildings (
            {analysis?.nearby_features?.buildings_count ?? 0})
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={showDisasters}
              onChange={(e) => setShowDisasters(e.target.checked)}
            />
            Historical Incidents ({disasters.length})
          </label>
        </div>

        {/* Error & Service Fallback Banners */}
        {(mapError || serviceError) && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[var(--status-fail)]/40 bg-[var(--status-fail)]/10 px-4 py-2.5 text-xs text-[var(--status-fail)]"
          >
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              <span>{serviceError || mapError}</span>
            </div>
            <Button
              size="sm"
              variant="outline"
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

        {/* MapLibre GL JS Canvas */}
        <div className="relative h-[420px] w-full overflow-hidden rounded-lg border border-[var(--border-subtle)] bg-[#080808]">
          <div
            ref={mapContainerRef}
            data-testid="gis-map-container"
            className="h-full w-full"
          />
          <div className="pointer-events-none absolute left-3 top-3 rounded-md bg-[#080808]/85 px-2.5 py-1 text-[11px] text-white -xs">
            Lat: {lat} • Lon: {lon}
          </div>
        </div>

        <div className="flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
          <Info className="h-3.5 w-3.5 shrink-0 text-[var(--accent-primary)]" />
          <span>
            Map tiles © OpenStreetMap contributors. Plan footprint positioning
            is an approximate engineering preview unless matched to certified
            survey / cadastral coordinates.
          </span>
        </div>
      </Card>

      {/* Site Intelligence & Historical Disasters */}
      {analysis && (
        <div className="grid gap-5 lg:grid-cols-2">
          <Card>
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <CheckSquare className="h-4 w-4 text-[var(--accent-primary)]" />
                Site Intelligence &amp; Planning Authority Checklist
              </div>
              <Badge variant="review">PRELIMINARY</Badge>
            </div>

            <p className="text-xs font-semibold text-[var(--text-primary)]">
              {analysis.eligibility_result.identified_authority}
            </p>
            <div className="mt-2 rounded-lg border border-[var(--status-review)]/30 bg-[var(--status-review)]/10 p-2.5 text-[11px] text-[var(--status-review)]">
              {analysis.eligibility_result.disclaimer}
            </div>

            {!analysis.nearby_features.available && (
              <div className="mt-2 rounded bg-[var(--status-fail)]/10 p-2 text-[11px] text-[var(--status-fail)]">
                Nearby OSM infrastructure lookup unavailable:{" "}
                {analysis.nearby_features.error}
              </div>
            )}

            <div className="mt-4 grid gap-4 sm:grid-cols-2 text-xs">
              <div className="space-y-1.5">
                <div className="font-semibold">Detected Site Context</div>
                {analysis.eligibility_result.potential_constraints.map(
                  (c, i) => (
                    <div key={i} className="text-[var(--text-secondary)]">
                      • {c}
                    </div>
                  )
                )}
              </div>
              <div className="space-y-1.5">
                <div className="font-semibold">
                  Required Verification Documents
                </div>
                {analysis.eligibility_result.missing_documents_checklist.map(
                  (d, i) => (
                    <div key={i} className="text-[var(--text-secondary)]">
                      □ {d}
                    </div>
                  )
                )}
              </div>
            </div>
          </Card>

          <Card>
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <AlertTriangle className="h-4 w-4 text-[var(--status-fail)]" />
                Historical Disaster Exposure Indicators ({disasters.length})
              </div>
              <Badge variant="neutral">USGS + NASA EONET</Badge>
            </div>
            {disasterDisclaimer && (
              <p className="mb-3 rounded-lg bg-[var(--bg-panel)] p-2.5 text-[11px] text-[var(--text-secondary)]">
                {disasterDisclaimer}
              </p>
            )}
            <div className="max-h-64 space-y-2 overflow-y-auto text-xs">
              {disasters.length === 0 ? (
                <p className="text-[var(--text-secondary)]">
                  No historical disaster records retrieved within search radius
                  (or external USGS/NASA APIs are currently unavailable).
                </p>
              ) : (
                disasters.map((d, idx) => (
                  <div key={idx} className="surface-panel p-3">
                    <div className="flex items-center justify-between gap-2 font-semibold">
                      <span>{d.title}</span>
                      <Badge variant="critical">{d.category}</Badge>
                    </div>
                    <div className="mt-1 text-[11px] text-[var(--text-secondary)]">
                      Date: {d.event_date || "N/A"} • Distance:{" "}
                      {d.distance_km ?? "?"} km •{" "}
                      {d.magnitude_or_severity || "-"}
                    </div>
                    <div className="text-[10px] text-[var(--text-muted)]">
                      Source: {d.data_source} ({d.data_coverage})
                    </div>
                  </div>
                ))
              )}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
