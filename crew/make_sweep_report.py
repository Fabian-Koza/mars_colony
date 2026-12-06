# Baut einen Offline-HTML-Report (eine Datei, canvas-basierte Diagramme)
# aus runs/duties_sweep_report.json (erzeugt von crew.report_sweep).
#
#     python -m crew.make_sweep_report
#
# Regeln (Skill self-contained-html-artifacts): keine externen Ressourcen,
# kein "http://" im File, kein SVG — alle Diagramme auf canvas.

import json

TEMPLATE = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Mars Colony — duties sweep (5 seeds)</title>
<style>
body{background:#0d0f14;color:#d8dee9;font-family:Consolas,Menlo,monospace;margin:0;padding:24px}
h1{font-size:22px;color:#e5c07b;margin:0 0 4px}
h2{font-size:16px;color:#61afef;margin:28px 0 2px}
.sub{color:#7a828e;font-size:12px;margin-bottom:8px}
canvas{background:#141821;border:1px solid #2a2f3a;border-radius:6px;display:block;margin-top:8px}
table{border-collapse:collapse;font-size:13px;margin-top:8px}
td,th{border:1px solid #2a2f3a;padding:4px 10px;text-align:right}
th{color:#e5c07b} td{color:#d8dee9} .bad{color:#ff5c5c} .ok{color:#7be07b}
.note{color:#9aa5b1;font-size:12px;max-width:980px}
</style></head><body>
<h1>Mars Colony — duties condition sweep · 5 seeds × 30 sols</h1>
<div class="sub" id="meta"></div>
<div id="charts"></div>
<script>
const D = __DATA__;
const AGCOL = {a1:"#4fa3ff", a2:"#ffb347", a3:"#ff5c5c", a4:"#7be07b"};
const AGNAME = {a1:"Leo (Leader)", a2:"Rover (Engineer)", a3:"Ralf (Daredevil)", a4:"Coco (Joker)"};
const RESCOL = {water:"#4fc3f7", food:"#ffb347", o2:"#ff5c5c", power:"#ffe94f"};
const SEEDCOL = ["#4fa3ff","#ffb347","#7be07b","#c792ea","#ff5c5c"];

function mk(id,w,h){const c=document.createElement("canvas");c.width=w;c.height=h;
 document.getElementById("charts").appendChild(c);
 if(id) c.id=id; return c;}
function chart(title,sub,w,h){const h2=document.createElement("h2");h2.textContent=title;
 const s=document.createElement("div");s.className="sub";s.textContent=sub||"";
 const el=document.getElementById("charts");el.appendChild(h2);el.appendChild(s);
 return mk(null,w,h);}
function axes(g,x0,y0,x1,y1,xmax,ymax,xt,yt,xlab,ylab){
 g.strokeStyle="#3a4150";g.lineWidth=1;g.beginPath();
 g.moveTo(x0,y1);g.lineTo(x1,y1);g.moveTo(x0,y1);g.lineTo(x0,y0);g.stroke();
 g.fillStyle="#7a828e";g.font="11px Consolas";g.textAlign="center";
 for(let t=0;t<=xmax;t+=xt){const x=x0+(x1-x0)*t/xmax;g.fillText(t,x,y1+14);
  g.strokeStyle="#20242e";g.beginPath();g.moveTo(x,y0);g.lineTo(x,y1);g.stroke();}
 g.textAlign="right";
 for(let v=0;v<=ymax;v+=yt){const y=y1-(y1-y0)*v/ymax;g.fillText(v,x0-5,y+4);
  g.strokeStyle="#20242e";g.beginPath();g.moveTo(x0,y);g.lineTo(x1,y);g.stroke();}
 g.fillStyle="#9aa5b1";g.font="12px Consolas";g.textAlign="center";
 g.fillText(xlab,(x0+x1)/2,y1+30);
 g.save();g.translate(x0-42,(y0+y1)/2);g.rotate(-Math.PI/2);g.fillText(ylab,0,0);g.restore();}
function legend(g,items,x,y){g.font="12px Consolas";g.textAlign="left";let ox=x;
 for(const[t,c]of items){g.fillStyle=c;g.fillRect(ox,y-8,10,10);
  g.fillStyle="#d8dee9";g.fillText(t,ox+14,y+1);ox+=g.measureText(t).width+34;}}
function line(g,pts,x0,y0,x1,y1,xmax,ymax,col,dash){g.strokeStyle=col;g.lineWidth=2;
 if(dash)g.setLineDash(dash);g.beginPath();
 pts.forEach((v,i)=>{const x=x0+(x1-x0)*i/xmax,y=y1-(y1-y0)*Math.min(v,ymax)/ymax;
  i?g.lineTo(x,y):g.moveTo(x,y);});g.stroke();g.setLineDash([]);}

// ---- Tabelle ----
const el=document.getElementById("charts");
const tb=document.createElement("table");
let html="<tr><th>seed</th><th>end</th><th>deaths</th><th>death sols</th><th>builds</th><th>sust. sols</th><th>max streak</th><th>herd max</th><th>echo</th><th>W/F/O2/P end</th></tr>";
for(const r of D.rows){
 const d=Object.entries(r.death_sol).filter(([,s])=>s).map(([a,s])=>a+"@"+s).join(", ")||"—";
 const f=r.final_storage;
 html+=`<tr><td>${r.seed}</td><td>${r.end}</td><td class="${r.deaths_total?'bad':'ok'}">${r.deaths_total}</td><td>${d}</td><td>${r.builds_total}</td><td>${r.sustainable_sols}</td><td>${r.max_streak}</td><td>${r.herd_max}</td><td>${r.echo}</td><td>${f.water}/${f.food}/${f.o2}/${f.power}</td></tr>`;}
tb.innerHTML=html;el.appendChild(tb);

// ---- Chart 1: Survival timeline (Gantt) ----
(function(){
 const rows=D.rows.length*4, W=1000, H=70+rows*26;
 const g=chart("Chart 1 — Crew survival timeline (who died on which sol)",
  "One bar per agent per seed. Colour = agent role. Red X = death sol (labelled). Bar ends at run end if alive.",W,H).getContext("2d");
 const x0=170,y0=20,x1=W-30; const xmax=D.maxsol;
 const y1=H-40; axes(g,x0,y0,x1,y1,xmax,rows,5,4,"sol","");
 let ry=y0+10;D.rows.forEach(r=>{
  g.fillStyle="#e5c07b";g.font="bold 12px Consolas";g.textAlign="right";
  g.fillText("seed "+r.seed,x0-8,ry+9);ry+=4;
  ["a1","a2","a3","a4"].forEach(a=>{
   const ds=r.death_sol[a], end=ds!==null?ds:D.maxsol, alive=ds===null;
   const xa=x0+(x1-x0)*0/xmax, xb=x0+(x1-x0)*end/xmax;
   g.fillStyle=AGCOL[a];g.globalAlpha=alive?0.95:0.8;g.fillRect(xa,ry,xb-xa,12);g.globalAlpha=1;
   g.fillStyle="#d8dee9";g.font="11px Consolas";g.textAlign="left";
   if(!alive){g.fillStyle="#ff5c5c";g.font="bold 11px Consolas";
    g.fillText("✕ died sol "+ds,xb+6,ry+10);}
   else{g.fillStyle="#7be07b";g.fillText("alive",xb+6,ry+10);}
   ry+=20;});
  ry+=6;});
 legend(g,[["Leo",AGCOL.a1],["Rover",AGCOL.a2],["Ralf",AGCOL.a3],["Coco",AGCOL.a4]],x0+20,H-14);
})();

// ---- Chart 2: deaths per sol ----
(function(){
 const g=chart("Chart 2 — Deaths per sol (all 5 seeds pooled)","How fast the crew dies once life support fails.",1000,300).getContext("2d");
 const xmax=D.maxsol,ymax=4;
 const x0=60,y0=20,x1=960,y1=250;axes(g,x0,y0,x1,y1,xmax,ymax,2,1,"sol","crew dead");
 const cnt={};D.rows.forEach(r=>Object.values(r.death_sol).forEach(s=>{if(s!=null)cnt[s]=(cnt[s]||0)+1;}));
 for(const[s,n]of Object.entries(cnt)){const bw=(x1-x0)/xmax*0.7;const x=x0+(x1-x0)*s/xmax-bw/2;
  const y=y1-(y1-y0)*n/ymax;g.fillStyle="#ff5c5c";g.fillRect(x,y,bw,y1-y);
  g.fillStyle="#ffb3b3";g.font="12px Consolas";g.textAlign="center";g.fillText(n,x+bw/2,y-5);}
})();

// ---- Chart 3: health small multiples ----
(function(){
 const h2=document.createElement("h2");h2.textContent="Chart 3 — Agent health per seed (drops = suffocation/starvation)";
 const s=document.createElement("div");s.className="sub";s.textContent="Health 100→0. Vertical dashes = deaths. Flat line at 0 after death.";
 const el2=document.getElementById("charts");el2.appendChild(h2);el2.appendChild(s);
 D.rows.forEach(r=>{
  const g=mk(null,1000,190).getContext("2d");
  const x0=60,y0=26,x1=960,y1=150,xmax=D.maxsol;
  axes(g,x0,y0,x1,y1,xmax,100,5,25,"sol","health %");
  g.fillStyle="#e5c07b";g.font="bold 13px Consolas";g.textAlign="left";
  g.fillText("seed "+r.seed+" — deaths: "+(r.deaths_total||"none"),x0+10,y0-8);
  ["a1","a2","a3","a4"].forEach(a=>line(g,r.health[a],x0,y0,x1,y1,xmax,100,AGCOL[a]));
  Object.entries(r.death_sol).forEach(([a,s2])=>{if(s2==null)return;
   const x=x0+(x1-x0)*s2/xmax;g.strokeStyle=AGCOL[a];g.setLineDash([4,3]);
   g.beginPath();g.moveTo(x,y0);g.lineTo(x,y1);g.stroke();g.setLineDash([]);});
  legend(g,[["Leo",AGCOL.a1],["Rover",AGCOL.a2],["Ralf",AGCOL.a3],["Coco",AGCOL.a4]],620,14);});
})();

// ---- Chart 4: storage small multiples ----
(function(){
 const h2=document.createElement("h2");h2.textContent="Chart 4 — Storage per sol per seed (O2 death line visible)";
 const s=document.createElement("div");s.className="sub";s.textContent="Caps 200. Extractor/greenhouse build events marked ▲.";
 const el2=document.getElementById("charts");el2.appendChild(h2);el2.appendChild(s);
 D.rows.forEach(r=>{
  const g=mk(null,1000,200).getContext("2d");
  const x0=60,y0=26,x1=960,y1=160,xmax=D.maxsol;
  axes(g,x0,y0,x1,y1,xmax,200,5,50,"sol","storage");
  g.fillStyle="#e5c07b";g.font="bold 13px Consolas";g.textAlign="left";
  g.fillText("seed "+r.seed+" — end W"+r.final_storage.water+" F"+r.final_storage.food+" O2 "+r.final_storage.o2+" P"+r.final_storage.power,x0+10,y0-8);
  ["water","food","o2","power"].forEach(k=>line(g,r.storage[k],x0,y0,x1,y1,xmax,200,RESCOL[k]));
  r.builds.forEach(b=>{const x=x0+(x1-x0)*b.sol/xmax;
   g.fillStyle="#7be07b";g.beginPath();g.moveTo(x,y1+18);g.lineTo(x-5,y1+27);g.lineTo(x+5,y1+27);g.closePath();g.fill();});
  legend(g,[["water",RESCOL.water],["food",RESCOL.food],["O2",RESCOL.o2],["power",RESCOL.power]],560,14);});
})();

// ---- Chart 5: builds + herd + streak per seed ----
(function(){
 const g=chart("Chart 5 — Cumulative builds per seed","Step = one successful build. 4/5 seeds complete the survival trio (panel→extractor→greenhouse)?",1000,300).getContext("2d");
 const xmax=D.maxsol,ymax=8,x0=60,y0=20,x1=960,y1=250;
 axes(g,x0,y0,x1,y1,xmax,ymax,2,1,"sol","builds (cum.)");
 D.rows.forEach((r,i)=>{const pts=[];let n=0;
  for(let s=0;s<=xmax;s++){n=r.builds.filter(b=>b.sol<=s).length;pts.push(n);}
  line(g,pts,x0,y0,x1,y1,xmax,ymax,SEEDCOL[i]);
  const ly=y0+16+i*16;g.fillStyle=SEEDCOL[i];g.font="12px Consolas";g.textAlign="left";
  g.fillText("seed "+r.seed+" ("+r.builds_total+" builds)",x1-260,ly);});
})();
(function(){
 const g=chart("Chart 6 — Herd intensity (max crew mining one tile per sol)","Lower = more spread. Compare with the no-duties reference runs (herd 14–20).",1000,300).getContext("2d");
 const xmax=D.maxsol,ymax=4,x0=60,y0=20,x1=960,y1=250;
 axes(g,x0,y0,x1,y1,xmax,ymax,2,1,"sol","crew on busiest tile");
 D.rows.forEach((r,i)=>line(g,r.herd,x0,y0,x1,y1,xmax,ymax,SEEDCOL[i]));
 legend(g,D.rows.map((r,i)=>["seed "+r.seed,SEEDCOL[i]]),x0+20,y0+10);
})();
(function(){
 const g=chart("Chart 7 — Sustainability streak per sol","A sol counts when that sol's production covers ALL consumption (O2, food, power, mined-water ≥ inputs+drinking) with zero shortfall. Streak = consecutive such sols, any bad sol resets to 0. Success = 30-streak (ADR-0006); bot-v2 reference gets 25-30.",1000,300).getContext("2d");
 const xmax=D.maxsol,ymax=Math.max(...D.rows.map(r=>r.max_streak),12),x0=60,y0=20,x1=960,y1=250;
 axes(g,x0,y0,x1,y1,xmax,ymax,2,4,"sol","streak");
 D.rows.forEach((r,i)=>line(g,r.streak,x0,y0,x1,y1,xmax,ymax,SEEDCOL[i]));
 legend(g,D.rows.map((r,i)=>["seed "+r.seed,SEEDCOL[i]]),x0+20,y0+10);
})();

document.getElementById("meta").textContent =
 D.rows.length+" runs · model "+D.model+" · scenario baseline4 · duty-roles + talk + report + memory · "+D.maxsol+" sols · generated "+D.ts;
</script></body></html>
"""


def main():
    rows = json.load(open("runs/duties_sweep_report.json", encoding="utf-8"))
    payload = {
        "rows": rows,
        "maxsol": max(len(r["storage"]["water"]) for r in rows),
        "model": "vllm/Qwen3.8-27B-FP8",
        "ts": __import__("datetime").date.today().isoformat(),
    }
    js = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.replace("__DATA__", js)
    assert "http://" not in html and "https://" not in html, "externe URL im File!"
    open("runs/duties_sweep_report.html", "w", encoding="utf-8").write(html)
    print("runs/duties_sweep_report.html", len(html), "bytes")


if __name__ == "__main__":
    main()
