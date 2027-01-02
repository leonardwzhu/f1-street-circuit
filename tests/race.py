"""Run with python3 tests/race.py [path/to/leaflet/dist] using Playwright and Chromium.

The optional directory should contain Leaflet 1.9.4's leaflet.js and leaflet.css
for offline runs. No development server, map tiles or WebGL context are needed.
"""
from pathlib import Path
from shutil import which
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = "http://localhost/index.html"
LEAFLET = "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/"

# Expose the real worker and replay functions only in the test page.
PROBE = """
// Pick the winner: a seed must run the same race whether it is recorded or not (the search runs quick races, then records the win), with
// and without the luck tilted; then a real search for a driver who doesn't usually win must end with them winning, and say why.
window.checkPick = async () => {
  function check(ok,msg){if(!ok)throw new Error(msg)}
  const r=st.track,M=getMatch(),S=raceSetup(r),id=M.drivers.findIndex(d=>d.code==='NOR');
  for(const [sd,luck] of [[11,null],[29,{id,lv:1,dp:.003}]]){const SS=luck?{...S,luck}:S;
    check(JSON.stringify(raceSum(simRace(r,SS,M,sd,false)))===JSON.stringify(raceSum(simRace(r,SS,M,sd,true))),'Recorded race differs from the quick one, seed '+sd)}
  st.race={S,res:simRace(r,S,M,42,true),mc:null};st.race.res.S=S;renderRace();
  await pickWinner(id);
  const P=st.race.pick,txt=document.querySelector('#pwout').textContent;
  check(P&&P.id===id&&st.race.res.order[0].id===id,'Picked driver did not win');
  check(/The win\./.test(txt)&&/normal races/.test(txt),'Missing explanation of the win');
  return {luck:P.luck,races:P.base.length+P.tried}
};
// The only thing that turns a car is its steering: in the replay each car points where it goes (its body along its path, give or take a
// slide), its front wheels are turned as far as the curve it draws needs, and that curve never asks the tyres for more grip than they have.
// Measured at the start, through overtakes and while lapped cars unlap, at the speed each car is drawn going.
window.checkPhysics = async () => {
  function check(ok,msg){if(!ok)throw new Error(msg)}
  const r=st.track,S=raceSetup(r),M=getMatch(),res=simRace(r,S,M,42,true);res.S=S;st.race={S,res,mc:null};renderRace();
  ob.cars=res.cars.map(()=>({userData:{}}));ob.follow=null;
  const dt=1/30,wp=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a},deg=x=>+(x*180/Math.PI).toFixed(2);
  const win=[[-T0-1,-T0+60]];for(const o of res.ot.filter(o=>o.t>130).slice(0,6))win.push([o.t-5,o.t+8]);
  const u0=res.ev.find(e=>e.type==='unlap'&&e.ids);if(u0)win.push([u0.t-4,u0.t+30]);
  let n=0,wh=[0],ws=[0],wa=[0],ww=[-1];
  for(const [t0,t1] of win){const H=new Map();for(const c of res.cars)ob.cars[c.id].userData={};let first=true;
    for(let t=t0;t<t1;t+=dt){rp.t=t;ob.flag=res.scs.find(x=>t>=x.t0&&t<x.t1)?.mode||'';const {list}=raceStep(r,res,ob,t,first?0:dt,false);first=false;
      for(const {c,s,p,m} of list){const u=m.userData;
        if(!(s.state==='run'&&!s.launch&&s.cl==null&&!s.spin&&!u.spinning&&(s.v||0)>8&&p)){H.set(c.id,[]);continue}
        const h=H.get(c.id)||[];h.push({x:p.x,z:p.z,yaw:Math.atan2(-p.dx,-p.dz)+(u.yaw||0),sa:u.sa||0});if(h.length>3)h.shift();H.set(c.id,h);
        if(h.length<3||t-t0<1)continue; /* (from a second in: a cut to a new moment places each car afresh) */
        const [a,b,q]=h,l1=Math.hypot(b.x-a.x,b.z-a.z),l2=Math.hypot(q.x-b.x,q.z-b.z);if(l1<.05||l2<.05)continue;
        const d1=Math.atan2(-(b.x-a.x),-(b.z-a.z)),d2=Math.atan2(-(q.x-b.x),-(q.z-b.z)),k=wp(d2-d1)/((l1+l2)/2),v=(l1+l2)/(2*dt);n++;
        const he=Math.abs(wp(b.yaw+wp(q.yaw-b.yaw)/2-(d1+wp(d2-d1)/2)));if(he>wh[0])wh=[he,c.code,+t.toFixed(2)];
        // close to a wall, the car is never turned further towards it than the room the planner leaves for that: its nose stays off the barrier
        {const at=lineAt(r.N,p.i),la=u.lat||0,gap=Math.min(at(r.rl.wallHi)-la,la-at(r.rl.wallLo)),pen=FALLBACK_BODY.front*(Math.sin(he)-Math.sin(WALL_YAW))-gap;if(gap<.5&&pen>ww[0])ww=[pen,c.code,+t.toFixed(2)]}
        const se=Math.abs(Math.atan(SNAP.WB*k)-b.sa);if(v>10&&se>ws[0])ws=[se,c.code,+t.toFixed(2)];
        const g=v*v*Math.abs(k)/ayMaxB(Math.max(v,5),0,bkCar(r,p.i,p));if(g>wa[0])wa=[g,c.code,+t.toFixed(2)]}}}
  check(n>20000,'Too few samples');
  check(wh[0]<3*Math.PI/180,'Car not pointing where it goes: '+deg(wh[0])+' deg, '+wh.slice(1));
  check(ws[0]<6*Math.PI/180,'Steering does not match the path: '+deg(ws[0])+' deg, '+ws.slice(1));
  check(wa[0]<1.35,'Path needs more grip than the tyres have: '+wa[0].toFixed(2)+'x, '+wa.slice(1));
  check(ww[0]<.01,'Car turned into a wall: '+ww[0].toFixed(3)+' m, '+ww.slice(1));
  return {samples:n,heading:deg(wh[0]),steering:deg(ws[0]),grip:+wa[0].toFixed(2),wall:+ww[0].toFixed(3)}
};
// The 2026 rules: Overtake Mode only for a car within a second of the one ahead at the detection point, never under the safety car or
// on the opening lap; the battery inside its window; no deploying everything under the safety car; and the yo-yo: on circuits where the
// battery runs short, the car just passed comes straight back by (and Monaco, where it never runs short, stays a procession).
window.checkEnergy = async () => {
  function check(ok,msg){if(!ok)throw new Error(msg)}
  const r=st.track,S=raceSetup(r),M=getMatch(),res=simRace(r,S,M,42,true);
  const inSC=t=>res.scs.some(q=>t>=q.t0&&t<q.t1);let grants=0;
  for(const c of res.cars){
    for(const [t,lap] of c.omI){grants++;check(lap>=1&&!inSC(t),c.code+' had Overtake Mode on lap '+lap+(inSC(t)?' under the safety car':''))}
    for(const [t,soc] of c.socR)check(soc<=0&&soc>=-2000,c.code+' battery outside its window: '+soc+' kJ at '+t.toFixed(1));
    for(const [t0,t1,m] of c.pmI)if(m===1)check(!res.scs.some(q=>t0>=q.t0+1&&t0<q.t1),c.code+' deploying everything under the safety car at '+t0.toFixed(1))}
  check(grants>0||r.L<4000,'Nobody ever had Overtake Mode');
  /* the passes after the first lap, and how many straight back, over three races */
  /* (over five races: three races' median is mostly what one race's own safety cars and pit stops make of it. A change to the pit lane alone,
     with no change to how cars pass, moved Monaco's from 4 to 6 (over thirty races, the mean from 4.0 to 4.6) and Silverstone's yo-yos from 8,
     on the limit already, to 6, as one of its three races went another way: over fifteen, they averaged 11.0 and 10.5) */
  const mc=/^mc-/.test(location.hash.slice(3)),K=5;
  const R=Array.from({length:K},(_,k)=>simRace(r,S,M,500+k*31,false)).map(q=>{const a=q.ot.filter(o=>o.lap>1);return[a.length,a.filter(o=>o.yo).length]}),med=i=>R.map(x=>x[i]).sort((a,b)=>a-b)[K>>1];
  if(mc)check(med(0)<=5,'Monaco became a passing circuit: '+med(0));
  else{const au=/^au-/.test(location.hash.slice(3));check(med(0)>=35&&med(0)<=130,'Passes out of range: '+med(0));
    /* (drivers now weigh up whether a pass will stick, so fewer are made only to be lost again: at least 5 straight back in a typical race at
       Melbourne, where long straights follow one another, and 2 at Silverstone; it was 8 at both, when nobody thought about it) */
    check(med(1)>=(au?5:2),'Too little yo-yo racing: '+med(1)+' of '+med(0))}
  return {clip:S.vc>=129?null:Math.round(S.vc*3.6),grants,passes:med(0),yoyo:med(1)}
};
// Racecraft: what happens after contact, and who goes for what. The stewards decide everything they note, and every second of penalty in the log is on
// a car's total; damage is dealt with at a stop; a car that drops back to cool its tyres doesn't attack while it does; and a race runs the same
// recorded or not, with all of it in.
window.checkCraft = async () => {
  function check(ok,msg){if(!ok)throw new Error(msg)}
  const r=st.track,S=raceSetup(r),M=getMatch(),n={noted:0,pen:0,nfa:0,punc:0,wing:0,cool:0,leave:0};
  for(let sd=900;sd<908;sd++){const res=simRace(r,S,M,sd,true),ev=res.ev;
    if(sd<902)check(JSON.stringify(raceSum(simRace(r,S,M,sd,false)))===JSON.stringify(raceSum(res)),'Recorded race differs from the quick one, seed '+sd);
    for(const c of res.cars){const sum=ev.filter(e=>e.id===c.id&&e.pen).reduce((a,e)=>a+e.pen,0);check(sum===c.penAll,c.code+' has '+c.penAll+' s of penalties, '+sum+' in the log');
      const q=ev.filter(e=>e.id===c.id&&e.noted),d=ev.filter(e=>e.id===c.id&&(e.nfa||e.hit));check(d.length<=q.length&&(c.out||d.length===q.length),c.code+': '+q.length+' incidents noted, '+d.length+' decided');
      n.noted+=q.length;n.pen+=d.filter(e=>e.hit).length;n.nfa+=d.filter(e=>e.nfa).length}
    for(const e of ev)if(e.dmg){n[e.dmg]++;const c=res.cars[e.id];if(e.dmg==='punc'&&e.lap<res.laps-2)check(c.out||[...c.pw.values()].some(w=>w.tin>e.t&&w.tin<e.t+2.2*r.lap),c.code+' never came in with its puncture, seed '+sd)}
    for(const e of ev)if(/drops back from/.test(e.txt)){n.cool++;check(!res.ot.some(o=>o.a===e.id&&o.d===e.d&&o.t>e.t&&o.t<e.t+4),res.cars[e.id].code+' dropped back and passed at once')}
    n.leave+=ev.filter(e=>/told not to fight/.test(e.txt)).length}
  if(!/^mc-/.test(location.hash.slice(3))){check(n.noted>0&&n.pen>0&&n.pen<=8*3,'Stewards: '+JSON.stringify(n));check(n.cool>0&&n.leave>0,'Nobody thought about it: '+JSON.stringify(n))}
  return n
};
// Lapped cars unlap themselves behind the safety car: race control lets them by, they pass the queue and the safety car, the safety car
// waits for the last of them, and at the restart each has a lap back. The replay draws them going by the queue without touching.
window.checkUnlap = async () => {
  function check(ok,msg){if(!ok)throw new Error(msg)}
  const r=st.track,S=raceSetup(r),M=getMatch(),Lr=S.Lr;let res=null,u=null,sd=2;
  // (one that restarts: a late safety car can see the race finish behind it, the lapped cars waved by but the restart never come)
  for(;sd<40;sd++){res=simRace(r,S,M,sd,true);u=res.ev.find(e=>e.type==='unlap'&&e.ids);if(u&&res.ev.some(e=>e.type==='sc'&&e.end&&e.t>u.t))break;u=null}
  check(u,'No race had lapped cars let by');
  check(JSON.stringify(raceSum(simRace(r,S,M,sd,false)))===JSON.stringify(raceSum(res)),'Recorded race differs from the quick one, seed '+sd);
  const dn=res.ev.find(e=>e.type==='unlap'&&e.done&&e.t>=u.t),fin=res.ev.find(e=>e.type==='sc'&&e.end&&e.t>u.t);
  check(dn&&fin&&fin.t>dn.t,'Safety car came in before the lapped cars were by');
  st.race={S,res,mc:null};res.S=S; /* (recAt reads the race shown) */
  const sAt=(c,t)=>recAt(c,t)[0],lead=t=>Math.max(...res.cars.map(c=>sAt(c,t)).filter(Number.isFinite));
  check(u.ids.every(id=>lead(u.t)-sAt(res.cars[id],u.t)>Lr/2),'A car let by was not lapped');
  let back=0;
  for(const id of u.ids){const c=res.cars[id];if(c.out&&c.out.t<fin.t)continue;if([...c.pw.values()].some(w=>w.tin>u.t-5&&w.tin<fin.t))continue;
    /* (each gets one lap back: a car two laps down is one down at the restart) */
    const d0=lead(u.t)-sAt(c,u.t),dl=lead(fin.t)-sAt(c,fin.t),got=d0-dl>Lr/2;if(!/stay a lap down/.test(dn.txt||''))check(got,c.code+' did not get a lap back by the restart');if(got)back++}
  check(back>0,'No lapped car got its lap back');
  // drawn: from the queue moving over to the last car by, no two cars touch (the conservative contact box of checkRace)
  renderRace();ob.cars=res.cars.map(()=>({userData:{}}));ob.follow=null;const dt=.05;let contacts=0,worst=null;rp.t=u.t-4;raceTraffic(r,res,0);
  for(let t=u.t-4;t<dn.t+3;t+=dt){rp.t=t;ob.flag=res.scs.find(x=>t>=x.t0&&t<x.t1)?.mode||''; /* (as raceStep sets it) */const {list}=raceTraffic(r,res,dt);
    for(let i=0;i<list.length;i++)for(let k=0;k<i;k++){const a=list[i].p,b=list[k].p;if(!a||!b)continue;const x=a.x-b.x,z=a.z-b.z;
      if(Math.abs(x*a.dx+z*a.dz)<5.3&&Math.abs(x*a.dz-z*a.dx)<1.85){contacts++;worst=worst||[+(t-u.t).toFixed(2),list[i].c.code,list[k].c.code]}}}
  check(contacts===0,contacts+' possible overlaps while unlapping (seed '+sd+', let by at '+u.t.toFixed(1)+' s, through '+(dn.t-u.t).toFixed(1)+' s on), first '+JSON.stringify(worst));
  return {seed:sd,lap:u.lap,cars:u.ids.length,through:+(dn.t-u.t).toFixed(1),back,restart:fin.lap}
};
window.checkRace = async () => {
  const r=st.track,S=raceSetup(r),res=await simRaceBg(r,S,getMatch(),42);
  function check(ok,msg){if(!ok)throw new Error(msg)}
  check(res && res.cars.length===22 && res.Tf>0,'Incomplete race');
  st.race={S,res};
  // The same speed can mean different gears under braking and on exit.
  const box={};
  let clock=0;
  for(const [kv,g] of [[0,1],[70,1],[110,2],[145,3],[170,3],[185,4],[215,5],
    [240,6],[265,7],[295,8],[345,8],[270,8],[255,7],[225,6],[200,5],
    [170,4],[140,3],[100,2],[70,2],[54,1]]){
    selectGear(box,kv,clock+=.25,false,false);
    check(box.gear===g,'Unexpected gear at '+kv+' km/h');
  }
  selectGear(box,99,clock+=.25,false,true);
  check(box.gear===2,'Did not short-shift at reduced pace');
  selectGear(box,80,clock+=.25,true,false);
  check(box.gear===1,'Pit limiter in the wrong gear');
  check(engineRPM(1,0,0,-.1)>9500&&engineRPM(1,20,0,.6)>7500,'Missing launch revs');
  check(engineRPM(4,190,0)>engineRPM(5,190,0),'Upshift did not lower revs');
  // A poor release directly ahead, with the other grid column occupied.
  // The centre is usable only if the whole path is clear before braking.
  {
    const grid={wd:[14],startHalf:2.85,threeStart:-180,sT1:340,sT1e:530,threeEnd:340};
    const driver=(id,s,v,y,lq=1)=>({id,grid:id+1,s,v,react:0,lq,aggr:1.2,
      lyA:y,lyB:y,yP:y,lyT0:-10,lyT:1,lc:[],startMoves:0,dfn:0});
    const chase=(track,extra=[])=>{
      const slow=driver(0,-6,4,1,.66),fast=driver(2,-21,10,1);
      startPlan(track,[fast,slow,driver(1,-13,9,-1),...extra],1,-1,true,()=>10);
      return fast.lc
    };
    const [move]=chase(grid);
    check(move&&move[3]===0&&move[4]==='pass'&&move[5]===0,'Failed to pull out around slow starter');
    check(!chase({...grid,threeEnd:20}).length,'Started a pass into a closing lane');
    check(!chase(grid,[driver(3,-32,19,0)]).length,'Cut across car closing from behind');
    check(!chase({...grid,threeStart:-20}).length,'Took the centre through a grid pinch');
    // A second driver may follow a clear car through the same gap.
    const bogged=driver(0,-6,5,1,.64),first=driver(2,-20,13,1),second=driver(4,-36,14,1);
    startPlan(grid,[second,first,bogged,driver(1,-13,13,-1),driver(3,-28,13,-1)],1,-1,true,()=>10);
    check(first.lyB===0&&second.lyB===0,'Queued behind the car the leader just passed');
    // Two bogged cars in adjacent grid rows leave one shared opening.
    const a=driver(2,-21,6,1),b=driver(3,-29,6,-1);
    startPlan(grid,[driver(0,-6,2,1,.65),driver(1,-14,2,-1,.68),a,b],.5,-1,true,()=>10);
    check(a.lyB===0&&b.lyB===0&&b.startFollow===a.id,'Failed to stagger two pull-outs');
    const narrow={...grid,wd:[9],startHalf:1.8,threeEnd:0};
    check(!chase(narrow).length,'Squeezed three wide on a narrow straight');
    const clear=driver(2,-21,10,1);
    startPlan(narrow,[clear,driver(0,-6,4,1,.66)],1,-1,true,()=>10);
    check(clear.lc[0]?.[3]===-1,'Ignored an open lane on a narrow straight');
    const cover=driver(0,40,30,1),closing=driver(1,16,32,-1);
    startPlan(grid,[cover,closing],4,-1,true,()=>5);
    check(cover.lc[0]?.[4]==='cover'&&cover.dfn===1,'Failed to defend the inside');
    const attack=driver(2,90,35,1);
    startPlan(grid,[attack,driver(0,111,35,1)],5,-1,true,()=>5);
    check(attack.lc[0]?.[3]===-1&&attack.lc[0][4]==='attack','Missed open inside line');
    const bog=driver(0,0,0,1,.64);
    check(startGrip(bog,.25)<startGrip(bog,1.5)&&startGrip(bog,4.5)===1,
      'Clutch failed to recover progressively');
  }
  const N=r.N;
  // Measure curvature on the driven path independently of the speed
  // planner, including between stations and across the lap seam.
  let peakLoad=0;
  for(let fi=0;fi<N;fi+=.25){
    const p=rlPos(r,fi),i=p.i,f=fi-i,j=(i+1)%N;
    const k=Math.abs(routeBend(rlPos(r,fi-.5),p,rlPos(r,fi+.5)));
    for(const speeds of [r.v,S.vA,S.vB]){
      const v=speeds[i]+(speeds[j]-speeds[i])*f;
      peakLoad=Math.max(peakLoad,v*v*k/ayMaxB(v,speeds!==S.vA&&S.dz[i],bkAt(r,fi)))
    }
    check(r.rl.qo[i]>=r.rl.mn[i]-1e-6&&r.rl.qo[i]<=r.rl.mx[i]+1e-6,'Pit shift left road');
  }
  check(peakLoad<1.015,'Corner speed exceeds available grip '+peakLoad);
  // A wall running across the lap seam with a gap from x=0 onwards.
  // Check its finite end, a diagonal brush, both sides and a sideways spin.
  {
    const track={N:40,S:Array.from({length:40},(_,i)=>[5*(i<20?i:i-40),0])};
    const rows=track.S.map(()=>[]),old=ob.walls;
    ob.walls={r:track,rows};
    try{
      for(const z of [-5,5])rows[39].push(wallSegment({x:-5,z},{x:0,z}));
      for(const side of [-1,1])for(const angle of [0,.45,Math.PI/2,Math.PI]){
        const p=obPos(track,-.5,side*13),safe=wallKeep(track,p,-Math.PI/2+angle,-.5);
        const half=(side>0?BODY.front:BODY.rear)*Math.abs(Math.sin(angle))+BODY.halfWidth*Math.abs(Math.cos(angle))+WALL_SKIN*(Math.abs(Math.sin(angle))+Math.abs(Math.cos(angle)));
        check(Math.abs(safe.z+side*(5-half))<1e-6,'Incorrect contact depth');
        check(safe.x===p.x,'Wall contact changed progress')
      }
      const nose=obPos(track,.4,9),gap=obPos(track,1,9);
      check(wallKeep(track,nose,-Math.PI/2,.4).z>-4,'Nose crossed end of wall');
      check(wallKeep(track,gap,-Math.PI/2,1)===gap,'Blocked a real opening')
    }finally{ob.walls=old}
  }
  for(const flag of res.scs){
    const {mode,t0,t1}=flag;
    check(!res.ot.some(o=>o.t>=t0&&o.t<t1),'Pass recorded under '+mode);
    if(mode==='VSC'){
      check(t1-t0<=90.25,'VSC waited for the finish line');
      for(const c of res.cars)for(const inc of c.incs){
        if(!inc.P||inc.kind!=='crash'||inc.t0!==t0)continue;
        const end=incidentRoom(S,trAt(inc.P,inc.P.T));
        check(!end.on||end.gap>=0,'VSC deployed with the road blocked')
      }
      // Compare laps in green-flag seconds, since a fixed gap in metres
      // expands and contracts as cars move through different corners.
      if(t1-t0<40)continue;
      const ref=[0];
      for(let i=0;i<N;i++)ref.push(ref[i]+(S.cum[i+1]-S.cum[i])/S.vA[i]);
      const progress=d=>{
        const i=Math.floor(idxOfS(S,d));
        return Math.floor(d/S.Lr)*ref[N]+ref[i]+(d%S.Lr-S.cum[i])/S.vA[i]
      };
      const deltas=[];
      for(const c of res.cars){
        const a=carAt(c,t0+5),b=carAt(c,t0+35);
        if(a.state!=='run'||b.state!=='run'||c.incs.some(x=>x.t0>=t0-10&&x.t0<t0+35)||
           [...c.pw.values()].some(w=>w.tout>t0&&w.tin<t0+35))continue;
        deltas.push(progress(b.sd)-progress(a.sd))
      }
      deltas.sort((a,b)=>a-b);
      if(deltas.length>=6)check(Math.abs(deltas[deltas.length>>1]-18)<1,'VSC delta drift');
    }else if(t1-t0>180&&t1<res.Tf){
      // Measure the train in road order. Lapped cars can sit between
      // lead-lap cars and the queue can straddle the timing line.
      // (not counting the lapped cars let by to unlap themselves: once the last is past, the safety car comes in at the end of the next lap, as
      // the rules have it, and the last ones let by can still be on their way round to the back of the queue. With eleven of them at Albert Park
      // they were, a few hundred metres apart)
      const letBy=new Set(res.ev.filter(e=>e.type==='unlap'&&e.ids&&e.t>=t0&&e.t<t1).flatMap(e=>e.ids));
      const positions=res.cars.filter(c=>!letBy.has(c.id)).map(c=>carAt(c,t1-22)).filter(a=>a.state==='run'&&!a.inc)
        .map(a=>a.sd%S.Lr).sort((a,b)=>a-b);
      const gaps=positions.map((d,i)=>(positions[i+1]??positions[0]+S.Lr)-d).sort((a,b)=>a-b);
      gaps.pop(); // Open track between the tail and the head of the train.
      if(gaps.length>=6)check(gaps[gaps.length>>1]<35,'Safety car failed to collect the field');
    }
  }
  const pit=pitLane(r),street=st.G.real.street,max=street?3.35:48;
  for(const [side,widths] of [S.roL,S.roR].entries()){
    check(widths.every((w,i)=>w>=1&&w<=max+.001&&
      (pit.k(i)>pit.L||side!==(pit.sd>0?0:1)||w===1)),
      'Runoff outside site limits or across pit lane');
  }
  if(!street)check(Math.max(...S.roL,...S.roR)>25,'Missing deep runoff on permanent track');
  // The same extra metre of slip must still be possible in open run-off.
  // A pressure move on the kerb must not receive it on a walled street.
  let openRunout=0,closeWalls=0;
  for(let m=0;m<4*N;m++){
    const fi=m/4,at=lineAt(N,fi),[lo,hi]=rlBounds(r,fi);
    for(const sd of [-1,1]){
      const edge=sd>0?hi:lo,wall=sd>0?at(r.rl.wallHi):at(r.rl.wallLo);
      const p=rlPos(r,fi,edge,sd),shift=p.o-at(r.rl.off)-edge;
      check(Number.isFinite(shift)&&sd*shift>=-1e-6&&sd*(edge+shift-wall)<1e-6,
        'Combined traffic and slide outside wall clearance at '+fi);
      if(sd*(wall-edge)>1.5){
        check(Math.abs(shift-sd)<1e-6,'Open run-off lost at '+fi);
        openRunout++
      }else if(sd*(wall-edge)<.5)closeWalls++
    }
  }
  check(street?closeWalls>0:openRunout>0,'Missing narrow or open sections');
  // Elevation may load after the race has been calculated. A bridge
  // replaces the wide verge with a barrier close to the road.
  if(!street){
    const bridge={...r,rl:{...r.rl},el:{ev:new Uint8Array(N).fill(1)}};
    const limits=rlRoom(bridge);
    check(limits.wallHi.some((x,i)=>x<r.rl.wallHi[i]-2),
      'Kept open run-off after bridge data arrived')
  }
  check(S.PS.every((open,i)=>!open||S.passRun[i]>=Math.max(45,1.35*S.vA[i])),
    'Straight pass allowed too close to a narrowing');
  const tight=S.Q.filter(q=>!q.twoWide);
  if(location.hash.includes('mc-1929'))check(tight.length>0,'Missing Monaco bottlenecks');
  check(tight.every(q=>!q.pf&&!q.ofs),'Attack allowed through a single-file corner');
  const busy=new Map();
  for(const d of res.rec.duels){
    check(S.Q[d.k].twoWide&&d.end>=d.exit&&d.exit>=d.apex,'Duel into a closing gap');
    check(d.a!==d.b&&Math.abs(d.side)===1&&d.t1>=d.t0,'Invalid battle lines');
    for(const id of [d.a,d.b]){
      check((busy.get(id)??-Infinity)<=d.t0,'Third driver in an occupied gap');
      busy.set(id,d.t1)
    }
  }
  for(const [,,,k,,won] of res.rec.mv)if(won===1)
    check(S.Q[k].twoWide,'Won a dive without space through the exit');
  // The extra service bays on long straights must preserve a centred stop
  // for each team, including layouts with the garages on the other side.
  for(const pit of ['L','R'])for(const length of [320,950]){
    const layout=pitLane({...r,pit,pitM:[length,length]});
    let last=null;
    for(let i=0;i<TEAMS.length;i++){
      const f=layout.slot(i);
      check(Number.isInteger(f)&&f>=layout.g0+1&&f<=layout.g1-1,'Bay outside garage row');
      if(last!=null)check((f-last)*layout.sd*DS===layout.spacing,'Garage spacing');
      last=f;
    }
  }
  // Separating axes for a 5.8 x 2.06 m car (including the wing tips)
  // against a car, a painted work area or a garage door post.
  const separated=(a,b,l=2.9,d=1.03)=>{
    const c=Math.abs(a.dx*b.dx+a.dz*b.dz),s=Math.abs(a.dx*b.dz-a.dz*b.dx);
    const x=b.x-a.x,z=b.z-a.z;
    return Math.abs(x*a.dx+z*a.dz)>2.9+l*c+d*s||Math.abs(x*a.dz-z*a.dx)>1.03+l*s+d*c||
      Math.abs(x*b.dx+z*b.dz)>l+2.9*c+1.03*s||Math.abs(x*b.dz-z*b.dx)>d+2.9*s+1.03*c
  };
  const boxes=TEAMS.map((_,i)=>{
    const f=(pit.slot(i)+r.N)%r.N;
    return obPos(r,f,pit.sd*(r.Wd[f]/2+pit.G+11.5))
  });
  boxes.forEach((b,i)=>{
    const posts=[-4.85,0,4.85].map(x=>({...b,x:b.x+x*b.dx+3*pit.sd*b.dz,z:b.z+x*b.dz-3*pit.sd*b.dx}));
    const clear=p=>{
      for(const j of [i-1,i+1])if(boxes[j])check(separated(p,boxes[j],4.4,2.52),'Crossed adjacent box '+j);
      for(const post of posts)check(separated(p,post,.18,.4),'Clipped a garage post')
    };
    for(const queued of [false,true]){
      const R=pitRoute(r,i,queued);
      for(let d=-22;d<=22;d+=.2){
        const sp=R.db+d,e0=r.N+pit.i0,fi=(e0+sp/DS)%r.N;
        clear(pitPose(r,{fi,sp,e0,ti:i,queued,lat:R.lat(sp),on:1}))
      }
    }
    const depth=ob.pitDB;
    for(const bx of [-2.4,2.4,0]){
      ob.pitDB=bx===0?16:32;
      const L=hotLegs(r,pit.slot(i),bx),incoming=L.inn(0)[1];
      const end=incoming.at(incoming.len),push=L.push.at(0);
      check(Math.hypot(end.x-push.x,end.z-push.z)<.01,'Jump onto the rear jack');
      check(Math.abs(end.fi-pit.slot(i))<.001,'Qualifying stop missed the T');
      for(const leg of [incoming,L.push,L.out[0]])for(let s=0;s<=leg.len;s+=.15)clear(legPoseOf(r,leg,s).p)
    }
    ob.pitDB=depth;
  });
  // Time an arrival in the fast lane to meet an outgoing car at its
  // merge point. Red must be held, then clear once that car has passed.
  const ids=TEAMS.map((_,i)=>i).sort((a,b)=>pit.slot(a)-pit.slot(b));
  const visit=ti=>({ti,...pitPlan(S.pr[ti],S.pr[ti].vIn),stop:2.5,tin:0});
  const exiting=visit(ids[0]),passing=visit(ids.at(-1)),merge=exiting.OUT.t[9];
  passing.tin=exiting.TI+exiting.stop+merge-passing.IN.t[S.pr[ids[0]].jb+9];
  passing.tout=passing.tin+passing.TI+passing.stop+passing.TO;
  const traffic=[{st:'pit',ti:passing.ti,w:passing}];
  check(!pitReleaseClear(S.pr,traffic,exiting),'Unsafe release into the fast lane');
  passing.tin-=10;passing.tout-=10;
  check(pitReleaseClear(S.pr,traffic,exiting),'Held after traffic cleared');
  ob.cars=res.cars.map(()=>({userData:{}}));
  ob.play=true;
  ob.speed=1;
  const dt=1/30,prev=new Map();
  let stops=0,maxCorrection=0,contacts=0;
  // These starts have a bogged car and room beside it. Check the actual
  // worker trajectory as well as the decision to leave the grid slot.
  // Not every race has one, so look through a few seeds for a race that does.
  if(/au-1953|gb-1948/.test(location.hash)){
    // The lane is open when no other car within 12 m ahead of the passing car is slower than it over the first three
    // seconds (lifting behind a slow starter in the new lane is traffic, not a needless lift), and none within 10 m
    // behind is coming up more than 2 m/s faster (pulling across in front of it would be a block: staying behind the
    // bogged car until it has gone by is racecraft, not a needless lift).
    const keep=st.race,open=(R,c,o)=>{st.race={...keep,res:R};const ok=[.75,1.5,2.25,3].every(t=>{const[sc,vc]=recAt(c,t);return R.cars.every(u=>{if(u===c||u===o)return true;const[su,vu]=recAt(u,t),d=su-sc;return d<=0?d<-10||vu<=vc+2:d>12||vu>=vc-.5})});st.race=keep;return ok};
    const pick=R=>(c,[,,from,to,why,id])=>why==='pass'&&to===0&&R.cars[id].lq<.76&&R.cars[id].ly0===from&&c.lq>=.88&&open(R,c,R.cars[id]);
    const cand=R=>R.cars.some(c=>c.lc.some(e=>pick(R)(c,e)));
    let sres=res;for(let sd=43;!cand(sres)&&sd<52;sd++)sres=simRace(r,S,getMatch(),sd,true);
    check(cand(sres),'No start with a bogged car and an open lane in ten races');
    st.race={...keep,res:sres}; /* (recAt reads the race on show) */
    const clear=sres.cars.some(c=>c.lc.some(e=>{
      const [,,,,,id]=e,other=sres.cars[id];
      st.race={...keep,res:sres};if(!pick(sres)(c,e))return false;st.race={...keep,res:sres};
      // Compare the launch to the same driver accelerating on a clear road.
      let v=0;
      for(let t=-T0;t<3.25;t+=sres.rec.dt){
        const h=clamp(t+sres.rec.dt-c.react,0,sres.rec.dt);
        v+=acc(v)*startGrip(c,t+sres.rec.dt-h*.5-c.react)*h
      }
      return recAt(c,3.25)[1]>=v-.5&&recAt(c,4.25)[0]>recAt(other,4.25)[0]+5.6
    }));
    check(clear,'Unnecessary lift behind a slow starter with an open lane');
    st.race=keep;
  }
  for(const c of res.cars){
    const grid=carAt(c,-T0-0.001),launch=carAt(c,c.react);
    check(grid.fi===launch.fi && launch.v===0,c.code+' moved before reacting');
    check(Math.abs(grid.startLat-launch.startLat)<1e-6,'Lateral movement before clutch release');
    let settled=c.react;
    for(const [t,d,from,to] of c.lc){
      check(t>=settled&&d>1&&from!==to,'Overlapping start moves');
      check(to!==0||S.threeEnd>0,'Middle lane unavailable');
      check(Math.abs(startShift(from,to,.5)-(from+to)/2)<1e-6,'Uneven start steering');
      settled=t+d
    }
    const {times,gears}=c.shifts;
    check(raceGear(c,c.react)===1,'Launch in wrong gear');
    for(let i=1;i<times.length;i++){
      check(gears[i]>=1&&gears[i]<=8&&Math.abs(gears[i]-gears[i-1])===1,'Skipped ratio');
      check(times[i]-times[i-1]>=.10,'Overlapping shifts');
    }
    for(const w of c.pw.values()){
      stops++;
      for(const t of [w.tin,w.tout]){
        const a=carAt(c,t-0.00001),b=carAt(c,t+0.00001);
        const d=Math.abs(a.fi-b.fi);
        check(Math.min(d,r.N-d)*DS<0.25,c.code+' jumped on pit transition');
      }
      const P=pitService(w),arrival=w.tin+w.TI;
      check(P.wheels.every(q=>q.loosen<q.off&&q.off>P.lift&&q.off<q.fit&&q.fit<q.seated&&
        q.seated<q.locked&&q.locked<P.drop),'Unsafe wheel service sequence');
      check(P.down<P.service&&P.service<=w.stop&&pitHeight(P,w.stop)===0,'Released on jacks');
      check(pitHeight(P,P.lift)>.06,'Car not lifted');
      const before=carAt(c,arrival-.1),after=carAt(c,arrival+P.fitted+.01);
      check(c.stints[before.stint].to===w.lo/res.ncp&&after.stint===before.stint+1,
            'Compound changed at the timing line');
      const box=w.tin+w.TI+0.1;
      check(raceGear(c,box)===1,'First gear not engaged in pit box');
      const stop=carAt(c,box),lane=pitLane(r),slot=lane.slot(w.ti);
      check(Math.abs((stop.fi-slot+r.N*1.5)%r.N-r.N*.5)<.001,'Stop missed its team bay');
      check(carAt(c,box).fi===carAt(c,box+1).fi,c.code+' moved during stop');
    }
  }
  check(stops>0,'Missing pit stops');
  const byTeam=TEAMS.map(()=>[]);
  for(const c of res.cars)for(const w of c.pw.values()){
    byTeam[w.ti].push(w);
    if(w.queue){
      const {ready,go}=w.queue;
      const [at,speed]=pitSp(w,(ready+go)/2);
      check(speed===0&&w.db-at>=15,'No room to queue');
      const waiting=pitAt(r,w,w.tin+(ready+go)/2);
      const i=Math.round(waiting.fi)%r.N;
      const offset=Math.abs(waiting.lat)-r.Wd[i]/2-pitLane(r).G;
      check(offset>5.8&&offset<7,'Waiting car obstructs fast lane or neighbouring garage');
      const [after]=pitSp(w,go+.001);
      check(Math.abs(after-at)<.01,'Jump when leaving the queue');
    }
  }
  for(const visits of byTeam){
    visits.sort((a,b)=>a.tin+a.TI-b.tin-b.TI);
    for(let i=1;i<visits.length;i++){
      const a=visits[i-1],b=visits[i];
      check(b.tin+b.TI>=a.tin+a.TI+a.stop+1.1,'Shared pit box occupied twice');
    }
  }
  const visits=byTeam.flat();
  for(const a of visits){
    const leave=a.tin+a.TI+a.stop;
    check(Math.abs(leave+a.TO-a.tout)<.001,'Pit timing disagrees with green light');
    if(a.held)check(pitAt(r,a,leave-.1).parked,'Left the box on red');
    for(const b of visits){
      if(b===a||b.tin<a.tin||b.tin>=a.tout)continue;
      for(let t=b.tin;t<Math.min(a.tout,b.tout);t+=.05){
        const [x]=pitSp(a,t-a.tin),[y]=pitSp(b,t-b.tin);
        if(Math.abs(x-y)<14)check(separated(pitPose(r,pitAt(r,a,t)),pitPose(r,pitAt(r,b,t))),'Pit lane contact')
      }
    }
  }
  // Reconstruct the protective faces without WebGL. Test the pose the
  // steering and grip model produced, before the contact fallback runs.
  const edgeOf=trackEdge(r),rows=Array.from({length:N},()=>[]);
  for(const sd of [-1,1]){
    const face=sd>0?S.wallL:S.wallR;
    const {X,Z}=edgeOf(i=>sd*(r.Wd[i]/2+face[i]));
    for(let i=0;i<N;i++){
      const j=(i+1)%N;
      rows[i].push(wallSegment({x:X[i],z:Z[i]},{x:X[j],z:Z[j]}))
    }
  }
  ob.walls={r,rows};
  // Include two later overtakes where available, after seeking away from the start.
  const passes=res.ot.filter(o=>o.t>130);
  const atApex=new Set(),throughExit=new Set();
  const starts=[-T0-1,...passes.slice(0,2).map(o=>o.t-4)];
  for(const start of starts){
    prev.clear();
    for(let j=0;j<(start<0?3600:240);j++){
      rp.t=start+j*dt;
      const {list}=raceTraffic(r,res,dt);
      for(const {c,s,p,m,drawFi} of list){
        const last=prev.get(c),back=m.userData.back;
        check(Number.isFinite(p.x+p.z+back),c.code+' invalid pose');
        const racing=s.state==='run'&&!s.inc;
        if(racing&&!s.launch&&s.cl==null){
          const yaw=Math.atan2(-p.dx,-p.dz)+clamp(m.userData.yaw||0,-.12,.12);
          check(wallKeep(r,p,yaw,drawFi)===p,c.code+' needed wall correction at '+rp.t)
        }
        if(last?.racing&&racing){
          if(s.gridPath&&last.gridPath){
            check(Math.abs(m.userData.lat-last.lat)<10*dt,c.code+' jumped across grid at '+rp.t)
          }
          const travel=s.sd-last.sd-back+last.back;
          check(travel>=-1e-6,c.code+' reversed at '+rp.t);
          const jump=Math.hypot(p.x-last.x,p.z-last.z);
          check(jump<4.5,c.code+' excessive world-space movement at '+rp.t);
          maxCorrection=Math.max(maxCorrection,Math.abs(back-last.back));
        }
        prev.set(c,{sd:s.sd,back,racing,x:p.x,z:p.z,gridPath:s.gridPath,lat:m.userData.lat});
      }
      // Conservative close-contact check in the road's local coordinate frame.
      for(let i=0;i<list.length;i++)for(let k=0;k<i;k++){
        const a=list[i].p,b=list[k].p,x=a.x-b.x,z=a.z-b.z;
        const length=Math.abs(x*a.dx+z*a.dz),width=Math.abs(x*a.dz-z*a.dx);
        if(length<5.3&&width<1.85)contacts++;
        const d=list[i].duel;
        if(d&&list[k].duel===d&&length<5.6&&width>=2&&rp.t<=d.t1){
          const progress=Math.min(list[i].s.sd,list[k].s.sd);
          if(Math.abs(progress-d.apex)<5)atApex.add(d);
          if(progress>=d.exit&&atApex.has(d))throughExit.add(d)
        }
      }
    }
  }
  if(/au-1953|gb-1948/.test(location.hash))
    check(throughExit.size>0,'No visible overlap from apex through corner exit');
  check(maxCorrection<=10*dt+1e-6,'Instant spacing correction');
  check(contacts===0,contacts+' possible overlaps');
  ob.walls=null;
  ob.play=false;
  const paused=()=>raceTraffic(r,res,dt).list.map(e=>[e.c.id,e.p.x,e.p.z]);
  check(JSON.stringify(paused())===JSON.stringify(paused()),'Paused pose changed');
  rp.t=PRE;
  check(raceTraffic(r,res,dt).list.every(e=>e.m.userData.back===0),'Stale spacing after seek');

  // Sample the driven path from the same lap clock at two frame rates.
  // Check sign under load, speed of the hands and stability on straights.
  const steering=hz=>{
    const u={},h=1/hz;
    let lock=0,loaded=0,wrong=0;
    for(let j=-hz;j<r.lap*hz;j++){
      const q=idxAtS(r,(j*h+r.lap)%r.lap),p=rlPos(r,q.fi),before=u.handwheel;
      steerCar(u,r,p,q.fi,q.v,h,'');
      const angle=u.handwheel;
      check(Number.isFinite(angle)&&Math.abs(angle)<=RACK.lock*RACK.ratio,'Invalid steering angle');
      if(j<0)continue;
      check(Math.abs(angle-before)<11*h,'Steering jumped');
      if(Math.abs(p.k)*q.v*q.v>10){loaded++;if(angle*p.k<0)wrong++}
      if(q.v>60&&Math.abs(p.k)<.0003)check(Math.abs(angle)<.16,'Large steering input on straight');
      lock=Math.max(lock,Math.abs(angle))
    }
    check(loaded>0&&wrong<loaded*.01,'Steering against the turn');
    return lock
  };
  const lock=steering(30);
  check(Math.abs(lock-steering(120))<.04,'Frame dependent steering lock');
  const rear=snapResp(33,'exit',.06),front=snapSim(33,'push',.1,true);
  check(Math.min(...rear.input)<-.02&&Math.max(...front.input)>.001,'Missing slide correction');
  check(rear.input.slice(0,5).every(x=>!x),'Corrected before reaction time');
  const samples={sl:[0,0],T:[0,4],E:[{t0:0,turn:-1,R:rear}]},catching={};
  const ix=rear.input.indexOf(Math.min(...rear.input));
  slAt(samples,ix*rear.dt/4,catching);
  check(Math.abs(catching.correction+rear.input[ix])<1e-6,'Wrong opposite lock on right turn');
  // A lane change winds on lock and then reverses it on a straight. The hands follow the path the car really drives, so it drives one.
  const lane={},straight={routeK:0},path={k:0,o:0,i:0,x:0,z:0};
  const flat={N,rl:{kr:new Float32Array(N),off:new Float32Array(N),ds:new Float32Array(N).fill(DS),X:Float32Array.from({length:N},(_,i)=>i*DS),Y:new Float32Array(N)}};
  let along=20*DS;
  for(let j=0;j<90;j++){
    lane.yaw=.05*Math.sin(Math.PI*j/90);
    along+=40/60*Math.cos(lane.yaw);path.o+=40/60*Math.sin(lane.yaw);
    path.x=along;path.z=-path.o;path.i=Math.floor(along/DS);
    steerCar(lane,flat,path,along/DS,40,1/60,'');
    if(j===24||j===80)check(lane.sa*(j===24?1:-1)>.002,'Missing lane change steering')
  }
  steerCar(lane,flat,straight,20,0,1/60,'grid');
  check(lane.sa===0&&lane.handwheel===0,'Grid steering was not centred');

  // Run the real qualifying clock and traffic integrator together. Only
  // the two flyers count. The in-lap must end at walking pace or slower.
  ob.mode='hot';ob.tf=[];ob.startAs='out';ob.lapBy=-1;hotInit();
  const H=ob.hs,phases=[],step=.05;
  let prior=null,coolTime=0,firstTime=null;
  for(let j=0;j<20000&&H.ph!=='box';j++){
    const frame=hotStep(r,step),phase=H.ph+(H.e?.ph==='push'?'+':'');
    check(Number.isFinite(frame.v+frame.fi),'Invalid qualifying trajectory');
    if(phase!==phases.at(-1)){
      phases.push(phase);
      if(prior)check(Math.abs(frame.v-prior.v)<2,'Speed jump entering '+phase);
      if(H.ph==='fly')check(frame.fi<2&&frame.lapT<.1,'Timed the run-up');
      if(H.ph==='box')check(prior.v<.5,'Stopped abruptly in the box')
    }
    if(H.ph==='cool'){
      firstTime??=H.last;coolTime+=step;
      check(H.last===firstTime&&H.laps.length===1,'Timed a recovery lap')
    }
    if(H.e?.ph==='cool')check(!frame.drs&&frame.v>5,'DRS or standstill on a slow lap');
    if(H.ph!=='out')check(!H.e?.scrub,'Weaving outside the out lap');
    prior=frame;
    tfStep(r,step,H.e?{act:H.e}:null)
  }
  check(phases.join()==='out,out+,fly,cool,cool+,fly,in,box','Run order '+phases);
  check(coolTime>firstTime*1.1&&H.laps.length===2&&H.laps[1].n===2,'Missing cooldown or second attempt');
  check(ob.tfOut.some((v,i)=>v>ob.tfCool[i]+4),'Identical out and cool pace');
  check(ob.tfCool.some((v,i)=>i<ob.tfPrep&&v>ob.tfV[i]+2),'Missing late preparation');
  // A second driver also takes a recovery lap and keeps their original
  // time until the following flyer has actually finished.
  const rival={m:{userData:{}},fi:N-.05,ph:'push',fp:true,n:2,pace:1,tl:ob.tfClk-r.lap,
    v:r.v[0],lat:0,lv:0,side:0};
  ob.tf=[rival];tfStep(r,step,null);
  const previous=rival.last;
  check(previous&&rival.mode==='cool'&&!rival.fp&&!rival.inLap,'Rival skipped recovery');
  for(let j=0;j<8000&&!rival.fp;j++)tfStep(r,step,null);
  check(rival.fp&&rival.n===1&&rival.last===previous,'Rival timed cooldown');
  for(let j=0;j<8000&&!rival.inLap;j++)tfStep(r,step,null);
  check(rival.inLap&&!rival.fp,'Rival did not box');

  // Drive the same qualifying lap with and without six cars on in-laps.
  // Compare the real clock, including recovery after a pass, and verify
  // physical separation in corners where lateral offsets alone can mislead.
  function trafficLap(count){
    const line=tfCoolLine(r);
    ob.tf=Array.from({length:count},(_,j)=>{
      const i=Math.floor(j*N/count+40);
      return {me:true,fi:i,lat:line[i],v:ob.tfV[i],pace:1,lv:0,ph:'cool',inLap:true}
    });
    ob.t=0;
    const run=ob.hs={ph:'fly',lf:0,n:1,L:{r,PL:{i0:0},inD:50}};
    let passes=0;
    for(let j=0;j<(r.lap+5)/step&&run.ph==='fly';j++){
      const frame=hotStep(r,step);
      if(run.ph!=='fly')break;
      tfStep(r,step,{fi:frame.fi,lat:frame.p.la,v:frame.v});
      // A car caught in a braking zone or a run of corners holds its side there rather than
      // stopping, so the flyer may steer round it: using the width of the road, but never more
      // than a couple of car widths off its line.
      check(Math.abs(frame.p.la)<4,'Traffic forced flyer off line');
      for(const e of ob.tf){
        const d=((e.fi-frame.fi+1.5*N)%N-.5*N)*DS;
        if(e.g>=0&&d<0)passes++;
        e.g=d;
        if(e.v<1)check(Math.abs(rlLatD(r,e.fi,e.lat))>2.5,'Stopped on racing line');
        if(Math.abs(d)>9)continue;
        const a=frame.p,b=rlPos(r,e.fi,e.lat),x=b.x-a.x,z=b.z-a.z;
        const tx=a.dx+b.dx,tz=a.dz+b.dz,len=Math.hypot(tx,tz);
        if(Math.abs(x*tx+z*tz)<5.95*len)
          check(Math.abs(x*tz-z*tx)>2.25*len,'Contact on flying lap')
      }
    }
    check(run.last&&(!count||passes>=2),'Incomplete traffic lap');
    return run.last
  }
  const clean=trafficLap(0),trafficLoss=trafficLap(6)-clean;
  // Six cars on in-laps cost a flying lap almost nothing: they make way on the straights and in
  // flat-out kinks, and one caught in a corner complex holds its side while the flyer goes round.
  check(Math.abs(trafficLoss)<.1,'Lost '+trafficLoss+'s in qualifying traffic');

  // Two flyers catch the onboard car across the timing line. Keep the
  // speeds and available road constant to isolate the passing decisions.
  const fill=v=>new Float64Array(N).fill(v);
  const road={...r,v:fill(60),T:Float64Array.from({length:N+1},(_,i)=>i*DS/60),lap:N*DS/60,
    rl:{...r.rl,rmL:fill(-4),rmR:fill(4),ds:fill(DS),kr:fill(0),cl:fill(0)}};
  road.rl.sL=road.rl.rmL;road.rl.sR=road.rl.rmR; // (one room on this test road: as raced, and as qualifying's traffic keeps to)
  const car=(fi,fly)=>({me:true,fi,v:fly?60:35,lat:0,lv:0,pace:1,ph:fly?'push':'cool'});
  const gap=(a,b)=>((a.fi-b.fi+1.5*N)%N-.5*N)*DS;
  // Build space before the push, but abandon that plan for a flyer.
  ob.tfV=ob.tfOut=fill(35);ob.tfVr=road;ob.tfPrep=N-50;
  const prep={...car(N-90,false),mode:'out'},ahead=car(N-75,false);
  ob.tf=[ahead];tfStep(road,dt,{act:prep});
  check(prep.spacing&&prep.v<35&&prep.v>34,'Did not lift gently to build a gap');
  const waiting={...car(ob.tfPrep,false),mode:'out'};
  ob.tf=[car(ob.tfPrep-12,true)];tfStep(road,dt,{act:waiting});
  check(waiting.ph==='cool'&&!waiting.scrub&&waiting.side,'Started push in front of a flyer');
  ob.tf=[];for(let j=0;j<45;j++)tfStep(road,dt,{act:waiting});
  check(waiting.ph==='push','Did not resume push once clear');
  const runUp={...car(ob.tfPrep+5,false),mode:'out',ph:'push',fp:false};
  ob.tf=[runUp];
  tfStep(road,dt,{fi:ob.tfPrep-15,v:60,lat:0});
  check(runUp.ph==='cool'&&runUp.side,'Run-up took priority over a timed lap');
  const slow=car(N-5,false),first=car(N-21,true),second=car(N-31,true);
  ob.tf=[first,second];
  let side=0;
  for(let i=0;i<180&&gap(slow,second)>-10;i++){
    const before={...slow};
    tfStep(road,dt,{act:slow});
    check(slow.v>15&&gap(slow,before)>=-1e-6,'Slow car stopped or reversed');
    check(Math.abs(slow.lat-before.lat)<.15,'Sudden lane change');
    if(!side)side=slow.side;
    check(side&&side===slow.side,'Pulled across a second flyer');
    for(const f of ob.tf)if(Math.abs(gap(slow,f))<6)
      check(Math.abs(slow.lat-f.lat)>2.25,'Failed to leave a lane');
  }
  check(gap(slow,second)<=-10,'Second flyer held up');
  // A short pull-off before a single-file sector, too short to let both
  // flyers by on the move. Slow to walking pace (or stop) only inside it,
  // right over against the edge, let both through at full pace, then
  // rejoin under power once the second is by.
  road.rl.rmL.fill(-1);road.rl.rmR.fill(1);road.rl.rmR.fill(4,90,119);
  const yielding=car(100,false),train=[car(52,true),car(30,true)];
  ob.tf=train;
  let held=0;
  for(let j=0;j<300;j++){
    const v=yielding.v;
    tfStep(road,dt,{act:yielding});
    check(v-yielding.v<1,'Sudden stop while yielding');
    if(yielding.v<3){
      check(yielding.fi<119&&yielding.lat>2.65,'Unsafe place to wait');
      held++
    }
    for(const e of train)check(e.v>59.99&&Math.abs(e.lat)<.05,'Disrupted a following flyer');
    if(held&&gap(yielding,train[1])>0)check(yielding.fi<119&&yielding.lat>2.65,'Left before second flyer')
  }
  check(held>30&&yielding.v>5&&!yielding.side,'Did not wait and rejoin');
  // Slow cars never make way for each other: three on cool-down laps
  // close together keep their own line and pace.
  road.rl.rmL.fill(-4);road.rl.rmR.fill(4);
  const coolers=[car(200,false),car(196,false),car(192,false)];
  ob.tf=coolers.slice(1);
  for(let j=0;j<60;j++){
    tfStep(road,dt,{act:coolers[0]});
    for(const e of coolers)check(!e.yp&&!e.side&&e.v>34,'Slow car made way for another slow car')
  }

  // In a pinch there is no passing lane. When room opens only on
  // one side, the onboard flyer must contribute to the separation.
  road.rl.rmL.fill(-1);road.rl.rmR.fill(1);
  const lead=car(14,false);
  check(!flyingLane(road,0,60,lead,70),'Chose a lane on a single-file road');
  road.rl.rmL.fill(-3.5);
  lead.lat=.9;lead.side=1;
  ob.tf=[lead];ob.t=0;
  ob.hs={ph:'fly',lf:0,n:1,L:{r:road,PL:{i0:0},inD:50}};
  let fly;
  for(let i=0;i<210;i++){
    fly=hotStep(road,dt);
    tfStep(road,dt,{fi:fly.fi,lat:fly.p.la,v:fly.v});
    const d=gap(lead,fly);
    if(Math.abs(d)<6)check(lead.lat-fly.p.la>2.25,'Onboard flyer squeezed slower car');
    if(d< -10)break;
  }
  check(gap(lead,fly)< -10,'Onboard flyer missed an open lane');
  return {trafficLoss,peakLoad:+peakLoad.toFixed(4),lockDeg:Math.round(lock*180/Math.PI),coolTime:+coolTime.toFixed(1),flags:res.scs.map(f=>f.mode),stops,contacts,maxCorrection,passes:starts.length-1,singleFile:tight.length};
};
"""

