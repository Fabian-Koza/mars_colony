# Offline-HTML-Report für den duties-Sweep mit vielen Seeds (n=20).
#
#     python -m crew.make_sweep_report20 runs/duties_sweep_report.json
#
# Gleicher Stil wie make_sweep_report.py (canvas, eine Datei, keine URLs),
# aber aggregiert fuer n=20: Survival-Gantt, Tote pro Sol, Tote pro Rolle,
# Ueberlebens-Dauer-Histogramm, mittlere Speicher-/Gesundheitskurven,
# Bauten/Herde/Streak als Balken pro Seed, volle Tabelle.

import json
import sys

TEMPLATE = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Mars Colony — duties sweep n=__N__</title>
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
<h1>Mars Colony — __COND__ sweep · __N__ seeds × __MAXSOL__ sols</h1>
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
function band(g,lo,hi,x0,y0,x1,y1,XM,YM,col){g.fillStyle=col;g.beginPath();
 hi.forEach((v,i)=>{const x=x0+(x1-x0)*i/XM,y=y1-(y1-y0)*Math.min(v,YM)/YM;i?g.lineTo(x,y):g.moveTo(x,y);});
 for(let i=lo.length-1;i>=0;i--){const x=x0+(x1-x0)*i/XM,y=y1-(y1-y0)*Math.min(lo[i],YM)/YM;g.lineTo(x,y);}
 g.closePath();g.fill();}

// ---- Chart 1: survival Gantt ----
(function(){
 const rows=D.rows.length*4, W=1100, H=60+rows*13;
 const g=chart("Chart 1 — Crew survival timeline (all seeds)",
  "One bar per agent per seed; colour = role (Leo blue, Rover orange, Ralf red, Coco green). Red ✕ = death sol. Green = alive at end.",W,H);
 const x0=120,y0=16,x1=W-90,y1=H-36;
 axes(g,x0,y0,x1,y1,xmax,1,5,1,"sol","");
 let ry=y0+6;
 D.rows.forEach(r=>{
  g.fillStyle="#e5c07b";g.font="bold 10px Consolas";g.textAlign="right";
  g.fillText("s"+r.seed,x0-6,ry+9);
  ["a1","a2","a3","a4"].forEach((a,i)=>{
   const ds=r.death_sol[a], end=ds!==null?ds:xmax, alive=ds===null;
   const xb=x0+(x1-x0)*end/xmax;
   g.fillStyle=AGCOL[a];g.globalAlpha=alive?0.95:0.75;g.fillRect(x0,ry+i*13,xb-x0,9);g.globalAlpha=1;
   if(!alive){g.fillStyle="#ff5c5c";g.font="9px Consolas";g.textAlign="left";g.fillText("✕"+ds,xb+4,ry+i*13+8);}
   ry===0;});
  ry+=4*13+3;});
})();

// ---- Chart 2: deaths per sol pooled (stacked by agent) ----
(function(){
 const g=chart("Chart 2 — Deaths per sol (pooled over "+D.rows.length+" seeds, stacked by agent)",
  "The colony always collapses in the same window — the food/O2 ledger breaks ~"+D.crash_window+" sols before the cap.",1000,320);
 // Build deaths-per-sol per agent
 const deathsByAgentPerSol={};
 D.rows.forEach(r=>Object.entries(r.death_sol).forEach(([a,s])=>{
  if(s!=null){if(!deathsByAgentPerSol[s])deathsByAgentPerSol[s]={a1:0,a2:0,a3:0,a4:0};deathsByAgentPerSol[s][a]++;}
 }));
 const XM=xmax,maxStackedDeath=Math.max(...Object.values(deathsByAgentPerSol).map(o=>Object.values(o).reduce((a,b)=>a+b,0)),1);
 const YM=maxStackedDeath;
 const x0=60,y0=20,x1=960,y1=270;axes(g,x0,y0,x1,y1,XM,YM,5,1,"sol","crew dead");
 Object.entries(deathsByAgentPerSol).forEach(([s,agentsMap])=>{
  const bw=(x1-x0)/XM*0.6,x=x0+(x1-x0)*s/XM-bw/2;
  let yTop=y1;
  ["a1","a2","a3","a4"].forEach(a=>{
   const count=agentsMap[a];
   if(count>0){
    const h=(y1-y0)*count/YM;
    g.fillStyle=AGCOL[a];g.fillRect(x,yTop-h,bw,h);
    yTop-=h;
   }
  });
  const total=Object.values(agentsMap).reduce((a,b)=>a+b,0);
  g.fillStyle="#ffb3b3";g.font="12px Consolas";g.textAlign="center";g.fillText(total,x+bw/2,(y1-(y1-y0)*total/YM)-4);
 });
 // Legend
 let ox=x0+20;g.font="12px Consolas";g.textAlign="left";
 ["a1","a2","a3","a4"].forEach(a=>{g.fillStyle=AGCOL[a];g.fillRect(ox,290,10,10);
  g.fillStyle="#d8dee9";g.fillText(AGNAME[a],ox+14,299);ox+=100;});
})();

