// MapLibre for the camera and controls, deck.gl (as a MapLibre control) for everything drawn.
// No basemap tiles: the district's own roads, parks and buildings are the basemap, so the page
// needs no third-party tile host. A vector basemap (e.g. PMTiles on the same CloudFront
// distribution) can be added to STYLE later for street labels.

import { MapboxOverlay } from "@deck.gl/mapbox";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useMemo, useRef, useState } from "react";
import { C, COOLER_LUT, HEAT_LUT, SHADE_LUT } from "../lib/colors";
import { bbox, lngLatToOffset, offsetToLngLat } from "../lib/geom";
import { coolerValues, paint, paintPriority, paintShadeWithGain, sidewalkShade, spread } from "../lib/raster";
import { loadOverview, type Overview } from "../lib/data";
import type { DistrictData } from "../lib/types";
import type { Quad } from "../lib/viewstats";
import { useLayersOn, usePlaceholderResults, useStore, useView } from "../state/store";
import { buildLayers, newTrees, prepare, priorityComponentMask, tooltip } from "./layers";
import { OV_WATER, overviewLayers } from "./overview";

const STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "background", type: "background", paint: { "background-color": OV_WATER } }], // the opening citywide map's water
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
  const chosen = useStore((s) => s.chosen);
  const layersOn = useLayersOn();
  // no result layers until a district is chosen and a switch is on: the district as it is
  const mode = useStore((s) => (layersOn ? s.mode : "base"));
  const view = useView();
  const [overview, setOverview] = useState<Overview | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const shownOverview = useRef(false); // the overview has been on screen: fly into a district
  const overviewRef = useRef<Overview | null>(null); // the same, for the event listeners
  const hour = useStore((s) => s.hour);

  // results belong to the district on screen only once both have loaded
  const result = shown && d && shown.summary.district.id === d.meta.id ? shown.arrays : null;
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
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "bottom-left");
    map.addControl(new maplibregl.ScaleControl({ unit: "imperial" }), "bottom-left");
    map.addControl(
      new maplibregl.AttributionControl({
        compact: true,
        customAttribution: "NYC DCP, NYC OTI, NYC Parks, MTA, TNC / UVM canopy 2021 · see About the data",
      }),
      "bottom-left",
    );
    // On a phone the open credit is a two-line box across the map, so it starts closed there: the
    // "i" button opens it. Wide screens keep it open.
    if (window.matchMedia("(max-width: 900px)").matches) {
      const credit = map.getContainer().querySelector(".maplibregl-ctrl-attrib");
      credit?.classList.remove("maplibregl-compact-show");
      credit?.removeAttribute("open");
    }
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
      const d = useStore.getState().district;
      if (!d) return;
      const c = map.getCenter();
      useStore.getState().setCamera(
        [c.lng.toFixed(5), c.lat.toFixed(5), map.getZoom().toFixed(2), map.getBearing().toFixed(0), map.getPitch().toFixed(0)].join(","),
      );
      useStore.getState().setViewQuad(viewQuad(map, d.meta.origin));
    };
    const onUrl = (e: Event) => jumpToCamera(map, (e as CustomEvent<string | null>).detail);
    // "Jump to" a place, and back to the whole district (also after "Clear choices")
    const onFly = (e: Event) => {
      const { lon, lat, zoom } = (e as CustomEvent<{ lon: number; lat: number; zoom: number }>).detail;
      map.flyTo({ center: [lon, lat], zoom, pitch: PITCH_3D, bearing: BEARING_3D, duration: 1400, essential: true });
    };
    const onFit = () => {
      const d = useStore.getState().district;
      if (d) fitDistrict(map, d, true);
    };
    const onOverview = () => {
      const ov = overviewRef.current;
      if (ov) fitOverview(map, ov, true);
    };
    map.on("moveend", onMove);
    map.on("resize", onMove);
    window.addEventListener("canopy:camera", onUrl);
    window.addEventListener("canopy:fly", onFly);
    window.addEventListener("canopy:fit", onFit);
    window.addEventListener("canopy:overview", onOverview);
    return () => {
      map.off("moveend", onMove);
      map.off("resize", onMove);
      window.removeEventListener("canopy:camera", onUrl);
      window.removeEventListener("canopy:fly", onFly);
      window.removeEventListener("canopy:fit", onFit);
      window.removeEventListener("canopy:overview", onOverview);
    };
  }, []);

  // Fly to a district when it loads (or to the camera in the URL)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !d) return;
    if (!useStore.getState().chosen) return;
    if (jumpToCamera(map, useStore.getState().camera)) return;
    fitDistrict(map, d, shownOverview.current);
  }, [d]);

  // The opening map: the boroughs and the pilot districts, until a district is chosen
  useEffect(() => {
    if (chosen || overview) return;
    let live = true;
    loadOverview(cfg).then(
      (ov) => {
        if (!live) return;
        overviewRef.current = ov;
        setOverview(ov);
        const map = mapRef.current;
        if (map && !useStore.getState().chosen) fitOverview(map, ov, false);
      },
      (e: Error) => console.error("overview", e),
    );
    return () => {
      live = false;
    };
  }, [cfg, chosen, overview]);
  useEffect(() => {
    if (!chosen) shownOverview.current = true;
  }, [chosen]);

  // The view on the ground, for the in-view figures. A jump to where the camera already is
  // fires no moveend, so set it whenever a district arrives as well.
  useEffect(() => {
    const map = mapRef.current;
    if (map && d) useStore.getState().setViewQuad(viewQuad(map, d.meta.origin));
  }, [d]);

  const p = useMemo(() => (d ? prepare(cfg, d) : null), [cfg, d]);

  // With the surrounding city drawn, what is left behind it is water
  useEffect(() => {
    const map = mapRef.current;
    if (!map || (chosen && !d)) return;
    const paintIt = () => map.setPaintProperty("background", "background-color", !chosen ? OV_WATER : d?.context ? C.water : "#eef1ee");
    if (map.isStyleLoaded()) paintIt();
    else map.once("styledata", paintIt);
  }, [d, chosen]);

  const sidewalkImage = useMemo(() => {
    if (!d || !p) return null;
    const g = d.meta.grid2;
    if (mode === "priorities") {
      paintPriority(p.swRgba, p.swOffsets, d.sidewalkNear, priorityComponentMask(cfg));
    } else if (mode === "shade") {
      const hi = Math.max(0, cfg.hours.indexOf(hour));
      const today = sidewalkShade(d.shadeBase, d.sidewalk.length, hi, [hi]);
      if (!showAfter) paint(p.swRgba, p.swOffsets, today, SHADE_LUT);
      else {
        // the new trees' shade is stored against today's trees in the model's year, when that model is on
        const planted = sidewalkShade(d.shadeThen ?? d.shadeBase, d.sidewalk.length, hi, [hi], { pos: result!.shadePos, values: result!.shadeAfter });
        if (showChange) paintShadeWithGain(p.swRgba, p.swOffsets, today, planted, SHADE_LUT);
        else paint(p.swRgba, p.swOffsets, planted, SHADE_LUT);
      }
    } else return null;
    spread(p.swRgba, p.swFringe);
    return new ImageData(p.swRgba, g.nx, g.ny);
  }, [cfg, d, p, mode, hour, showAfter, showChange, result]);

  const heatRange = shown?.summary.heat.rangeC;
  // nothing to compare today with: no new trees, and today's trees held as they are
  const noNewTrees = (shown?.summary.trees.new ?? 0) === 0 && !shown?.summary.baseline;
  const heatImage = useMemo(() => {
    if (!d || !p || mode !== "heat") return null;
    const g = d.meta.grid10;
    if (!showAfter || noNewTrees) {
      // today (held, or nothing switched on): the felt-heat surface as it is, cool blue to hot red
      paint(p.heatRgba, p.heatOffsets, d.heatBase, HEAT_LUT);
    } else {
      // with new trees: only where the street feels cooler, in blue, deeper the cooler. Changes
      // smaller than about-the-same are left out, as the panel reads them "about the same".
      // Heat bytes run 0..255 over the summary's range (the config's stand-in range as a fallback).
      const [lo, hi] = heatRange ?? cfg.heatDisplay.standinRangeC;
      const bytesPerC = 255 / (hi - lo);
      const cooler = coolerValues(d.heatBase, result!.heatAfter, cfg.heatDisplay.changeScaleC * bytesPerC, cfg.heatDisplay.aboutTheSameC * bytesPerC);
      paint(p.heatRgba, p.heatOffsets, cooler, COOLER_LUT);
    }
    return new ImageData(p.heatRgba, g.nx, g.ny);
  }, [cfg, d, p, mode, showAfter, noNewTrees, result, heatRange]);


  const fresh = useMemo(() => (result && showAfter ? newTrees(cfg, result) : null), [cfg, result, showAfter]);

  useEffect(() => {
    const overlay = overlayRef.current;
    if (!overlay) return;
    if (!chosen) {
      const map = mapRef.current;
      overlay.setProps({
        layers: overview ? overviewLayers(overview, hovered, (id) => useStore.getState().setDistrict(id)) : [],
        getTooltip: null,
        onHover: (info: { layer?: { id: string } | null; object?: { id: string } }) => {
          const id = info.layer?.id === "overview-districts" && info.object ? info.object.id : null;
          setHovered(id);
          if (map) map.getCanvas().style.cursor = id ? "pointer" : "";
        },
      } as never);
      return;
    }
    mapRef.current && (mapRef.current.getCanvas().style.cursor = "");
    if (!d || !p) {
      overlay.setProps({ layers: [] });
      return;
    }
    overlay.setProps({
      layers: buildLayers({ cfg, d, p, mode, view, sidewalkImage, heatImage, fresh }),
      getTooltip: tooltip(cfg, d, result) as never,
      onHover: () => {},
    } as never);
  }, [cfg, chosen, overview, hovered, d, p, mode, view, sidewalkImage, heatImage, fresh, result]);

  return <div ref={el} className="map" aria-label="Map of the district" role="region" />;
}

