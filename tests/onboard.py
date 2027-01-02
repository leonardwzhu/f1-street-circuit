"""Playwright WebGL smoke test. Run with python3 tests/onboard.py [node_modules].

The optional directory supplies leaflet@1.9.4 and three@0.128.0 for offline runs.
No live map, building or elevation service is needed.
"""
from pathlib import Path
from shutil import which
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = "http://localhost/index.html"
LEAFLET = "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.*"
THREE = "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"

# Only the test page gets this fixture and manual frame clock.
PROBE = """
window.prepareRace=async()=>{
  const r=st.track,S=raceSetup(r),res=await simRaceBg(r,S,getMatch(),42);
  st.race={S,res};renderRace();
  const elements=[];
  for(let i=0;i<r.N;i+=12){
    const g=[[-2,35],[2,35],[2,52],[-2,52]].map(([d,l])=>{
      const p=obPos(r,i+d,l);
      return st.G.toLL([p.x,-p.z]);
    });
    elements.push({k:'b',id:i+1,bt:i%24?'office':'detached',g});
  }
  const get=cache.get.bind(cache);
  cache.get=k=>k.startsWith('v8:city:')?{elements,lu:1,far:1,furn:[],pt2:1,hw:[],rd:[]}:get(k);
  ob.mute=true;localStorage.setItem('obtime','day');
  setTab('race');
  return res.order.filter(c=>!c.out).slice(0,3).map(c=>c.name)
};
window.directPodium=()=>ob.podG&&ob.play&&ob.cap?.pt>0&&ob.reel?.list.length===1;
window.startReplay=async()=>{
  closeOnboard();setTab('circuit');
  const res=st.race.res;
  rp.t=4;
  await openOnboard(res.cars.find(c=>c.grid===10).id);
  cancelAnimationFrame(ob.raf);clearTimeout(ob.idleT);
  if(!ob.ren)throw Error($('#obmsg').textContent);
  ob.play=false;obHud('min');
};
window.cityReady=()=>ob.spectators?.length&&ob.city.some(m=>m.name==='building details');
let ts=1000;
window.frame=(view,play=false)=>{
  ob.view=view;ob.play=play;ob.ui=-1000;
  obFrame(ts+=16);cancelAnimationFrame(ob.raf);
  const visible=ob.spectators.filter(c=>c.layers[0].visible);
  return {time:rp.t,groups:ob.spectators.length,visible:visible.length,
    cars:ob.list.length,position:ob.cam.position.toArray(),fov:ob.cam.fov,
    gear:ob.f.gear,wheelGear:ob.wheel?.userData.gear,triangles:ob.ren.info.render.triangles};
};
/* Explore, left alone: what is drawn must go on looking at the point Explore is aimed at. Read as the picture is drawn: later steps of the
   frame (the blur) can put the camera's matrix right again after the event */
window.checkExplore=()=>{
  const saved=ob.view,aim=new THREE.Vector3(),dir=new THREE.Vector3(),draw=ob.ren.render;let worst=0,seen=0,i=0;
  ob.ren.render=function(sc,cam){
    draw.call(this,sc,cam);
    if(sc!==ob.scene||cam!==ob.cam||i<4)return;
    const m=cam.matrixWorld,e=m.elements;seen++;
    dir.set(-e[8],-e[9],-e[10]);aim.copy(ob.fc.t).sub(new THREE.Vector3().setFromMatrixPosition(m));
    worst=Math.max(worst,dir.angleTo(aim));
  };
  try{for(;i<12;i++)window.frame('free')}finally{ob.ren.render=draw}
  window.frame(saved);
  if(seen<8)throw Error('Explore was not drawn');
  if(!(worst<0.002))throw Error('Explore looks '+(worst*180/Math.PI).toFixed(0)+' degrees away from its target');
  return 'aimed';
};
window.checkDriverCam=()=>{
  const check=(ok,msg)=>{if(!ok)throw Error(msg)};
  const select=$('#obcam'),saved=ob.view,time=rp.t;
  const choose=v=>{select.value=v;select.dispatchEvent(new Event('change'));window.frame(ob.view)};
  rp.t=12;choose('driver');
  const D=ob.driverSeat,U=ob.wheel.userData,u=ob.cars[ob.follow].userData;
  check(ob.f.cam==='driver'&&D?.seat.visible&&D.hub.visible,'Driver camera unavailable');
  check(D.head.material===u.helmet.material&&D.head.geometry===u.helmet.geometry&&u.helmet.visible,
        'Driver camera lost the selected helmet');
  check(U.rot.rotation.z===u.handwheel&&U.ang===u.handwheel,'Driver camera has separate steering');
  const yaw=D.head.rotation.y;
  check(Math.abs(yaw)>.01&&Math.abs(yaw-ob.f.hy)<1e-6,'Helmet did not follow the look into the corner');
  const fits=(m,x,y,z)=>{
    const p=m.localToWorld(new THREE.Vector3(x,y,z)).project(ob.cam);
    return Math.abs(p.x)<1&&Math.abs(p.y)<1&&Math.abs(p.z)<1
  };
  for(const aspect of [390/844,844/390,16/9]){
    ob.cam.aspect=aspect;window.frame('driver');
    check(fits(D.head,0,.116,0)&&fits(D.head,0,-.11,-.12)&&
          fits(U.rot,0,-.08,0)&&U.hands.every(h=>fits(h.hand,0,0,0)),
          'Driver camera cropped helmet or wheel at '+aspect);
    check(D.head.rotation.y===yaw&&rp.t===12,'Paused helmet drifted')
  }
  obSize();choose('cockpit');
  check(!D.seat.visible&&!D.hub.visible&&!u.helmet.visible&&ob.f.hy===yaw,
        'Driver camera leaked into cockpit');
  rp.t=time;choose(saved);
  check(u.helmet.visible&&!D.seat.visible,'Exterior helmet was not restored');
  return {driver:U.driver,yaw}
};
window.checkWalls=()=>{
  const r=st.track,{rows}=ob.walls;
  let impacts=0,open=0,tested=0,clear=0;
  for(let i=0;i<r.N;i++){
    let expected=0;
    for(const side of [0,1]){
      if(ob.GAP[side][i]){open++;continue}
      expected++;
      if(ob.IMPd[side][i]>0){impacts++;expected++}
      // Force a spin beyond the barrier. The corrected car must stay
      // on the road side even when none of its corners touched the wall.
      const fi=i+.5,sg=side?-1:1,p=obPos(r,fi,sg*(r.Wd[i]/2+ob.RO[side][i]+8));
      const yaw=Math.atan2(-p.dx,-p.dz)+Math.PI/2,safe=wallKeep(r,p,yaw,fi);
      if(safe===p)throw Error('Crossed a solid barrier at '+fi);
      const shift=Math.hypot(safe.x-p.x,safe.z-p.z);
      if(shift<5)throw Error('Stopped on wrong side at '+fi);
      tested++
    }
    if(rows[i].length!==expected)throw Error('Wrong collision faces at '+i);
    // Inspect the raw pose before carPose can shorten a slide or move
    // the car. Include points between the planner's quarter stations.
    for(let j=0;j<8;j++){
      const fi=i+j/8,[lo,hi]=rlBounds(r,fi);
      for(const [lat,xo] of [[0,0],[-100,0],[100,0],[lo,-1.5],[hi,1.5]]){
        const p=rlPos(r,fi,lat,xo);
        // (turned as far off its path as the planner leaves room for: no closer to a wall than a real car on the limit gets, and the
        // cars' body angle near walls is measured to stay inside it)
        for(const slip of [-WALL_YAW,0,WALL_YAW]){
          const yaw=Math.atan2(-p.dx,-p.dz)+slip;
          if(wallKeep(r,p,yaw,fi)!==p)
            throw Error('Wall correction at '+[fi,lat,xo,slip].join(', '));
          clear++
        }
      }
    }
  }
  if(!open||!impacts)throw Error('Missing pit opening or impact protection');
  return {tested,open,impacts,clear}
};
window.checkPaint=()=>{
  const check=(ok,msg)=>{if(!ok)throw new Error(msg)};
  const named=name=>ob.scene.getObjectByName(name);
  const main=named('main grandstand'),corner=named('corner grandstand');
  check(main?.userData.seating.covered&&main.userData.seating.bayCount>=2&&
    main.userData.seating.rows>corner?.userData.seating.rows,'Missing stepped grandstand blocks');
  check(ob.stands.length>=3&&named('grandstand spectators')?.material.map.isCanvasTexture,
    'Missing stands or crowds');
  check(named('marshal shelters')&&named('safety car lines')?.geometry.index.count===12,
    'Missing marshal shelters or either safety car line');
  const signs=ob.scene.children.filter(c=>c.name==='Straight Mode');
  check(signs.length===st.track.drs.length,'Straight Mode signage differs from the zones');
  const pit=pitLane(st.track),consoles=named('pit wall consoles');
  check(consoles?.geometry.attributes.position.count>1000,'Missing team stations');
  // Project the fixed deck and seats onto the nearest fast-lane section.
  // Reject any pieces that overlap a passing car, including at the lap seam.
  const lane=[];
  for(let i=pit.b0;i<=pit.b1;i+=.25){
    const fi=(i+st.track.N)%st.track.N;
    const w=st.track.Wd[Math.round(fi)%st.track.N];
    lane.push(obPos(st.track,fi,pit.sd*(w/2+pit.car(pit.k(fi)))))
  }
  const verts=consoles.geometry.attributes.position;
  for(let i=0;i<verts.count;i++){
    const x=verts.getX(i),y=verts.getY(i),z=verts.getZ(i);
    for(const q of lane){
      if(y-q.y>1.24||Math.abs(x-q.x)>2||Math.abs(z-q.z)>2)continue;
      const d=(x-q.x)*q.dx+(z-q.z)*q.dz;
      if(Math.abs(d)<.7)check(Math.abs((x-q.x)*q.dz-(z-q.z)*q.dx)>1.05,
        'Pit wall intrudes on the fast lane')
    }
  }
  check(named('timing pylon')&&ob.pylon,'Missing physical timing tower');
  const display=ob.pylon.tex,order=st.race.res.cars.map(c=>({c}));
  ob.pylon.update(order,2);
  const version=display.version;
  ob.pylon.update(order,2);
  check(display.version===version,'Unchanged board uploaded twice');
  ob.pylon.update(order,3,'SC');
  check(display.version>version,'Timing board did not follow the lap change');
  const manual=named('pit wall signal boards');
  const driver=order.find(e=>e.c.team===TEAMS[4].name);
  ob.showBoards([{...driver,state:'run',fi:pit.slot(4)-10}],20);
  check(manual.visible,'Missing board for an approaching driver');
  ob.showBoards([{...driver,state:'pit',fi:pit.slot(4)}],20);
  check(!manual.visible,'Stale board after driver entered the pit lane');
  paint(true);
  const podium=ob.scene.getObjectByName('podium and race control');
  check(podium?.material.map?.isCanvasTexture&&podium.geometry.attributes.position.count>=30,
    'Missing podium, numbered rostrum or race control signage');
  check(ob.scene.getObjectByName('street runoff')?.geometry.attributes.position.count>0,
    'No paved runoff at Albert Park');
  for(const [side,widths] of [st.race.S.roL,st.race.S.roR].entries())
    check(widths.every((w,i)=>w===ob.RO[side][i]),'Visible barriers differ from race geometry');
  const cars=st.race.res.cars.map(c=>ob.cars[c.id].userData);
  const wings=cars.map(u=>u.flap.children[0].material.map);
  check(wings.every(t=>t?.isCanvasTexture)&&new Set(wings).size===TEAMS.length,
        'Expected one shared rear wing texture per team');
  const patterns=new Set([...new Set(wings)].map(t=>t.image.toDataURL()));
  check(patterns.size===TEAMS.length,'Constructors have identical rear wing paint');
  check(new Set(cars.map(u=>u.shell.material)).size===cars.length,
        'Team-mates share the same driver markings');
  const art=new Set(cars.map(u=>u.shell.material.userData.livery));
  check(art.size===TEAMS.length,'Expected one bodywork texture per team');
  for(const u of cars){
    const map=u.shell.material.userData.livery;
    check(map?.isCanvasTexture&&map.name==='Bodywork '+u.liv,'Wrong livery for '+u.liv);
    check(map===liveryArt(u.liv),'Car missed the shared paint cache')
  }
  for(const [x,y,w,h] of [[0,0,1024,192],[0,192,1024,192],[0,384,512,128]]){
    // Both elevations and the nose should carry artwork on every team.
    const signatures=new Set();
    for(const t of art){
      const pixels=t.image.getContext('2d').getImageData(x,y,w,h).data;
      let hash=0;
      for(let i=0;i<pixels.length;i+=4)if(pixels[i+3]){
        const rgb=pixels[i]*65536+pixels[i+1]*256+pixels[i+2];
        hash=(Math.imul(hash,31)+rgb+i)|0
      }
      check(hash!==0,'Empty panel on '+t.name);
      signatures.add(hash)
    }
    if(y<384)check(signatures.size===TEAMS.length,'Repeated side graphics')
  }
  // Compare the crown without the race numbers. A colour swap on the
  // same paint template should not count as two driver designs.
  const crowns=new Set(),profiles=new Set();
  for(const c of st.race.res.cars){
    const helmet=ob.cars[c.id].userData.helmet;
    const rival=ob.tfM.find(m=>m.userData.code===c.code);
    const map=helmet.material.map;
    check(HELM[c.code]&&map?.name==='Helmet '+c.code,'Missing paint for '+c.code);
    check(rival?.userData.shell.material===ob.cars[c.id].userData.shell.material,
          'Wrong qualifying bodywork for '+c.code);
    check(rival?.userData.helmet.material===helmet.material,'Wrong qualifying paint for '+c.code);
    const near=helmetGeometry(c.code),far=helmetGeometry(c.code,true);
    profiles.add(near.userData.helmetStyle);
    check(near.userData.helmetStyle===HELMET_STYLE[c.code]&&
          far.userData.helmetStyle===near.userData.helmetStyle&&far.index.count<near.index.count,
          'Wrong helmet profile or detail level for '+c.code);
    for(const mesh of [helmet,rival.userData.helmet]){
      check(mesh.geometry===(mesh.geometry.userData.low?far:near),'Wrong helmet for '+c.code)
    }
    check(map.image.width===1024&&map.image.height===512,'Invalid helmet atlas');
    const a=map.image.getContext('2d').getImageData(0,0,1024,96).data;
    const colours=new Map(),shape=[];
    for(let j=0;j<a.length;j+=4*5){
      const rgb=a[j]*65536+a[j+1]*256+a[j+2];
      if(!colours.has(rgb))colours.set(rgb,colours.size);
      shape.push(colours.get(rgb))
    }
    crowns.add(shape.join(','))
  }
  check(crowns.size===cars.length,'Drivers share a crown design');
  check(profiles.size===4&&helmetGeometry('guest')===helmetGeometry('HAM'),'Missing helmet profiles');
  check(helmetGeometry('LAW')===helmetGeometry('SAI')&&
        helmetGeometry('LAW').index.count>helmetGeometry('HAM').index.count&&
        helmetGeometry('LAW',true)===helmetGeometry('HAM',true),
        'Rear blade detail or shared traffic mesh missing');
  check(helmetGeometry('VER')===helmetGeometry('HAD')&&
        helmetGeometry('VER').userData.helmetStyle==='sf3'&&
        helmetGeometry('BOT').userData.helmetStyle==='st5'&&
        helmetGeometry('ALB').userData.helmetStyle==='gp7','Incorrect chin profiles');
  // Sample the painted centreline of the actual mesh, excluding the
  // optics and hardware. These three profiles have different chin arcs.
  const reach=(code,row,low)=>{
    const {position,uv,lensUV}=helmetGeometry(code,low).attributes;
    for(let i=0;i<uv.count;i++){
      if(uv.getX(i)===.5&&uv.getY(i)===1-row/256&&lensUV.getX(i)===2)
        return -position.getZ(i)*1000
    }
    throw Error('Missing chin section for '+code)
  };
  for(const low of [false,true]){
    const lip=code=>reach(code,225,low)-reach(code,191,low);
    check(lip('NOR')< -6&&lip('BOT')>1&&Math.abs(lip('ALB'))<2,
          'Helmet chin profiles have lost their distinct contours')
  }
  for(const g of carKit.helmetGeometries.values()){
    g.computeBoundingBox();
    const size=g.boundingBox.getSize(new THREE.Vector3());
    check(size.x>.22&&size.x<.28&&size.y>.22&&size.y<.27&&size.z>.27&&size.z<.35,
          'Helmet dimensions outside cockpit envelope');
    const {uv,lensUV}=g.attributes;
    check(g.index.count/3<=(g.userData.low?400:10000),'Excessive helmet mesh detail');
    for(let i=0;i<g.index.count;i+=3){
      if(lensUV.getX(g.index.getX(i))!==3)continue;
      const a=uv.getX(g.index.getX(i)),b=uv.getX(g.index.getX(i+1)),c=uv.getX(g.index.getX(i+2));
      check(Math.max(a,b,c)-Math.min(a,b,c)<.1,'Spoiler spans the rear paint seam')
    }
    check(lensUV.count===uv.count&&lensUV.array.every(Number.isFinite)&&
          lensUV.array.some((x,i)=>i%2===0&&Math.abs(x)<1)===!g.userData.low,
          'Invalid visor coordinates or detail level');
    check(uv.array.every(v=>v>=0&&v<=1)&&g.attributes.normal.array.every(Number.isFinite),
          'Invalid helmet projection')
  }
  const start=obPos(st.track,0,0);
  check(ob.lights.length===5&&ob.lights.every(l=>{
    const normal=l.getWorldDirection(new THREE.Vector3());
    return normal.x*start.dx+normal.z*start.dz<-.99;
  }),'The five banks of start lights must face the grid');
  return {teams:new Set(wings).size,cars:cars.length,helmets:crowns.size,profiles:profiles.size};
};
// Without scene lights an ordinary painted stripe stays black. Check the
// studio reflection moves across a fixed sample in the centre of the lens.
window.checkVisor=()=>{
  const T=THREE,r=ob.ren,scene=new T.Scene(),cam=new T.OrthographicCamera(-.16,.16,.16,-.16,.1,2);
  const target=new T.WebGLRenderTarget(128,128),previous=r.getRenderTarget();
  const m=new T.Mesh(helmetGeometry('NOR'),helmetFinish('NOR'));
  scene.add(m);cam.position.z=1;
  const sample=tilt=>{
    m.rotation.set(tilt,Math.PI,0);
    // Keep the same point on the visor in the middle of the frame.
    m.position.y=.1436*Math.sin(tilt);
    r.render(scene,cam);
    if(r.info.render.calls!==1)throw Error('Extra visor draw call');
    const pixel=new Uint8Array(4);
    r.readRenderTargetPixels(target,64,64,1,1,pixel);
    return pixel
  };
  try{
    r.setRenderTarget(target);
    const brightness=([r,g,b])=>r+g+b;
    const bright=brightness(sample(-.17)),dark=brightness(sample(.32));
    if(Math.abs(bright-dark)<25)throw Error('Visor highlight did not move');
    // Switching drivers must replace the shader tint, even when they
    // share a compiled program and the camera angle has not changed.
    const tint=code=>{
      m.geometry=helmetGeometry(code);m.material=helmetFinish(code);
      const [r,,b]=sample(-.17);
      return r-b
    };
    const bronze=tint('HAM'),blue=tint('VER');
    if(bronze<20||blue>-20)throw Error('Incorrect visor tints '+[bronze,blue]);
    return {bright,dark,bronze,blue}
  }finally{r.setRenderTarget(previous);target.dispose()}
};
window.checkSteering=()=>{
  const W=ob.wheel.userData,m=W.car,u=m.userData;
  const check=(ok,msg)=>{if(!ok)throw Error(msg)};
  const tick=()=>wheelUpdate(m,true,1/60,{gear:3,kv:95,v:26,acc:0,rpm:8500});
  const initial=u.sa,rate=u.rackRate;
  for(const side of [-1,1]){
    // Sweep through full opposite lock and test the actual model pivots.
    for(let i=0;i<90;i++){
      steerCar(u,st.track,{routeK:side*.16},0,8,1/60,'pit');
      steerUprights(u);tick();
      check(Math.abs(W.rot.rotation.z-u.sa*RACK.ratio)<1e-7,'Cockpit rack lag');
      for(const H of W.hands){
        check(H.hand.position.equals(H.rest),'Hand slipped off grip');
        check(H.hand.position.clone().applyMatrix4(W.rot.matrix).distanceTo(H.cuff.position)<1e-6,'Cuff gap at lock')
      }
    }
    const inner=u.fw.find(w=>w.position.x*side<0),outer=u.fw.find(w=>w.position.x*side>0);
    check(W.ang*side>Math.PI&&W.ang*side<4,'Missing hairpin lock');
    check(inner.rotation.y*side>u.sa*side&&outer.rotation.y*side<u.sa*side&&outer.rotation.y*side>0,
      'Incorrect inner and outer steering angles');
    const held=W.ang;
    steerCar(u,st.track,{routeK:0},0,0,0,'pit');tick();
    check(W.ang===held,'Wheel moved during pause')
  }
  u.sa=initial;u.rackRate=rate;u.handwheel=initial*RACK.ratio;steerUprights(u);tick();
  return true
};
function checkRacewear(H,team,driver){
  const id=team+':'+driver;
  const fabric=H.hand.getObjectByName('glove back').material;
  if(fabric.userData.racewear!==id||!fabric.map.isCanvasTexture)
    throw Error('Wrong driver gloves for '+id);
  for(const part of [H.hand,H.cuff,H.sleeve])part.traverse(m=>{
    if(!m.isMesh)return;
    const {position,uv,normal}=m.geometry.attributes;
    if(m.material!==fabric||position.count!==uv.count||!uv.array.every(x=>x>=0&&x<=1)||
       !normal.array.every(Number.isFinite)||!position.array.every(Number.isFinite))
      throw Error('Invalid '+m.name+' for '+id)
  });
  return fabric
}
window.checkGestures=()=>{
  const check=(ok,msg)=>{if(!ok)throw Error(msg)};
  const U=ob.wheel.userData,m=U.car,u=m.userData,L=U.hands[0],R=U.hands[1];
  const tick=(dt,changes={})=>wheelUpdate(m,true,dt,{gear:5,kv:190,v:53,acc:0,rpm:11000,...changes});
  const driver=u.helmet.material.userData.driver;
  const cloth=checkRacewear(L,u.liv,driver);
  check(checkRacewear(R,u.liv,driver)===cloth,'Gloves should share the same fabric');
  const finger=H=>H.hand.getObjectByName('glove finger').geometry.attributes.position.array;
  const raised={};
  tick(0,{cut:true,flag:'BLUE'});
  check(U.alert==='BLUE FLAG'&&U.leds.count===19,'Incorrect flag message or LED cluster');
  const reaches=(hand,control)=>{
    const thumb=hand.hand.getObjectByName('glove thumb');
    thumb.updateWorldMatrix(true,false);
    const tip=U.rot.worldToLocal(thumb.localToWorld(new THREE.Vector3(0,.056,0)));
    return Math.hypot(tip.x-control.position.x,tip.y-control.position.y)<.009 &&
      tip.z>control.position.z && tip.z-control.position.z<.02
  };
  tick(.15,{pit:true});
  check(reaches(L,U.B.pl),'Left thumb missed pit limiter');
  check(U.B.pl.position.z<U.B.pl.userData.z,'Pit limiter was not pressed');
  tick(0,{cut:true});
  check(U.B.pl.position.z===U.B.pl.userData.z,'Button stuck across cut');
  tick(.15,{drs:true});
  check(reaches(R,U.B.drs)&&U.B.drs.position.z<U.B.drs.userData.z,'Right thumb missed DRS');
  tick(0,{cut:true});
  const initialAngle=U.bbRoll.rotation.y,stop={acc:-42,v:70};
  tick(.08,stop);
  check(U.bbRoll.rotation.y===initialAngle,'Brake balance moved before contact');
  tick(.09,stop);
  check(reaches(L,U.bbRoll)&&U.bbRoll.rotation.y!==initialAngle,'Missed brake balance roller');
  tick(0,{cut:true});
  check(!U.press&&U.B.drs.position.z===U.B.drs.userData.z,'Press persisted across cut');
  for(const ty of ['wave','sorry','fist','shake']){
    check(gestSet(m,ty),'Could not start '+ty);
    if(ty!=='shake'){
      gestDraw(m,.1,false);
      check(!u.gest.go,'Lifted hand while turning');
    }
    const initial=finger(L).slice();
    const prev=L.hand.position.clone();
    let peak=-Infinity;
    for(let i=0;i<115;i++){
      gestDraw(m,1/60,true);tick(1/60);
      check(R.hand.position.equals(R.rest),'Right hand lost its grip');
      const wrist=L.hand.position.clone().applyMatrix4(U.rot.matrix);
      check(wrist.distanceTo(L.cuff.position)<1e-6,'Cuff separated');
      check(prev.distanceTo(L.hand.position)<.025,'Hand jumped');
      prev.copy(L.hand.position);
      peak=Math.max(peak,wrist.y);
      if(i===38&&ty!=='shake'){
        check(finger(L).every(Number.isFinite),'Invalid finger vertices');
        raised[ty]=Math.max(...finger(L));
        u.helmet.visible=true;gestDraw(m,0,true);
        check(u.arm.visible&&finger(u.gestureHand).every((v,k)=>v===finger(L)[k]),'Camera pose mismatch');
        check(checkRacewear(u.gestureHand,u.liv,driver)===cloth,'Different gloves in external camera');
        u.helmet.visible=false;gestDraw(m,0,true);
        check(!u.arm.visible,'Duplicate cockpit glove')
      }
    }
    check(!u.gest&&L.hand.position.equals(L.rest)&&finger(L).every((v,k)=>v===initial[k]),'Grip did not recover');
    check(ty==='shake'?peak<0:peak>.05,'Unexpected '+ty+' height '+peak)
  }
  check(raised.wave>raised.fist+.025,'Fist failed to close');
  return raised
};
window.checkPodium=()=>{
  const check=(ok,msg)=>{if(!ok)throw Error(msg)};
  const clips=reelList(),cap=clips.at(-1),res=st.race.res;
  check(cap.podium&&cap.top.join()===res.order.filter(c=>!c.out).slice(0,3).map(c=>c.id).join(),
        'Podium classification mismatch');
  check(reelFor(cap.top[1]).at(-1).podium&&!reelFor(res.order[3].id).at(-1).podium,
        'Wrong podium in personal reel');
  const tick=()=>{obFrame(ts+=1000/30);cancelAnimationFrame(ob.raf)};
  const finish=clips.at(-2);
  // The ceremony is made ready a step at a time behind the clips before it, unseen.
  let steps=0;for(;steps<80&&!ob.podPre?.ready;steps++){podAhead(st.track,cap);ob.podPre.n=9;ob.podPre.last=-1e9}
  const made=ob.podPre;
  check(made.ready&&steps>8&&made.W.D.length===cap.top.length&&!ob.podG&&!$('#onboard').classList.contains('pod'),
        'Ceremony not made ready behind the clips '+steps);
  ob.reel={list:[finish,cap],i:0,speed:1};
  startClip(finish);ob.view='cockpit';rp.t=rp.end;ob.play=true;tick();
  const W=ob.podG;
  check(W?.cap===cap&&ob.play&&rp.t===rp.end,'Failed to enter ceremony at race end');
  check(W===made.W&&!ob.podPre,'Ceremony built twice');
  for(const d of W.D){
    const {helmet,liv}=ob.cars[d.c.id].userData;
    check(d.torso.material.map.name==='Suit '+liv+':'+d.c.code,'Wrong suit for '+d.c.code);
    for(const a of d.arms){
      checkRacewear(a.H,liv,d.c.code);
      check(a.upper.material.map?.isCanvasTexture&&a.upper.geometry.attributes.uv.array.every(u=>u>=0&&u<=1),
            'Missing or distorted sleeve texture for '+d.c.code)
    }
    check(d.head.children.some(m=>m.geometry===helmetGeometry(d.c.code)&&m.material===helmet.material),
          'Different podium paint for '+d.c.code)
  }
  check(['#tower','#obcap','.obtop','.hud','#obscrub'].every(s=>!$(s).getClientRects().length),
        'Race UI covers ceremony');
  ob.play=false;
  const fits=(d,p)=>{
    const v=d.root.localToWorld(p).project(W.cam);
    return Math.abs(v.x)<.97&&Math.abs(v.y)<.94&&Math.abs(v.z)<=1
  };
  for(const aspect of [390/844,844/390,16/9]){
    ob.cam.aspect=aspect;cap.pt=POD.photo+2.5;tick();
    for(const d of W.D){
      check(fits(d,new THREE.Vector3(0,-.65,.85))&&fits(d,new THREE.Vector3(0,2.62,0)),
            'Cropped podium '+aspect);
      check(d.cup.visible&&!d.bottle.visible,'Missing trophy in group photo')
    }
  }
  check(W.D.every(d=>d.root.position.y===W.D[0].h),'Not together on the top step');
  // The fans, the circuit round the stage, and one turn each with the trophy, third place first.
  check(W.cube&&W.views>0&&W.around.material.uniforms.m.value===W.cube.texture,'No view of the circuit');
  check(ob.ren.getRenderTarget()===null&&ob.carGroup.visible,'The view of the circuit left something changed');
  const fans=[];W.scene.traverse(m=>{if(m.isInstancedMesh&&m.geometry.attributes.pTop)fans.push(m)});
  check(fans.reduce((n,m)=>n+m.count,0)>600,'No fans below the stage');
  for(const [k,from,to] of [[2,POD.p3,POD.p2],[1,POD.p2,POD.win],[0,POD.win,POD.fans]]){
    cap.pt=from-.1;tick();
    check(!W.D[k].cup.visible&&W.D[k].rest.visible,'Trophy given too soon');
    cap.pt=to-.3;tick();
    check(W.D[k].cup.visible&&!W.D[k].rest.visible&&W.D[k].cup.position.y>1,'Trophy not lifted');
    check($('#obpodium').dataset.show===String(k)&&fits(W.D[k],new THREE.Vector3(0,2.3,0)),'Wrong name or trophy out of shot')
  }
  cap.pt=POD.fans+1;tick();
  check(!W.back.visible&&W.cam.position.z<0&&W.cam.getWorldDirection(new THREE.Vector3()).z>.9,'Winner does not face the fans');
  obSize();cap.pt=1;tick();
  check(W.back.visible,'Backdrop missing');
  const wave=W.D[0].arms[1].H;
  const extent=()=>Math.max(...wave.hand.getObjectByName('glove finger').geometry.attributes.position.array);
  const open=extent();
  cap.pt=POD.win+2.4;tick();
  check(open>extent()+.02,'Podium hand did not close on trophy');
  check(W.D[0].cup.position.y>1&&W.bits.visible&&ob.ren.info.render.triangles>0,'Missing winner shot');
  const pour=POD.spray+2;cap.pt=pour;tick();
  const foam=W.foam.geometry.attributes.position.array.slice();
  check(W.foam.visible&&W.foam.geometry.drawRange.count>300&&foam.every(Number.isFinite),'Missing spray');
  tick();
  check(cap.pt===pour&&foam.every((x,i)=>x===W.foam.geometry.attributes.position.array[i]),'Spray moved on pause');
  cap.pt=cap.dur-.01;ob.play=true;tick();
  check(!ob.play&&!ob.reel&&ob.podG===W&&$('#obplay').textContent==='Replay','Lost final photo');
  $('#obplay').click();tick();
  check(ob.play&&cap.pt<.1&&!W.foam.visible&&!W.bits.visible,'Replay kept celebration effects');
  $('#obpodback').click();tick();
  check(!ob.play&&!ob.podG&&!$('#onboard').classList.contains('pod')&&ob.f,'Did not restore race after ceremony');
  // A double click before the next animation frame must not skip the ceremony.
  ob.reel={list:[finish,cap],i:0,speed:1};
  startClip(finish);
  $('#obskip').click();$('#obskip').click();
  check(ob.cap===cap&&$('#obskip').hidden,'Skipped past the podium');
  $('#obpodback').click();tick();
  return cap.top
};
window.checkHotGears=()=>{
  const original=ob.ren.render;
  ob.ren.render=()=>{};
  try{
    ob.mode='hot';ob.follow=-1;ob.view='cockpit';ob.speed=1;ob.play=true;
    const tick=()=>{obFrame(ts+=1000/30);cancelAnimationFrame(ob.raf);return ob.f.gear};
    ob.startAs='garage';hotInit();
    if(tick()!==0||$('#obg').textContent!=='N')throw Error('Garage not in neutral');
    const r=st.track,h=ob.hs,L=h.L,traffic=ob.tf;
    const mate={st:'box',m:{userData:{mate:true,ti:ob.gTeam}}};
    ob.tf=[mate];h.go=true;
    hotStep(r,.1);
    if(h.ph!=='garage'||!h.holding)throw Error('Released into an occupied box');
    ob.tf=[];hotStep(r,.1);
    if(h.ph!=='out'||h.holding)throw Error('Did not release after traffic cleared');
    h.ph='box';h.legs=L.inn(0);h.li=2;h.v=0;
    for(let t=0;t<GC.push;t+=.05){
      h.w=t;tick();
      if(t>.6&&ob.f.rpm!==0)throw Error('Engine running during garage recovery');
      if(!ob.hot.userData.spin.every(s=>s.visible))throw Error('Wheel removed during return');
      const crew=ob.gcP.find(c=>c.G.visible);
      if(!crew)throw Error('Missing garage crew');
      // The people who wait at the car are the ones out fetching it.
      if(ob.garAt[0].visible)throw Error('Crew still waiting at the car as it is pushed in');
      for(const m of crew.ms)if(m.visible&&Math.abs(m.position.x)<1.35&&Math.abs(m.position.z)<3.22)
        throw Error('Mechanic walked through the car at '+t)
    }
    for(let i=0;i<420&&h.ph!=='parked';i++)tick();
    if(h.ph!=='parked'||ob.f.gear!==0||ob.f.rpm!==0)throw Error('Pushback failed');
    tick();if(!ob.garAt[0].visible||!ob.garAtt.visible)throw Error('Parked car without its crew or blankets');
    // The team-mate's car is taken apart while it waits, and is whole again, on its wheels with its driver in, when it goes out.
    {const e=traffic.find(e=>e.m.userData.mate),W=ob.garW,u=e.m.userData,was={st:e.st,w:e.w,legs:e.legs,inLap:e.inLap},y=e.m.position.y,clk=ob.tfClk;
      const on=()=>u.spin.filter(s=>s.parent.visible).length,step=d=>{ob.tfClk+=d;e.w-=d;e.m.position.y=y;u.helmet.visible=true;garWorkStep(W,e,true)} /* (each frame stands it on the floor, driver and all, first) */;
      Object.assign(e,{st:'gar',w:60,legs:null,inLap:false});u.plain=false;W.t=null;step(0);
      if(!u.bare||on()||!W.cover.visible||u.helmet.visible||e.m.position.y<y+.25)throw Error('Team-mate not worked on in the garage');
      while(e.w>.5)step(.1);
      if(u.bare||on()!==4||W.cover.visible||W.stand.visible||!u.helmet.visible||Math.abs(e.m.position.y-y)>1e-6)throw Error('Team-mate released in pieces');
      if(W.men.some(m=>!(Math.abs(m.position.x)>1.1||Math.abs(m.position.z)>3.2)))throw Error('Mechanic in the way of the team-mate');
      Object.assign(e,was);ob.tfClk=clk}
    // Cross the line into a cooldown through the real dashboard, audio
    // and radio loop. The driver can still box before the second push.
    ob.startAs='fly';hotInit();tick();
    const run=ob.hs;
    ob.t=run.D.lap-.01;run.soc=.4;tick();
    if(run.ph!=='cool'||!$('#oblap').textContent.includes('Cool-down')||ob.whI.drs)
      throw Error('Cooldown state '+JSON.stringify([run.ph,$('#oblap').textContent,ob.whI.drs]));
    for(let i=0;i<40;i++)tick();
    if(run.soc<=.4||run.soc!==ob.wheel.userData.soc||ob.f.thr>=.9)
      throw Error('No cockpit recharge or lift');
    $('#obbox').click();tick();
    if(!run.box||!run.e.inLap)throw Error('Cannot box on cooldown');
    $('#obbox').click();tick();
    if(run.box||run.e.inLap)throw Error('Cannot cancel box on cooldown');
    ob.tf=traffic;
    ob.startAs='fly';hotInit();
    let g=tick(),up=0,down=0;
    if(g<5)throw Error('Flying start used launch gearing');
    for(let j=0;j<450;j++){
      const next=tick();
      if(Math.abs(ob.hot.userData.sa*RACK.ratio-ob.wheel.userData.ang)>1e-6)
        throw Error('Qualifying steering mismatch');
      if(Math.abs(next-g)>1||next!==ob.wheel.userData.gear||
         $('#obg').textContent!==String(next)||!Number.isFinite(ob.f.rpm))
        throw Error('Invalid qualifying shift');
      if(next>g)up++;
      if(next<g)down++;
      g=next
    }
    if(!up||!down)throw Error('No qualifying shift sequence '+JSON.stringify([up,down,g,ob.hs.ph,Math.round(ob.hs.e?.v||0),ob.hs.n]));
    return {up,down}
  }finally{ob.ren.render=original}
};
// The pit crew move like people: walking and running no faster than a person can (and never snapping from place to place), turning
// at a person's rate, and never in the way of their car while it moves, at race stops and when a qualifying car comes back in.
window.checkCrewMotion=()=>{
  const r=st.track,res=st.race.res,T=THREE,wp=new T.Vector3(),inv=new T.Matrix4();let vmax=0,wmax=0,gap=9,n=0;
  const look=(C,car,moving,dt,prev,tag)=>{C.G.updateMatrixWorld(true);car.updateMatrixWorld(true);inv.copy(car.matrixWorld).invert();const [HW,FR,RE]=crewCarBox(car);
    C.ms.forEach((pm,j)=>{if(!pm.visible)return prev.delete(tag+j);pm.getWorldPosition(wp);const pr=prev.get(tag+j);
      if(pr){const v=Math.hypot(wp.x-pr.x,wp.z-pr.z)/dt;let dr=pm.rotation.y-pr.ry;dr=Math.atan2(Math.sin(dr),Math.cos(dr));vmax=Math.max(vmax,v);wmax=Math.max(wmax,Math.abs(dr)/dt);n++}
      prev.set(tag+j,{x:wp.x,z:wp.z,ry:pm.rotation.y});
      if(moving){const l=wp.clone().applyMatrix4(inv),a=-l.z,ea=Math.max(a-FR,-RE-a,0),eb=Math.max(Math.abs(l.x)-HW,0);gap=Math.min(gap,Math.hypot(ea,eb)-.25)}})};
  for(const {c,w} of res._pwL.slice(0,3)){const t0=w.tin+w.TI,R=pitRoute(r,w.ti),fi=(w.e+R.db/DS)%r.N,q=obPosS(r,fi,R.lat(R.db)),prev=new Map(),key=c.id+':'+w.lo;
    ob.cam.position.set(q.x+6,q.y+4,q.z+6);ob.bkT=null;
    for(let u=t0-14;u<t0+w.stop+8;u+=1/30){raceStep(r,res,ob,u,1/30,true);raceCrew(r,res,u);const C=(ob.crewP||[]).find(C=>C.G.visible&&C.key===key);if(!C){prev.clear();continue}
      look(C,ob.cars[c.id],u<t0-.01||u>t0+w.stop+.01,1/30,prev,'r')}}
  if(!(n>3000))throw Error('No race crew checked');
  const race=[vmax,wmax,gap];vmax=0;wmax=0;gap=9;n=0;
  ob.mode='hot';ob.follow=-1;ob.startAs='garage';ob.play=true;hotInit();ob.tf=null;const prev=new Map();let trk=null;
  for(let t=0;t<420;t+=1/30){tfStep(r,1/30,null,1/30);tfDraw(r,1/30);
    if(!trk||!['in','box','push'].includes(trk.st))trk=(ob.tf||[]).find(e=>e.st==='in'&&e.legs&&e.li>=e.legs.length-3)||null;
    if(trk)ob.cam.position.set(trk.m.position.x+5,4,trk.m.position.z+5);garCrew(r,1/30);
    for(const C of ob.gcP||[]){if(!C.G.visible||!C.m){prev.clear();continue}const e=(ob.tf||[]).find(e=>e.m===C.m);if(!e||e.st==='push')continue;look(C,C.m,e.st==='in'&&e.v>.2,1/30,prev,C.m.uuid)}}
  if(!(n>300))throw Error('No qualifying crew checked');
  const quali=[vmax,wmax,gap];
  for(const [v,w,g] of [race,quali])if(v>5.2||w>5||g<0)throw Error('Pit crew moving inhumanly or into the car: '+JSON.stringify({race,quali}));
  return {race:race.map(x=>+x.toFixed(2)),quali:quali.map(x=>+x.toFixed(2))}
};
// The pit entry and exit lines: in the race and in qualifying, a car going in or coming out never crosses one (no part of it on the far
// side), and no other car runs onto the pit side of one.
// The crew must stay drawn while the car comes in, in every view. The TV
// camera films the pit lane from far away on a long lens.
window.checkCrewApproach=()=>{
  const res=st.race.res,original=ob.ren.render,keep={mode:ob.mode,follow:ob.follow,view:ob.view,play:ob.play,t:rp.t};
  ob.ren.render=()=>{};raceCrew(st.track,res,0);const out={};
  try{for(const view of ['tv','chase'])for(const {c,w} of res._pwL.slice(0,8)){
      const key=c.id+':'+w.lo,t0=w.tin+w.TI;ob.mode='race';ob.follow=c.id;ob.view=view;ob.play=false;let seen=0,lost=0;
      for(let u=t0-6;u<t0+.5;u+=.1){rp.t=u;obFrame(ts+=1000/30);cancelAnimationFrame(ob.raf);
        // the crew serving this car, or its team-mate first in a double stack
        const on=(ob.crewP||[]).some(C=>C.G.visible&&(C.key===key||res._pwL.some(o=>o.w.ti===w.ti&&o.c.id+':'+o.w.lo===C.key)));
        if(on)seen++;else if(seen)lost++}
      if(!seen||lost)throw Error('Crew not drawn as '+c.code+' comes in ('+view+'): '+JSON.stringify({seen,lost}));
      out[view]=(out[view]||0)+1}}
  finally{ob.ren.render=original;Object.assign(ob,{mode:keep.mode,follow:keep.follow,view:keep.view,play:keep.play});rp.t=keep.t}
  return out
};
window.checkPitLines=()=>{
  const r=st.track,res=st.race.res,P=ob.pl,N=r.N,sd=P.sd,W=r.Wd;let pit=-9,race=-9,nPit=0;
  const edgeOff=(fi,lat)=>sd*lat-W[((Math.floor(fi)%N)+N)%N]/2;
  const look=(fi,lat,onPit)=>{const L=pitLineAt(P,fi,N);if(L==null)return;const o=edgeOff(fi,lat);
    if(onPit){nPit++;pit=Math.max(pit,(L+PLN.w)-(o-1))}else race=Math.max(race,(o+1)-L)};
  for(const {c,w} of res._pwL.slice(0,4)){ob.bkT=null;
    for(let t=w.tin-14;t<w.tout+10;t+=1/30){const tr=raceStep(r,res,ob,t,1/30,false);
      for(const f of tr.list){if(!f.p||f.s.cl!=null)continue;const A=obPos(r,f.s.fi,0),B=obPos(r,f.s.fi,1),lat=(f.p.x-A.x)*(B.x-A.x)+(f.p.z-A.z)*(B.z-A.z);
        if(f.c.id===c.id){if(f.s.state==='pit'||f.pin>0.5)look(f.s.fi,lat,true)}else if(f.s.state==='run'&&!(f.pin>0.5))look(f.s.fi,lat,false)}}}
  if(!(nPit>100))throw Error('No race car checked at the pit lines');
  if(pit>0.05||race>0.05)throw Error('Race car over a pit line: '+JSON.stringify({pit,race}));
  const rp0=[pit,race];pit=-9;race=-9;nPit=0;
  ob.mode='hot';ob.follow=-1;ob.startAs='garage';ob.play=true;hotInit();ob.tf=null;
  for(let t=0;t<700;t+=0.05){tfStep(r,0.05,null,0.05);
    for(const e of ob.tf||[]){
      if(!e.st||e.st==='run')look(e.fi,e.lat+r.rl.off[((Math.floor(e.fi)%N)+N)%N],!!e.pexit);
      else if(e.st==='in'&&e.li===0&&e.legs){const lg=e.legs[0],q=lg.at(Math.max(0,Math.min(e.s,lg.len))),fi=((q.fi%N)+N)%N,c0=obPos(r,fi,0),c1=obPos(r,fi,1);
        look(fi,(q.x-c0.x)*(c1.x-c0.x)+(q.z-c0.z)*(c1.z-c0.z),true)}}}
  if(!(nPit>100))throw Error('No qualifying car checked at the pit lines');
  if(pit>0.05||race>0.05)throw Error('Qualifying car over a pit line: '+JSON.stringify({pit,race}));
  return {race:rp0.map(x=>+x.toFixed(2)),quali:[+pit.toFixed(2),+race.toFixed(2)]}
};
window.checkPitAudio=async()=>{
  const w=st.race.res._pwL[0].w,P=pitService(w);
  // Exercise the real engine and effects graph without audible output.
  ob.mute=false;sndInit();
  const S=ob.snd;
  S.out.disconnect();await S.ac.resume();
  try{
    sndSet(true,8000,.5,false,80/3.6,0,0,{inside:true,limiter:true});
    const samples=['jack','undo','seat','tighten','drop','launch','roll','release','thud','chirp','hiss'].map(k=>pitSample(S,k));
    for(const b of samples){
      const signal=b.getChannelData(0);
      if(!signal.every(Number.isFinite)||!signal.some(x=>Math.abs(x)>.1))throw Error('Invalid pit audio')
    }
    pitAudio(S,w,0,P.sounds,1,true);
    pitAudio(S,w,.35*P.scale,P.sounds,1);
    pitAudio(S,w,.70*P.scale,P.sounds,1);
    if(S.pitAudio.live.size!==6)throw Error('Expected both jacks and four guns');
    pitAudio(S,w,.70*P.scale,P.sounds,1);
    if(S.pitAudio.live.size!==6)throw Error('Repeated audio on stationary frame');
    pitAudio(S,w,.12,P.sounds,1);
    if(S.pitAudio.live.size)throw Error('Stale sounds after rewind');
    pitAudio(S,w,P.fitted,P.sounds,1,true);
    if(S.pitAudio.live.size)throw Error('Seek played skipped events');
    pitAudio(S,w,P.fitted+.1,P.sounds,0);
    if(S.pitAudio)throw Error('Pit sound active during pause');
    return samples.length
  }finally{ob.mute=true;ob.snd=null;await S.ac.close()}
};
window.checkDriverPaint=()=>{
  const u=ob.hot.userData;
  for(const k of [1,0]){
    ob.lapBy=k;hotInit();
    const code=TEAMS[ob.gTeam].d[k][1],c=st.race.res.cars.find(c=>c.code===code);
    const other=ob.cars[c.id].userData;
    wheelUpdate(ob.hot,true,0,{cut:true,gear:1,kv:0,v:0,acc:0,rpm:4000});
    for(const H of ob.wheel.userData.hands)checkRacewear(H,u.liv,code);
    if(u.helmet.geometry!==helmetGeometry(code,u.low))throw Error('Wrong hot lap helmet for '+code);
    if(!['shell','helmet','tcam'].every(part=>u[part].material===other[part].material))
      throw Error('Hot lap and race liveries disagree for '+code);
  }
  return true;
};
window.changeLight=()=>{
  const old=ob.scene.environment;
  $('#obtime').value='night';$('#obtime').onchange({target:$('#obtime')});
  return !!ob.scene.environment&&old!==ob.scene.environment;
};
// Exercise the same frame loop as normal playback. Skip GPU submission during
// the comparisons, then draw the pit stop with the real renderer restored.
// A pass is shown whole: from 3 s before the attacker's first move in the
// sequence that won it, to at least 4 s after it, and the onboard replay
// starts before the dive or run round the outside that did it.
window.checkWholeMoves=()=>{
  const res=st.race.res,L=reelList(),MV=res.rec.mv,DU=res.rec.duels;let whole=0,n=0,rp0=0;
  for(const c of L){const e=c.e;if(!e||e.type!=='ot'||e.d==null)continue;
    const [t0,t1]=moveSpan(res,e.id,e.d,e.t,4.5,5);
    if(c.replay){const m=MV.filter(m=>m[1]===e.id&&m[2]===e.d&&m[4]!=='cover'&&m[0]<=e.t&&m[0]>e.t-10);
      if(m.length&&c.t0>Math.min(...m.map(m=>m[0]))-1.9)throw Error('Replay starts after the move: '+e.txt);rp0++;continue}
    n++;if(c.t0+c.dur<e.t+4)throw Error('Pass clip ends too soon: '+e.txt);
    if(c.t0<=t0+.01&&c.t0+c.dur>=t1-.01)whole++}
  if(!n||whole<.7*n)throw Error('Passes cut short: '+JSON.stringify({n,whole}));
  return {passes:n,whole,replays:rp0,minutes:+(L.reduce((a,c)=>a+c.dur,0)/60).toFixed(1)}
};
// The road's height from noisy terrain data. A clean hill keeps its height
// and shape, and radar noise on flat ground (bumps of several metres every
// few hundred, trees, a dip into water) mostly goes, with no steep slopes.
window.checkElevFit=()=>{
  const N=1200,L=N*DS,rng=(s=>()=>(s=(s*16807)%2147483647)/2147483647)(7);
  const hill=Float32Array.from({length:N},(_,i)=>{const x=i*DS;return 40*Math.exp(-.5*((x-L/2)/180)**2)+.1*(rng()-.5)});
  const flat=Float32Array.from({length:N},(_,i)=>{const x=i*DS;return 3+2.5*Math.sin(x/90)+1.8*Math.sin(x/37+1)+(rng()<.03?12:0)+(i%400<6?-8:0)});
  const stat=h=>{let mx=-1e9,mn=1e9,g=0;const w=Math.round(50/DS);for(let i=0;i<N;i++){mx=Math.max(mx,h[i]);mn=Math.min(mn,h[i]);g=Math.max(g,Math.abs(h[(i+w)%N]-h[i])/(w*DS))}return{range:+(mx-mn).toFixed(2),grade:+(100*g).toFixed(1)}};
  const a=stat(elevFit(hill,elevNoise(hill))),b=stat(elevFit(flat,elevNoise(flat))),b0=stat(flat);
  if(Math.abs(a.range-40)>1)throw Error('Clean hill lost its height: '+JSON.stringify(a));
  if(b.range>4.5||b.grade>4)throw Error('Noise kept as hills: '+JSON.stringify({b,raw:b0}));
  return {hill:a,noisy:b,rawNoisy:b0,noise:+elevNoise(flat).toFixed(2)}
};
window.checkHighlights=async()=>{
  const check=(ok,msg)=>{if(!ok)throw new Error(msg)};
  const clips=reelList(),pass=clips.find(c=>c.shot&&c.t0>60);
  const pit=clips.find(c=>c.e.type==='pit'&&c.e.lo!=null);
  check(pass&&pit,'Missing overtake or pit highlight');
  // This test projects the car centre into the frame each tick. Force
  // the external lead-in even when the director picks a T-cam this time.
  pass.pre='chase';
  const driver=reelFor(pass.follow).find(c=>c.shot);
  check(driver,'Missing driver pass');
  const tickFrame=()=>{
    obFrame(ts+=1000/30);cancelAnimationFrame(ob.raf);
    if(ob.wheel?.visible&&ob.me){
      const car=ob.cars[ob.follow],wheel=ob.wheel.userData;
      check(wheel.car===car&&wheel.ang===car.userData.handwheel,'Wrong steering at camera cut')
    }
  };
  const models=()=>ob.list.map(({c,m})=>{
    const u=m.userData;
    return [c.id,...m.position.toArray(),m.rotation.y,u.sa,u.handwheel,...u.fw.map(w=>w.rotation.y),u.lg,u.og,u.flapA,u.slip,u.back];
  });
  const frames=Math.ceil((pass.e.t+1-pass.t0)*30);
  const original=ob.ren.render;
  ob.ren.render=()=>{};
  try{
    ob.speed=1;ob.play=true;ob.follow=pass.follow;ob.view='chase';
    obSeek(pass.t0);ob.last=0;tickFrame();
    const baseline=[],gears=[];
    for(let j=0;j<frames;j++){tickFrame();baseline.push(models());gears.push([ob.f.gear,ob.f.rpm])}
    const res=st.race.res;
    for(const [i,c] of res.order.entries()){
      const n=res.ev.filter(e=>e.type==='ot'&&e.id===c.id).length;
      const lost=res.ev.filter(e=>e.type==='ot'&&e.d===c.id).length;
      check(c.overtakes===n&&c.passedBy===lost&&$('#res').rows[i].cells[3].textContent===n+' ·'+lost,
            'Incorrect overtake total for '+c.code);
      const reel=reelFor(c.id),finish=reel.find(k=>k.e.type==='fin');
      check(reel.every(k=>k.follow===c.id),'Driver reel switched cars');
      if(finish)check(finish.e.txt.includes(n+' overtake'),'Missing finish count');
    }
    // Driver ID zero is a real selection. Only the empty option means a TV reel.
    $('#rhlw').value='0';await watchReel();tickFrame();
    check(ob.f.cam==='cockpit'&&ob.follow===0&&$('#obcam').value==='cockpit'&&$('#obtv').hidden,
          'Driver reel did not start in the cockpit');
    check(ob.f.gear===1&&ob.wheel.userData.gear===1&&$('#obg').textContent==='1',
          'Grid gear mismatch');
    rp.t=-T0-.1;tickFrame();
    check(ob.f.rpm>9500&&ob.f.gear===1,'Launch clutch did not hold revs');
    reelNext();tickFrame();
    check(ob.f.cam==='cockpit'&&ob.follow===0,'Driver camera changed at next clip');
    closeOnboard();
    check(ob.view==='chase','Reel overwrote the normal replay camera');
    $('#rhlw').value=String(pass.follow);await watchReel();tickFrame();
    $('#obcam').value='tcam';$('#obcam').dispatchEvent(new Event('change'));
    reelNext();tickFrame();
    check(ob.f.cam==='tcam'&&ob.follow===pass.follow,'Clip reset camera selection');
    $('#obcam').value='driver';$('#obcam').dispatchEvent(new Event('change'));
    reelNext();tickFrame();
    check(ob.f.cam==='driver'&&ob.driverSeat.seat.visible&&ob.follow===pass.follow,
          'Driver camera lost between highlights');
    endReel(true);
    check($('#obmsg').textContent.includes(res.cars[pass.follow].overtakes+' overtake'),
          'Missing driver summary');
    closeOnboard();
    $('#rhlw').value='';await watchReel();cancelAnimationFrame(ob.raf);
    check(ob.view==='tv'&&$('#obcam').value==='tv'&&!$('#obtv').hidden,'Whole race lost TV view');
    ob.reel={list:[driver,pass],i:0,speed:1};
    startClip(driver);tickFrame();
    // Let the reel prepare an automatic cut. Each frame has a bounded
    // amount of extra work and the lead-in never moves a visible car.
    const visible=JSON.stringify(models());
    prepareNextHighlight(st.track,st.race.res);
    check(JSON.stringify(models())===visible,'Preparation moved live cars');
    const prep=ob.reel.prep;
    for(let j=0;j<240&&prep.k<prep.count;j++){
      const k=prep.k;
      tickFrame();
      check(prep.k-k<=1,'Lead-in ran in a burst');
    }
    check(prep.k===prep.count&&prep.count===100,'Next clip was not ready');
    FX.smoke.A[0]=1;
    reelNext();tickFrame();
    check(!ob.reel.prep&&ob.bkO===prep.bkO,'Prepared clip was discarded');
    check(FX.smoke.A[0]===0,'Smoke from previous clip');
    const near=(B,A)=>{let ok=B.length===A.length,mx=0;A.forEach((r,i)=>r.forEach((x,k)=>{const y=B[i]&&B[i][k];if(typeof x==='number'&&typeof y==='number')mx=Math.max(mx,Math.abs(x-y));else if(JSON.stringify(x)!==JSON.stringify(y))ok=false}));near.mx=mx;return ok&&mx<0.01};
    for(const [j,poses] of baseline.entries()){
      tickFrame();
      check(ob.f.gear===gears[j][0]&&Math.abs(ob.f.rpm-gears[j][1])<.01,
            'Gear or RPM changed in highlight');
      const centre=ob.me.m.position.clone();
      centre.y+=.55;centre.project(ob.cam);
      // (an onboard the director cuts to in the build-up sits on the car: the rear-facing and front-wing cameras too)
      if(!/tcam|cockpit|driver|rear|wing/.test(ob.f.cam))check(Math.abs(centre.x)<1&&Math.abs(centre.y)<1&&Math.abs(centre.z)<1,
            'Featured car left the frame '+JSON.stringify([j,(pass.t0+j/30-pass.e.t).toFixed(2),ob.f.cam,ob.tv&&ob.tv.mode,centre.toArray().map(x=>+x.toFixed(2))]));
      // (to within a centimetre and a hundredth of a radian: a clip's prepared lead-in can leave the last bits of a car's state different, and
      // the steering's own smoothing carries that on, by a few thousandths at most)
      check(near(models(),poses),'Different physics in highlights: '+near.mx)
    }
    // An early skip finishes just the remaining steps before handing off.
    ob.reel.i=0;startClip(driver);tickFrame();
    for(let j=0;j<35;j++)tickFrame();
    const partial=ob.reel.prep;
    check(partial.k>0&&partial.k<partial.count,'Expected partial lead-in');
    reelNext();tickFrame();tickFrame();
    // (to the same centimetre and hundredth of a radian)
    check(partial.k===partial.count&&near(models(),baseline[0]),'Skipping changed the replay: '+near.mx);
    // No trackside camera can see this pass. The fallback must work on the
    // first frame, with the clip still usable for the next playback.
    const cameras=ob.tvCams,shot=JSON.stringify(pass.shot);
    try{
      ob.tvCams=[];
      rp.t=pass.shot.t;tickFrame();
      check(ob.f.cam==='chase'&&JSON.stringify(pass.shot)===shot,'Invalid shot fallback');
      ob.play=false;
      // (car by car: two cars side by side can swap places in the list, which is ordered by where each is drawn, without either moving)
      const byId=()=>JSON.stringify(models().sort((a,b)=>a[0]-b[0])),paused=byId();
      tickFrame();check(byId()===paused,'Cars moved on pause');
    }finally{ob.tvCams=cameras}
    ob.play=true;rp.t=pass.t0+pass.dur;tickFrame();
    check(!ob.play&&!ob.reel&&!ob.cap,'Reel did not finish');
  }finally{ob.ren.render=original}
  startClip(pit);
  const w=pitWin(st.race.res.cars[pit.follow],pit.e.lo);
  rp.t=w.tin+w.TI+w.stop/2;
  tickFrame();
  check(ob.f.gear===1&&ob.f.rpm<4500,'Pit stop clutch or gear mismatch');
  check(ob.me.s.parked&&ob.f.cam==='chase'&&ob.cam.position.y>ob.me.m.position.y+4,
        'Pit stop missed the box');
  check(ob.ren.info.render.triangles>0,'Empty highlight frame');
  const named=name=>ob.scene.getObjectByName(name);
  const {lamps,slots}=ob.release;
  check(lamps.count===TEAMS.length&&lamps.instanceColor.count===TEAMS.length,'Missing pit lights');
  check(named('pit box marks').geometry.attributes.position.count===TEAMS.length*12,'Missing box');
  check(named('garage crew and equipment')&&named('driver fascias')&&named('pit boards'),
        'Garage furnishings missing');
  check(named('paddock service lane')&&named('truck wheels')&&named('hospitality fronts'),
        'Missing paddock at Albert Park');
  const signal=()=>{const c=new THREE.Color();lamps.getColorAt(slots[w.ti],c);return c};
  check(signal().r>.99&&signal().g<.3,'Missing red during service');
  const stops=st.race.res._pwL;
  // Sweep real crew meshes against the car's oriented footprint on
  // approach, during service and on departure. Include double stacks.
  const r=st.track,res=st.race.res,pt=new THREE.Vector3();
  const cameraPosition=ob.cam.position.clone();
  for(const {w:b} of stops){
    const arrival=b.tin+b.TI,leave=arrival+b.stop,rack={};
    let left=false,right=false;
    for(let t=arrival-2;t<leave+2;t+=.08){
      const state=pitAt(r,b,t),car=pitPose(r,state);
      steerCar(rack,r,car,state.fi,state.pv,.08,'pit');
      left||=rack.sa>.025;right||=rack.sa<-.025;
      if(t>arrival+.45&&t<leave)check(Math.abs(rack.sa)<.003,'Steered during service');
      ob.cam.position.set(car.x,car.y,car.z);raceCrew(r,res,t);
      for(const crew of ob.crewP)if(crew.G.visible){
        const kit=crew.kit;
        const tools=t<arrival||t>=leave?[kit.front,kit.rear,...kit.corners.flatMap(c=>[c.used.g,c.fresh.g])]:[];
        for(const m of [...crew.ms,...tools])if(m.visible){
          pt.copy(m.position).applyMatrix4(crew.G.matrixWorld);
          const x=pt.x-car.x,z=pt.z-car.z;
          check(Math.abs(x*car.dx+z*car.dz)>3.22||Math.abs(x*car.dz-z*car.dx)>1.35,
                'Pit crew in car path at '+t)
        }
      }
    }
    check(left&&right,'Did not turn in and straighten at the box');
  }
  const arrival=w.tin+w.TI,P=pitService(w),car=ob.cars[pit.follow];
  ob.cam.position.copy(cameraPosition);
  const sample=t=>{
    raceCrew(r,res,arrival+t);
    return ob.crewP.find(c=>c.G.visible&&c.car===car)
  };
  const mid=sample(P.pen+1.0*P.scale); // every old wheel off (by 0.85), no new one on yet (from 1.6)
  check(mid&&mid.kit.corners.every(c=>c.hub.visible&&c.used.g.visible&&c.fresh.g.visible),
        'Missing hub, used wheel or replacement');
  check(car.userData.spin.every(s=>!s.visible),'Wheels still attached during swap');
  sample(P.down);
  check(car.userData.spin.every(s=>s.visible),'Missing wheel on release');
  sample(.85*P.scale);sample(-.5);
  check(car.userData.spin.every(s=>s.visible),'Rewind left a wheel off');
  raceCrew(r,res,rp.t);
  pitSignals(stops,w.tin+w.TI+w.stop+.1);
  check(signal().g>.99,'Missing green on release');
  pitSignals(stops,rp.t);
  check(signal().r>.99&&signal().g<.3,'Rewind retained green');
  const caption=$('#obcap').getBoundingClientRect();
  check(caption.left>innerWidth/2&&caption.bottom<=$('#obscrub').getBoundingClientRect().top,
        'Caption covers the pit stop or timeline');
  // A single hitch must not soften the picture. Sustained slow frames
  // should bypass identical quality settings on a 1x display.
  ob.play=true;
  const level=ob.q.l;
  ob.q.t0=ob.q.last=ts;ob.q.n=ob.q.slow=0;
  obQual(ts+=610);
  check(ob.q.l===level,'Quality dropped on an isolated hitch');
  for(let j=0;j<15;j++)obQual(ts+=50);
  check(ob.q.l>level&&ob.tFar<1,'Slow playback did not reduce rendering load');
  return {clips:clips.length,comparedFrames:frames,driver:pass.follow};
};
"""