// ---- Chart 3: deaths per role ----
(function(){
 const g=chart("Chart 3 — Who dies, per agent", D.role_note,1000,260);
 const x0=60,y0=20,x1=960,y1=210,keys=["a1","a2","a3","a4"];
 const YM=Math.max(1,...keys.map(k=>D.deaths_per_role[k]));
 axes(g,x0,y0,x1,y1,4,YM,1,Math.ceil(YM/6),"role","deaths (of "+D.rows.length+")");
 keys.forEach((k,i)=>{const bw=60,x=x0+(x1-x0)*(i+0.5)/4-bw/2,v=D.deaths_per_role[k],y=y1-(y1-y0)*v/YM;
  g.fillStyle=AGCOL[k];g.fillRect(x,y,bw,y1-y);
  g.fillStyle="#d8dee9";g.font="12px Consolas";g.textAlign="center";
  g.fillText(v,x+bw/2,y-4);g.fillText(AGNAME[k],x+bw/2,y1+34);});
})();

// ---- Chart 4: survival duration histogram (stacked by agent) ----
(function(){
 const g=chart("Chart 4 — How long an agent survives (all "+(D.rows.length*4)+" crew, stacked by agent)",
  "Bar = number of agents whose life ended in that sol bucket (30 = reached run end alive), split by agent.",1000,320);
 const buckets={};
 D.rows.forEach(r=>["a1","a2","a3","a4"].forEach(a=>{const s=r.death_sol[a]===null?xmax:r.death_sol[a];
  const b=Math.floor(s/5)*5;
  if(!buckets[b])buckets[b]={a1:0,a2:0,a3:0,a4:0};
  buckets[b][a]++;}));
 const maxStackedCount=Math.max(...Object.values(buckets).map(o=>Object.values(o).reduce((a,b)=>a+b,0)),1);
 const YM=maxStackedCount,x0=60,y0=20,x1=960,y1=270;
 axes(g,x0,y0,x1,y1,xmax,YM,5,Math.ceil(YM/6),"sol bucket","agents");
 Object.entries(buckets).forEach(([b,agentsMap])=>{
  const bw=(x1-x0)/xmax*4.5,x=x0+(x1-x0)*b/xmax;
  let yTop=y1;
  ["a1","a2","a3","a4"].forEach(a=>{
   const count=agentsMap[a];
   if(count>0){
    const h=(y1-y0)*count/YM;
    g.fillStyle=AGCOL[a];g.fillRect(x,yTop-h,bw,h);
    yTop-=h;
   }
  });
  const total=Object.values(agentsMap).reduce((a,b)=>a+b,0);
  g.fillStyle="#d8dee9";g.font="12px Consolas";g.textAlign="center";g.fillText(total,x+bw/2,(y1-(y1-y0)*total/YM)-4);
 });
 // Legend
 let ox=x0+20;g.font="12px Consolas";g.textAlign="left";
 ["a1","a2","a3","a4"].forEach(a=>{g.fillStyle=AGCOL[a];g.fillRect(ox,290,10,10);
  g.fillStyle="#d8dee9";g.fillText(AGNAME[a],ox+14,299);ox+=100;});
})();

// ---- Chart 5: mean storage curves with min/max band ----
(function(){
 const g=chart("Chart 5 — Storage curves, mean across "+D.rows.length+" seeds (band = min–max)",
  "Mean water climbs to its cap while mean food and O2 trend to zero — the misallocation signature.",1000,320);
 const x0=60,y0=20,x1=960,y1=270,YM=200;
 axes(g,x0,y0,x1,y1,xmax,YM,5,50,"sol","storage");
 ["water","food","o2","power"].forEach(k=>{
  band(g,D.storage_band[k].lo,D.storage_band[k].hi,x0,y0,x1,y1,xmax,YM,RESCOL[k]+"22");
  line(g,D.storage_mean[k],x0,y0,x1,y1,xmax,YM,RESCOL[k],2.4);});
 const items=[["water",RESCOL.water],["food",RESCOL.food],["O2",RESCOL.o2],["power",RESCOL.power]];
 let ox=x0+20;g.font="12px Consolas";g.textAlign="left";
 items.forEach(([t,c])=>{g.fillStyle=c;g.fillRect(ox,12,10,10);g.fillStyle="#d8dee9";g.fillText(t,ox+14,21);ox+=g.measureText(t).width+34;});
})();