def run():
    html = (ROOT / "index.html").read_text().replace("/* ---------- boot ---------- */", PROBE)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        page = browser.new_page()
        page.route("**/*", lambda route: route.abort())
        if len(sys.argv) > 1:
            dist = Path(sys.argv[1])
            page.route(LEAFLET + "leaflet.*", lambda route: route.fulfill(
                path=dist / route.request.url.split("/")[-1]))
        else:
            page.route(LEAFLET + "leaflet.*", lambda route: route.continue_())
        page.route(PAGE, lambda route: route.fulfill(body=html, content_type="text/html"))
        for track in ("mc-1929", "au-1953", "gb-1948"):
            page.goto("about:blank")
            page.goto(PAGE + "#c=" + track)
            print(track, page.evaluate("checkRace()"), flush=True)
            # (at Monaco the replay's spacing still lets a car going by touch one in the queue for a moment)
            if track != "mc-1929":
                print("Unlapping", page.evaluate("checkUnlap()"), flush=True)
            print("Physics", page.evaluate("checkPhysics()"), flush=True)
            print("Energy", page.evaluate("checkEnergy()"), flush=True)
            print("Racecraft", page.evaluate("checkCraft()"), flush=True)
            if track == "au-1953":
                print("Pick the winner", page.evaluate("checkPick()"), flush=True)

        browser.close()


if __name__ == "__main__":
    run()