def run():
    html = (ROOT / "index.html").read_text().replace("/* ---------- boot ---------- */", PROBE)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"),
                                     args=["--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 800, "height": 520})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda msg: errors.append(msg.text)
                if "Shader Error" in msg.text else None)
        page.route("**/*", lambda route: route.abort())
        if len(sys.argv) > 1:
            modules = Path(sys.argv[1]).resolve()
            page.route(LEAFLET, lambda r: r.fulfill(
                path=modules / "leaflet/dist" / r.request.url.split("/")[-1]))
            page.route(THREE, lambda r: r.fulfill(path=modules / "three/build/three.min.js"))
        else:
            for url in (LEAFLET, THREE):
                page.route(url, lambda r: r.continue_())
        page.route(PAGE, lambda r: r.fulfill(body=html, content_type="text/html"))
        page.goto(PAGE + "#c=au-1953")
        top = page.evaluate("prepareRace()")
        page.select_option("#rhlw", index=4)
        page.get_by_role("button", name="Watch podium", exact=True).click()
        page.wait_for_function("directPodium()", timeout=90000)
        labels = page.locator("#obpodium li").all_text_contents()
        assert len(labels) == len(top) and all(label.startswith(name) for label, name in zip(labels, top))
        assert page.locator("#obskip").is_hidden()
        print("Direct podium", labels, flush=True)
        page.evaluate("startReplay()")
        page.wait_for_function("cityReady()", timeout=90000)
        day = page.evaluate("frame('tcam')")
        print("T-cam", day, flush=True)
        assert day["cars"] == 22 and day["gear"] > 1 and day["triangles"] > 0
        assert 0 < day["visible"] < day["groups"]
        print("Driver cam", page.evaluate("checkDriverCam()"), flush=True)
        print("Walls", page.evaluate("checkWalls()"), flush=True)
        print("Paint", page.evaluate("checkPaint()"), flush=True)
        print("Visor", page.evaluate("checkVisor()"), flush=True)
        print("Explore", page.evaluate("checkExplore()"), flush=True)
        for width, height in [(800, 520), (390, 844), (844, 390)]:
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_function("""() => {
              const hud=document.querySelector('.hud').getBoundingClientRect();
              const bar=document.querySelector('#obscrub').getBoundingClientRect();
              const scrub=document.querySelector('#obt').getBoundingClientRect();
              const hit=document.elementFromPoint(scrub.x+scrub.width/2,scrub.y+scrub.height/2);
              return hit?.id==='obt' && hud.height>0 && hud.top>=0 && hud.bottom<=bar.top && hud.right<=innerWidth;
            }""")
        page.click("#obmore")
        assert page.locator("#obset").bounding_box()["y"] >= 0
        page.click("#obmore")
        cockpit = page.evaluate("frame('cockpit')")
        assert cockpit["wheelGear"] == day["gear"] and cockpit["time"] == day["time"]
        assert page.evaluate("checkSteering()")
        print("Gestures", page.evaluate("checkGestures()"), flush=True)
        chase = page.evaluate("frame('chase',true)")
        assert chase["time"] > day["time"] and chase["position"] != day["position"]
        assert page.evaluate("changeLight()")
        page.wait_for_function("cityReady()", timeout=90000)
        night = page.evaluate("frame('tcam')")
        print("Night", night, flush=True)
        assert night["groups"] == day["groups"] and night["time"] == chase["time"]
        print("Elevation fit", page.evaluate("checkElevFit()"), flush=True)
        print("Whole moves", page.evaluate("checkWholeMoves()"), flush=True)
        print("Highlights", page.evaluate("checkHighlights()"), flush=True)
        print("Podium", page.evaluate("checkPodium()"), flush=True)
        print("Pit sounds", page.evaluate("checkPitAudio()"), flush=True)
        assert page.evaluate("checkDriverPaint()")
        print("Qualifying shifts", page.evaluate("checkHotGears()"), flush=True)
        print("Pit crew", page.evaluate("checkCrewMotion()"), flush=True)
        print("Pit lines", page.evaluate("checkPitLines()"), flush=True)
        print("Crew on approach", page.evaluate("checkCrewApproach()"), flush=True)
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    run()