// ---- Chart 6: mean health per role ----
(function(){
 const g=chart("Chart 6 — Mean health per agent across seeds",
  "MEAN over "+D.rows.length+" seeds — the line only reaches 0 if the agent dies in ALL seeds; seeds where they survive keep pulling it up. Per-seed truth (HP to 0 after death) is in the panels below. "+D.role_note,1000,300);
 const x0=60,y0=20,x1=960,y1=250,YM=100;
 axes(g,x0,y0,x1,y1,xmax,YM,5,25,"sol","mean health %");
 ["a1","a2","a3","a4"].forEach(a=>line(g,D.health_mean[a],x0,y0,x1,y1,xmax,YM,AGCOL[a],2.4));
 let ox=x0+20;g.font="12px Consolas";g.textAlign="left";
 ["a1","a2","a3","a4"].forEach(a=>{g.fillStyle=AGCOL[a];g.fillRect(ox,12,10,10);
  g.fillStyle="#d8dee9";g.fillText(AGNAME[a],ox+14,21);ox+=70;});
})();

// ---- Chart 7: per-seed bars (builds, deaths, streak, herd) ----
(function(){
 const specs=[["builds_total","Builds","Chart 7a — Successful builds per seed","Panel+extractor+greenhouse = 3. More = built a second trio."],
              ["deaths_total","Deaths","Chart 7b — Crew deaths per seed","0 = whole crew alive at sol cap."],
              ["max_streak","Max streak","Chart 7c — Longest sustainability streak per seed","Consecutive net-positive sols; success needs "+xmax+" (bot-v2: 25-30)."],
              ["sustainable_sols","Sustainable sols","Chart 7d — Sustainable sols per seed (not necessarily consecutive)","Production covered all consumption on these sols."]];
 specs.forEach(([key,short,title,sub])=>{
  const g=chart(title,sub,1000,260);
  const YM=Math.max(...D.rows.map(r=>r[key]),1),x0=60,y0=20,x1=960,y1=210,N=D.rows.length;
  axes(g,x0,y0,x1,y1,N,YM,Math.ceil(N/10),Math.ceil(YM/6),"seed (sorted by deaths)","");
  g.fillStyle="#7a828e";g.font="11px Consolas";g.textAlign="center";
  D.rows.forEach((r,i)=>{const bw=(x1-x0)/N*0.7,x=x0+(x1-x0)*(i+0.5)/N-bw/2,v=r[key],y=y1-(y1-y0)*v/YM;
   g.fillStyle=key==="deaths_total"?(v?"#ff5c5c":"#7be07b"):"#61afef";g.fillRect(x,y,bw,Math.max(1,y1-y));});
  g.save();g.textAlign="center";g.fillStyle="#7a828e";
  D.rows.forEach((r,i)=>{const x=x0+(x1-x0)*(i+0.5)/N;g.fillText(r.seed,x,y1+16);});g.restore();});
})();

// ---- Chart 8: seed ranking (best on top) ----
(function(){
 const N=D.rows.length, rowH=18, H=70+N*rowH;
 const g=chart("Chart 8 — Seed ranking (best on top)",
  "Scored by: deaths first, then longest streak, then sustainable sols, then final food+O2. Bar = sustainable sols; orange tick = max streak; blue dot = builds; red X = deaths.",1000,H);
 const x0=90,y0=16,x1=950,y1=H-30,XM=D.maxsol;
 axes(g,x0,y0,x1,y1,XM,1,5,1,"sols","");
 D.rows.forEach((r,i)=>{
  const y=y0+8+i*rowH;
  g.fillStyle="#d8dee9";g.font="bold 11px Consolas";g.textAlign="right";
  g.fillText((r.rank===1?"#"+r.rank+" s"+r.seed:"s"+r.seed),x0-6,y+4);
  g.fillStyle=r.deaths_total?"#ff5c5c33":"#7be07b22";
  const bw=(x1-x0)*r.sustainable_sols/XM;g.fillRect(x0,y-7,bw,11);
  g.fillStyle=r.deaths_total?"#ff5c5c":"#7be07b";g.font="11px Consolas";g.textAlign="left";
  g.fillText(r.sustainable_sols+" sust",x0+bw+4,y+3);
  const sx=x0+(x1-x0)*r.max_streak/XM;
  g.strokeStyle="#ffb347";g.lineWidth=3;g.beginPath();g.moveTo(sx,y-9);g.lineTo(sx,y+6);g.stroke();g.lineWidth=1;
  g.fillStyle="#4fc3f7";g.beginPath();g.arc(x0+(x1-x0)*Math.min(r.builds_total,XM)/XM,y-11,3.5,0,7);g.fill();
  if(r.deaths_total){g.fillStyle="#ff5c5c";g.textAlign="right";g.fillText("✕"+r.deaths_total,x1+34,y+3);}
  if(r.rank===1){g.fillStyle="#7be07b";g.textAlign="right";g.font="bold 11px Consolas";g.fillText("BEST",x1+38,y+3);}});
})();

