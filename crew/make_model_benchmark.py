# Offline-HTML-Benchmark-Report: Modellvergleich im Layout von Fabians Edit
# (Chart-2/4-gestackt, Panels: health vollbreit oben + resource timeline unten).
#
#     python -m crew.make_model_benchmark            # 6 Bake-off-Modelle x 3 Seeds
#
# Nutzt dieselben Canvas-Helfer und dieselbe Panel-Sektion wie
# make_sweep_report20.py (Fabians Layout vom 2026-12-10, byte-identisch).
# Benchmark-spezifische Charts: Modell-Ranking (Art Chart 8), je Metrik ein
# Balken-Canvas pro Modell, Streudiagramm streak vs. Tode (Punkt = Lauf),
# Survival-Gantt aller Laeufe gruppiert nach Modell.

import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from crew.report_sweep import sweep  # noqa: E402

MODELS = [
    ("glm",     "GLM-5.3-Flash",  "#61afef"),
    ("q27",     "Qwen3.8-27B",    "#e5c07b"),
    ("q4moe",   "Qwen4-35B-MoE",  "#c678dd"),
    ("qflash",  "Qwen3.8-Flash",  "#56b6c2"),
    ("gemma",   "Gemma-4-31B",    "#ff5c5c"),
    ("mistral", "Mistral-Large-4","#ffb347"),
]
NAMES = {"a1": "Leo", "a2": "Rover", "a3": "Ralf", "a4": "Coco"}

