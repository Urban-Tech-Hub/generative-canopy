// The opening map: the five boroughs, flat and quiet, with the pilot districts to choose from.

import type { Layer, PickingInfo } from "@deck.gl/core";
import { PathLayer, PolygonLayer, TextLayer } from "@deck.gl/layers";
import { C, hex } from "../lib/colors";
import type { Overview } from "../lib/data";

type Part = { id: string; polygon: [number, number][][] };

/** The citywide map's own land and borough edges: plainly land against the water around it. */
export const OV_WATER = "#d3dee5";
const OV_LAND = "#f3f4f1";
const OV_EDGE = "#b9bfb9";
const OV_SUBWAY = "#cdd3de";

export function overviewLayers(ov: Overview, hovered: string | null, pick: (id: string) => void): Layer[] {
  const boroughs: Part[] = ov.boroughs.map((polygon, i) => ({ id: `b${i}`, polygon }));
  const districts: Part[] = ov.districts.flatMap((d) => d.rings.map((polygon) => ({ id: d.id, polygon })));
  return [
    new PolygonLayer<Part>({
      id: "overview-boroughs",
      data: boroughs,
      getPolygon: (r) => r.polygon,
      getFillColor: hex(OV_LAND),
      getLineColor: hex(OV_EDGE),
      getLineWidth: 1,
      lineWidthUnits: "pixels",
    }),
    // faint, to find your way by
    new PathLayer<[number, number][]>({
      id: "overview-subway",
      data: ov.subway,
      getPath: (r) => r,
      getColor: hex(OV_SUBWAY),
      getWidth: 1.5,
      widthUnits: "pixels",
      jointRounded: true,
      capRounded: true,
    }),
    new PolygonLayer<Part>({
      id: "overview-districts",
      data: districts,
      getPolygon: (r) => r.polygon,
      getFillColor: (r) => hex(C.canopy, r.id === hovered ? 200 : 130),
      getLineColor: hex(C.canopyText, 230),
      getLineWidth: (r) => (r.id === hovered ? 2.5 : 1.5),
      lineWidthUnits: "pixels",
      pickable: true,
      onClick: (info: PickingInfo<Part>) => info.object && pick(info.object.id),
      updateTriggers: { getFillColor: hovered, getLineWidth: hovered },
    }),
    new TextLayer<Overview["districts"][number]>({
      id: "overview-labels",
      data: ov.districts,
      getPosition: (d) => d.at,
      getText: (d) => d.label,
      getSize: 15,
      getColor: hex(C.text),
      fontFamily: "Helvetica Neue, Arial, Helvetica, sans-serif",
      fontWeight: 700,
      outlineWidth: 3,
      outlineColor: hex(C.paper),
      fontSettings: { sdf: true },
      getTextAnchor: "middle",
      getAlignmentBaseline: "center",
    }),
  ];
}
