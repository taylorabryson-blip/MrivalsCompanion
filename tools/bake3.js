// Regional and historical maps for World Engine.
// Each map: land from Natural Earth 1:10m, terrain from Natural Earth regions (+ a few hand-placed,
// clearly approximate ranges where no data exists at this scale), owners from modern borders,
// the historical-basemaps 1800 layer, or approximate zones around historical seats of power.
const fs = require("fs");
const { feature } = require("topojson-client");
const c10 = require("./countries-10m.json");
const countries10 = feature(c10, c10.objects.countries).features;
const regions10 = JSON.parse(fs.readFileSync("ne_10m_geography_regions_polys.geojson")).features;
const lakes10 = JSON.parse(fs.readFileSync("ne_10m_lakes.geojson")).features;
const rivers10 = JSON.parse(fs.readFileSync("ne_10m_rivers_lake_centerlines.geojson")).features;
const hist1800 = JSON.parse(fs.readFileSync("hist/world_1800.geojson")).features;

function makeProj(lon0, lat0, lon1, lat1, W){
  const m = lat => 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * lat * Math.PI / 180));
  const K = W / ((lon1 - lon0) * Math.PI / 180), YMAX = m(lat1), H = Math.ceil((YMAX - m(lat0)) * K);
  return { W, H, px:lon => (lon - lon0) / (lon1 - lon0) * W, py:lat => (YMAX - m(lat)) * K };
}
function rasterPolys(P, geom, onTile){
  const { W, H, px, py } = P;
  const polys = geom.type === "Polygon" ? [geom.coordinates] : geom.type === "MultiPolygon" ? geom.coordinates : [];
  for (const poly of polys){
    const rings = poly.map(r => r.map(([lo, la]) => [px(lo), py(la)]));
    let y0 = Infinity, y1 = -Infinity, x0 = Infinity, x1 = -Infinity; rings.forEach(r => r.forEach(p => { y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); }));
    if (x1 < 0 || x0 > W || y1 < 0 || y0 > H) continue;
    for (let j = Math.max(0, Math.floor(y0)); j <= Math.min(H - 1, Math.ceil(y1)); j++){ const yc = j + 0.5, xs = [];
      for (const r of rings) for (let i = 0; i < r.length - 1; i++){ const [ax, ay] = r[i], [bx, by] = r[i + 1]; if ((ay <= yc && by > yc) || (by <= yc && ay > yc)) xs.push(ax + (yc - ay) / (by - ay) * (bx - ax)); }
      xs.sort((a, b) => a - b);
      for (let q = 0; q + 1 < xs.length; q += 2){ const a = Math.max(0, Math.ceil(xs[q] - 0.5)), b = Math.min(W - 1, Math.ceil(xs[q + 1] - 0.5) - 1); for (let i = a; i <= b; i++) onTile(j * W + i); } } } }
