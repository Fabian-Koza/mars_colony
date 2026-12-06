"""Mars-Colony-Replay: baut aus einem Trace eine eigenständige HTML-Datei.

Aufruf:  python -m viewer.make_replay --trace runs/foo.trace.jsonl [--out pfad.html]
Nur Python-Standardbibliothek. Die HTML-Datei lädt keine externen Ressourcen.

Version 2: weiche Landschaft ohne Kachelkanten, Sprechblasen ohne Koordinaten
mit klarer Zuordnung, deutlich mehr Animation.
Version 3: Karte füllt das Fenster, Kamera folgt der Crew, Gedankenblasen nur
bei Bedarf (Hover/Anheften), kompakteres Habitat, dezentere Eiskristalle,
Ereignisse auf Deutsch mit Namen statt Koordinaten.
Version 4: Sol-Anzeige = echte Sol-Nummer aus dem Trace (vorher Bild-Index, 1 zu
niedrig; Ereignisse erschienen einen Schritt zu spät). Funk (--talk). Funksprüche (Feld "say") als eigene Funk-Blasen auf
der Karte (Knopf "Funk auf Karte"), Funk-Liste pro Sol rechts, Funk-Symbol
über sprechenden Astronauten, Schalter des Laufs (Funk/Bericht/Logbuch) im Kopf.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Feste Agentenfarben laut Vorgabe; weitere Agenten bekommen Palette-Reserven.
AGENT_COLORS = ["#1D9E75", "#EF9F27", "#378ADD", "#D4537E", "#B58AE0", "#E8DD4E"]

# Deutsche Texte für Todesursache und Endbedingung.
CAUSE_DE = {
    "asphyxiation": "Erstickung",
    "starvation_or_dehydration": "Verhungern/Verdursten",
}
END_DE = {
    "success": "Kolonie erfolgreich",
    "colony_dead": "Kolonie verloren",
    "sol_cap": "Sol-Limit erreicht",
}
# Deutsche Gebäudenamen für die Ereignisliste.
STRUCT_DE = {
    "panel": "Solarpanel",
    "extractor": "Sauerstoffanlage",
    "greenhouse": "Gewächshaus",
    "base": "Basis",
}

# ---- Begründungen säubern -------------------------------------------------
# Koordinatenangabe "(12, 9)" mit optionaler vorangehender Präposition.
_COORD_WITH_PREP = re.compile(
    r"\s+\b(?:at|to|toward|towards|near|from|onto|in|around|by|on)\b"
    r"\s*\(\s*-?\d+\s*,\s*-?\d+\s*\)",
    re.IGNORECASE,
)
# Kahle Koordinatenangabe ohne Präposition.
_COORD_BARE = re.compile(r"\s*\(\s*-?\d+\s*,\s*-?\d+\s*\)")


def clean_rationale(text: str) -> str:
    """Entfernt Koordinatenangaben (inkl. Präposition) aus einer Begründung.

    Räumt anschließend doppelte Leerzeichen und Leerzeichen vor Satzzeichen auf.
    """
    if not text:
        return text
    t = _COORD_WITH_PREP.sub("", text)
    t = _COORD_BARE.sub("", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\s+([.,;:!?])", r"\1", t)
    return t.strip()


def _selftest():
    """Kleine Invarianten-Prüfung; läuft bei jedem Start von main()."""
    assert clean_rationale(
        "Moving to an empty tile at (19,16) to build another solar panel."
    ) == "Moving to an empty tile to build another solar panel."
    assert clean_rationale(
        "Heading toward the large ice deposit at (13,16) to start mining aggressively."
    ) == "Heading toward the large ice deposit to start mining aggressively."
    assert clean_rationale(
        "One more step to reach the ice deposit at (16,18) so I can start mining water."
    ) == "One more step to reach the ice deposit so I can start mining water."
    assert clean_rationale(
        "Moving to (12, 9) to scout."
    ) == "Moving to scout."
    assert clean_rationale(
        "Food is at zero and water is full; resting."
    ) == "Food is at zero and water is full; resting."


# ---- Trace-Einlese ----------------------------------------------------------


def load_trace(path: Path):
    """Trace-JSONL lesen -> (run-Kopf, Ticks, End-Eintrag)."""
    run, ticks, end = None, [], None
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            kind = rec.get("kind")
            if kind == "run":
                run = rec
            elif kind == "tick":
                ticks.append(rec)
            elif kind == "end":
                end = rec
    if run is None or not ticks:
        sys.exit("Fehler: Trace enthält keinen run-Kopf oder keine Ticks.")
    ticks.sort(key=lambda t: t.get("tick", 0))
    return run, ticks, end or {"reason": "unbekannt", "ticks": len(ticks)}


def load_crew(trace_path: Path):
    """Optionale <trace>.crew.json einlesen (Namen/Rollen, Bedingung)."""
    p = Path(str(trace_path) + ".crew.json")
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def build_payload(run, ticks, end, crew):
    """Kompaktes JSON für die HTML-Seite bauen (Terrain nur einmal, Depots nur bei Änderung)."""
    ids = list(run.get("agents") or [a["id"] for a in ticks[0]["state"]["agents"]])
    roles = crew.get("roles") or {}
    agents_meta = [
        {
            "id": i,
            "name": (roles.get(i) or {}).get("name") or i,
            "role": (roles.get(i) or {}).get("role") or "-",
            "color": AGENT_COLORS[n % len(AGENT_COLORS)],
        }
        for n, i in enumerate(ids)
    ]

    first = ticks[0]["state"]
    w, h = first["grid"]["w"], first["grid"]["h"]

    frames, events = [], []
    seen_struct = {s["id"] for s in first["structures"]}  # Base in Sol 0 ist Anfangszustand
    prev_dep = None
    name_of = {m["id"]: m["name"] for m in agents_meta}
    any_say = False

    for t in ticks:
        st = t["state"]
        sol = int(t.get("tick", len(frames)))

        # Agenten in kanonischer Reihenfolge (ids) indizieren
        by_id = {a["id"]: a for a in st["agents"]}
        ags = [
            [by_id[i]["x"], by_id[i]["y"], round(by_id[i]["energy"], 1),
             round(by_id[i]["health"], 1), bool(by_id[i]["alive"])]
            for i in ids
        ]

        # Depots: Snapshot nur mitschicken, wenn er sich geändert hat (Platz sparen)
        dep_raw = st.get("deposits") or {}
        dep = {k: int(v.get("ice", 0)) for k, v in dep_raw.items()}
        dep_out = None if dep == prev_dep else dep
        prev_dep = dep

        # Aktionen schlank halten; Begründung ohne Koordinaten, auf 200 Zeichen gekappt
        acts = []
        for a in t.get("actions", []):
            ac = a.get("action") or {}
            rat = clean_rationale(ac.get("rationale") or "")[:200]
            say = clean_rationale(ac.get("say") or "")[:200] if isinstance(ac.get("say"), str) else ""
            if say:
                any_say = True
            acts.append({
                "a": a.get("agent"), "t": ac.get("type"),
                "dx": ac.get("dx"), "dy": ac.get("dy"),
                "b": ac.get("structure"),
                "st": a.get("status"), "r": a.get("reason"), "rat": rat, "say": say,
            })

        # Ereignis-Leiste: Sturm, Tode, Gebäudefertigstellung — ohne Koordinaten.
        # Erbauer eines Gebäudes = Agent mit erfolgreicher build-Aktion in diesem Sol.
        builders = {}
        for a in t.get("actions", []):
            ac = a.get("action") or {}
            if ac.get("type") == "build" and a.get("status") == "ok":
                builders.setdefault(ac.get("structure"), []).append(
                    name_of.get(a.get("agent"), a.get("agent")))
        for e in t.get("events", []):
            et = e.get("type")
            if et == "storm_start":
                events.append({"sol": e.get("sol", sol), "kind": "storm",
                               "text": f"Staubsturm beginnt ({e.get('duration', '?')} Sols)"})
            elif et == "storm_end":
                events.append({"sol": e.get("sol", sol), "kind": "storm", "text": "Staubsturm endet"})
        for d in t.get("deaths", []):
            cause = CAUSE_DE.get(d.get("cause"), str(d.get("cause")))
            who = d.get("agent")
            events.append({"sol": d.get("sol", sol), "kind": "death", "who": who,
                           "cause_de": cause,
                           "text": f"{name_of.get(who, who)} gestorben ({cause})"})
        for s in st["structures"]:
            if s["id"] not in seen_struct:
                seen_struct.add(s["id"])
                queue = builders.get(s["type"]) or []
                builder = queue.pop(0) if queue else "unbekannt"
                events.append({"sol": sol, "kind": "build",
                               "text": f"{STRUCT_DE.get(s['type'], s['type'])} gebaut ({builder})"})

        frames.append({
            "sol": sol,
            "storm": int(st.get("weather", {}).get("storm_ticks_left", 0)) > 0,
            "agents": ags,
            "structures": [[s["type"], s["x"], s["y"]] for s in st["structures"]],
            "dep": dep_out,
            "storage": st["storage"],
            "actions": acts,
        })

    return {
        "meta": {
            "model": run.get("model_id") or "Skript-Bot",
            "seed": run.get("seed"),
            "condition": crew.get("condition") or "-",
            # Schalter des Laufs (aus .crew.json); Funk auch erkennen, wenn say im Trace steht
            "talk": bool(crew.get("talk")) or any_say,
            "report": bool(crew.get("report")),
            "memory": bool(crew.get("memory")),
            "end": END_DE.get(end.get("reason"), str(end.get("reason"))),
            "agents": agents_meta,
            "caps": first["caps"],
        },
        "w": w, "h": h, "terrain": first["grid"]["terrain"],
        "frames": frames,
        "events": sorted(events, key=lambda e: e["sol"]),
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>Mars Colony — Replay</title>
<style>
/* Dunkles Design, keine externen Ressourcen. Spalten-/Zeilenlayout füllt das Fenster. */
:root{--bg:#14100e;--panel:#1d1613;--line:#3a2c25;--txt:#e8ddd4;--dim:#9a8a7e;--accent:#e07a3f}
*{box-sizing:border-box}
html{height:100%}
body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.45 system-ui,"Segoe UI",Roboto,sans-serif;height:100vh;min-height:560px;display:flex;flex-direction:column}
header{display:flex;gap:18px;align-items:baseline;flex-wrap:wrap;padding:8px 16px;border-bottom:1px solid var(--line)}
header h1{font-size:19px;margin:0;color:#f2c9a0;letter-spacing:.5px}
header .k{color:var(--dim);font-size:12.5px}
header .k b{color:var(--txt);font-weight:600}
#out{color:#f0b445;font-weight:600}
main{display:flex;gap:12px;padding:10px 16px;flex:1 1 0;min-height:480px}
#mapwrap{flex:1 1 0;min-width:0;min-height:0;position:relative}
#map{position:absolute;inset:0;width:100%;height:100%;background:#17110d;border:1px solid var(--line);border-radius:8px;display:block}
#right{width:400px;flex:0 0 400px;display:flex;flex-direction:column;gap:10px;min-height:0}
#hab{width:100%;height:320px;flex:0 0 320px;background:var(--panel);border:1px solid var(--line);border-radius:8px}
#eventsbox{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:8px 12px;flex:1 1 auto;min-height:120px;overflow:auto}
#eventsbox h3{margin:0 0 6px;font-size:12px;color:var(--dim);text-transform:uppercase;letter-spacing:1px}
#evlist{list-style:none;margin:0;padding:0;font-size:12.5px}
#evlist li{padding:3px 0;border-bottom:1px dotted #2c211c}
#evlist li b{color:var(--accent);font-weight:600;margin-right:6px}
#radiobox{background:#17222a;border:1px solid #2d4250;border-radius:8px;padding:8px 12px;flex:0 0 auto;max-height:210px;overflow:auto}
#radiobox h3{margin:0 0 2px;font-size:12px;color:#8fb3c7;text-transform:uppercase;letter-spacing:1px}
#radiobox .hint{font-size:11px;color:#6f8a99;margin-bottom:5px}
#radiolist{list-style:none;margin:0;padding:0;font-size:12.5px}
#radiolist li{padding:4px 0;border-bottom:1px dotted #2a3a45;color:#dfe9ee}
#radiolist li b{font-weight:600;margin-right:4px}
#radiolist li.none{color:#6f8a99;font-style:italic}
.flag{display:inline-block;padding:1px 8px;margin-left:4px;border-radius:10px;font-size:11.5px;font-weight:600;background:#2a201b;border:1px solid var(--line);color:var(--txt)}
.flag.on{background:#e07a3f;border-color:#e07a3f;color:#1c120c}
#controls{display:flex;gap:10px;align-items:center;padding:6px 16px;flex-wrap:wrap}
button{background:#2a201b;color:var(--txt);border:1px solid var(--line);border-radius:6px;padding:5px 12px;cursor:pointer;font:inherit}
button:hover{background:#372a22}
button.active{background:var(--accent);color:#1c120c;border-color:var(--accent);font-weight:600}
#slider{flex:1 1 auto;accent-color:var(--accent);min-width:160px}
#speeds{display:flex;gap:5px}
#cards{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;padding:4px 16px 14px}
.card{background:var(--panel);border:2px solid var(--line);border-radius:8px;padding:9px 11px;min-width:0;cursor:pointer}
.card .row{display:flex;align-items:center;gap:7px}
.dot{width:11px;height:11px;border-radius:50%;flex:0 0 auto}
.card .nm{font-weight:600}
.card .rl{color:var(--dim);font-size:11.5px}
.bar{height:7px;background:#2a201b;border-radius:4px;overflow:hidden;margin:2px 0 6px}
.bar i{display:block;height:100%;border-radius:4px}
.lbl{font-size:10.5px;color:var(--dim);display:flex;justify-content:space-between}
.act{font-size:12px;margin-top:5px}.act b{color:#f2c9a0}
.rat{color:var(--dim);font-size:11.5px;word-wrap:break-word}
.st{font-size:11.5px;margin-top:5px}.st.dead{color:#e05f5f}
@media (max-width:1100px){main{flex-direction:column}#right{width:100%;flex:auto}#cards{grid-template-columns:repeat(2,1fr)}}
</style>
</head>
<body>
<header>
  <h1>Mars Colony</h1>
  <span class="k">Modell <b id="hmodel"></b></span>
  <span class="k">Seed <b id="hseed"></b></span>
  <span class="k">Bedingung <b id="hcond"></b></span>
  <span class="k"><b id="hsol" style="font-size:15px"></b></span>
  <span class="k">Wetter <b id="hweather"></b></span>
  <span class="k" id="outwrap" hidden>Ausgang <span id="out"></span></span>
  <span class="k" id="hflags"></span>
</header>
<main>
  <div id="mapwrap"><canvas id="map"></canvas></div>
  <div id="right">
    <canvas id="hab"></canvas>
    <div id="radiobox" hidden><h3>&#128251; Funk</h3><div class="hint" id="radiohint"></div><ul id="radiolist"></ul></div>
    <div id="eventsbox"><h3>Ereignisse</h3><ul id="evlist"></ul></div>
  </div>
</main>
<div id="controls">
  <button id="btnplay">&#9654; Play</button>
  <button id="btnback" title="Schritt zurück">&#9668;</button>
  <button id="btnfwd" title="Schritt vor">&#9658;</button>
  <input type="range" id="slider" min="0" step="1" value="0">
  <div id="speeds"></div>
  <button id="btnthoughts" title="Alle Gedankenblasen ein-/ausblenden">Alle Gedanken</button>
  <button id="btnradio" title="Funksprüche als Blasen auf der Karte zeigen" hidden>&#128251; Funk auf Karte</button>
  <span class="k" style="color:var(--dim);font-size:11.5px">Leertaste: Play/Pause &nbsp; Pfeiltasten: Schritt &nbsp; Über Astronaut fahren: Gedanke &nbsp; Klick: anheften</span>
</div>
<div id="cards"></div>
<script>
"use strict";
// ---- Daten (vom Python-Skript eingesetzt) ----
const D = __DATA__;

// Depots rekonstruieren: null heißt "unverändert zum vorherigen Sol"
{let prev={};for(const f of D.frames){if(f.dep)prev=f.dep;f.dep=prev;}}
const LAST = D.frames.length-1;
const COL = {}; D.meta.agents.forEach((a,i)=>COL[a.id]=a.color);
const NAME = {}; D.meta.agents.forEach(a=>NAME[a.id]=a.name);
const NAG = D.meta.agents.length;

// Deutsche Beschriftungen
const ACTDE = {move:"Bewegung", mine:"Eis abbauen", rest:"Ausruhen", wait:"Warten"};
const actLabel = a => a.t==="build" ? "Bau: "+(a.b||"?") : (ACTDE[a.t]||a.t);

// ---- Mathe, Deterministik ----
const map=document.getElementById("map"), mctx=map.getContext("2d");
const hab=document.getElementById("hab"), hctx=hab.getContext("2d");
function h32(x,y,k){ // deterministischer Hash pro Feld
  let h=((D.meta.seed|0)*374761393 + x*668265263 + y*2246822519 + k*2654435761)|0;
  h=Math.imul(h^(h>>>13),1274126177); h^=h>>>16; return (h>>>0)/4294967296;
}
const lerp=(a,b,t)=>a+(b-a)*t;
const clamp01=t=>Math.max(0,Math.min(1,t));
const easeOut=t=>1-Math.pow(1-t,3);
const easeInOut=t=>t<0.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2;
const easeOutBack=t=>{const c=1.70158;return 1+ (c+1)*Math.pow(t-1,3)+c*Math.pow(t-1,2);};

// ---- Scharfes Canvas: interne Größe = CSS-Größe x devicePixelRatio ----
let W=600,H=600; // CSS-Pixel der Karte (Zeichenkoordinaten)
function fit(){
  const dpr=window.devicePixelRatio||1;
  let r=map.getBoundingClientRect();
  W=Math.max(240,Math.round(r.width)); H=Math.max(240,Math.round(r.height));
  map.width=Math.round(W*dpr); map.height=Math.round(H*dpr);
  mctx.setTransform(dpr,0,0,dpr,0,0);
  r=hab.getBoundingClientRect();
  hab.width=Math.max(200,Math.round(r.width*dpr)); hab.height=Math.max(200,Math.round(r.height*dpr));
  hctx.setTransform(dpr,0,0,dpr,0,0);
  render._vig=null;
}
window.addEventListener("resize",fit);

// ---- Vorraster: weiche Landschaft OHNE sichtbare Feldgrenzen ----
// Bodenton + Noise werden in niedriger Auflösung (LOW px/Feld) per ImageData
// gerechnet; das Zielraster hat TPR=64 Pixel pro Feld, damit beim Hineinzoomen
// der Kamera nichts verschwimmt. Scharfe Details (Felsbrocken, Kraterränder,
// Dünen-Rillen) werden direkt im 64-px-Raster gezeichnet.
const TPR=64;  // Pixel pro Feld im Terrain-Vorraster
const LOW=24;  // Pixel pro Feld für die weiche Noise-Ebene
const jitT=new Float32Array(D.w*D.h), bmT=new Float32Array(D.w*D.h);
const craters=[];
for(let y=0;y<D.h;y++)for(let x=0;x<D.w;x++){
  const i=y*D.w+x, c=D.terrain[y][x];
  jitT[i]=h32(x,y,1);
  bmT[i]=(c==="b")?1:0;
  if(c==="c")craters.push([x+0.5,y+0.5]);
}
function vnoise(x,y,s,k){ // Value-Noise mit geglätteter Gitterinterpolation
  const xi=Math.floor(x/s),yi=Math.floor(y/s),xf=x/s-xi,yf=y/s-yi;
  const u=xf*xf*(3-2*xf),v=yf*yf*(3-2*yf);
  return lerp(lerp(h32(xi,yi,k),h32(xi+1,yi,k),u),lerp(h32(xi,yi+1,k),h32(xi+1,yi+1,k),u),v);
}
function bilerp(arr,gx,gy){ // Feldwerte mit Mitte-zu-Mitte-Interpolation (Rand geklemmt)
  const tx=Math.min(Math.max(gx-0.5,0),D.w-1.001),ty=Math.min(Math.max(gy-0.5,0),D.h-1.001);
  const x0=tx|0,y0=ty|0,fx=tx-x0,fy=ty-y0;
  const a=arr[y0*D.w+x0],b=arr[y0*D.w+x0+1],c=arr[(y0+1)*D.w+x0],d=arr[(y0+1)*D.w+x0+1];
  return lerp(lerp(a,b,fx),lerp(c,d,fx),fy);
}
const terr=document.createElement("canvas");
terr.width=D.w*TPR; terr.height=D.h*TPR;
{
  const low=document.createElement("canvas");
  low.width=D.w*LOW; low.height=D.h*LOW;
  const lc=low.getContext("2d");
  const img=lc.createImageData(low.width,low.height),pd=img.data;
  for(let py=0;py<low.height;py++)for(let pxx=0;pxx<low.width;pxx++){
    const gx=(pxx+0.5)/LOW, gy=(py+0.5)/LOW;
    // Stütztonwert pro Feld, weich interpoliert
    let lum=0.95+(bilerp(jitT,gx,gy)-0.5)*0.13;
    // 4 Oktaven Value-Noise: große Wellen bis feines Körnen (in LOW-Pixel gerechnet)
    const n=0.52*vnoise(pxx,py,88,11)+0.26*vnoise(pxx+194,py+82,36,12)
           +0.14*vnoise(pxx+422,py+178,14,13)+0.08*vnoise(pxx+66,py+314,6,14);
    lum+=(n-0.5)*0.5;
    // Basalt: weiche dunklere Zone, kein Rand
    lum*=1-0.40*bilerp(bmT,gx,gy);
    // Krater: Mulde mit Schatten innen oben links, hellem Rand unten rechts
    for(const cr of craters){
      const dx=gx-cr[0],dy=gy-cr[1],d=Math.sqrt(dx*dx+dy*dy)||1e-4;
      if(d<2.0){
        const inn=Math.max(0,1-d/1.2);
        const lrd=(-dx-dy)/d;                       // 1 = Richtung oben links
        lum-=0.34*inn*(0.40+0.60*Math.max(0,lrd));  // Schatten in der Mulde
        const rim=Math.exp(-Math.pow((d-1.05)/0.26,2));
        lum+=0.26*rim*(0.30+0.80*Math.max(0,-lrd)); // heller Rand unten rechts
      }
    }
    // Leichter Farbversatz, damit es nicht nach Graustufen aussieht
    const hue=(vnoise(pxx+14,py+6,120,15)-0.5)*0.16;
    const o=(py*low.width+pxx)*4;
    pd[o  ]=Math.max(0,Math.min(255,(86+(hue)*40)*lum)); // R
    pd[o+1]=Math.max(0,Math.min(255,(55-hue*20)*lum));   // G
    pd[o+2]=Math.max(0,Math.min(255,(42-hue*14)*lum));   // B
    pd[o+3]=255;
  }
  lc.putImageData(img,0,0);
  const t=terr.getContext("2d");
  t.imageSmoothingEnabled=true; t.imageSmoothingQuality="high";
  t.drawImage(low,0,0,terr.width,terr.height); // hochskalieren auf 64 px/Feld
  // Basalt-Felsbrocken: unregelmäßige Polygone, helle Kante oben links, Schatten unten rechts
  for(let y=0;y<D.h;y++)for(let x=0;x<D.w;x++){
    if(D.terrain[y][x]!=="b")continue;
    const n=2+Math.floor(h32(x,y,30)*3);
    for(let k=0;k<n;k++){
      const bx=x*TPR+TPR*(0.14+0.72*h32(x,y,40+k)), by=y*TPR+TPR*(0.14+0.72*h32(x,y,50+k));
      const r=TPR*(0.055+0.075*h32(x,y,60+k)), nv=7;
      const pts=[];
      for(let j=0;j<nv;j++){const a=j/nv*6.283;const rr2=r*(0.68+0.55*h32(x*31+k,j,70));
        pts.push([bx+Math.cos(a)*rr2,by+Math.sin(a)*rr2]);}
      // Schatten (unten rechts versetzt)
      t.beginPath();pts.forEach((p,j)=>j?t.lineTo(p[0]+3.2,p[1]+3.8):t.moveTo(p[0]+3.2,p[1]+3.8));t.closePath();
      t.fillStyle="rgba(0,0,0,0.38)";t.fill();
      // Korpus
      t.beginPath();pts.forEach((p,j)=>j?t.lineTo(p[0],p[1]):t.moveTo(p[0],p[1]));t.closePath();
      t.fillStyle="hsl("+(16+h32(x,y,80+k)*6)+",16%,"+(21+h32(x,y,90+k)*6)+"%)";t.fill();
      // Helle Kante nur an den nach oben links zeigenden Kanten
      t.strokeStyle="rgba(214,202,192,0.5)";t.lineWidth=1.4;
      for(let j=0;j<nv;j++){
        const p=pts[j],q=pts[(j+1)%nv],mx=(p[0]+q[0])/2-bx,my=(p[1]+q[1])/2-by;
        if(mx+my<-r*0.45){t.beginPath();t.moveTo(p[0],p[1]);t.lineTo(q[0],q[1]);t.stroke();}
      }
    }
  }
  // Krater: weicher heller Bogen unten rechts, Schattenbogen innen oben links
  for(const cr of craters){
    const cx=cr[0]*TPR,cy=cr[1]*TPR;
    t.lineCap="round";
    t.strokeStyle="rgba(238,205,172,0.20)";t.lineWidth=TPR*0.10;
    t.beginPath();t.arc(cx,cy,TPR*1.02,-0.05,Math.PI/2+0.05);t.stroke();
    t.strokeStyle="rgba(238,205,172,0.10)";t.lineWidth=TPR*0.20;
    t.beginPath();t.arc(cx,cy,TPR*1.06,0,Math.PI/2);t.stroke();
    t.strokeStyle="rgba(0,0,0,0.22)";t.lineWidth=TPR*0.12;
    t.beginPath();t.arc(cx,cy,TPR*0.80,Math.PI*1.0,Math.PI*1.5);t.stroke();
  }
  // Feine Dünen-Rillen: lang gestreckte, leicht geschwungene Linien
  for(let i=0;i<Math.round(D.h*1.8);i++){
    const yb=h32(i,77,20)*terr.height, amp=TPR*(1.5+h32(i,78,20)*3.5);
    const ph=h32(i,79,20)*6.283, k=0.0028+h32(i,80,20)*0.0028;
    t.beginPath();
    for(let x2=0;x2<=terr.width;x2+=22){
      const y2=yb+Math.sin(x2*k+ph)*amp+Math.sin(x2*0.0008+ph*2)*TPR*0.7;
      x2?t.lineTo(x2,y2):t.moveTo(x2,y2);
    }
    t.strokeStyle=(i%2)?"rgba(255,214,178,0.05)":"rgba(46,18,8,0.06)";
    t.lineWidth=1.8;t.stroke();
  }
}

// ---- kleine Zeichenhelfer ----
function rr(g,x,y,w,h,r){g.beginPath();g.moveTo(x+r,y);g.arcTo(x+w,y,x+w,y+h,r);g.arcTo(x+w,y+h,x,y+h,r);g.arcTo(x,y+h,x,y,r);g.arcTo(x,y,x+w,y,r);g.closePath();}
function wrap(s,n){const w=[];let l="";for(const wd of String(s).split(/\s+/)){if((l+" "+wd).trim().length>n){if(l)w.push(l.trim());l=wd;}else l=(l?l+" ":"")+wd;}if(l)w.push(l.trim());return w;}
const trunc=(s,n)=>s.length>n?s.slice(0,n-1)+"\u2026":s;

// ---- Kamera: folgt der Crew, gleitet weich ----
// Ziel pro Sol: Rechteck um alle LEBENDEN Agenten + Basis (+3 Felder Rand),
// kürzeste Seite mind. 9 Felder, nie größer als die Karte, Seitenverhältnis
// wie der Canvas. Sind alle tot: Rechteck um alle Agenten.
const cam={x:D.w/2,y:D.h/2,s:50};
function camTarget(s){
  const f=D.frames[s];
  const alive=f.agents.filter(a=>a[4]);
  const src=alive.length?alive:f.agents;
  let mn0=Infinity,mx0=-Infinity,mn1=Infinity,mx1=-Infinity;
  for(const a of src){mn0=Math.min(mn0,a[0]);mx0=Math.max(mx0,a[0]);mn1=Math.min(mn1,a[1]);mx1=Math.max(mx1,a[1]);}
  const base=f.structures.find(st=>st[0]==="base");
  if(base&&alive.length){mn0=Math.min(mn0,base[1]);mx0=Math.max(mx0,base[1]);mn1=Math.min(mn1,base[2]);mx1=Math.max(mx1,base[2]);}
  let cx=(mn0+mx0)/2, cy=(mn1+mx1)/2;
  let hw=(mx0-mn0)/2+3+0.5, hh=(mx1-mn1)/2+3+0.5;   // +3 Felder Rand
  // kürzeste Seite mindestens 9 Felder
  if(Math.min(hw,hh)<4.5){hw=Math.max(hw,4.5);hh=Math.max(hh,4.5);}
  // Seitenverhältnis an den Canvas anpassen
  const A=W/H;
  if(hw/hh<A)hw=hh*A; else hh=hw/A;
  // nie größer als die ganze Karte
  if(hw>D.w/2||hh>D.h/2){const f1=Math.min(D.w/2/hw,D.h/2/hh);hw*=f1;hh*=f1;}
  hw=Math.max(hw,4.5);hh=Math.max(hh,4.5);
  // Ausschnitt innerhalb der Karte halten
  cx=Math.min(Math.max(cx,hw),D.w-hw); cy=Math.min(Math.max(cy,hh),D.h-hh);
  return {x:cx,y:cy,s:W/(2*hw)};
}
function camSnap(s){const t=camTarget(s);cam.x=t.x;cam.y=t.y;cam.s=t.s;}
function camGlide(){ // pro Frame ca. 8 % des Abstands zum Ziel
  const t=camTarget(sol);
  cam.x+=(t.x-cam.x)*0.08; cam.y+=(t.y-cam.y)*0.08; cam.s+=(t.s-cam.s)*0.08;
}
// Welt (Felder) -> Bildschirm (CSS-Pixel)
const tx2x=v=>(v-cam.x)*cam.s+W/2, ty2y=v=>(v-cam.y)*cam.s+H/2;

// ---- Gebäude (Symbole aus v1/v2 behalten) ----
function drawStructure(g,type,cx,cy,T,scale,now,salt){
  g.save();g.translate(cx,cy);
  if(scale!==1){g.scale(scale,scale);}
  if(type==="base"){ // Kuppel hellgrau, kleines blinkendes Warnlicht
    g.fillStyle="#8f8a83";g.fillRect(-T*0.42,T*0.16,T*0.84,T*0.18);
    const d=g.createLinearGradient(-T*0.38,-T*0.4,T*0.38,T*0.2);d.addColorStop(0,"#e8e4de");d.addColorStop(1,"#a9a49c");
    g.fillStyle=d;g.beginPath();g.arc(0,T*0.18,T*0.38,Math.PI,0);g.closePath();g.fill();
    g.fillStyle="#3d3833";rr(g,-T*0.09,T*0.02,T*0.18,T*0.32,3);g.fill();
    const on=((now*0.0011+salt)%1)<0.22; // blinkendes Licht
    g.fillStyle=on?"#ff5540":"#5a2a22";
    g.beginPath();g.arc(T*0.2,-T*0.12,T*0.045,0,7);g.fill();
    if(on){g.fillStyle="rgba(255,90,60,0.28)";g.beginPath();g.arc(T*0.2,-T*0.12,T*0.11,0,7);g.fill();}
  }else if(type==="panel"){ // Solarpanel dunkelblau, geneigt; gelegentliches Glitzern
    g.fillStyle="#5d5750";g.fillRect(-T*0.05,-T*0.05,T*0.1,T*0.35);
    g.rotate(-0.35);g.fillStyle="#16324f";rr(g,-T*0.36,-T*0.32,T*0.72,T*0.42,3);g.fill();
    g.strokeStyle="#3b6ea5";g.lineWidth=1.5;g.stroke();
    g.beginPath();for(let i=1;i<3;i++){g.moveTo(-T*0.36+i*T*0.24,-T*0.32);g.lineTo(-T*0.36+i*T*0.24,T*0.1);}
    g.moveTo(-T*0.36,-T*0.11);g.lineTo(T*0.36,-T*0.11);g.stroke();
    const bin=Math.floor(now/850);
    if(h32(salt*7+1,salt*3+5,bin)>0.82){ // Glitzerstern an fester Position
      const gx2=-T*0.2+h32(salt,1,2)*T*0.4, gy2=-T*0.22+h32(salt,2,3)*T*0.3;
      g.strokeStyle="rgba(255,255,255,0.9)";g.lineWidth=1.4;g.beginPath();
      g.moveTo(gx2-4,gy2);g.lineTo(gx2+4,gy2);g.moveTo(gx2,gy2-4);g.lineTo(gx2,gy2+4);g.stroke();
    }
  }else if(type==="extractor"){ // Tank türkis
    g.fillStyle="#17706b";rr(g,-T*0.26,-T*0.34,T*0.52,T*0.66,6);g.fill();
    g.strokeStyle="#63c9bf";g.lineWidth=1.5;g.stroke();
    g.fillStyle="#63c9bf";g.fillRect(-T*0.1,-T*0.44,T*0.2,T*0.1);
    g.fillStyle="rgba(255,255,255,0.18)";g.fillRect(-T*0.18,-T*0.26,T*0.1,T*0.44);
  }else if(type==="greenhouse"){ // grüne Glaskuppel, sanft pulsierendes Leuchten
    const gl=0.10+0.07*Math.sin(now*0.0018+salt*2.4);
    const rg=g.createRadialGradient(0,T*0.05,2,0,T*0.05,T*0.6);
    rg.addColorStop(0,"rgba(140,255,160,"+(gl+0.12)+")");rg.addColorStop(1,"rgba(140,255,160,0)");
    g.fillStyle=rg;g.beginPath();g.arc(0,T*0.05,T*0.6,0,7);g.fill();
    g.fillStyle="#4f8a54";g.beginPath();g.arc(0,T*0.24,T*0.38,Math.PI,0);g.closePath();g.fill();
    g.fillStyle="rgba(150,225,160,"+(0.72+gl)+")";g.beginPath();g.arc(0,T*0.24,T*0.30,Math.PI,0);g.closePath();g.fill();
    g.strokeStyle="rgba(230,255,235,0.6)";g.lineWidth=1;
    g.beginPath();for(let i=-2;i<=2;i++){g.moveTo(i*T*0.13,T*0.24);g.lineTo(i*T*0.13*0.62,-T*0.02);}g.stroke();
  }
  g.restore();
}
// Eiskristalle: dezent (kleiner und durchscheinender), außer in Agentennähe
function drawIce(g,q,cx,cy,T,near){
  const sc=near?1:0.6, al=near?1:0.65; // 40 % kleiner / 65 % Deckkraft in der Ferne
  if(q===0){ // leeres Vorkommen: grauer, flacher Fleck
    g.save();g.globalAlpha=al;
    g.fillStyle="rgba(122,114,106,0.75)";g.beginPath();g.ellipse(cx,cy+T*0.12,T*0.26*sc,T*0.09*sc,0,0,7);g.fill();g.restore();return;
  }
  const s=T*(0.16+0.22*Math.min(q/300,1))*sc;
  const dia=(x,y,r)=>{g.beginPath();g.moveTo(x,y-r);g.lineTo(x+r*0.7,y);g.lineTo(x,y+r);g.lineTo(x-r*0.7,y);g.closePath();};
  g.save();g.globalAlpha=al;
  g.fillStyle="rgba(150,210,250,0.92)";g.strokeStyle="#dff2ff";g.lineWidth=1;
  dia(cx,cy,s);g.fill();g.stroke();
  dia(cx-s*0.8,cy+s*0.3,s*0.55);g.fill();g.stroke();
  dia(cx+s*0.75,cy+s*0.25,s*0.6);g.fill();g.stroke();
  g.fillStyle="rgba(255,255,255,0.8)";dia(cx-s*0.15,cy-s*0.3,s*0.22);g.fill();
  g.restore();
}
// Astronaut mit Animationsoptionen: Schritt-Takt, Blickrichtung, Atmen,
// Abbau-Schwung, Kipp-Winkel beim Tod, Wackeln bei ungültiger Aktion.
function drawAstronaut(g,alive,o){
  const T=o.T;
  g.save();g.globalAlpha=o.alpha;g.translate(o.cx+(o.shakeX||0),o.cy);
  if(!alive){ // kippt beim Tod langsam um, danach grau liegend
    g.rotate((o.tip===undefined?1:o.tip)*Math.PI/2);
    g.globalAlpha=o.alpha*0.9;
    g.fillStyle="#8d8d8d";rr(g,-T*0.1,-T*0.02,T*0.2,T*0.3,4);g.fill();
    g.fillStyle="#b7b7b7";g.beginPath();g.arc(0,-T*0.11,T*0.13,0,7);g.fill();
    g.strokeStyle="#6f6f6f";g.lineWidth=1.5;g.stroke();
    g.restore();
    if(o.tip===undefined||o.tip>=1){ // erst fertig umgekippt: kleines Kreuz
      g.strokeStyle="#e6e6e6";g.lineWidth=Math.max(2,T*0.055);
      g.beginPath();g.moveTo(o.cx-T*0.16,o.cy-T*0.3);g.lineTo(o.cx+T*0.16,o.cy-T*0.3);
      g.moveTo(o.cx,o.cy-T*0.46);g.lineTo(o.cx,o.cy-T*0.14);g.stroke();
    }
    return;
  }
  if(o.face<0)g.scale(-1,1); // Blick in Laufrichtung: Figur spiegeln
  const bob=o.bob||0;                       // Steh-Atmen / Geh-Wippen
  const sw=(o.walk===null)?0:Math.sin(o.walk);
  // Beine: gehen abwechselnd
  g.fillStyle="#d9d4cc";
  g.fillRect(-T*0.15-sw*2.5*(T/44),T*0.24+bob,T*0.12,T*0.09);
  g.fillRect(T*0.03+sw*2.5*(T/44),T*0.24+bob,T*0.12,T*0.09);
  // Rucksack (hinten = bildlinks durch Spiegelung wirksam)
  g.fillStyle="#c8c2b8";rr(g,-T*0.22,T*0.01+bob,T*0.08,T*0.2,3);g.fill();
  // weißer Anzug mit Farbstreifen
  g.fillStyle="#f2efe9";rr(g,-T*0.15,T*0.0+bob,T*0.3,T*0.3,T*0.09);g.fill();
  g.fillStyle=o.color;g.fillRect(-T*0.15,T*0.1+bob,T*0.3,T*0.07);
  // Arm: schwingt beim Abbauen ein Werkzeug, sonst hängend
  if(o.mine){
    g.save();g.translate(T*0.16,T*0.07+bob);g.rotate(-0.6+1.25*Math.sin(o.walk*0.9));
    g.strokeStyle="#f2efe9";g.lineWidth=T*0.06;g.beginPath();g.moveTo(0,0);g.lineTo(T*0.16,-T*0.06);g.stroke();
    g.strokeStyle="#8a6b4d";g.lineWidth=Math.max(1.6,T*0.045);g.beginPath();g.moveTo(T*0.16,-T*0.06);g.lineTo(T*0.3,-T*0.2);g.stroke();
    g.fillStyle="#bfe0f2";g.beginPath();g.arc(T*0.3,-T*0.2,T*0.05,0,7);g.fill();
    g.restore();
  }else{
    g.strokeStyle="#e5e1da";g.lineWidth=T*0.055;g.lineCap="round";
    g.beginPath();g.moveTo(T*0.15,T*0.05+bob);g.lineTo(T*0.19,T*0.17+bob+sw*1.5);g.stroke();
  }
  // Helm mit grünem Gesicht und zwei Augen (zur Blickrichtung verschoben)
  g.fillStyle="#f6f4f0";g.beginPath();g.arc(0,-T*0.14+bob,T*0.17,0,7);g.fill();
  g.strokeStyle="#c9c3ba";g.lineWidth=1.2;g.stroke();
  g.fillStyle="#3fbf6f";g.beginPath();g.arc(T*0.015,-T*0.14+bob,T*0.115,0,7);g.fill();
  g.fillStyle="#12251a";
  g.beginPath();g.arc(-T*0.03,-T*0.16+bob,T*0.022,0,7);g.arc(T*0.06,-T*0.16+bob,T*0.022,0,7);g.fill();
  g.restore();
}
// Kleines Gedanken-Symbol: farbige Wolke mit drei Punkten über dem Helm
function drawThoughtIcon(g,X,Y,color,T,now,i){
  const k=T/44, bob=Math.sin(now*0.0028+i*1.9)*1.6*k;
  const cy=Y-T*0.78+bob;
  g.save();g.globalAlpha=0.92;g.fillStyle=color;
  g.beginPath();
  g.arc(X-4.5*k,cy,3.6*k,0,7);g.arc(X,cy-2.4*k,4.4*k,0,7);g.arc(X+4.5*k,cy,3.6*k,0,7);
  g.fill();
  g.beginPath();g.arc(X-1.5*k,cy+6.5*k,1.7*k,0,7);g.fill();
  g.beginPath();g.arc(X-3*k,cy+9.8*k,1.1*k,0,7);g.fill();
  g.fillStyle="rgba(255,255,255,0.9)";
  for(let j=-1;j<=1;j++)g.beginPath(),g.arc(X+j*4*k,cy-1.2*k,1.1*k,0,7),g.fill();
  g.restore();
}

// Funk-Symbol: kleines Funkgerät mit Wellen, links über dem Helm
function drawRadioIcon(g,X,Y,color,T,now){
  const k=T/44, x=X-T*0.40, y=Y-T*0.70, pulse=0.5+0.5*Math.sin(now*0.006);
  g.save();
  g.fillStyle="#1c2a33";g.strokeStyle=color;g.lineWidth=1.6;
  rr(g,x-6*k,y-4*k,12*k,10*k,2.5*k);g.fill();g.stroke();
  g.beginPath();g.moveTo(x+3*k,y-4*k);g.lineTo(x+5*k,y-10*k);g.stroke();     // Antenne
  g.fillStyle=color;g.beginPath();g.arc(x-1.5*k,y+1*k,1.8*k,0,7);g.fill();   // Lautsprecher
  g.strokeStyle="rgba(170,215,240,"+(0.35+0.6*pulse)+")";g.lineWidth=1.3;   // Funkwellen
  for(let j=1;j<=2;j++){g.beginPath();g.arc(x+5*k,y-10*k,(3+j*3.2)*k,-1.1,0.2);g.stroke();}
  g.restore();
}

// ---- Sprechblasen: fester Platz, keine Überlappung, Linie zum Helm ----
const MAXBW=210; // max. Blasenbreite in px
function drawBubble(g,hx,hy,name,color,text,invalid,reason,placed,occ,solNow,radio){
  if(radio)name="\u{1F4FB} "+name+" funkt:";
  g.save();g.font="12px system-ui,'Segoe UI',sans-serif";
  const lines=wrap(trunc(text||"",170),33).slice(0,3);
  if(wrap(text||"",33).length>3)lines[2]=trunc(lines[2],31)+"\u2026";
  let bw=64;
  bw=Math.max(bw,g.measureText(name).width+16);
  for(const l of lines)bw=Math.max(bw,Math.min(MAXBW,g.measureText(l).width+16));
  bw=Math.min(bw,MAXBW);
  const rl=(invalid&&reason)?wrap(reason,30).slice(0,2):[];
  const hgt=20+lines.length*14+4+(rl.length?rl.length*12+3:0);
  // Viele Kandidaten: oben in vier Höhen, seitlich versetzt, links/rechts/unten.
  const hw=Math.round(bw/2);
  const cands=[[hx,hy-hgt-16],[hx,hy-hgt-64],[hx,hy-hgt-112],[hx,hy-hgt-160],
    [hx-hw-26,hy-hgt-10],[hx+hw+26,hy-hgt-10],[hx-hw-26,hy-hgt-58],[hx+hw+26,hy-hgt-58],
    [hx-hw-46,hy-Math.round(hgt/2)],[hx+hw+46,hy-Math.round(hgt/2)],
    [hx-hw-26,hy+cam.s*0.7],[hx+hw+26,hy+cam.s*0.7],[hx,hy+cam.s*1.3],[hx,hy-hgt-210]];
  const boxes=placed.concat(occ||[]); // Blasen dürfen auch keine Astronauten verdecken
  const penOf=(x,y)=>{
    let p=0;
    for(const q of boxes){
      const ix=Math.max(0,Math.min(x+bw,q.x+q.w)-Math.max(x,q.x));
      const iy=Math.max(0,Math.min(y+hgt,q.y+q.h)-Math.max(y,q.y));
      p+=ix*iy;
    }
    return p;
  };
  let best=null,bestPen=Infinity,bestD=Infinity;
  for(const c of cands){
    let x=Math.min(Math.max(c[0]-hw,4),W-bw-4);
    let y=Math.min(Math.max(c[1],4),H-hgt-4);
    if(y>hy-hgt-2&&hy-y>0&&y<=hy){y=Math.max(4,Math.min(hy-hgt-8,H-hgt-4));} // nie mittig über dem Helm
    const pen=penOf(x,y);
    if(pen<1){best={x,y,w:bw,h:hgt};bestPen=0;break;}
    const dist=Math.abs(x+hw-hx)+Math.abs(y+hgt-hy);
    if(pen<bestPen||(pen===bestPen&&dist<bestD)){bestPen=pen;bestD=dist;best={x,y,w:bw,h:hgt};}
  }
  if(bestPen>0){
    // Fallback: grobe Raster-Suche über die ganze Karte, kleinste Überlappung gewinnt
    for(let y=4;y<=H-hgt-4;y+=24)for(let x=4;x<=W-bw-4;x+=24){
      const pen=penOf(x,y);
      if(pen<bestPen){bestPen=pen;best={x,y,w:bw,h:hgt};}
    }
  }
  if(bestPen>0){console.warn("bubble overlap",solNow);}
  placed.push(best);
  // Verbindungslinie vom Helm zum nächstgelegenen Punkt des Blasenrands
  const nx=Math.max(best.x,Math.min(hx,best.x+best.w)),ny=Math.max(best.y,Math.min(hy,best.y+best.h));
  g.strokeStyle=color;g.globalAlpha=0.85;g.lineWidth=1.4;
  if(radio)g.setLineDash([4,3]);
  g.beginPath();g.moveTo(hx,hy);g.lineTo(nx,ny);g.stroke();
  g.setLineDash([]);
  g.globalAlpha=1;
  // Blase: 2px Rand in Agentenfarbe, NAME fett in Agentenfarbe, Text darunter
  g.fillStyle=radio?"rgba(24,38,48,0.96)":"rgba(242,238,232,0.96)";
  rr(g,best.x,best.y,best.w,best.h,radio?2:7);g.fill();
  g.strokeStyle=color;g.lineWidth=2;g.stroke();
  g.textAlign="left";
  g.fillStyle=color;g.font="bold 12px system-ui,'Segoe UI',sans-serif";
  g.fillText(name,best.x+8,best.y+15);
  g.fillStyle=radio?"#e3eef4":"#241b15";g.font="12px system-ui,'Segoe UI',sans-serif";
  lines.forEach((l,i)=>g.fillText(l,best.x+8,best.y+15+14+i*14));
  if(rl.length){g.fillStyle="#d0301f";g.font="bold 11px system-ui,sans-serif";
    rl.forEach((l,i)=>g.fillText(l,best.x+8,best.y+15+14+lines.length*14+4+i*12));}
  g.restore();
}

// ---- Gruppenversatz: Agenten auf einem Feld stehen NEBENEINANDER ----
function groupOffsets(n){
  if(n<=1)return[[0,0]];
  if(n===2)return[[-0.28,0],[0.28,0]];
  if(n===3)return[[0,-0.24],[-0.28,0.22],[0.28,0.22]]; // Dreieck
  if(n===4)return[[-0.27,-0.22],[0.27,-0.22],[-0.27,0.22],[0.27,0.22]]; // Quadrat
  return Array.from({length:n},(_,k)=>{const a=k/n*6.283;return[Math.cos(a)*0.3,Math.sin(a)*0.3];});
}

// ---- Blickrichtung und Todes-Sol vorab bestimmen ----
const FACING=[];{let cur=D.meta.agents.map(()=>1);
for(let s=0;s<D.frames.length;s++){
  const from=D.frames[Math.max(s-1,0)],to=D.frames[s];
  to.agents.forEach((a,i)=>{const dx=a[0]-from.agents[i][0];if(dx>0)cur[i]=1;else if(dx<0)cur[i]=-1;});
  FACING.push(cur.slice());
}}
const deathSol=D.meta.agents.map((_,i)=>{
  for(let s=0;s<D.frames.length;s++)if(!D.frames[s].agents[i][4])return s;
  return Infinity;
});

// ---- Habitat-Querschnitt (rechts): kompakt, große Werte, Trendpfeile ----
function habColor(frac,normal){return frac<0.15?"#ff5540":(frac<0.35?"#f0a35f":normal);}
function drawHab(f,now,s){
  const g=hctx,Ww=hab.width/(window.devicePixelRatio||1),Hh=hab.height/(window.devicePixelRatio||1);
  g.clearRect(0,0,Ww,Hh);
  const st=f.storage,C=D.meta.caps;
  const r=n=>Math.max(0,Math.min(1,n));
  const nOf=ty=>f.structures.filter(s2=>s2[0]===ty).length;
  const prev=s>0?D.frames[s-1].storage:null;
  rr(g,6,6,Ww-12,Hh-12,12);g.fillStyle="#1a1411";g.fill();
  g.strokeStyle="#4a382e";g.lineWidth=2;g.stroke();
  // Trendpfeil gegenüber dem vorherigen Sol
  const trend=(x,y,key)=>{
    if(!prev)return;
    const d=Math.round(st[key]-prev[key]);
    if(d===0){g.fillStyle="#6f5f55";g.font="10.5px system-ui,sans-serif";g.textAlign="left";g.fillText("—",x,y);return;}
    g.fillStyle=d>0?"#5fd08a":"#ff6b5a";g.font="bold 11px system-ui,sans-serif";g.textAlign="left";
    g.fillText((d>0?"\u25B2 ":"\u25BC ")+Math.abs(d),x,y);
  };
  // Wert + Balken + Trend, Farbe nach Füllgrad (blinkend unter 15 %)
  const metric=(x,y,w,frac,val,cap,color,key)=>{
    const blink=frac<0.15&&Math.sin(now/160)>0;
    const col=habColor(frac,color);
    g.fillStyle=blink?"#ff5540":(frac<0.15?"#ff5540":(frac<0.35?"#f0a35f":"#e8ddd4"));
    g.font="bold 21px system-ui,sans-serif";g.textAlign="left";
    g.fillText(Math.round(val),x,y+16);
    const wv=g.measureText(Math.round(val)+"").width;
    g.fillStyle="#8a7a6e";g.font="11px system-ui,sans-serif";
    g.fillText("/ "+cap,x+wv+5,y+16);
    trend(x+wv+g.measureText("/ "+cap).width+11,y+16,key);
    bar(g,x,y+23,w,frac,col);
  };
  const room=(x,y,w,hh,alert,title)=>{
    rr(g,x,y,w,hh,8);g.fillStyle="#211915";g.fill();
    g.strokeStyle=alert&&Math.sin(now/160)>0?"#ff4530":"#43332a";g.lineWidth=alert&&Math.sin(now/160)>0?2.5:1.2;g.stroke();
    g.fillStyle="#9a8a7e";g.font="10px system-ui,sans-serif";g.textAlign="left";g.fillText(title,x+8,y+14);
    return {x,y,w,h:hh};
  };
  // Warnungen für die Kommandozentrale
  const warns=[];
  if(st.power < nOf("extractor")+nOf("greenhouse")) warns.push("Zu wenig Strom für alle Anlagen");
  if(st.food===0) warns.push("Keine Nahrung!");
  if(st.o2 < 0.15*C.o2) warns.push("Sauerstoff kritisch");
  if(f.storm) warns.push("Staubsturm aktiv");
  // 1) Kommandozentrale: lebende Crew, Wetter, Warnungen
  const nAlive=f.agents.filter(a=>a[4]).length;
  const cm=room(10,10,Ww-20,88,warns.length>0,"Kommandozentrale");
  g.textAlign="left";
  g.fillStyle="#e8ddd4";g.font="bold 21px system-ui,sans-serif";
  const crewTxt=nAlive+" / "+NAG, crewW=g.measureText(crewTxt).width;
  g.fillText(crewTxt,cm.x+12,cm.y+44);
  g.fillStyle="#8a7a6e";g.font="11px system-ui,sans-serif";
  g.fillText("leben",cm.x+12+crewW+7,cm.y+44);
  g.fillStyle=f.storm?"#ff8b5a":"#9a8a7e";g.font="11px system-ui,sans-serif";
  g.fillText(f.storm?"Wetter: Staubsturm":"Wetter: klar",cm.x+12,cm.y+62);
  if(warns.length){
    g.fillStyle=Math.sin(now/160)>0?"#ff5540":"#c9402e";g.font="bold 11.5px system-ui,sans-serif";
    warns.slice(0,3).forEach((t,i)=>g.fillText("\u26A0 "+t,cm.x+130,cm.y+30+i*16));
  }else{
    g.fillStyle="#5f7f63";g.font="11.5px system-ui,sans-serif";
    g.fillText("keine Warnungen",cm.x+130,cm.y+30);
  }
  // 2) Drei kompakte Reihen: Gewächshaus, Sauerstoffanlage, Wasser & Energie
  const ry=106, rh3=(Hh-ry-10-16)/3, full=Ww-20;
  const gh=room(10,ry,full,rh3,st.food<0.15*C.food,"Gewächshaus");
  const o2=room(10,ry+rh3+8,full,rh3,st.o2<0.15*C.o2,"Sauerstoffanlage");
  const we=room(10,ry+2*(rh3+8),full,rh3,st.water<0.15*C.water||st.power<0.15*C.power,"Wasser & Energie");
  // Gewächshaus: Topfreihen rechts (Anzahl = Gewächshäuser), Wert links
  const ng=Math.min(nOf("greenhouse"),4);
  if(ng){
    for(let i=0;i<ng;i++){
      const x=gh.x+gh.w-104+i*26;
      g.fillStyle="#6b4a33";g.fillRect(x-6,gh.y+38,12,8);
      g.strokeStyle="#57c05e";g.lineWidth=1.6;g.beginPath();g.moveTo(x,gh.y+38);g.lineTo(x,gh.y+24);
      g.moveTo(x,gh.y+32);g.lineTo(x-5,gh.y+27);g.moveTo(x,gh.y+29);g.lineTo(x+5,gh.y+24);g.stroke();
    }
  }else{g.fillStyle="#5a4a40";g.font="10.5px system-ui,sans-serif";g.textAlign="right";g.fillText("kein Gewächshaus",gh.x+gh.w-12,gh.y+38);}
  metric(gh.x+10,gh.y+18,gh.w-130,r(st.food/C.food),st.food,C.food,"#7fc97f","food");
  // Sauerstoffanlage: Tank rechts mit Füllstand, Extraktorenanzahl daneben
  const ne=nOf("extractor"),fill=r(st.o2/C.o2);
  rr(g,o2.x+o2.w-46,o2.y+20,18,36,7);g.fillStyle="#173b3f";g.fill();g.strokeStyle="#3f7d80";g.lineWidth=1.2;g.stroke();
  if(fill>0.02){rr(g,o2.x+o2.w-44,o2.y+54-2-32*fill,14,32*fill,5);g.fillStyle="#59c8c0";g.fill();}
  g.fillStyle="#8a7a6e";g.font="10px system-ui,sans-serif";g.textAlign="left";g.fillText("Extrakt. x"+ne,o2.x+o2.w-108,o2.y+44);
  metric(o2.x+10,o2.y+18,o2.w-130,fill,st.o2,C.o2,"#59c8c0","o2");
  // Wasser & Energie: zwei Hälften nebeneinander, je mit Mini-Illustration
  const half=(full-52)/2;
  const fw=r(st.water/C.water),fp=r(st.power/C.power);
  rr(g,we.x+10+half,we.y+20,12,24,3);g.fillStyle="#152b3d";g.fill();g.strokeStyle="#3d6d94";g.lineWidth=1;g.stroke();
  if(fw>0.02){rr(g,we.x+11.5+half,we.y+42-2-20*fw,9,20*fw,2);g.fillStyle="#4f9fd8";g.fill();}
  metric(we.x+10,we.y+18,half,fw,st.water,C.water,"#4f9fd8","water");
  rr(g,we.x+we.w-34,we.y+28,22,15,3);g.fillStyle="#2c3a1e";g.fill();g.strokeStyle="#7a9440";g.lineWidth=1;g.stroke();
  if(fp>0){g.fillStyle="#d8c94f";g.fillRect(we.x+we.w-32,we.y+41-2-11*fp,18,11*fp);}
  g.fillStyle="#8a7a6e";g.font="10px system-ui,sans-serif";g.textAlign="left";g.fillText("Panels x"+nOf("panel"),we.x+we.w-96,we.y+40);
  metric(we.x+28+half,we.y+18,half-44,fp,st.power,C.power,"#d8c94f","power");
}
function bar(g,x,y,w,frac,color){
  rr(g,x,y,w,7,3);g.fillStyle="#2a201b";g.fill();
  if(frac>0.005){rr(g,x,y,Math.max(4,w*Math.min(frac,1)),7,3);g.fillStyle=color;g.fill();}
}

// ---- Kopf, Karten, Ereignisse ----
const els=id=>document.getElementById(id);
els("hmodel").textContent=D.meta.model;
els("hseed").textContent=D.meta.seed;
els("hcond").textContent=D.meta.condition;
{ // Schalter des Laufs als Plaketten: an = orange, aus = grau
  const fl=[["Funk",D.meta.talk],["Bericht",D.meta.report],["Logbuch",D.meta.memory]];
  els("hflags").innerHTML=fl.map(([n,on])=>'<span class="flag'+(on?' on':'')+'">'+(on?'':'ohne ')+n+'</span>').join("");
}
if(D.meta.talk){els("radiobox").hidden=false;els("btnradio").hidden=false;}
// Anzeige nutzt die echte Sol-Nummer aus dem Trace (beginnt bei 1), nicht den Bild-Index
const LASTSOL=D.frames[LAST].sol;
els("hsol").textContent="Sol "+D.frames[0].sol+" / "+LASTSOL;
const cards=D.meta.agents.map(a=>{
  const d=document.createElement("div");d.className="card";
  d.innerHTML='<div class="row"><span class="dot" style="background:'+a.color+'"></span>'+
    '<span class="nm">'+a.name+'</span><span class="rl">'+a.role+'</span></div>'+
    '<div class="lbl"><span>Energie</span><span class="ev"></span></div><div class="bar"><i class="be"></i></div>'+
    '<div class="lbl"><span>Gesundheit</span><span class="hv"></span></div><div class="bar"><i class="bh"></i></div>'+
    '<div class="act"></div><div class="rat"></div><div class="st"></div>';
  els("cards").appendChild(d);return d;
});
els("cards").style.gridTemplateColumns="repeat("+NAG+",1fr)";

// ---- Gedanken-Steuerung: Hover zeigt, Klick heftet an, "Alle Gedanken" ----
const pinned=new Set();  // angeheftete Agenten-IDs (mehrere erlaubt)
let hoverId=null, allTh=false;
function syncCards(){
  cards.forEach((c,j)=>{
    const a=D.meta.agents[j];
    const on=pinned.has(a.id)||a.id===hoverId;
    c.style.borderColor=on?a.color:"var(--line)";
    c.style.boxShadow=pinned.has(a.id)?"0 0 10px -2px "+a.color:"none";
  });
}
function togglePin(id){
  if(pinned.has(id))pinned.delete(id);else pinned.add(id);
  syncCards();
}
cards.forEach((d,i)=>{d.onclick=()=>togglePin(D.meta.agents[i].id);});
const screenPos=new Map(); // id -> {X,Y} in CSS-Pixeln (für Hover-Treffer)
map.addEventListener("mousemove",e=>{
  const r=map.getBoundingClientRect();
  const mx=e.clientX-r.left, my=e.clientY-r.top;
  let best=null,bd=0.6*cam.s; // Treffer radius: 0.6 Feld
  const f=D.frames[sol];
  D.meta.agents.forEach((a,i)=>{
    if(!f.agents[i][4])return;
    const p=screenPos.get(a.id);if(!p)return;
    const d=Math.hypot(p.X-mx,p.Y-my);
    if(d<bd){bd=d;best=a.id;}
  });
  hoverId=best;
  map.style.cursor=best?"pointer":"default";
  syncCards();
});
map.addEventListener("mouseleave",()=>{hoverId=null;map.style.cursor="default";syncCards();});
map.addEventListener("click",()=>{if(hoverId)togglePin(hoverId);});
const btnTh=els("btnthoughts");
btnTh.onclick=()=>{allTh=!allTh;btnTh.classList.toggle("active",allTh);};
let showRadio=false;
const btnRadio=els("btnradio");
btnRadio.onclick=()=>{showRadio=!showRadio;btnRadio.classList.toggle("active",showRadio);};
const esc=t=>String(t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

let lastRendered=-1;
function updatePanels(solNow){
  if(solNow===lastRendered)return;lastRendered=solNow;
  const f=D.frames[solNow];
  els("hsol").textContent="Sol "+f.sol+" / "+LASTSOL;
  els("hweather").textContent=f.storm?"Staubsturm":"Klar";
  els("slider").value=solNow;
  const done=solNow>=LAST;
  els("outwrap").hidden=!done; if(done)els("out").textContent=D.meta.end;
  // Crew-Karten
  D.meta.agents.forEach((a,i)=>{
    const s=f.agents[i],d=cards[i];
    const act=f.actions.find(x=>x.a===a.id);
    d.querySelector(".be").style.cssText="width:"+s[2]+"%;background:"+(s[2]>35?"#1D9E75":"#e07a3f");
    d.querySelector(".bh").style.cssText="width:"+s[3]+"%;background:"+(s[3]>35?"#378ADD":"#e05f5f");
    d.querySelector(".ev").textContent=Math.round(s[2]);
    d.querySelector(".hv").textContent=Math.round(s[3]);
    d.querySelector(".act").innerHTML=act?"<b>"+actLabel(act)+"</b>":"<b>—</b>";
    d.querySelector(".rat").textContent=act&&act.rat?trunc(act.rat,150):"";
    const st=d.querySelector(".st");
    if(s[4]){st.className="st";st.textContent="lebt";}
    else{
      st.className="st dead";
      const dd=D.events.find(e=>e.kind==="death"&&e.who===a.id);
      st.textContent=dd?"tot — "+dd.cause_de:"tot";
    }
  });
  // Funk-Liste: was in diesem Sol gefunkt wurde (kommt im nächsten Sol bei der Crew an)
  if(D.meta.talk){
    const said=f.actions.filter(x=>x.say);
    els("radiohint").textContent="gesendet in Sol "+f.sol+" \u2192 die Crew hört es in Sol "+(f.sol+1);
    els("radiolist").innerHTML=said.length
      ? said.map(x=>'<li><b style="color:'+COL[x.a]+'">'+esc(NAME[x.a])+':</b> \u201E'+esc(x.say)+'\u201C</li>').join("")
      : '<li class="none">kein Funkspruch in diesem Sol</li>';
  }
  // Ereignis-Leiste: neuestes oben
  const list=D.events.filter(e=>e.sol<=f.sol).slice().reverse();
  els("evlist").innerHTML=list.map(e=>"<li><b>Sol "+e.sol+"</b>"+e.text+"</li>").join("");
}

// ---- Zustand + Zeichen-schleife ----
let sol=0,segT=0,playing=false,speed=1,animT0=0;
const SOL_DUR=2.0; // Sekunden pro Sol bei 1x
const lastTs={t:0};
function posAt(i,f){ // interpolierte Kachelkoordinaten von Agent i
  const to=D.frames[sol].agents[i];
  const from=D.frames[Math.max(sol-1,0)].agents[i];
  return {x:lerp(from[0],to[0],f),y:lerp(from[1],to[1],f),alive:to[4],id:D.meta.agents[i].id,
          ex:to[0],ey:to[1]};
}
function render(now){
  const g=mctx;
  camGlide();
  const T=cam.s;         // Bildschirm-Pixel pro Feld
  const k=T/44;          // Skalierungsfaktor für Pixel-Details
  g.fillStyle="#17110d";g.fillRect(0,0,W,H);
  // Terrain-Ausschnitt aus dem 64-px-Vorraster (Außerhalb der Karte: dunkler Grund)
  const wv=W/T, vh=H/T, wx0=cam.x-wv/2, wy0=cam.y-vh/2;
  {
    const ax=Math.max(0,wx0),ay=Math.max(0,wy0),bx=Math.min(D.w,wx0+wv),by=Math.min(D.h,wy0+vh);
    if(bx>ax&&by>ay)
      g.drawImage(terr,ax*TPR,ay*TPR,(bx-ax)*TPR,(by-ay)*TPR,
                  (ax-wx0)*T,(ay-wy0)*T,(bx-ax)*T,(by-ay)*T);
  }
  const f=D.frames[sol];
  const fpos=playing?Math.min(segT/(0.55*SOL_DUR),1):easeOut(clamp01((now-animT0)/450));
  const elapsed=now-animT0; // ms seit Ankunft an diesem Sol (für Pop-/Wackel-Effekte)
  // Figuren-Positionen zuerst (Depots brauchen Agentennähe, Blasen die Fläche)
  const pts=D.meta.agents.map((a,i)=>posAt(i,fpos));
  const groups={};pts.forEach((p,i)=>{(groups[p.ex+","+p.ey]=groups[p.ex+","+p.ey]||[]).push(i);});
  const alivePts=pts.filter(p=>p.alive);
  const nearAgent=(x,y)=>alivePts.some(p=>Math.hypot(p.x-x,p.y-y)<=2);
  // Depots — Kristallgröße wandert weich vom alten zum neuen Wert
  const depPrev=sol>0?D.frames[sol-1].dep:null;
  const depChanged=sol>0&&depPrev!==f.dep;
  for(const kk in f.dep){
    const [x,y]=kk.split(",").map(Number);
    if(x<wx0-1||x>wx0+wv+1||y<wy0-1||y>wy0+vh+1)continue;
    const q=depChanged?Math.round(lerp(depPrev[kk]||0,f.dep[kk],fpos)):f.dep[kk];
    drawIce(g,q,tx2x(x+0.5),ty2y(y+0.5),T,nearAgent(x+0.5,y+0.5));
  }
  // Gebäude: neue "ploppen" mit Überschwingen, mit Staubwolke
  const prevStruct=new Set(sol>0?D.frames[sol-1].structures.map(s=>s[0]+","+s[1]+","+s[2]):["base,0,0"]);
  let salt=0;
  for(const s of f.structures){
    if(s[1]<wx0-1||s[1]>wx0+wv+1||s[2]<wy0-1||s[2]>wy0+vh+1){salt++;continue;}
    const key=s[0]+","+s[1]+","+s[2];
    const isNew=sol>0&&!prevStruct.has(key);
    const sc=isNew&&elapsed<500?easeOutBack(clamp01(elapsed/450)):1;
    drawStructure(g,s[0],tx2x(s[1]+0.5),ty2y(s[2]+0.5),T,sc,now,s[1]*13+s[2]*7+salt++);
    if(isNew&&elapsed<650){ // Staubwolke um die Baustelle
      const cx=tx2x(s[1]+0.5),cy=ty2y(s[2]+0.5);
      for(let j=0;j<8;j++){
        const a=j/8*6.283+h32(s[1],s[2],j)*1.4, r=(6+elapsed*0.06)*k;
        g.fillStyle="rgba(222,190,160,"+(0.30*(1-elapsed/650))+")";
        g.beginPath();g.arc(cx+Math.cos(a)*r,cy+Math.sin(a)*r,(3+elapsed*0.013)*k,0,7);g.fill();
      }
    }
  }
  // Figuren: tote zuerst, dann lebende; Gruppen bekommen feste Neben-/Dreiecks-/Quadratplätze
  const occ=[];     // belegte Flächen (Astronauten) für die Blasenplatzierung
  const bubbles=[]; // anzuzeigende Blasen (Hover/angeheftet/alle)
  const drawOrder=[];
  for(const pass of [false,true])for(let i=0;i<NAG;i++){
    if(pts[i].alive!==pass)continue;
    drawOrder.push(i);
  }
  for(const i of drawOrder){
    const p=pts[i],a=D.meta.agents[i];
    const grp=groups[p.ex+","+p.ey];
    const offs=groupOffsets(grp.length), oi=grp.indexOf(i);
    const X=tx2x(p.x)+offs[oi][0]*T, Y=ty2y(p.y)+offs[oi][1]*T;
    const act=f.actions.find(x=>x.a===a.id);
    const moving=fpos<0.999&&(D.frames[Math.max(sol-1,0)].agents[i][0]!==p.ex||D.frames[Math.max(sol-1,0)].agents[i][1]!==p.ey);
    screenPos.set(a.id,{X,Y});
    occ.push({x:X-0.35*T,y:Y-0.62*T,w:0.7*T,h:1.05*T});
    // Animationsoptionen dieser Figur in diesem Sol
    let alpha=1,tip,shakeX=0;
    if(pinned.size>0&&a.id!==hoverId&&!pinned.has(a.id))alpha=0.35; // Fokus bleibt beim Anheften
    if(!p.alive){
      tip=(sol===deathSol[i])?easeInOut(clamp01(elapsed/800)):undefined;
    }else if(act&&act.st==="invalid"&&elapsed<520){
      shakeX=Math.sin(now*0.06)*4*(1-elapsed/520); // kurze Schüttelbewegung
    }
    const bob=p.alive?(moving?-Math.abs(Math.sin(now*0.013+i))*2.2*k:Math.sin(now*0.0021+i*1.7)*1.3*k):0;
    // walk: Schritt-Takt während Bewegung; sonst Zahl für Abbau-Schwung, sonst null
    const walk=(moving&&p.alive)?now*0.014+i:(act&&act.t==="mine"?now*0.012:null);
    drawAstronaut(g,p.alive,{T,cx:X,cy:Y,alpha,tip,shakeX,face:FACING[sol][i],
      walk,bob,color:a.color,mine:p.alive&&act&&act.t==="mine"});
    if(!p.alive)continue;
    if(act&&act.st==="invalid"){ // rotes "!" über dem Helm
      g.save();g.fillStyle="rgba(224,60,40,"+(0.75+0.25*Math.sin(now*0.01))+")";
      g.font="bold "+(T*0.44)+"px system-ui,sans-serif";g.textAlign="center";
      g.fillText("!",X,Y-T*0.52);g.restore();
    }
    if(act&&act.t==="mine"){ // hellblaue Eis-Splitter, kontinuierlich
      const ox2=tx2x(p.ex+0.5), oy2=ty2y(p.ey+0.5);
      for(let j=0;j<6;j++){
        const ph=((now*0.0016)+h32(i,j,41))%1;
        const vx=Math.cos(h32(i,j,42)*6.283)*T*0.55, vy=-T*(0.4+0.4*h32(i,j,43));
        g.fillStyle="rgba(190,230,255,"+(0.9*(1-ph))+")";
        g.fillRect(ox2+vx*ph,oy2+vy*ph+T*1.1*ph*ph,2.4*k,2.4*k);
      }
    }
    if(act&&act.t==="rest"){ // "z" steigen langsam auf und verblassen
      for(let j=0;j<3;j++){
        const ph=((now*0.00030)+h32(i,j,44))%1;
        g.save();g.globalAlpha=(1-ph)*0.9*alpha;g.fillStyle="#cfe0ff";
        g.font="italic "+(10+7*ph)*k+"px system-ui,sans-serif";g.textAlign="center";
        g.fillText("z",X+T*0.3+ph*6*k,Y-T*0.45-ph*T*0.7);g.restore();
      }
    }
    if(act&&act.t==="wait"){ // Sanduhr dreht sich langsam
      g.save();g.translate(X+T*0.36,Y-T*0.42);g.rotate(now*0.0011);g.scale(k,k);
      g.strokeStyle="#e8d9a8";g.lineWidth=2;
      g.beginPath();g.moveTo(-6,-8);g.lineTo(6,-8);g.moveTo(-6,8);g.lineTo(6,8);
      g.moveTo(-5,-7);g.lineTo(0,0);g.lineTo(-5,7);g.moveTo(5,-7);g.lineTo(0,0);g.lineTo(5,7);g.stroke();
      g.fillStyle="rgba(232,217,168,0.8)";g.beginPath();g.moveTo(-3.4,-6);g.lineTo(3.4,-6);g.lineTo(0,-1);g.closePath();g.fill();
      g.restore();
    }
    // Funk: Symbol immer, Blase nur mit Knopf "Funk auf Karte"
    if(act&&act.say){
      drawRadioIcon(g,X,Y,a.color,T,now);
      if(showRadio)bubbles.push({X,Y,hx:X-T*0.40,hy:Y-T*0.78,name:a.name,color:a.color,
        text:act.say,invalid:false,reason:null,radio:true});
    }
    // Blase anzeigen? Standard: nur Gedanken-Symbol.
    const showB=allTh||pinned.has(a.id)||a.id===hoverId;
    if(showB&&act){
      bubbles.push({X,Y,hx:X,hy:Y-T*0.32,name:a.name,color:a.color,
        text:act.rat||actLabel(act),invalid:act.st==="invalid",reason:act.r});
    }else{
      drawThoughtIcon(g,X,Y,a.color,T,now,i);
    }
  }
  // Leichter Dauerstaub + Sturm
  g.save();
  for(let i=0;i<24;i++){ // immer present: hauchfeiner treibender Staub
    const s=h32(i,11,5);
    const x=(now*0.006*(0.3+s)+s*W*3)%W;
    const y=(now*0.002*(0.4+s*0.8)+h32(i,3,6)*H*2)%H;
    g.fillStyle="rgba(235,190,150,0.10)";g.fillRect(x,y,2.4,1.2);
  }
  if(f.storm){ // deutlich stärker: dichter Schleier, Abdunklung, wirbelnde Bahnen
    g.fillStyle="rgba(190,112,50,0.45)";g.fillRect(0,0,W,H);
    g.fillStyle="rgba(38,14,4,0.30)";g.fillRect(0,0,W,H);
    // wandernde Staubwolken
    for(let i=0;i<6;i++){
      const s=h32(i,13,8);
      const x=(now*0.02*(0.5+s)+s*W*2)%(W+240)-120;
      const y=(h32(i,14,8)*H*1.4+Math.sin(now*0.0008+i)*40)%H;
      const R=T*(1.6+2.4*s);
      const gr=g.createRadialGradient(x,y,2,x,y,R);
      gr.addColorStop(0,"rgba(216,150,86,0.28)");gr.addColorStop(1,"rgba(216,150,86,0)");
      g.fillStyle=gr;g.beginPath();g.arc(x,y,R,0,7);g.fill();
    }
    g.strokeStyle="rgba(245,190,120,0.6)";g.lineWidth=2;g.lineCap="round";
    for(let i=0;i<170;i++){
      const s=h32(i,7,3);
      const x=(now*0.028*(0.4+s)+s*W*3)%W;
      const y=(now*0.014*(0.4+s*0.8)+h32(i,3,1)*H*2)%H;
      const wv=Math.sin(now*0.006+i*1.7)*5; // Wirbel-Schwingung
      g.beginPath();g.moveTo(x,y);g.lineTo(x-12-s*14,y+wv*0.5);g.stroke();
    }
  }
  g.restore();
  // Leichte Vignette am Kartenrand
  {
    if(!render._vig){
      const gr=g.createRadialGradient(W/2,H/2,Math.min(W,H)*0.55,W/2,H/2,Math.max(W,H)*0.78);
      gr.addColorStop(0,"rgba(0,0,0,0)");gr.addColorStop(1,"rgba(0,0,0,0.30)");
      render._vig=gr;
    }
    g.fillStyle=render._vig;g.fillRect(0,0,W,H);
  }
  // Sprechblasen ganz oben, überlappungsfrei gegen Blasen UND Figuren
  const placed=[];
  for(const b of bubbles){
    if(!b.text)continue;
    drawBubble(g,b.hx,b.hy,b.name,b.color,b.text,b.invalid,b.reason,placed,occ,f.sol,b.radio);
  }
  drawHab(f,now,sol);
  updatePanels(sol);
}
function loop(ts){
  const dt=Math.min((ts-lastTs.t)/1000,0.1);lastTs.t=ts;
  if(playing){
    segT+=dt*speed;
    if(segT>=SOL_DUR){
      if(sol<LAST){sol++;segT=0;animT0=ts;}
      else{segT=SOL_DUR;setPlaying(false);}
    }
  }
  render(ts);
  requestAnimationFrame(loop);
}
// ---- Steuerung ----
function setPlaying(p){playing=p;segT=0;els("btnplay").innerHTML=p?"\u23F8 Pause":"\u25B6 Play";}
function goSol(j,animate){
  j=Math.max(0,Math.min(LAST,j));
  if(j===sol)return;
  const back=j<sol;
  sol=j;
  // Rückwärts immer ohne Lauf-Animation direkt zeigen
  animT0=(animate&&!back)?performance.now():-1e9;segT=0;
}
els("btnplay").onclick=()=>{if(!playing&&sol>=LAST)sol=0;setPlaying(!playing);};
els("btnback").onclick=()=>{setPlaying(false);goSol(sol-1,true);};
els("btnfwd").onclick=()=>{setPlaying(false);goSol(sol+1,true);};
els("slider").max=LAST;
els("slider").oninput=e=>{setPlaying(false);goSol(+e.target.value,false);};
const spd=document.getElementById("speeds");
[0.5,1,2,4].forEach(v=>{
  const b=document.createElement("button");b.textContent=v+"x";
  if(v===1)b.className="active";
  b.onclick=()=>{speed=v;[...spd.children].forEach(c=>c.classList.toggle("active",c===b));};
  spd.appendChild(b);
});
window.addEventListener("keydown",e=>{
  if(e.code==="Space"){e.preventDefault();e.target.blur&&e.target.blur();if(!playing&&sol>=LAST)sol=0;setPlaying(!playing);}
  else if(e.code==="ArrowRight"){e.preventDefault();setPlaying(false);goSol(sol+1,true);}
  else if(e.code==="ArrowLeft"){e.preventDefault();setPlaying(false);goSol(sol-1,true);}
});
fit();
camSnap(0); // Kamera startet beim Ziel von Sol 0, ohne Einlauf-Zoom
requestAnimationFrame(loop);
</script>
</body>
</html>
"""


def main():
    _selftest()  # kleine Eigenprüfung bei jedem Start

    ap = argparse.ArgumentParser(description="HTML-Replay aus Mars-Colony-Trace erzeugen")
    ap.add_argument("--trace", required=True, help="Pfad zur .trace.jsonl-Datei")
    ap.add_argument("--out", help="Ziel-HTML (Standard: Trace-Pfad mit .html)")
    args = ap.parse_args()

    trace = Path(args.trace)
    if not trace.exists():
        sys.exit(f"Fehler: Trace nicht gefunden: {trace}")

    # Standardausgabe: gleicher Pfad, nur .trace.jsonl -> .html
    if args.out:
        out = Path(args.out)
    elif trace.name.endswith(".trace.jsonl"):
        out = trace.with_name(trace.name[: -len(".trace.jsonl")] + ".html")
    else:
        out = trace.with_suffix(".html")

    run, ticks, end = load_trace(trace)
    payload = build_payload(run, ticks, end, load_crew(trace))

    # JSON in die Vorlage einsetzen; '</' escapen, damit </script> nicht bricht
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__DATA__", data)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"geschrieben: {out}  ({out.stat().st_size/1024:.1f} KB, {len(payload['frames'])} Sols)")


if __name__ == "__main__":
    main()
