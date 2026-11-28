import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import type { NewsRegion } from "../api/client";
import { newsCompanies, type NewsCompany } from "../pages/newsCompanies";

type Point = [number, number];
type Polygon = Point[][];
type Land = {
  features: { geometry: { type: "Polygon"; coordinates: Polygon } |
    { type: "MultiPolygon"; coordinates: Polygon[] } }[];
};
type View = { lat: number; lon: number };

const size = 440;
const radius = 210;
const rad = Math.PI / 180;

async function fetchLand() {
  const response = await fetch(`${import.meta.env.BASE_URL}world-land.geojson`);
  if (!response.ok) throw new Error("Globe land data unavailable");
  return response.json() as Promise<Land>;
}

function landMask(land: Land) {
  const canvas = document.createElement("canvas");
  canvas.width = 720;
  canvas.height = 360;
  const ctx = canvas.getContext("2d")!;
  for (const { geometry } of land.features) {
    const polygons = geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates;
    for (const polygon of polygons) {
      ctx.beginPath();
      for (const ring of polygon) {
        ring.forEach(([lon, lat], i) => {
          const x = (lon + 180) * 2;
          const y = (90 - lat) * 2;
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.closePath();
      }
      ctx.fill("evenodd");
    }
  }
  return ctx.getImageData(0, 0, 720, 360).data;
}

function project(point: View, view: View) {
  const delta = (point.lon - view.lon) * rad;
  const latitude = point.lat * rad;
  const tilt = view.lat * rad;
  const x = Math.cos(latitude) * Math.sin(delta);
  const y = Math.cos(tilt) * Math.sin(latitude) - Math.sin(tilt) * Math.cos(latitude) * Math.cos(delta);
  const depth = Math.sin(tilt) * Math.sin(latitude) + Math.cos(tilt) * Math.cos(latitude) * Math.cos(delta);
  return { x: 50 + 100 * radius * x / size, y: 50 - 100 * radius * y / size, depth };
}

function paint(canvas: HTMLCanvasElement, mask: Uint8ClampedArray | undefined, view: View) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const image = ctx.createImageData(size, size);
  const tiltSin = Math.sin(view.lat * rad);
  const tiltCos = Math.cos(view.lat * rad);
  for (let row = 0; row < size; row++) {
    const y = (size / 2 - row) / radius;
    const span = Math.sqrt(Math.max(0, 1 - y * y)) * radius;
    if (span === 0) continue;
    for (let col = Math.ceil(size / 2 - span); col <= size / 2 + span; col++) {
      const x = (col - size / 2) / radius;
      const depth = Math.sqrt(Math.max(0, 1 - x * x - y * y));
      const lat = Math.asin(Math.max(-1, Math.min(1, y * tiltCos + depth * tiltSin))) / rad;
      const lon = ((Math.atan2(x, depth * tiltCos - y * tiltSin) / rad + view.lon + 540) % 360) - 180;
      const mapX = Math.floor((lon + 180) * 2);
      const mapY = Math.min(359, Math.max(0, Math.floor((90 - lat) * 2)));
      const land = (mask?.[(mapY * 720 + mapX) * 4 + 3] ?? 0) / 255;
      const graticule = Math.min((lat + 90) % 30, 30 - (lat + 90) % 30, (lon + 180) % 30, 30 - (lon + 180) % 30);
      const line = graticule < 0.28 ? 14 * depth : 0;
      const light = Math.max(0, depth * 0.8 - x * 0.22 + y * 0.33);
      const i = (row * size + col) * 4;
      image.data[i] = 9 + 11 * light + 20 * land + line;
      image.data[i + 1] = 26 + 26 * light + 64 * land + line;
      image.data[i + 2] = 46 + 37 * light + 68 * land + line;
      image.data[i + 3] = 255;
    }
  }
  ctx.putImageData(image, 0, 0);
}

export function NewsGlobe({ regions, selected, selectedCompany, onSelect, onSelectCompany }: {
  regions: NewsRegion[];
  selected: string;
  selectedCompany?: string;
  onSelect: (id: string) => void;
  onSelectCompany: (company: NewsCompany) => void;
}) {
  const [view, setView] = useState<View>({ lat: 18, lon: 63 });
  const [mode, setMode] = useState<"companies" | "regions">("companies");
  const [openGroup, setOpenGroup] = useState("");
  const canvas = useRef<HTMLCanvasElement>(null);
  const drag = useRef<{ x: number; y: number; view: View }>();
  const mask = useRef<Uint8ClampedArray>();
  const land = useQuery({ queryKey: ["globe-land"], queryFn: fetchLand, staleTime: Infinity });

  useEffect(() => {
    if (land.data) mask.current = landMask(land.data);
  }, [land.data]);
  useEffect(() => {
    if (canvas.current) paint(canvas.current, mask.current, view);
  }, [view, land.data]);

  function focus(region: NewsRegion) {
    setView({ lat: region.lat, lon: region.lon });
    onSelect(region.id);
  }

  function turn(degrees: number) {
    setOpenGroup("");
    setView((current) => ({ ...current, lon: (current.lon + degrees) % 360 }));
  }

  function selectCompany(company: NewsCompany, center = false) {
    setOpenGroup("");
    if (center) setView({ lat: company.lat, lon: company.lon });
    onSelectCompany(company);
  }

  const groups: { x: number; y: number; companies: NewsCompany[] }[] = [];
  if (mode === "companies") {
    for (const company of newsCompanies) {
      const { x, y, depth } = project(company, view);
      if (depth < 0.12) continue;
      const nearby = groups.find((group) => Math.hypot(group.x - x, group.y - y) < 4.4);
      if (nearby) nearby.companies.push(company);
      else groups.push({ x, y, companies: [company] });
    }
  }
  const expanded = groups.find((group) => group.companies[0].ticker === openGroup);

  return (
    <section className="news-map" aria-label="Market news globe">
      <div className="news-map-heading">
        <div>
          <h2>News on the globe</h2>
          <p>Drag to rotate. Select a red pin for headlines.</p>
        </div>
        <div className="news-globe-controls">
          <button type="button" aria-label="Rotate globe west" onClick={() => turn(-45)}>West</button>
          <button type="button" aria-label="Rotate globe east" onClick={() => turn(45)}>East</button>
        </div>
      </div>
      <div className="news-map-options">
        <div className="news-map-modes" role="group" aria-label="Globe pin type">
          <button type="button" aria-pressed={mode === "companies"} onClick={() => setMode("companies")}>Companies</button>
          <button type="button" aria-pressed={mode === "regions"} onClick={() => { setMode("regions"); setOpenGroup(""); }}>Regions</button>
        </div>
        {mode === "companies" && (
          <label className="news-company-select">
            <span className="sr-only">Jump to a company pin</span>
            <select value={selectedCompany ?? ""} onChange={(event) => {
              const company = newsCompanies.find((item) => item.ticker === event.target.value);
              if (company) selectCompany(company, true);
            }}>
              <option value="" disabled>Jump to a company</option>
              {newsCompanies.map((company) => (
                <option key={company.ticker} value={company.ticker}>{company.name} ({company.ticker})</option>
              ))}
            </select>
          </label>
        )}
      </div>
      <div className="news-globe">
        <canvas
          aria-hidden="true"
          ref={canvas}
          width={size}
          height={size}
          onPointerDown={(event) => {
            setOpenGroup("");
            drag.current = { x: event.clientX, y: event.clientY, view };
            event.currentTarget.setPointerCapture(event.pointerId);
          }}
          onPointerMove={(event) => {
            if (!drag.current) return;
            const start = drag.current;
            setView({
              lon: (start.view.lon - (event.clientX - start.x) * 0.42) % 360,
              lat: Math.max(-75, Math.min(75, start.view.lat + (event.clientY - start.y) * 0.42)),
            });
          }}
          onLostPointerCapture={() => { drag.current = undefined; }}
        />
        {mode === "regions" && regions.map((region) => {
          const pin = project(region, view);
          if (pin.depth < 0.12) return null;
          return (
            <button
              key={region.id}
              type="button"
              className="news-pin"
              style={{ left: `${pin.x}%`, top: `${pin.y}%` }}
              aria-label={`${region.name} headlines`}
              aria-pressed={selected === region.id}
              title={region.name}
              onClick={() => onSelect(region.id)}
            >
              <span>{region.name}</span>
            </button>
          );
        })}
        {groups.map(({ x, y, companies }) => {
          const [company] = companies;
          const clustered = companies.length > 1;
          const label = clustered ? companies.map((item) => item.ticker).join(", ") : company.name;
          return (
            <button
              key={company.ticker}
              type="button"
              className={clustered ? "news-pin news-pin-group" : "news-pin news-pin-company"}
              style={{ left: `${x}%`, top: `${y}%` }}
              aria-label={clustered ? `Company pins: ${label}` : `${company.ticker} headlines from ${company.location}`}
              aria-expanded={clustered ? openGroup === company.ticker : undefined}
              aria-pressed={!clustered ? selectedCompany === company.ticker : undefined}
              data-selected={companies.some((item) => item.ticker === selectedCompany)}
              onClick={() => clustered
                ? setOpenGroup(openGroup === company.ticker ? "" : company.ticker)
                : selectCompany(company)}
            >
              {clustered && <b>{companies.length}</b>}
              <span>{label}</span>
            </button>
          );
        })}
      </div>
      {expanded && (
        <div className="news-region-list" aria-label="Choose a company from this pin">
          {expanded.companies.map((company) => (
            <button type="button" key={company.ticker} onClick={() => selectCompany(company)}>
              {company.ticker} · {company.name}
            </button>
          ))}
        </div>
      )}
      {mode === "regions" && <div className="news-region-list" aria-label="Choose a region">
        {regions.map((region) => (
          <button type="button" key={region.id} aria-pressed={selected === region.id} onClick={() => focus(region)}>
            {region.name}
          </button>
        ))}
      </div>}
      {mode === "companies" && !expanded && <p className="news-map-credit">Company locations · Numbered pins group nearby companies.</p>}
      {land.isError && <p className="news-map-credit">Map unavailable. Use the selection controls above.</p>}
      <p className="news-map-credit">Map data by Natural Earth</p>
    </section>
  );
}