/** The four corners of the map view on the ground, in meters from the district origin. */
function viewQuad(map: maplibregl.Map, origin: { lon: number; lat: number }): Quad {
  const { width, height } = map.getCanvas().getBoundingClientRect();
  return ([[0, 0], [width, 0], [width, height], [0, height]] as [number, number][]).map((pt) => {
    const ll = map.unproject(pt);
    return lngLatToOffset(origin, ll.lng, ll.lat);
  });
}

/** On a phone the map has the banner along its top and the zoom buttons down its left side. */
const PHONE_PADDING = { top: 52, bottom: 26, left: 50, right: 22 };

/** The pilot districts on the citywide map, flat and north up, clear of the side panels. */
function fitOverview(map: maplibregl.Map, ov: Overview, fly: boolean) {
  const [w, s, e, n] = ov.bounds;
  const wide = window.innerWidth > 900;
  const cam = map.cameraForBounds([[w, s], [e, n]], { padding: wide ? { top: 90, bottom: 70, left: 300, right: 360 } : PHONE_PADDING, bearing: 0, pitch: 0 });
  if (!cam) return;
  const to = { ...cam, bearing: 0, pitch: 0 };
  if (fly) map.flyTo({ ...to, duration: 1200, essential: true });
  else map.jumpTo(to);
}

/** The whole district in view, clear of the side panels; flown to, or jumped to on load. */
function fitDistrict(map: maplibregl.Map, d: DistrictData, fly: boolean) {
  const [x0, y0, x1, y1] = bbox(d.meta.boundary);
  const sw = offsetToLngLat(d.meta.origin, x0, y0);
  const ne = offsetToLngLat(d.meta.origin, x1, y1);
  const wide = window.innerWidth > 900;
  const cam = map.cameraForBounds([sw, ne], { padding: wide ? { top: 60, bottom: 60, left: 280, right: 340 } : PHONE_PADDING });
  if (!cam) return;
  const to = { ...cam, zoom: (cam.zoom ?? 13) + 0.35, pitch: PITCH_3D, bearing: BEARING_3D };
  if (fly) map.flyTo({ ...to, duration: 1200, essential: true });
  else map.jumpTo(to);
}

function jumpToCamera(map: maplibregl.Map, cam: string | null): boolean {
  if (!cam) return false;
  const [lng, lat, zoom, bearing, pitch] = cam.split(",").map(Number);
  if (![lng, lat, zoom, bearing, pitch].every(Number.isFinite)) return false;
  map.jumpTo({ center: [lng, lat], zoom, bearing, pitch });
  return true;
}