const ellipse = (lon, lat, rx, ry, n = 24) => ({ type:"Polygon", coordinates:[Array.from({ length:n + 1 }, (_, i) => { const a = i / n * Math.PI * 2; return [lon + Math.cos(a) * rx, lat + Math.sin(a) * ry]; })] });
function hsh(x, y){ let h = (x * 374761393 + y * 668265263) | 0; h = (h ^ (h >>> 13)) * 1274126177 | 0; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
function vn(x, y){ const ix = Math.floor(x), iy = Math.floor(y), ax = x - ix, ay = y - iy, sx = ax * ax * (3 - 2 * ax), sy = ay * ay * (3 - 2 * ay);
  const a = hsh(ix, iy), b = hsh(ix + 1, iy), c = hsh(ix, iy + 1), d = hsh(ix + 1, iy + 1); return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy; }
const fbm = (x, y) => vn(x, y) * 0.55 + vn(x * 2.1, y * 2.1) * 0.3 + vn(x * 4.3, y * 4.3) * 0.15;
function rle(arr){ const out = []; const vint = n => { do { let b = n & 127; n >>>= 7; if (n) b |= 128; out.push(b); } while (n); };
  for (let t = 0; t < arr.length;){ const v = arr[t]; let r = 1; while (t + r < arr.length && arr[t + r] === v) r++; vint(v); vint(r); t += r; }
  return Buffer.from(out).toString("base64"); }

function bake(cfg){
  const [lon0, lat0, lon1, lat1] = cfg.bbox, P = makeProj(lon0, lat0, lon1, lat1, cfg.W), { W, H, px, py } = P, N = W * H;
  const land = new Uint8Array(N), modern = new Int16Array(N).fill(-1);
  countries10.forEach((f, k) => rasterPolys(P, f.geometry, t => { land[t] = 1; modern[t] = k; }));
  (cfg.extraLand || []).forEach(g => rasterPolys(P, g, t => { land[t] = 1; }));
  lakes10.forEach(f => { if (cfg.skipLakes) return; rasterPolys(P, f.geometry, t => { land[t] = 0; }); });
  (cfg.extraWater || []).forEach(g => rasterPolys(P, g, t => { land[t] = 0; }));
  (cfg.reLand || []).forEach(g => rasterPolys(P, g, t => { land[t] = 1; }));
  // terrain
  const terr = new Uint8Array(N), TYPE = { "Range/mtn":1, "Foothills":2, "Plateau":2, "Desert":3, "Tundra":4 }, prio = [0, 5, 3, 2, 1];
  regions10.forEach(f => { let k = TYPE[f.properties.FEATURECLA]; if (!k) return; if (cfg.noPlateau && f.properties.FEATURECLA === "Plateau") return;
    rasterPolys(P, f.geometry, t => { if (land[t] && prio[k] >= prio[terr[t]]) terr[t] = k; }); });
  (cfg.ranges || []).forEach(([kind, g]) => rasterPolys(P, g, t => { if (land[t] && prio[kind] >= prio[terr[t]]) terr[t] = kind; }));
  const river = new Uint8Array(N);
  rivers10.forEach(f => { const sr = f.properties.scalerank ?? 9; if (sr > (cfg.riverRank || 7)) return;
    const lines = f.geometry.type === "LineString" ? [f.geometry.coordinates] : f.geometry.type === "MultiLineString" ? f.geometry.coordinates : [];
    for (const l of lines) for (let i = 0; i < l.length - 1; i++){ const x0 = px(l[i][0]), y0 = py(l[i][1]), x1 = px(l[i + 1][0]), y1 = py(l[i + 1][1]), n = Math.ceil(Math.hypot(x1 - x0, y1 - y0) * 2) + 1;
      for (let k = 0; k <= n; k++){ const x = Math.floor(x0 + (x1 - x0) * k / n), y = Math.floor(y0 + (y1 - y0) * k / n); if (x < 0 || y < 0 || x >= W || y >= H) continue; const t = y * W + x; if (land[t]) river[t] = 1; } } });
  // owners
  const owner = new Uint16Array(N), names = [], idx = new Map();
  const fid = name => { if (!idx.has(name)){ idx.set(name, names.length); names.push(name); } return idx.get(name) + 1; };
  if (cfg.owners === "modern"){
    for (let t = 0; t < N; t++) if (land[t] && modern[t] >= 0){ const nm = countries10[modern[t]].properties.name; owner[t] = fid(cfg.rename && cfg.rename[nm] || nm); }
  } else if (cfg.owners === "hist"){
    hist1800.forEach(f => { const nm = f.properties.NAME; if (!nm || !f.geometry) return; const to = cfg.histMap(nm, f.properties.SUBJECTO); if (!to) return; const v = fid(to); rasterPolys(P, f.geometry, t => { if (land[t]) owner[t] = v; }); });
  }
  if (cfg.zones){   // approximate zones grown from historical seats of power
    for (const z of cfg.zones){ fid(z.name); }
    const seeds = cfg.zones.flatMap(z => z.at.map(([la, lo]) => ({ v:idx.get(z.name) + 1, x:px(lo), y:py(la), w:z.weight || 1, r:z.radius ? z.radius / ((lon1 - lon0) / W) : Infinity, only:z.only })));
    for (let t = 0; t < N; t++){ if (!land[t]) continue; if (cfg.zonesOnlyWhere && !cfg.zonesOnlyWhere(modern[t] >= 0 ? countries10[modern[t]].properties.name : "")) continue;
      const x0_ = t % W + 0.5, y0_ = ((t / W) | 0) + 0.5, wa = W / 40, x = x0_ + wa * (fbm(x0_ / 60, y0_ / 60) - 0.5) * 2, y = y0_ + wa * (fbm(x0_ / 60 + 7.3, y0_ / 60 + 3.1) - 0.5) * 2, here = modern[t] >= 0 ? countries10[modern[t]].properties.name : ""; let best = 0, bd = Infinity;
      for (const s of seeds){ if (s.only && s.only !== here) continue; const d = Math.hypot(s.x - x, s.y - y); if (d > s.r) continue; const dd = d / s.w; if (dd < bd){ bd = dd; best = s.v; } }
      if (best) owner[t] = best; } }
  if (cfg.fillGaps){   // coastline mismatches between datasets: give unclaimed coast slivers to the nearest owner
    const q = []; for (let t = 0; t < N; t++) if (owner[t]) q.push(t); let h = 0, dist = new Uint8Array(N);
    while (h < q.length){ const t = q[h++]; if (dist[t] >= cfg.fillGaps) continue; const x = t % W;
      for (const n of [x > 0 ? t - 1 : -1, x < W - 1 ? t + 1 : -1, t - W, t + W]){ if (n < 0 || n >= N || !land[n] || owner[n]) continue; owner[n] = owner[t]; dist[n] = dist[t] + 1; q.push(n); } } }
  const grid = new Uint16Array(N); for (let t = 0; t < N; t++) grid[t] = land[t] ? (owner[t] || 0xFFFF) : 0;
  const counts = new Uint32Array(names.length + 1); for (let t = 0; t < N; t++) if (owner[t] && land[t]) counts[owner[t]]++;
  // grid value: 0 water, 65535 unclaimed land, k = faction k
  const out = { id:cfg.id, W, H, lon0, lon1, lat0, lat1, rle:rle(grid), terr:rle(terr), river:rle(river), countries:names.map((n, i) => [n, "", counts[i + 1]]) };
  fs.writeFileSync("maps/" + cfg.id + ".js", "MAPS[" + JSON.stringify(cfg.id) + "]=" + JSON.stringify(out) + ";\n");
  const landN = land.reduce((a, b) => a + b, 0), tc = [0, 0, 0, 0, 0]; for (let t = 0; t < N; t++) if (land[t]) tc[terr[t]]++;
  console.log(cfg.id, { W, H, land:landN, factions:names.length, kb:(fs.statSync("maps/" + cfg.id + ".js").size / 1024).toFixed(0), terrain:tc, top:names.map((n, i) => [n, counts[i + 1]]).sort((a, b) => b[1] - a[1]).slice(0, 8) });
  // preview
  const sharp = require("/opt/npm-tools/node_modules/sharp"), px3 = Buffer.alloc(N * 3);
  for (let t = 0; t < N; t++){ let c = [15, 30, 50]; if (land[t]){ const v = owner[t]; c = v ? [(v * 97) % 180 + 60, (v * 57) % 180 + 60, (v * 31) % 180 + 60] : [120, 120, 120]; if (terr[t] === 1) c = c.map(z => z * 0.6); if (river[t]) c = [70, 140, 220]; } px3[t * 3] = c[0]; px3[t * 3 + 1] = c[1]; px3[t * 3 + 2] = c[2]; }
  return sharp(px3, { raw:{ width:W, height:H, channels:3 } }).png().toFile("maps/" + cfg.id + ".png");
}
fs.mkdirSync("maps", { recursive:true });
// ---------- Thirteen Colonies, April 1775 (zones approximate) ----------
Promise.resolve()
.then(() => bake({ id:"colonies1775", bbox:[-92, 24.5, -64, 49], W:1000, owners:"none", riverRank:6, fillGaps:0,
  ranges:[[1, ellipse(-81.5, 37.3, 2.2, 3.2)], [2, ellipse(-77.5, 40.6, 1.6, 1.2)], [1, ellipse(-71.4, 44.2, 0.8, 0.5)], [2, ellipse(-73.3, 43.5, 1.0, 1.0)]],
  zones:[ { name:"Patriots of Massachusetts", at:[[42.45, -71.3]], radius:0.25, weight:5 },
          { name:"British Colonies", at:[[42.36, -71.06], [43.3, -70.6], [41.8, -72.6], [41.5, -71.4], [40.71, -74.0], [42.65, -73.75], [43.1, -75.2], [39.95, -75.16], [40.3, -76.9], [39.29, -76.6], [38.9, -75.5], [37.27, -76.7], [37.5, -78.6], [35.8, -78.6], [35.2, -80.8], [34.2, -77.9], [32.78, -79.93], [34.0, -81.0], [32.08, -81.09], [33.4, -82.0], [44.3, -69.8]], radius:3.2 },
          { name:"Province of Quebec", at:[[46.81, -71.21], [45.5, -73.57], [47.5, -70.0], [46.3, -72.5], [48.4, -68.5]], radius:4, weight:0.9 },
          { name:"Nova Scotia", at:[[44.65, -63.57], [45.95, -66.65], [46.2, -64.8]], radius:3 },
          { name:"British Florida", at:[[29.9, -81.3], [30.42, -87.22], [28.0, -81.8], [26.5, -81.5], [30.5, -84.3]], radius:3 },
          { name:"Haudenosaunee Confederacy", at:[[42.9, -76.6], [42.5, -78.5], [43.2, -75.5]], radius:2.2, weight:1.25 },
          { name:"Shawnee and Lenape", at:[[39.6, -83.0], [40.6, -81.5], [38.3, -84.5]], radius:3, weight:1.1 },
          { name:"Cherokee Nation", at:[[35.4, -84.3], [34.6, -83.9], [36.0, -85.5]], radius:2.6, weight:1.1 },
          { name:"Muscogee Creek", at:[[32.5, -85.6], [33.6, -86.5], [31.5, -86.0]], radius:3, weight:1.05 },
          { name:"Chickasaw and Choctaw", at:[[34.3, -88.7], [32.6, -89.3]], radius:3 },
          { name:"Spanish Louisiana", at:[[29.95, -90.07], [38.63, -90.2], [33.0, -91.5], [35.5, -91.0], [31.0, -92.0], [41.6, -91.0], [44.0, -91.5]], radius:5, weight:0.9 },
          { name:"Western Lakes Nations", at:[[44.5, -88.0], [42.3, -88.0], [45.8, -84.7], [43.0, -85.5], [46.6, -90.0]], radius:4 },
          { name:"Spanish Cuba", at:[[23.13, -82.38], [22.0, -79.0]], radius:4 } ] }))
// ---------- New Spain, September 1810 (zones approximate) ----------
.then(() => bake({ id:"mexico1810", bbox:[-108, 15.4, -94, 24.6], W:1000, owners:"none", riverRank:7, noPlateau:true,
  ranges:[[1, ellipse(-104.8, 22.5, 1.0, 2.8)], [1, ellipse(-97.8, 18.5, 0.9, 1.0)], [1, ellipse(-99.6, 17.4, 2.0, 0.6)], [1, ellipse(-96.6, 17.0, 1.0, 0.6)], [2, ellipse(-101.0, 20.6, 1.4, 0.8)], [2, ellipse(-99.6, 23.0, 1.0, 1.4)]],
  zones:[ { name:"Insurgents of the Bajío", at:[[21.16, -100.93]], radius:0.12, weight:5 },
          { name:"Viceroyalty of New Spain", at:[[19.43, -99.13], [21.02, -101.26], [20.67, -103.35], [21.88, -102.3], [22.15, -100.98], [19.7, -101.19], [19.04, -98.2], [17.06, -96.72], [16.86, -99.89], [19.18, -96.13], [22.77, -102.58], [23.7, -103.5], [20.6, -100.39], [18.5, -100.5], [17.5, -98.5], [20.5, -97.4], [23.0, -97.8], [22.3, -105.0], [24.0, -106.0], [16.0, -97.0], [18.0, -94.8]], weight:1 },
          { name:"Captaincy of Guatemala", at:[[16.75, -93.1], [15.8, -95.0]], radius:2.5, weight:1.2 } ] }))
