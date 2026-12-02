"""Mars-Colony-Replay: baut aus einem Trace eine eigenständige HTML-Datei.

Aufruf:  python -m viewer.make_replay --trace runs/foo.trace.jsonl [--out pfad.html]
Nur Python-Standardbibliothek. Die HTML-Datei lädt keine externen Ressourcen.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Feste Agentenfarben laut Vorgabe; weitere Agenten bekommen Palette-Reserven.
AGENT_COLORS = ["#1D9E75", "#EF9F27", "#378ADD", "#D4537E", "#B58AE0", "#E8DD4E"]

# Deutsche Texte für Todesursache und Endbedingung.
CAUSE_DE = {
    "asphyxiation": "Erstickung",
    "starvation_or_dehydration": "Verdurstung/Verhungerung",
}
END_DE = {
    "success": "Kolonie erfolgreich",
    "colony_dead": "Kolonie verloren",
    "sol_cap": "Sol-Limit erreicht",
}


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

        # Aktionen schlank halten; Begründung für die Karten auf 200 Zeichen kappen
        acts = []
        for a in t.get("actions", []):
            ac = a.get("action") or {}
            rat = (ac.get("rationale") or "")[:200]
            acts.append({
                "a": a.get("agent"), "t": ac.get("type"),
                "dx": ac.get("dx"), "dy": ac.get("dy"),
                "b": ac.get("structure"),
                "st": a.get("status"), "r": a.get("reason"), "rat": rat,
            })

        # Ereignis-Leiste: Sturm, Tode, Gebäudefertigstellung
        for e in t.get("events", []):
            et = e.get("type")
            if et == "storm_start":
                events.append({"sol": e.get("sol", sol), "text": f"Staubsturm beginnt ({e.get('duration', '?')} Sols)"})
            elif et == "storm_end":
                events.append({"sol": e.get("sol", sol), "text": "Staubsturm endet"})
        for d in t.get("deaths", []):
            events.append({"sol": d.get("sol", sol),
                           "text": f"{name_of.get(d.get('agent'), d.get('agent'))} stirbt ({CAUSE_DE.get(d.get('cause'), d.get('cause'))})"})
        for s in st["structures"]:
            if s["id"] not in seen_struct:
                seen_struct.add(s["id"])
                events.append({"sol": sol, "text": f"{s['type']} bei ({s['x']},{s['y']}) fertiggebaut"})

        frames.append({
            "sol": sol,
            "storm": int(st.get("weather", {}).get("storm_ticks_left", 0)) > 0,
            "agents": ags,
            "structures": [[s["type"], s["x"], s["y"]] for s in st["structures"]],
            "dep": dep_out,
            "storage": st["storage"],
            "actions": acts,
        })

    # Kamera: globale Grenzen aller Agenten/Gebäude + 3 Felder Rand, mindestens 12x12
    xs, ys = [], []
    for f in frames:
        xs += [a[0] for a in f["agents"]]; ys += [a[1] for a in f["agents"]]
        xs += [s[1] for s in f["structures"]]; ys += [s[2] for s in f["structures"]]
    x0, x1, y0, y1 = min(xs) - 3, max(xs) + 3, min(ys) - 3, max(ys) + 3
    while x1 - x0 + 1 < 12:  # Ausschnitt mindestens 12x2, innerhalb des Rasters
        x0, x1 = x0 - 1, x1 + 1
    while y1 - y0 + 1 < 12:
        y0, y1 = y0 - 1, y1 + 1
    x0 = max(0, x0); y0 = max(0, y0)
    x1 = min(w - 1, x1); y1 = min(h - 1, y1)

    return {
        "meta": {
            "model": run.get("model_id") or "Skript-Bot",
            "seed": run.get("seed"),
            "condition": crew.get("condition") or "-",
            "end": END_DE.get(end.get("reason"), str(end.get("reason"))),
            "agents": agents_meta,
            "caps": first["caps"],
        },
        "w": w, "h": h, "terrain": first["grid"]["terrain"],
        "cam": [x0, y0, x1, y1],
        "frames": frames,
        "events": sorted(events, key=lambda e: e["sol"]),
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>Mars Colony — Replay</title>
<style>
/* Dunkles Design, keine externen Ressourcen */
:root{--bg:#14100e;--panel:#1d1613;--line:#3a2c25;--txt:#e8ddd4;--dim:#9a8a7e;--accent:#e07a3f}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.45 system-ui,"Segoe UI",Roboto,sans-serif}
header{display:flex;gap:18px;align-items:baseline;flex-wrap:wrap;padding:10px 16px;border-bottom:1px solid var(--line)}
header h1{font-size:19px;margin:0;color:#f2c9a0;letter-spacing:.5px}
header .k{color:var(--dim);font-size:12.5px}
header .k b{color:var(--txt);font-weight:600}
#out{color:#f0b445;font-weight:600}
main{display:flex;gap:12px;padding:12px 16px 0;align-items:flex-start}
#mapwrap{flex:1 1 auto;min-width:0}
#map{width:100%;max-width:760px;aspect-ratio:1/1;background:#17110d;border:1px solid var(--line);border-radius:8px;display:block}
#right{width:392px;flex:0 0 392px;display:flex;flex-direction:column;gap:10px}
#hab{width:100%;background:var(--panel);border:1px solid var(--line);border-radius:8px}
#eventsbox{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:8px 12px;height:218px;overflow:auto}
#eventsbox h3{margin:0 0 6px;font-size:12px;color:var(--dim);text-transform:uppercase;letter-spacing:1px}
#evlist{list-style:none;margin:0;padding:0;font-size:12.5px}
#evlist li{padding:3px 0;border-bottom:1px dotted #2c211c}
#evlist li b{color:var(--accent);font-weight:600;margin-right:6px}
#controls{display:flex;gap:10px;align-items:center;padding:10px 16px;flex-wrap:wrap}
button{background:#2a201b;color:var(--txt);border:1px solid var(--line);border-radius:6px;padding:5px 12px;cursor:pointer;font:inherit}
button:hover{background:#372a22}
button.active{background:var(--accent);color:#1c120c;border-color:var(--accent);font-weight:600}
#slider{flex:1 1 auto;accent-color:var(--accent);min-width:160px}
#speeds{display:flex;gap:5px}
#cards{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;padding:6px 16px 16px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:9px 11px;min-width:0}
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
</header>
<main>
  <div id="mapwrap"><canvas id="map" width="760" height="760"></canvas></div>
  <div id="right">
    <canvas id="hab" width="392" height="452"></canvas>
    <div id="eventsbox"><h3>Ereignisse</h3><ul id="evlist"></ul></div>
  </div>
</main>
<div id="controls">
  <button id="btnplay">&#9654; Play</button>
  <button id="btnback" title="Schritt zurück">&#9668;</button>
  <button id="btnfwd" title="Schritt vor">&#9658;</button>
  <input type="range" id="slider" min="0" step="1" value="0">
  <div id="speeds"></div>
  <span class="k" style="color:var(--dim);font-size:11.5px">Leertaste: Play/Pause &nbsp; Pfeiltasten: Schritt</span>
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

// Deutsche Beschriftungen
const ACTDE = {move:"Bewegung", mine:"Eis abbauen", rest:"Ausruhen", wait:"Warten"};
const actLabel = a => a.t==="build" ? "Bau: "+(a.b||"?") : (ACTDE[a.t]||a.t);
const ICON = {mine:"\u26CF", build:"\uD83D\uDD27", wait:"\u231B"};

// ---- Kamera und Terrain-Vorraster (feste Zufallsvariation, seedbasiert) ----
const TILE=44, M=8;
const [cx0,cy0,cx1,cy1]=D.cam;
const VW=cx1-cx0+1, VH=cy1-cy0+1;
const map=document.getElementById("map"), mctx=map.getContext("2d");
map.width=VW*TILE+M*2; map.height=VH*TILE+M*2;
const hab=document.getElementById("hab"), hctx=hab.getContext("2d");
function h32(x,y,k){ // deterministischer Hash pro Feld
  let h=((D.meta.seed|0)*374761393 + x*668265263 + y*2246822519 + k*2654435761)|0;
  h=Math.imul(h^(h>>>13),1274126177); h^=h>>>16; return (h>>>0)/4294967296;
}
const terr=document.createElement("canvas");
terr.width=D.w*TILE; terr.height=D.h*TILE;
{
  const t=terr.getContext("2d");
  for(let y=0;y<D.h;y++)for(let x=0;x<D.w;x++){
    const c=D.terrain[y][x], px=x*TILE, py=y*TILE;
    const r1=h32(x,y,1),r2=h32(x,y,2),r3=h32(x,y,3);
    // Boden: Rot-Braun mit leichter Variation
    let L=17+r1*7, S=44+r2*10, H=13+r3*4;
    if(c==="b"){L*=0.55;H-=2;}
    t.fillStyle="hsl("+H+","+S+"%,"+L+"%)"; t.fillRect(px,py,TILE,TILE);
    // Sprenkel
    for(let k=0;k<3;k++){
      const sx=h32(x,y,10+k),sy=h32(x,y,20+k),sh=h32(x,y,30+k);
      t.fillStyle="hsla(16,40%,"+(sh>0.5?L+7:L-6)+"%,0.5)";
      t.fillRect(px+sx*(TILE-4),py+sy*(TILE-4),3,3);
    }
    if(c==="b"){ // Basalt: kleine helle Steine
      for(let k=0;k<3;k++){
        t.fillStyle="rgba(150,135,125,0.55)";
        t.beginPath();t.arc(px+6+h32(x,y,40+k)*(TILE-12),py+6+h32(x,y,50+k)*(TILE-12),1.5+h32(x,y,60+k)*1.6,0,7);t.fill();
      }
    }
    if(c==="c"){ // Krater: dunkle Mulde mit hellem Rand
      const g=t.createRadialGradient(px+TILE/2,py+TILE/2,2,px+TILE/2,py+TILE/2,TILE*0.46);
      g.addColorStop(0,"#0d0908");g.addColorStop(0.8,"rgba(13,9,8,0.35)");g.addColorStop(1,"rgba(13,9,8,0)");
      t.fillStyle=g;t.fillRect(px,py,TILE,TILE);
      t.strokeStyle="rgba(214,180,150,0.5)";t.lineWidth=2;
      t.beginPath();t.arc(px+TILE/2,py+TILE/2,TILE*0.4,0,7);t.stroke();
    }
  }
}

// ---- kleine Zeichenhelfer ----
function rr(g,x,y,w,h,r){g.beginPath();g.moveTo(x+r,y);g.arcTo(x+w,y,x+w,y+h,r);g.arcTo(x+w,y+h,x,y+h,r);g.arcTo(x,y+h,x,y,r);g.arcTo(x,y,x+w,y,r);g.closePath();}
function wrap(s,n){const w=[];let l="";for(const wd of String(s).split(/\s+/)){if((l+" "+wd).trim().length>n){if(l)w.push(l.trim());l=wd;}else l=(l?l+" ":"")+wd;}if(l)w.push(l.trim());return w;}
const trunc=(s,n)=>s.length>n?s.slice(0,n-1)+"\u2026":s;
const px=f=>(f.x-cx0+0.5)*TILE+M, py=f=>(f.y-cy0+0.5)*TILE+M; // Tile-Mittelpunkt
const lerp=(a,b,t)=>a+(b-a)*t;

// ---- Figuren und Symbole ----
function drawStructure(g,type,cx,cy){
  const T=TILE;
  g.save();g.translate(cx,cy);
  if(type==="base"){ // Kuppel hellgrau
    g.fillStyle="#8f8a83";g.fillRect(-T*0.42,T*0.16,T*0.84,T*0.18);
    const d=g.createLinearGradient(-T*0.38,-T*0.4,T*0.38,T*0.2);d.addColorStop(0,"#e8e4de");d.addColorStop(1,"#a9a49c");
    g.fillStyle=d;g.beginPath();g.arc(0,T*0.18,T*0.38,Math.PI,0);g.closePath();g.fill();
    g.fillStyle="#3d3833";rr(g,-T*0.09,T*0.02,T*0.18,T*0.32,3);g.fill();
  }else if(type==="panel"){ // Solarpanel dunkelblau, geneigt
    g.fillStyle="#5d5750";g.fillRect(-T*0.05,-T*0.05,T*0.1,T*0.35);
    g.rotate(-0.35);g.fillStyle="#16324f";rr(g,-T*0.36,-T*0.32,T*0.72,T*0.42,3);g.fill();
    g.strokeStyle="#3b6ea5";g.lineWidth=1.5;g.stroke();
    g.beginPath();for(let i=1;i<3;i++){g.moveTo(-T*0.36+i*T*0.24,-T*0.32);g.lineTo(-T*0.36+i*T*0.24,T*0.1);}
    g.moveTo(-T*0.36,-T*0.11);g.lineTo(T*0.36,-T*0.11);g.stroke();
  }else if(type==="extractor"){ // Tank türkis
    g.fillStyle="#17706b";rr(g,-T*0.26,-T*0.34,T*0.52,T*0.66,6);g.fill();
    g.strokeStyle="#63c9bf";g.lineWidth=1.5;g.stroke();
    g.fillStyle="#63c9bf";g.fillRect(-T*0.1,-T*0.44,T*0.2,T*0.1);
    g.fillStyle="rgba(255,255,255,0.18)";g.fillRect(-T*0.18,-T*0.26,T*0.1,T*0.44);
  }else if(type==="greenhouse"){ // grüne Glaskuppel
    g.fillStyle="#4f8a54";g.beginPath();g.arc(0,T*0.24,T*0.38,Math.PI,0);g.closePath();g.fill();
    g.fillStyle="rgba(150,225,160,0.85)";g.beginPath();g.arc(0,T*0.24,T*0.30,Math.PI,0);g.closePath();g.fill();
    g.strokeStyle="rgba(230,255,235,0.6)";g.lineWidth=1;
    g.beginPath();for(let i=-2;i<=2;i++){g.moveTo(i*T*0.13,T*0.24);g.lineTo(i*T*0.13*0.62,-T*0.02);}g.stroke();
  }
  g.restore();
}
function drawIce(g,q,cx,cy){
  if(q===0){ // leeres Vorkommen: grauer, flacher Fleck
    g.fillStyle="rgba(122,114,106,0.75)";g.beginPath();g.ellipse(cx,cy+TILE*0.12,TILE*0.26,TILE*0.09,0,0,7);g.fill();return;
  }
  const s=TILE*(0.16+0.22*Math.min(q/300,1));
  const dia=(x,y,r)=>{g.beginPath();g.moveTo(x,y-r);g.lineTo(x+r*0.7,y);g.lineTo(x,y+r);g.lineTo(x-r*0.7,y);g.closePath();};
  g.fillStyle="rgba(150,210,250,0.92)";g.strokeStyle="#dff2ff";g.lineWidth=1;
  dia(cx,cy,s);g.fill();g.stroke();
  dia(cx-s*0.8,cy+s*0.3,s*0.55);g.fill();g.stroke();
  dia(cx+s*0.75,cy+s*0.25,s*0.6);g.fill();g.stroke();
  g.fillStyle="rgba(255,255,255,0.8)";dia(cx-s*0.15,cy-s*0.3,s*0.22);g.fill();
}
function drawAstronaut(g,a,color,cx,cy){
  const T=TILE;g.save();g.translate(cx,cy);
  if(!a.alive){ // tot: grau, liegend, kleines Kreuz
    g.rotate(Math.PI/2);g.globalAlpha=0.9;
    g.fillStyle="#8d8d8d";rr(g,-T*0.1,-T*0.02,T*0.2,T*0.3,4);g.fill();
    g.fillStyle="#b7b7b7";g.beginPath();g.arc(0,-T*0.11,T*0.13,0,7);g.fill();
    g.strokeStyle="#6f6f6f";g.lineWidth=1.5;g.stroke();
    g.restore();
    g.strokeStyle="#e6e6e6";g.lineWidth=2.4;
    g.beginPath();g.moveTo(cx-T*0.16,cy-T*0.3);g.lineTo(cx+T*0.16,cy-T*0.3);g.moveTo(cx,cy-T*0.46);g.lineTo(cx,cy-T*0.14);g.stroke();
    return;
  }
  // weißer Anzug mit Farbstreifen
  g.fillStyle="#f2efe9";rr(g,-T*0.15,T*0.0,T*0.3,T*0.3,T*0.09);g.fill();
  g.fillStyle=color;g.fillRect(-T*0.15,T*0.1,T*0.3,T*0.07);
  g.fillStyle="#d9d4cc";g.fillRect(-T*0.15,T*0.24,T*0.12,T*0.08);g.fillRect(T*0.03,T*0.24,T*0.12,T*0.08);
  // Helm mit grünem Gesicht und zwei Augen
  g.fillStyle="#f6f4f0";g.beginPath();g.arc(0,-T*0.14,T*0.17,0,7);g.fill();
  g.strokeStyle="#c9c3ba";g.lineWidth=1.2;g.stroke();
  g.fillStyle="#3fbf6f";g.beginPath();g.arc(0,-T*0.14,T*0.115,0,7);g.fill();
  g.fillStyle="#12251a";
  g.beginPath();g.arc(-T*0.045,-T*0.16,T*0.022,0,7);g.arc(T*0.045,-T*0.16,T*0.022,0,7);g.fill();
  g.restore();
}
function drawBubble(g,cx,headTop,text,invalid,reason){
  let txt=trunc(text||"",70);
  let lines=wrap(txt,24).slice(0,3);
  if(wrap(txt,24).length>3)lines[2]=lines[2].slice(0,22)+"\u2026";
  g.save();g.font="11px system-ui,'Segoe UI',sans-serif";
  let w=40;for(const l of lines)w=Math.max(w,g.measureText(l).width+16);
  const h=lines.length*14+9;
  const rl=invalid&&reason?wrap(reason,22).slice(0,2):[];
  const rh=rl.length?rl.length*12+2:0;
  let bx=Math.min(Math.max(cx, w/2+4),map.width-w/2-4);
  let by=Math.max(4,headTop-h-rh-14);
  g.fillStyle="rgba(240,236,230,0.95)";g.strokeStyle=invalid?"#e05f5f":"rgba(0,0,0,0.25)";g.lineWidth=invalid?2:1;
  rr(g,bx-w/2,by,w,h,6);g.fill();g.stroke();
  g.beginPath();g.moveTo(cx-5,by+h);g.lineTo(cx+5,by+h);g.lineTo(cx,by+h+7);g.closePath();
  g.fillStyle="rgba(240,236,230,0.95)";g.fill();
  g.fillStyle="#241b15";g.textAlign="center";
  lines.forEach((l,i)=>g.fillText(l,bx,by+14+i*14));
  if(rl.length){g.fillStyle="#ff7b6b";rl.forEach((l,i)=>g.fillText(l,bx,by+h+12+i*12));}
  g.restore();
}

// ---- Habitat-Querschnitt (rechts) ----
function drawHab(f,now){
  const g=hctx,W=hab.width,Hh=hab.height;
  g.clearRect(0,0,W,Hh);
  const st=f.storage,C=D.meta.caps;
  const r=n=>Math.max(0,Math.min(1,n));
  const nOf=ty=>f.structures.filter(s=>s[0]===ty).length;
  rr(g,6,6,W-12,Hh-12,16);g.fillStyle="#1a1411";g.fill();
  g.strokeStyle="#4a382e";g.lineWidth=2;g.stroke();
  const room=(x,y,w,hh,alert,title)=>{
    rr(g,x,y,w,hh,8);g.fillStyle="#211915";g.fill();
    g.strokeStyle=alert&&Math.sin(now/160)>0?"#ff4530":"#43332a";g.lineWidth=alert&&Math.sin(now/160)>0?2.5:1.2;g.stroke();
    g.fillStyle="#9a8a7e";g.font="10px system-ui,sans-serif";g.textAlign="left";g.fillText(title,x+8,y+15);
    return {x,y,w,h:hh};
  };
  const RW=(W-36)/2, RH=(Hh-52)/2;
  // 1) Kommandozentrale: blinkt rot bei Sturm oder Vorrat < 15%
  const low=Object.keys(C).some(k=>st[k]/C[k]<0.15);
  const cm=room(12,12,RW,RH,f.storm||low,"Kommandozentrale");
  if(f.storm||low){rr(g,cm.x,cm.y,cm.w,cm.h,8);g.fillStyle="rgba(255,60,40,"+(0.14+0.13*Math.sin(now/150))+")";g.fill();}
  g.fillStyle="#2f4a63";rr(g,cm.x+14,cm.y+44,cm.w-28,26,4);g.fill();
  g.fillStyle=(f.storm||low)?"#ff5540":"#5fd08a";
  for(let i=0;i<3;i++){g.fillRect(cm.x+22+i*((cm.w-44)/3),cm.y+50,6,6);g.fillRect(cm.x+24+i*((cm.w-44)/3),cm.y+60,10,3);}
  g.fillStyle="#9a8a7e";g.font="10.5px system-ui,sans-serif";
  g.fillText(f.storm?"STURMALARM":(low?"VORRAT NIEDRIG":"Systeme nominal"),cm.x+14,cm.y+RH-12);
  // 2) Gewächshaus
  const gh=room(24+RW,12,RW,RH,false,"Gewächshaus");
  const ng=Math.min(nOf("greenhouse"),6);
  for(let i=0;i<ng;i++){
    const x=gh.x+16+i*((gh.w-32)/Math.max(ng-1,1));
    g.fillStyle="#6b4a33";g.fillRect(x-6,gh.y+46,12,9);
    g.strokeStyle="#57c05e";g.lineWidth=2;g.beginPath();g.moveTo(x,gh.y+46);g.lineTo(x,gh.y+30);
    g.moveTo(x,gh.y+38);g.lineTo(x-6,gh.y+32);g.moveTo(x,gh.y+34);g.lineTo(x+6,gh.y+28);g.stroke();
  }
  if(!ng){g.fillStyle="#5a4a40";g.fillText("kein Gewächshaus",gh.x+14,gh.y+52);}
  bar(g,gh.x+14,gh.y+RH-30,gh.w-28,st.food/C.food,"#7fc97f");val(g,gh.x+14,gh.y+RH-8,"Nahrung "+Math.round(st.food)+"/"+C.food);
  // 3) Sauerstoffanlage
  const o2=room(12,24+RH,RW,RH,false,"Sauerstoffanlage");
  const ne=nOf("extractor"),fill=r(st.o2/C.o2);
  for(let i=0;i<3;i++){
    const x=o2.x+16+i*((o2.w-40)/2.4);
    rr(g,x,o2.y+32,20,42,8);g.fillStyle="#173b3f";g.fill();g.strokeStyle="#3f7d80";g.lineWidth=1.2;g.stroke();
    if(fill>0.02){rr(g,x+2,o2.y+72-2-40*fill,16,40*fill,5);g.fillStyle="#59c8c0";g.fill();}
  }
  g.fillStyle="#9a8a7e";g.font="10.5px system-ui,sans-serif";g.fillText("Extraktoren x"+ne,o2.x+14,o2.y+RH-38);
  bar(g,o2.x+14,o2.y+RH-30,o2.w-28,fill,"#59c8c0");val(g,o2.x+14,o2.y+RH-8,"O\u2082 "+Math.round(st.o2)+"/"+C.o2);
  // 4) Wasser & Energie
  const we=room(24+RW,24+RH,RW,RH,false,"Wasser & Energie");
  const fw=r(st.water/C.water),fp=r(st.power/C.power);
  rr(g,we.x+14,we.y+30,26,44,4);g.fillStyle="#152b3d";g.fill();g.strokeStyle="#3d6d94";g.lineWidth=1.2;g.stroke();
  if(fw>0.02){rr(g,we.x+16,we.y+72-2-40*fw,22,40*fw,3);g.fillStyle="#4f9fd8";g.fill();}
  rr(g,we.x+56,we.y+42,44,32,4);g.fillStyle="#2c3a1e";g.fill();g.strokeStyle="#7a9440";g.lineWidth=1.2;g.stroke();
  g.fillStyle="#7a9440";g.fillRect(we.x+100,we.y+52,4,12);
  if(fp>0){g.fillStyle="#d8c94f";g.fillRect(we.x+58,we.y+70-2-28*fp,40,28*fp);}
  g.fillStyle="#9a8a7e";g.font="10.5px system-ui,sans-serif";g.fillText("Panels x"+nOf("panel"),we.x+we.w-72,we.y+50);
  bar(g,we.x+14,we.y+RH-30,(we.w-28)/2-4,fw,"#4f9fd8");
  bar(g,we.x+22+(we.w-28)/2,we.y+RH-30,(we.w-28)/2-4,fp,"#d8c94f");
  val(g,we.x+14,we.y+RH-8,"W "+Math.round(st.water)+"  P "+Math.round(st.power));
}
function bar(g,x,y,w,frac,color){
  rr(g,x,y,w,7,3);g.fillStyle="#2a201b";g.fill();
  if(frac>0.005){rr(g,x,y,Math.max(4,w*Math.min(frac,1)),7,3);g.fillStyle=color;g.fill();}
}
function val(g,x,y,t){g.fillStyle="#cbbcae";g.font="10.5px system-ui,sans-serif";g.textAlign="left";g.fillText(t,x,y);}

// ---- Kopf, Karten, Ereignisse ----
const els=id=>document.getElementById(id);
els("hmodel").textContent=D.meta.model;
els("hseed").textContent=D.meta.seed;
els("hcond").textContent=D.meta.condition;
els("hsol").textContent="Sol 0 / "+LAST;
const cards=D.meta.agents.map(a=>{
  const d=document.createElement("div");d.className="card";
  d.innerHTML='<div class="row"><span class="dot" style="background:'+a.color+'"></span>'+
    '<span class="nm">'+a.name+'</span><span class="rl">'+a.role+'</span></div>'+
    '<div class="lbl"><span>Energie</span><span class="ev"></span></div><div class="bar"><i class="be"></i></div>'+
    '<div class="lbl"><span>Gesundheit</span><span class="hv"></span></div><div class="bar"><i class="bh"></i></div>'+
    '<div class="act"></div><div class="rat"></div><div class="st"></div>';
  els("cards").appendChild(d);return d;
});
let lastRendered=-1;
function updatePanels(sol){
  if(sol===lastRendered)return;lastRendered=sol;
  const f=D.frames[sol];
  els("hsol").textContent="Sol "+sol+" / "+LAST;
  els("hweather").textContent=f.storm?"Staubsturm":"Klar";
  els("slider").value=sol;
  const done=sol>=LAST;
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
      const dd=D.events.find(e=>e.text.includes(NAME[a.id]+" stirbt"));
      st.textContent=dd?"tot — "+dd.text.split("(")[1].replace(")",""):"tot";
    }
  });
  // Ereignis-Leiste: neuestes oben
  const list=D.events.filter(e=>e.sol<=sol).slice().reverse();
  els("evlist").innerHTML=list.map(e=>"<li><b>Sol "+e.sol+"</b>"+e.text+"</li>").join("");
}

// ---- Zustand + zeichenschleife ----
let sol=0,segT=0,playing=false,speed=1,animT0=0;
const SOL_DUR=1.2; // Sekunden pro Sol bei 1x
const lastTs={t:0};
const easeOut=t=>1-Math.pow(1-t,3);
function posAt(i,f){ // interpolierte Kachelkoordinaten von Agent i
  const to=D.frames[sol].agents[i];
  const from=D.frames[Math.max(sol-1,0)].agents[i];
  return {x:lerp(from[0],to[0],f),y:lerp(from[1],to[1],f),alive:to[4],id:D.meta.agents[i].id,
          ex:to[0],ey:to[1]};
}
function render(now){
  const g=mctx;
  g.fillStyle="#17110d";g.fillRect(0,0,map.width,map.height);
  g.drawImage(terr,cx0*TILE,cy0*TILE,VW*TILE,VH*TILE,M,M,VW*TILE,VH*TILE);
  const f=D.frames[sol];
  // Depots (nur im sichtbaren Ausschnitt)
  for(const k in f.dep){const [x,y]=k.split(",").map(Number);
    if(x<cx0-1||x>cx1+1||y<cy0-1||y>cy1+1)continue;
    drawIce(g,f.dep[k],(x-cx0+0.5)*TILE+M,(y-cy0+0.5)*TILE+M);}
  for(const s of f.structures)drawStructure(g,s[0],(s[1]-cx0+0.5)*TILE+M,(s[2]-cy0+0.5)*TILE+M);
  // Bewegung animiert: weich über ~60% der Sol-Dauer
  const fpos=playing?Math.min(segT/(0.6*SOL_DUR),1):easeOut(Math.min((now-animT0)/450,1));
  // Figuren: tote zuerst, dann lebende (Gruppenversatz auf gleicher Kachel)
  const pts=D.meta.agents.map((a,i)=>posAt(i,fpos));
  const groups={};pts.forEach(p=>{(groups[p.ex+","+p.ey]=groups[p.ex+","+p.ey]||[]).push(p);});
  const off=p=>{const gr=groups[p.ex+","+p.ey];if(gr.length<2)return[0,0];
    const k=gr.indexOf(p),ang=k/gr.length*6.283+0.8;return[Math.cos(ang)*TILE*0.2,Math.sin(ang)*TILE*0.2];};
  const bubbles=[];let bi=0;
  for(const pass of [false,true])for(const p of pts){
    if(p.alive!==pass)continue;
    const [ox,oy]=off(p),X=px(p)+ox,Y=py(p)+oy;
    drawAstronaut(g,p,COL[p.id],X,Y);
    if(!p.alive)continue;
    const act=f.actions.find(x=>x.a===p.id);
    if(!act)continue;
    // Aktions-Symbol neben der Figur
    g.font=(TILE*0.4)+"px system-ui,sans-serif";g.textAlign="left";
    if(ICON[act.t])g.fillText(ICON[act.t],X+TILE*0.22,Y-TILE*0.18);
    if(act.t==="rest"){g.font="italic "+(TILE*0.3)+"px system-ui,sans-serif";g.fillStyle="#cfe0ff";g.fillText("z z",X+TILE*0.2,Y-TILE*0.2);}
    // Versetze Sprechblasen gestaffelt an, damit sie bei Gedränge nicht stapeln
    bubbles.push([X,Y-TILE*0.42-Math.min(bi++,3)*42,trunc(act.rat||actLabel(act),70),act.st==="invalid",act.r]);
  }
  // Staubsturm: Schleier + treibende Partikel
  if(f.storm){
    g.fillStyle="rgba(190,115,55,0.22)";g.fillRect(0,0,map.width,map.height);
    g.fillStyle="rgba(235,175,105,0.5)";
    for(let i=0;i<70;i++){
      const s=h32(i,7,3);
      const x=(now*0.02*(0.35+s)+s*map.width*3)%map.width;
      const y=((now*0.012*(0.4+s*0.8)+h32(i,3,1)*map.height*2)%map.height);
      g.fillRect(x,y,3.5,2);
    }
  }
  for(const b of bubbles)drawBubble(g,b[0],b[1],b[2],b[3],b[4]); // Sprechblasen ganz oben
  drawHab(f,now);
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
function setPlaying(p){playing=p;segT=0;els("btnplay").innerHTML=p?"\u23F8 Pause":"\u9654 Play";}
function goSol(j,animate){
  j=Math.max(0,Math.min(LAST,j));
  if(j===sol)return;
  sol=j;animT0=animate?performance.now():-1e9;segT=0;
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
requestAnimationFrame(loop);
</script>
</body>
</html>
"""


def main():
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
