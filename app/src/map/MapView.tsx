// MapLibre for the camera and controls, deck.gl (as a MapLibre control) for everything drawn.
// No basemap tiles: the district's own roads, parks and buildings are the basemap, so the page
// needs no third-party tile host. A vector basemap (e.g. PMTiles on the same CloudFront
// distribution) can be added to STYLE later for street labels.

import { MapboxOverlay } from "@deck.gl/mapbox";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useMemo, useRef } from "react";
import { HEAT_LUT, SHADE_LUT } from "../lib/colors";
import { bbox, offsetToLngLat } from "../lib/geom";
import { paint, paintPriority, sidewalkShade } from "../lib/raster";
import { useStore } from "../state/store";
import { buildLayers, newTrees, prepare, tooltip } from "./layers";

const STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "background", type: "background", paint: { "background-color": "#eef1ee" } }],
};

// MapLibre 6 loads its worker by URL; let Vite bundle it next to the app.
maplibregl.setWorkerUrl(workerUrl);

const PITCH_3D = 52;
const BEARING_3D = -24;

export function MapView() {
  const el = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const overlayRef = useRef<MapboxOverlay | null>(null);

  const cfg = useStore((s) => s.cfg)!;
  const d = useStore((s) => s.district);
  const arrays = useStore((s) => s.arrays);
  const summary = useStore((s) => s.summary);
  const mode = useStore((s) => s.mode);
  const compare = useStore((s) => s.compare);
  const view = useStore((s) => s.view);
  const hour = useStore((s) => s.hour);
  const weights = useStore((s) => s.scenario?.weights);
  const draftWeights = useStore((s) => s.draft?.weights);

  // results belong to the district on screen only once both have loaded
  const result = arrays && summary && d && summary.district.id === d.meta.id ? arrays : null;
  const showAfter = compare === "after" && result !== null;

  useEffect(() => {
    const map = new maplibregl.Map({
      container: el.current!,
      style: STYLE,
      center: [-73.89, 40.75],
      zoom: 12,
      pitch: PITCH_3D,
      bearing: BEARING_3D,
      maxPitch: 75,
      attributionControl: false,
      canvasContextAttributes: { antialias: true },
    });
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "bottom-right");
    map.addControl(new maplibregl.ScaleControl({ unit: "imperial" }), "bottom-right");
    map.addControl(
      new maplibregl.AttributionControl({
        compact: true,
        customAttribution: "NYC DCP, NYC OTI, NYC Parks, TNC / UVM canopy 2021 · see About the data",
      }),
      "bottom-right",
    );
    const overlay = new MapboxOverlay({ interleaved: false, layers: [] });
    map.addControl(overlay as unknown as maplibregl.IControl);
    mapRef.current = map;
    overlayRef.current = overlay;
    return () => {
      map.remove();
      mapRef.current = null;
      overlayRef.current = null;
    };
  }, []);

  // Keep the camera in the URL so a view can be shared
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const onMove = () => {
      if (!useStore.getState().district) return;
      const c = map.getCenter();
      useStore.getState().setCamera(
        [c.lng.toFixed(5), c.lat.toFixed(5), map.getZoom().toFixed(2), map.getBearing().toFixed(0), map.getPitch().toFixed(0)].join(","),
      );
    };
    const onUrl = (e: Event) => jumpToCamera(map, (e as CustomEvent<string | null>).detail);
    map.on("moveend", onMove);
    window.addEventListener("canopy:camera", onUrl);
    return () => {
      map.off("moveend", onMove);
      window.removeEventListener("canopy:camera", onUrl);
    };
  }, []);

  // Fly to a district when it loads (or to the camera in the URL)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !d) return;
    if (jumpToCamera(map, useStore.getState().camera)) return;
    const [x0, y0, x1, y1] = bbox(d.meta.boundary);
    const sw = offsetToLngLat(d.meta.origin, x0, y0);
    const ne = offsetToLngLat(d.meta.origin, x1, y1);
    const is3d = useStore.getState().view === "3d";
    const cam = map.cameraForBounds([sw, ne], { padding: { top: 60, bottom: 60, left: 280, right: 340 } });
    if (cam) map.jumpTo({ ...cam, zoom: (cam.zoom ?? 13) + (is3d ? 0.35 : 0), pitch: is3d ? PITCH_3D : 0, bearing: is3d ? BEARING_3D : 0 });
  }, [d]);

  // 3D or plan (not on first render: the URL camera or the district fit decides that)
  const firstView = useRef(true);
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (firstView.current) {
      firstView.current = false;
      return;
    }
    map.easeTo(view === "3d" ? { pitch: PITCH_3D, bearing: BEARING_3D, duration: 700 } : { pitch: 0, bearing: 0, duration: 700 });
  }, [view]);

  const p = useMemo(() => (d ? prepare(cfg, d) : null), [cfg, d]);

  const windowIdx = useMemo(
    () => cfg.hours.flatMap((h, i) => (h >= cfg.heatWindow.from && h <= cfg.heatWindow.to ? [i] : [])),
    [cfg],
  );

  const activeTypes = useMemo(() => {
    const w = mode === "priorities" ? draftWeights : weights; // the priorities view previews the sliders
    return new Set(cfg.priorityTypes.flatMap((pt, i) => ((w?.[pt.id] ?? 0) > 0 ? [i] : [])));
  }, [cfg, mode, weights, draftWeights]);

  const sidewalkImage = useMemo(() => {
    if (!d || !p) return null;
    const g = d.meta.grid2;
    if (mode === "priorities") {
      const mask = [...activeTypes].reduce((m, i) => m | (1 << i), 0);
      paintPriority(p.swRgba, p.swOffsets, d.sidewalkNear, mask);
    } else if (mode === "shade") {
      const hi = hour === "window" ? "window" : cfg.hours.indexOf(hour);
      const after = showAfter ? { pos: result!.shadePos, values: result!.shadeAfter } : undefined;
      const values = sidewalkShade(d.shadeBase, d.sidewalk.length, hi, windowIdx, after);
      paint(p.swRgba, p.swOffsets, values, SHADE_LUT);
    } else return null;
    return new ImageData(p.swRgba, g.nx, g.ny);
  }, [cfg, d, p, mode, hour, showAfter, result, windowIdx, activeTypes]);

  const heatImage = useMemo(() => {
    if (!d || !p || mode !== "heat") return null;
    const g = d.meta.grid10;
    paint(p.heatRgba, p.heatOffsets, showAfter ? result!.heatAfter : d.heatBase, HEAT_LUT);
    return new ImageData(p.heatRgba, g.nx, g.ny);
  }, [d, p, mode, showAfter, result]);

  const fresh = useMemo(() => (result && showAfter ? newTrees(cfg, result) : null), [cfg, result, showAfter]);

  useEffect(() => {
    const overlay = overlayRef.current;
    if (!overlay) return;
    if (!d || !p) {
      overlay.setProps({ layers: [] });
      return;
    }
    overlay.setProps({
      layers: buildLayers({ cfg, d, p, mode, compare, view, sidewalkImage, heatImage, fresh, activeTypes }),
      getTooltip: tooltip(cfg, d, result) as never,
    });
  }, [cfg, d, p, mode, compare, view, sidewalkImage, heatImage, fresh, activeTypes, result]);

  return <div ref={el} className="map" aria-label="Map of the district" role="region" />;
}

function jumpToCamera(map: maplibregl.Map, cam: string | null): boolean {
  if (!cam) return false;
  const [lng, lat, zoom, bearing, pitch] = cam.split(",").map(Number);
  if (![lng, lat, zoom, bearing, pitch].every(Number.isFinite)) return false;
  map.jumpTo({ center: [lng, lat], zoom, bearing, pitch });
  return true;
}