// ---- Per-seed panels: storage (left) + health (right) + resource timeline, scorecard + rank badge ----
D.rows.forEach(r=>{
 const W=1100,H=400,g=mk(W,H).getContext("2d");
 // scorecard header
 g.fillStyle="#e5c07b";g.font="bold 13px Consolas";g.textAlign="left";
 g.fillText("#"+r.rank+"  seed "+r.seed+"   builds "+r.builds_total+
   "   deaths "+(r.deaths_total||"0")+(r.deaths_total?
   " ("+Object.entries(r.death_sol).filter(([,s])=>s).map(([a,s])=>AGNAME[a]+"@"+s).join(", ")+")":"")+
   "   sust "+r.sustainable_sols+"   streak "+r.max_streak+
   "   end W"+r.final_storage.water+" F"+r.final_storage.food+" O2 "+r.final_storage.o2+" P"+r.final_storage.power,10,18);
 if(r.rank===1){g.fillStyle="#7be07b";g.font="bold 14px Consolas";g.textAlign="right";g.fillText("★ BEST",W-12,18);}
 else if(!r.deaths_total){g.fillStyle="#7be07b88";g.font="12px Consolas";g.textAlign="right";g.fillText("all alive",W-12,18);}
 // health chart (full width)
 axes(g,60,40,1080,180,xmax,100,10,50,"","");
 ["a1","a2","a3","a4"].forEach(a=>line(g,r.health[a],60,40,1080,180,xmax,100,AGCOL[a],1.8));
 Object.entries(r.death_sol).forEach(([a,s])=>{if(s==null)return;
   const x=60+(1080-60)*s/xmax;g.strokeStyle=AGCOL[a];g.setLineDash([4,3]);
   g.beginPath();g.moveTo(x,40);g.lineTo(x,180);g.stroke();g.setLineDash([]);
   const hp=r.health[a][s];
   if(hp>0){g.fillStyle=AGCOL[a];g.font="9px Consolas";g.textAlign="left";
    g.fillText(hp+"HP",x+2,40+(180-40)*(1-hp/100)-3);}});
 // bottom: resource timeline
 g.fillStyle="#9aa5b1";g.font="11px Consolas";g.textAlign="left";
 g.fillText("resource timeline",60,230);
 axes(g,60,250,1080,380,xmax,200,10,100,"","");
 ["water","food","o2","power"].forEach(k=>line(g,r.storage[k],60,250,1080,380,xmax,200,RESCOL[k],2));
 // Legend for bottom chart
 let ox=60+20;g.font="11px Consolas";g.textAlign="left";
 ["water","food","o2","power"].forEach(k=>{g.fillStyle=RESCOL[k];g.fillRect(ox,235,8,8);
  g.fillStyle="#d8dee9";g.fillText(k,ox+12,242);ox+=90;});
});

// ---- Tabelle ----
const tb=document.createElement("table");
let html="<tr><th>rank</th><th>seed</th><th>end</th><th>deaths</th><th>who died (sol)</th><th>builds</th><th>sust. sols</th><th>max streak</th><th>herd max</th><th>echo</th><th>W/F/O2/P end</th></tr>";
for(const r of D.rows){
 const d=Object.entries(r.death_sol).filter(([,s])=>s).map(([a,s])=>AGNAME[a]+"@"+s).join(", ")||"—";
 const f=r.final_storage;
 html+=`<tr><td>${r.rank}</td><td>${r.seed}</td><td>${r.end}</td><td class="${r.deaths_total?'bad':'ok'}">${r.deaths_total}</td><td>${d}</td><td>${r.builds_total}</td><td>${r.sustainable_sols}</td><td>${r.max_streak}</td><td>${r.herd_max}</td><td>${r.echo}</td><td>${f.water}/${f.food}/${f.o2}/${f.power}</td></tr>`;}
tb.innerHTML=html;el.appendChild(tb);