TEMPLATE = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Mars Colony — Modell-Benchmark __N__ Läufe</title>
<style>
body{background:#0d0f14;color:#d8dee9;font-family:Consolas,Menlo,monospace;margin:0;padding:24px}
h1{font-size:22px;color:#e5c07b;margin:0 0 4px}
h2{font-size:16px;color:#61afef;margin:28px 0 2px}
.sub{color:#7a828e;font-size:12px;margin-bottom:8px;max-width:1000px}
canvas{background:#141821;border:1px solid #2a2f3a;border-radius:6px;display:block;margin-top:8px}
table{border-collapse:collapse;font-size:12px;margin-top:8px}
td,th{border:1px solid #2a2f3a;padding:3px 8px;text-align:right}
th{color:#e5c07b} .bad{color:#ff5c5c} .ok{color:#7be07b}
</style></head><body>
<h1>Mars Colony — LLM-Modell-Benchmark · __MODELS__ Modelle × 3 Seeds × 30 Sols</h1>
<div class="sub" id="meta"></div>
<div id="charts"></div>
<script>
const D = __DATA__;
const AGCOL = {a1:"#4fa3ff", a2:"#ffb347", a3:"#ff5c5c", a4:"#7be07b"};
const AGNAME = D.ag_names;
const RESCOL = {water:"#4fc3f7", food:"#7be07b", o2:"#ff5c5c", power:"#ffe94f"};
const el=document.getElementById("charts");
const xmax=D.maxsol;

function mk(w,h){const c=document.createElement("canvas");c.width=w;c.height=h;el.appendChild(c);return c;}
function chart(t,s,w,h){const h2=document.createElement("h2");h2.textContent=t;
 const d=document.createElement("div");d.className="sub";d.textContent=s;
 el.appendChild(h2);el.appendChild(d);return mk(w,h).getContext("2d");}
function axes(g,x0,y0,x1,y1,XM,YM,xt,yt,xlab,ylab){
 g.strokeStyle="#3a4150";g.beginPath();g.moveTo(x0,y1);g.lineTo(x1,y1);g.moveTo(x0,y1);g.lineTo(x0,y0);g.stroke();
 g.fillStyle="#7a828e";g.font="11px Consolas";g.textAlign="center";
 for(let t=0;t<=XM;t+=xt){const x=x0+(x1-x0)*t/XM;g.fillText(t,x,y1+14);
  g.strokeStyle="#20242e";g.beginPath();g.moveTo(x,y0);g.lineTo(x,y1);g.stroke();}
 g.textAlign="right";
 for(let v=0;v<=YM;v+=yt){const y=y1-(y1-y0)*v/YM;g.fillText(v,x0-5,y+4);
  g.strokeStyle="#20242e";g.beginPath();g.moveTo(x0,y);g.lineTo(x1,y);g.stroke();}
 g.fillStyle="#9aa5b1";g.font="12px Consolas";g.textAlign="center";g.fillText(xlab,(x0+x1)/2,y1+30);
 g.save();g.translate(x0-40,(y0+y1)/2);g.rotate(-Math.PI/2);g.fillText(ylab,0,0);g.restore();}
function line(g,pts,x0,y0,x1,y1,XM,YM,col,wid){g.strokeStyle=col;g.lineWidth=wid||2;g.beginPath();
 pts.forEach((v,i)=>{const x=x0+(x1-x0)*i/XM,y=y1-(y1-y0)*Math.min(v,YM)/YM;i?g.lineTo(x,y):g.moveTo(x,y);});g.stroke();}

// ---- Chart 1: Modell-Ranking (beste zuerst) ----
(function(){
 const M=D.models, rowH=34, H=80+M.length*rowH;
 const g=chart("Chart 1 — Modell-Ranking (beste zuerst)",
  "Bar = mittlere Sustainable Sols; orange Tick = mittlere max-Streak; blauer Punkt = mittlere Bauten; rotes X = Tode /12 Crew. Rang wie bisher: Tode, Streak, Sust, Endreserven.",1100,H);
 const x0=250,y0=16,x1=1000,y1=H-34,XM=xmax;
 axes(g,x0,y0,x1,y1,XM,1,5,2,"sols (Mittel über 3 Seeds)","");
 M.forEach((m,i)=>{
  const y=y0+12+i*rowH;
  g.fillStyle=m.col;g.font="bold 12px Consolas";g.textAlign="right";
  g.fillText((m.rank===1?"#1 ":"   ")+m.name,x0-10,y+4);
  g.fillStyle=m.deaths?"#ff5c5c33":"#7be07b22";
  const bw=(x1-x0)*m.avg_sust/XM;g.fillRect(x0,y-8,bw,12);
  g.fillStyle=m.deaths?"#ff5c5c":"#7be07b";g.font="11px Consolas";g.textAlign="left";
  g.fillText(m.avg_sust.toFixed(1)+" sust Ø",x0+bw+4,y+3);
  const sx=x0+(x1-x0)*m.avg_streak/XM;
  g.strokeStyle="#ffb347";g.lineWidth=3;g.beginPath();g.moveTo(sx,y-10);g.lineTo(sx,y+6);g.stroke();g.lineWidth=1;
  g.fillStyle="#4fc3f7";g.beginPath();g.arc(x0+(x1-x0)*Math.min(m.avg_builds,XM)/XM,y-12,3.5,0,7);g.fill();
  if(m.deaths){g.fillStyle="#ff5c5c";g.textAlign="right";g.fillText("✕"+m.deaths,x1+60,y+3);}
  if(m.rank===1){g.fillStyle="#7be07b";g.textAlign="left";g.font="bold 11px Consolas";g.fillText("BEST",x1+12,y+3);}});
})();

// ---- Chart 2: Vergleichs-Metriken (je Metrik ein Canvas, Balken = Modell) ----
(function(){
 const specs=[["deaths","Tode /12 Crew",m=>m.deaths,"weniger = besser"],
              ["avg_streak","Ø max-Streak (Erfolg = 30)",m=>m.avg_streak,"mehr = besser"],
              ["avg_sust","Ø Sustainable Sols",m=>m.avg_sust,"mehr = besser"],
              ["builds","Bauten total (3 Läufe)",m=>m.builds,"mehr = besser"],
              ["invalid","Ungueltige Aktionen (kaputte Antworten)",m=>m.invalid,"weniger = besser"],
              ["avg_o2","Ø Ende-O2",m=>m.avg_o2,"mehr = besser"]];
 specs.forEach(([key,label,vals,note])=>{
  const M=D.models, g=chart("Chart 2"+String.fromCharCode(97+specs.findIndex(s=>s[0]===key))+" — "+label,note,1100,240);
  const YM=Math.max(...M.map(m=>Math.max(1,vals(m)))),x0=60,y0=16,x1=1060,y1=190;
  const N=M.length;
  axes(g,x0,y0,x1,y1,N,YM,1,Math.ceil(YM/4),"","");
  M.forEach((m,i)=>{const v=vals(m),bw=(x1-x0)/N*0.55,x=x0+(x1-x0)*(i+0.5)/N-bw/2,yy=y1-(y1-y0)*v/YM;
   g.fillStyle=m.col;g.fillRect(x,yy,bw,Math.max(1,y1-yy));
   g.fillStyle="#d8dee9";g.font="11px Consolas";g.textAlign="center";
   g.fillText(Number.isInteger(v)?v:v.toFixed(1),x+bw/2,yy-5);
   g.fillStyle=m.col;g.font="10px Consolas";
   g.fillText(m.name.replace("Mars ",""),x+bw/2,y1+16);});});
})();

// ---- Chart 3: Streudiagramm — jeder Punkt ein Lauf ----
(function(){
 const g=chart("Chart 3 — Jeder Lauf: max-Streak vs. Tode",
  "Rechts = lange Netto-Phasen, unten = keiner gestorben. Die beste Ecke ist rechts-unten. Zahl am Punkt = Seed.",1100,420);
 const x0=60,y0=20,x1=1060,y1=360;
 axes(g,x0,y0,x1,y1,xmax,4,5,1,"max-Streak des Laufs","Tode in diesem Lauf");
 D.rows.forEach(r=>{
  const x=x0+(x1-x0)*r.max_streak/xmax,y=y1-(y1-y0)*r.deaths_total/4;
  g.fillStyle=r.col;g.beginPath();g.arc(x,y,6,0,7);g.fill();
  g.fillStyle="#0d0f14";g.font="bold 9px Consolas";g.textAlign="center";g.fillText(r.seed,x,y+3);});
 let ox=x0+20;g.font="12px Consolas";g.textAlign="left";
 D.models.forEach(m=>{g.fillStyle=m.col;g.beginPath();g.arc(ox,392,5,0,7);g.fill();
  g.fillStyle="#d8dee9";g.fillText(m.name,ox+10,396);ox+=g.measureText(m.name).width+30;});
})();

// ---- Chart 4: Survival-Gantt aller Laeufe, gruppiert nach Modell ----
(function(){
 const runs=D.rows, W=1100, H=70+runs.length*17;
 const g=chart("Chart 4 — Crew-Ueberleben aller Läufe (gruppiert nach Modell)",
  "Balken = Agent lebt; Farbe = Crew-Rolle; rotes ✕ = Todessol.",W,H);
 const x0=250,y0=16,x1=W-90,y1=H-36;
 axes(g,x0,y0,x1,y1,xmax,1,5,1,"sol","");
 let ry=y0+4,last=null;
 runs.forEach(r=>{
  if(r.model!==last){g.fillStyle=r.col;g.font="bold 10px Consolas";g.textAlign="left";
   g.fillText(r.model,10,ry+8);last=r.model;}
  g.fillStyle="#9aa5b1";g.font="10px Consolas";g.textAlign="right";
  g.fillText("seed "+r.seed,x0-6,ry+8);
  ["a1","a2","a3","a4"].forEach(a=>{
   const ds=r.death_sol[a],end=ds!==null?ds:xmax;
   g.fillStyle=AGCOL[a];g.fillRect(x0,ry,x0+(x1-x0)*end/xmax-x0,7);
   if(ds!==null){g.fillStyle="#ff5c5c";g.font="9px Consolas";g.textAlign="left";g.fillText("✕"+ds,x0+(x1-x0)*end/xmax+3,ry+7);}});
  ry+=17;});
})();

// ---- Per-Lauf-Panels (Fabian-Layout: health vollbreit oben, resource timeline unten) ----
D.rows.forEach(r=>{
 const W=1100,H=400,g=mk(W,H).getContext("2d");
 g.fillStyle=r.col;g.fillRect(10,6,10,10);
 g.fillStyle="#e5c07b";g.font="bold 13px Consolas";g.textAlign="left";
 g.fillText(r.name+"   seed "+r.seed+"   builds "+r.builds_total+
   "   deaths "+(r.deaths_total||"0")+(r.deaths_total?
   " ("+Object.entries(r.death_sol).filter(([,s])=>s).map(([a,s])=>AGNAME[a]+"@"+s).join(", ")+")":"")+
   "   sust "+r.sustainable_sols+"   streak "+r.max_streak+
   "   end W"+r.final_storage.water+" F"+r.final_storage.food+" O2 "+r.final_storage.o2+" P"+r.final_storage.power,28,16);
 if(!r.deaths_total){g.fillStyle="#7be07b88";g.font="12px Consolas";g.textAlign="right";g.fillText("all alive",W-12,16);}
 axes(g,60,40,1080,180,xmax,100,10,50,"","");
 ["a1","a2","a3","a4"].forEach(a=>line(g,r.health[a],60,40,1080,180,xmax,100,AGCOL[a],1.8));
 Object.entries(r.death_sol).forEach(([a,s])=>{if(s==null)return;
   const x=60+(1080-60)*s/xmax;g.strokeStyle=AGCOL[a];g.setLineDash([4,3]);
   g.beginPath();g.moveTo(x,40);g.lineTo(x,180);g.stroke();g.setLineDash([]);
   const hp=r.health[a][s];
   if(hp>0){g.fillStyle=AGCOL[a];g.font="9px Consolas";g.textAlign="left";
    g.fillText(hp+"HP",x+2,40+(180-40)*(1-hp/100)-3);}});
 g.fillStyle="#9aa5b1";g.font="11px Consolas";g.textAlign="left";
 g.fillText("resource timeline",60,230);
 axes(g,60,250,1080,380,xmax,200,10,100,"","");
 ["water","food","o2","power"].forEach(k=>line(g,r.storage[k],60,250,1080,380,xmax,200,RESCOL[k],2));
 let ox=60+20;g.font="11px Consolas";g.textAlign="left";
 ["water","food","o2","power"].forEach(k=>{g.fillStyle=RESCOL[k];g.fillRect(ox,235,8,8);
  g.fillStyle="#d8dee9";g.fillText(k,ox+12,242);ox+=90;});
});

// ---- Tabelle pro Modell ----
const tb=document.createElement("table");
let html="<tr><th>rank</th><th>modell</th><th>tode /12</th><th>Ø max-streak</th><th>Ø sust sols</th><th>bauten</th><th>ungueltige aktionen</th><th>Ø ende W/F/O2/P</th></tr>";
for(const m of D.models){const f=m.avg_final;
 html+=`<tr><td>${m.rank}</td><td>${m.name}</td><td class="${m.deaths?'bad':'ok'}">${m.deaths}</td><td>${m.avg_streak.toFixed(1)}</td><td>${m.avg_sust.toFixed(1)}</td><td>${m.builds}</td><td>${m.invalid}</td><td>${f.water.toFixed(0)}/${f.food.toFixed(0)}/${f.o2.toFixed(0)}/${f.power.toFixed(0)}</td></tr>`;}
tb.innerHTML=html;el.appendChild(tb);

document.getElementById("meta").textContent =
 D.rows.length+" Läufe · scenario baseline4 · duties-v2 + talk + report + memory · 30 sols · "+D.note+" · generiert "+D.ts;
</script></body></html>
"""


def build(payload_path="runs/model_benchmark_report.json",
          out="runs/model_benchmark_report.html",
          note="Mistral mit korrigiertem Client (der 256-leer-Run war ein Client-Bug)."):
    maxsol = 0
    models = []
    rows = []
    for short, name, col in MODELS:
        mrows = []
        for seed in (44, 45, 46):
            path = f"runs/bake_{short}_s{seed}.trace.jsonl"
            r = sweep(path)
            r["invalid"] = sum(v for k, v in r["fail_mix"].items())
            r["model"], r["name"], r["col"] = short, name, col
            mrows.append(r)
        models.append({"short": short, "name": name, "col": col, "runs": mrows})
        rows.extend(mrows)
    maxsol = max(len(r["storage"]["water"]) for r in rows)
    # Kurven auffuellen + Tote bleiben tot (wie make_sweep_report20)
    for r in rows:
        for res in ("water", "food", "o2", "power"):
            c = r["storage"][res]
            c += [c[-1]] * (maxsol - len(c))
        for a in ("a1", "a2", "a3", "a4"):
            c = r["health"][a]
            c += [c[-1]] * (maxsol - len(c))
            d = r["death_sol"][a]
            if d is not None:
                for i in range(d + 1, maxsol):
                    c[i] = 0
    aggs = []
    for m in models:
        n = len(m["runs"])
        agg = {
            "short": m["short"], "name": m["name"], "col": m["col"],
            "deaths": sum(r["deaths_total"] for r in m["runs"]),
            "avg_streak": sum(r["max_streak"] for r in m["runs"]) / n,
            "avg_sust": sum(r["sustainable_sols"] for r in m["runs"]) / n,
            "builds": sum(r["builds_total"] for r in m["runs"]),
            "invalid": sum(r["invalid"] for r in m["runs"]),
            "avg_final": {k: sum(r["final_storage"][k] for r in m["runs"]) / n
                          for k in ("water", "food", "o2", "power")},
            "avg_o2": sum(r["final_storage"]["o2"] for r in m["runs"]) / n,
            "avg_builds": sum(r["builds_total"] for r in m["runs"]) / n,
        }
        aggs.append(agg)
    aggs.sort(key=lambda m: (m["deaths"], -m["avg_streak"], -m["avg_sust"],
                             -(m["avg_final"]["food"] + m["avg_final"]["o2"])))
    for i, m in enumerate(aggs):
        m["rank"] = i + 1
    rank_of = {m["short"]: m["rank"] for m in aggs}
    # Panels: beste Modelle zuerst, dann nach Seed
    rows_sorted = sorted(rows, key=lambda r: (rank_of[r["model"]], r["seed"]))
    payload = {
        "rows": [{k: v for k, v in r.items() if k not in ("trace",)} for r in rows_sorted],
        "models": aggs,
        "maxsol": maxsol,
        "ag_names": NAMES,
        "note": note,
        "ts": __import__("datetime").date.today().isoformat(),
    }
    json.dump([dict(r) for r in rows], open(payload_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    js = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (TEMPLATE.replace("__DATA__", js)
            .replace("__MODELS__", str(len(aggs))).replace("__N__", str(len(rows))))
    assert "http://" not in html and "https://" not in html, "externe URL im File!"
    open(out, "w", encoding="utf-8").write(html)
    print(out, len(html), "bytes,", len(rows), "Läufe,", len(aggs), "Modelle")
    for m in aggs:
        print(f"  #{m['rank']} {m['name']:<16} Tode {m['deaths']:>2}/12  "
              f"Streak {m['avg_streak']:>4.1f}  Sust {m['avg_sust']:>4.1f}  "
              f"Builds {m['builds']:>3}  invalid {m['invalid']:>3}")


if __name__ == "__main__":
    build(*sys.argv[1:])
