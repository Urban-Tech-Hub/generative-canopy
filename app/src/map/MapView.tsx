// MapLibre for the camera and controls, deck.gl (as a MapLibre control) for everything drawn.
// No basemap tiles: the district's own roads, parks and buildings are the basemap, so the page
// needs no third-party tile host. A vector basemap (e.g. PMTiles on the same CloudFront
// distribution) can be added to STYLE later for street labels.

import { MapboxOverlay } from "@deck.gl/mapbox";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useMemo, useRef } from "react";
import { COOLER_LUT, HEAT_LUT, SHADE_LUT } from "../lib/colors";
import { bbox, offsetToLngLat } from "../lib/geom";
import { prioritiesApply } from "../lib/scenario";
import { coolerValues, paint, paintGain, paintPriority, sidewalkShade } from "../lib/raster";
import { usePlaceholderResults, useStore } from "../state/store";
import { activeComponentMask, buildLayers, newTrees, prepare, tooltip } from "./layers";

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
  // the setting's results; while the next setting loads, the previous one's (same district) so
  // the planted trees do not flash away. Never after a failed read.
  const shown = usePlaceholderResults();
  const mode = useStore((s) => s.mode);
  const view = useStore((s) => s.view);
  const hour = useStore((s) => s.hour);
  const chosen = useStore((s) => s.scenario?.priorities);
  const strategy = useStore((s) => s.scenario?.strategy);

  // results belong to the district on screen only once both have loaded
  const result = shown && d && shown.summary.district.id === d.meta.id ? shown.arrays : null;
  const heatRange = shown?.summary.heat.rangeC;
  const showAfter = view !== "today" && result !== null;
  const showChange = view === "change" && result !== null;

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
    const wide = window.innerWidth > 900;
    const cam = map.cameraForBounds([sw, ne], { padding: wide ? { top: 60, bottom: 60, left: 280, right: 340 } : 24 });
    if (cam) map.jumpTo({ ...cam, zoom: (cam.zoom ?? 13) + 0.35, pitch: PITCH_3D, bearing: BEARING_3D });
  }, [d]);

  const p = useMemo(() => (d ? prepare(cfg, d) : null), [cfg, d]);

  // The priorities lens works for every strategy: where the sliders do not apply, every priority
  // place is lit, matching the headline (shade near all priority places).
  const positions = useMemo(
    () => (strategy && prioritiesApply(cfg, strategy) ? chosen : Object.fromEntries(cfg.priorities.map((pr) => [pr.id, 1]))),
    [cfg, strategy, chosen],
  );

  const activeTypes = useMemo(
    () => new Set(cfg.priorities.flatMap((pr, i) => ((positions?.[pr.id] ?? 0) > 0 ? [i] : []))),
    [cfg, positions],
  );

  const sidewalkImage = useMemo(() => {
    if (!d || !p) return null;
    const g = d.meta.grid2;
    if (mode === "priorities") {
      paintPriority(p.swRgba, p.swOffsets, d.sidewalkNear, activeComponentMask(cfg, positions ?? {}));
    } else if (mode === "shade") {
      const hi = Math.max(0, cfg.hours.indexOf(hour));
      const today = sidewalkShade(d.shadeBase, d.sidewalk.length, hi, [hi]);
      if (!showAfter) paint(p.swRgba, p.swOffsets, today, SHADE_LUT);
      else {
        const planted = sidewalkShade(d.shadeBase, d.sidewalk.length, hi, [hi], { pos: result!.shadePos, values: result!.shadeAfter });
        if (showChange) paintGain(p.swRgba, p.swOffsets, today, planted);
        else paint(p.swRgba, p.swOffsets, planted, SHADE_LUT);
      }
    } else return null;
    return new ImageData(p.swRgba, g.nx, g.ny);
  }, [cfg, d, p, mode, hour, showAfter, showChange, result, positions]);

  const heatImage = useMemo(() => {
    if (!d || !p || mode !== "heat") return null;
    const g = d.meta.grid10;
    if (showChange) {
      // heat bytes run 0..255 over the summary's range (the config's stand-in range as a fallback)
      const [lo, hi] = heatRange ?? cfg.heatDisplay.standinRangeC;
      const bytesPerC = 255 / (hi - lo);
      const fullScale = cfg.heatDisplay.changeScaleC * bytesPerC;
      // smaller changes read "about the same" in the headline, so the map leaves them out too
      const minCooler = cfg.heatDisplay.aboutTheSameC * bytesPerC;
      paint(p.heatRgba, p.heatOffsets, coolerValues(d.heatBase, result!.heatAfter, fullScale, minCooler), COOLER_LUT);
    } else paint(p.heatRgba, p.heatOffsets, showAfter ? result!.heatAfter : d.heatBase, HEAT_LUT);
    return new ImageData(p.heatRgba, g.nx, g.ny);
  }, [cfg, d, p, mode, showAfter, showChange, result, heatRange]);

  const fresh = useMemo(() => (result && showAfter ? newTrees(cfg, result) : null), [cfg, result, showAfter]);

  useEffect(() => {
    const overlay = overlayRef.current;
    if (!overlay) return;
    if (!d || !p) {
      overlay.setProps({ layers: [] });
      return;
    }
    overlay.setProps({
      layers: buildLayers({ cfg, d, p, mode, view, sidewalkImage, heatImage, fresh, activeTypes }),
      getTooltip: tooltip(cfg, d, result) as never,
    });
  }, [cfg, d, p, mode, view, sidewalkImage, heatImage, fresh, activeTypes, result]);

  return <div ref={el} className="map" aria-label="Map of the district" role="region" />;
}

function jumpToCamera(map: maplibregl.Map, cam: string | null): boolean {
  if (!cam) return false;
  const [lng, lat, zoom, bearing, pitch] = cam.split(",").map(Number);
  if (![lng, lat, zoom, bearing, pitch].every(Number.isFinite)) return false;
  map.jumpTo({ center: [lng, lat], zoom, bearing, pitch });
  return true;
}