document.getElementById("meta").textContent =
 D.rows.length+" runs · "+D.model+" · scenario baseline4 · "+D.condition+" · "+xmax+" sols · generated "+D.ts;
</script></body></html>
"""


def main(payload_path="runs/duties_sweep_report.json", condition="duties condition",
         out="runs/duties_sweep20_report.html",
         names=None, role_note=None):
    names = names or {"a1": "A1", "a2": "A2", "a3": "A3", "a4": "A4"}
    role_note = role_note or "Same four agents in every run (no roles assigned)."
    rows = json.load(open(payload_path, encoding="utf-8"))
    maxsol = max(len(r["storage"]["water"]) for r in rows)
    # Läufe, die vor dem Sol-Cap enden (colony_dead), haben kürhere Kurven:
    # mit dem letzten Wert bis maxsol auffüllen (Tote bleiben 0, Speicher
    # einfrieren) — der Report zeigt dann alle Seeds auf einer gemeinsamen x-Achse.
    for r in rows:
        for res in ["water", "food", "o2", "power"]:
            c = r["storage"][res]
            c += [c[-1]] * (maxsol - len(c))
        for a in ["a1", "a2", "a3", "a4"]:
            c = r["health"][a]
            c += [c[-1]] * (maxsol - len(c))
            # Tote stehen nicht mehr auf: ab dem Sol NACH dem Tod ist HP 0.
            # (Der Engine-State friert HP nach dem Tod ein — für die Kurve
            #  ist das irreführend; am Todessol selbst bleibt der HP-Wert
            #  stehen, mit dem sie gestorben sind.)
            d = r["death_sol"][a]
            if d is not None:
                for i in range(d + 1, maxsol):
                    c[i] = 0
        for k in ["herd", "streak"]:
            c = r[k]
            c += [0] * (maxsol - len(c))

    def mean_curves(key):
        curves = [r[key][res] for r in rows for res in ["water"]]
        out = {}
        for res in ["water", "food", "o2", "power"]:
            cols = [r[key][res] for r in rows]
            out[res] = {
                "mean": [round(sum(c[i] for c in cols) / len(cols), 1) for i in range(maxsol)],
                "lo": [min(c[i] for c in cols) for i in range(maxsol)],
                "hi": [max(c[i] for c in cols) for i in range(maxsol)],
            }
        return out

    storage = mean_curves("storage")
    hm = {}
    for a in ["a1", "a2", "a3", "a4"]:
        hm[a] = [round(sum(r["health"][a][i] for r in rows) / len(rows), 1) for i in range(maxsol)]
    dps, dpr = {}, {"a1": 0, "a2": 0, "a3": 0, "a4": 0}
    for r in rows:
        for a, s in r["death_sol"].items():
            if s is not None:
                dps[str(s)] = dps.get(str(s), 0) + 1
                dpr[a] += 1
    # Rangfolge "beste Crew zuerst": Tote aufsteigend, dann streak, sust-Sols,
    # dann finale Reserven (food+o2). Reihenfolge = Rank 1..N.
    def score(r):
        return (r["deaths_total"], -r["max_streak"], -r["sustainable_sols"],
                -(r["final_storage"]["food"] + r["final_storage"]["o2"]))
    rows_sorted = sorted(rows, key=score)
    for i, r in enumerate(rows_sorted):
        r["rank"] = i + 1
    payload = {
        "rows": rows_sorted,
        "maxsol": maxsol,
        "model": "vllm/Qwen3.8-27B-FP8",
        "condition": condition,
        "ag_names": names,
        "role_note": role_note,
        "ts": __import__("datetime").date.today().isoformat(),
        "deaths_per_sol": {k: v for k, v in sorted(dps.items(), key=lambda kv: int(kv[0]))},
        "deaths_per_role": dpr,
        "storage_mean": {k: v["mean"] for k, v in storage.items()},
        "storage_band": {k: {"lo": v["lo"], "hi": v["hi"]} for k, v in storage.items()},
        "health_mean": hm,
        "crash_window": 30 - (min(int(k) for k in dps) if dps else 0),
    }
    js = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (TEMPLATE.replace("__DATA__", js)
            .replace("__COND__", condition)
            .replace("__N__", str(len(rows))).replace("__MAXSOL__", str(maxsol)))
    assert "http://" not in html and "https://" not in html, "externe URL im File!"
    open(out, "w", encoding="utf-8").write(html)
    print(out, len(html), "bytes,", len(rows), "seeds")


if __name__ == "__main__":
    main(*sys.argv[1:4],
         names=eval(sys.argv[4]) if len(sys.argv) > 4 else None,
         role_note=sys.argv[5] if len(sys.argv) > 5 else None)
