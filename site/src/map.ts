import { Map as MapLibre, NavigationControl, Marker, setWorkerUrl, type ExpressionSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import type { FeatureCollection } from "geojson";
import type { Catchment } from "./data";
import { colours } from "./theme";

setWorkerUrl(workerUrl);

const GB: [[number, number], [number, number]] = [[-7.6, 49.9], [1.9, 59.2]];
const PLACES: [string, number, number][] = [
  ["Inverness", -4.22, 57.48], ["Edinburgh", -3.19, 55.95], ["Newcastle", -1.61, 54.97], ["Manchester", -2.24, 53.48],
  ["Norwich", 1.3, 52.63], ["Cardiff", -3.18, 51.48], ["London", -0.12, 51.51], ["Plymouth", -4.14, 50.37],
];

export interface Look {
  /** Class colours, low to high. */
  steps: string[];
  /** Class of each catchment with a score. */
  classes: Map<string, number>;
  /** Show only this class, if set. */
  only: number | null;
  selected: string | null;
}

export class CatchmentMap {
  private map: MapLibre;
  private bounds = new Map<string, [number, number, number, number]>();
  private look: Look | null = null;
  private ready = false;

  constructor(el: HTMLElement, shapes: FeatureCollection, land: FeatureCollection, catchments: Catchment[],
              on: { pick(id: string): void; hover(id: string | null, x: number, y: number): void }) {
    const area = new Map(catchments.map((c) => [c.id, c.area]));
    for (const f of shapes.features) {
      const id = f.properties!.id as string;
      // Catchments nest, so small ones are drawn last and stay on top.
      f.properties!.order = -(area.get(id) ?? 0);
      this.bounds.set(id, extent(f.geometry));
    }
    this.map = new MapLibre({
      container: el, bounds: GB, fitBoundsOptions: { padding: this.padding(16) }, attributionControl: false,
      dragRotate: false, pitchWithRotate: false, maxZoom: 12, minZoom: 4,
      style: {
        version: 8,
        sources: { land: { type: "geojson", data: land }, catchments: { type: "geojson", data: shapes, tolerance: 0.2 } },
        layers: [
          { id: "sea", type: "background" },
          { id: "land", type: "fill", source: "land" },
          { id: "fill", type: "fill", source: "catchments", layout: { "fill-sort-key": ["get", "order"] } },
          { id: "edge", type: "line", source: "catchments", paint: { "line-width": ["interpolate", ["linear"], ["zoom"], 5, 0.3, 9, 1.2] } },
          { id: "hover", type: "line", source: "catchments", filter: ["==", ["get", "id"], ""], paint: { "line-width": 1.5 } },
          { id: "pick", type: "line", source: "catchments", filter: ["==", ["get", "id"], ""], paint: { "line-width": 3 } },
        ],
      },
    });
    this.map.touchZoomRotate.disableRotation();
    this.map.addControl(new NavigationControl({ showCompass: false }), "bottom-left");
    for (const [name, lon, lat] of PLACES) {
      const label = document.createElement("span");
      label.className = "place";
      label.textContent = name;
      new Marker({ element: label, anchor: "left" }).setLngLat([lon, lat]).addTo(this.map);
    }
    this.map.on("load", () => { this.ready = true; if (this.look) this.show(this.look); });
    this.map.on("click", (e) => {
      const hit = this.at(e.point);
      if (hit) on.pick(hit);
    });
    this.map.on("mousemove", (e) => {
      const hit = this.at(e.point);
      this.map.getCanvas().style.cursor = hit ? "pointer" : "";
      this.map.setFilter("hover", ["==", ["get", "id"], hit ?? ""]);
      on.hover(hit, e.point.x, e.point.y);
    });
    this.map.on("mouseout", () => { if (this.ready) this.map.setFilter("hover", ["==", ["get", "id"], ""]); on.hover(null, 0, 0); });
  }

  /** The smallest catchment under a point. */
  private at(point: { x: number; y: number }): string | null {
    if (!this.ready) return null;
    const hits = this.map.queryRenderedFeatures([point.x, point.y], { layers: ["fill"] });
    hits.sort((a, b) => b.properties.order - a.properties.order);
    return hits[0]?.properties.id ?? null;
  }

  show(look: Look): void {
    this.look = look;
    if (!this.ready) return;
    const c = colours();
    const { steps } = look;
    const m = this.map;
    // Colours are looked up by id in the style, so a change of measure needs no new shapes.
    const colour: unknown[] = ["match", ["get", "id"]];
    // Catchments without a score are outlines only. One class alone gets dark edges, so that a
    // pale class still stands out.
    const edge: unknown[] = ["match", ["get", "id"]];
    const strength: unknown[] = ["match", ["get", "id"]];
    for (const [id, k] of look.classes) {
      colour.push(id, steps[k]);
      strength.push(id, look.only == null || look.only === k ? 1 : 0);
      edge.push(id, look.only == null ? c.line : look.only === k ? c.pick : c.none);
    }
    colour.push(c.none);
    strength.push(0);
    edge.push(c.none);
    m.setPaintProperty("sea", "background-color", c.sea);
    m.setPaintProperty("land", "fill-color", ["match", ["get", "name"], "United Kingdom", c.land, c.abroad]);
    m.setPaintProperty("fill", "fill-color", colour as ExpressionSpecification);
    m.setPaintProperty("fill", "fill-opacity", strength as ExpressionSpecification);
    m.setPaintProperty("edge", "line-color", edge as ExpressionSpecification);
    m.setPaintProperty("hover", "line-color", c.pick);
    m.setPaintProperty("pick", "line-color", c.pick);
    m.setFilter("pick", ["==", ["get", "id"], look.selected ?? ""]);
  }

  /** On a wide screen, keep clear of the controls on the left. */
  private padding(all: number) {
    const wide = matchMedia("(min-width: 861px)").matches;
    return { top: all, right: all, bottom: all, left: wide ? 200 + all : all };
  }

  goTo(id: string): void {
    const b = this.bounds.get(id);
    if (!b) return;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.map.fitBounds(b, { padding: this.padding(50), maxZoom: 8.5, animate: !still, duration: 900 });
  }

  whole(): void {
    this.map.fitBounds(GB, { padding: this.padding(16), duration: 600 });
  }

  resize(): void {
    this.map.resize();
  }
}

function extent(g: GeoJSON.Geometry): [number, number, number, number] {
  const b: [number, number, number, number] = [180, 90, -180, -90];
  const walk = (c: any): void => {
    if (typeof c[0] === "number") {
      b[0] = Math.min(b[0], c[0]); b[1] = Math.min(b[1], c[1]);
      b[2] = Math.max(b[2], c[0]); b[3] = Math.max(b[3], c[1]);
    } else c.forEach(walk);
  };
  if ("coordinates" in g) walk(g.coordinates);
  return b;
}
