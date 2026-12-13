// Models are built on first use, then reused for later passes.
import * as T from './three/three.module.min.js';

const tau = Math.PI*2;
export function buildFlyby(kind) {
  const root = new T.Group();
  const updates = [];
  const coat = (color,metalness=.4) => new T.MeshStandardMaterial({
    color,metalness,roughness:.5,side:T.DoubleSide,flatShading:true
  });
  const light = color => new T.MeshBasicMaterial({color,side:T.DoubleSide});
  const silver=coat(0xc6d0db), iron=coat(0x414957), rust=coat(0xdf6631);
  const gold=coat(0xf0ac42), glass=coat(0x223765), black=coat(0x131629);
  const ice=light(0x70efff), amber=light(0xff7f31);
  const cube=new T.BoxGeometry(), ball=new T.SphereGeometry(1,16,10);
  function mesh(g,m,x=0,y=0,z=0,parent=root) {
    const part=new T.Mesh(g,m);
    part.position.set(x,y,z);
    parent.add(part);
    return part;
  }
  function box(m,x,y,z,w,h,d,parent) {
    const part=mesh(cube,m,x,y,z,parent);
    part.scale.set(w,h,d);
    return part;
  }
  function sphere(m,x,y,z,r,parent) {
    const part=mesh(ball,m,x,y,z,parent);
    part.scale.setScalar(r);
    return part;
  }
  function tube(m,y,r,h,r2=r,parent) {
    return mesh(new T.CylinderGeometry(r,r2,h,24),m,0,y,0,parent);
  }
  function hoop(m,r,width,arc=tau,parent) {
    return mesh(new T.TorusGeometry(r,width,8,80,arc),m,0,0,0,parent);
  }
  function pivot(x=0,y=0,z=0) {
    const group=new T.Group();
    group.position.set(x,y,z);
    root.add(group);
    return group;
  }
  function link(m,a,b,w=.02,parent) {
    const start=new T.Vector3(...a), end=new T.Vector3(...b);
    const center=start.clone().lerp(end,.5);
    const part=box(m,...center.toArray(),w,w,start.distanceTo(end),parent);
    part.lookAt(end);
    return part;
  }
  function beacon(x,y,z,parent) {
    const node=sphere(amber,x,y,z,.034,parent);
    updates.push(t=>node.scale.setScalar(.019+.021*(.5+.5*Math.sin(3*t))**6));
  }
  function wing(x,y) {
    const arm=pivot(x,y,0);
    const s=Math.sign(x);
    box(silver,.47*s,0,0,1,.032,.032,arm);
    box(iron,.54*s,0,0,.86,.54,.025,arm);
    for(let j=0;j<6;j++) for(let i=-1;i<2;i++)
      box(glass,(.19+j*.14)*s,.175*i,0,.128,.16,.037,arm);
    updates.push(t=>arm.rotation.x=.8*Math.sin(.42*t+x));
  }

  if (kind==='ring') {
    // A habitation wheel with a missing sector and two dangling spokes.
    const rim=pivot();
    for(const z of [-.085,.085]) hoop(silver,.91,.034,5.21,rim).position.z=z;
    for(let i=0;i<20;i++) {
      const a=i*.265, x=Math.cos(a), y=Math.sin(a);
      box(i%5?iron:rust,.91*x,.91*y,0,.17,.205,.18,rim).rotation.z=a;
      box(i%4?ice:amber,.93*x,.93*y,.094,.018,.115,.009,rim).rotation.z=a;
      if(i%4===0) link(silver,[0,0,0],[.85*x,.85*y,0],.045,rim);
    }
    link(rust,[0,0,0],[.31,-.22,.08],.055,rim);
    link(silver,[.46,-.81,0],[.31,-.55,-.2],.044,rim);
    sphere(gold,0,0,0,.19);
    hoop(black,.21,.027);
    updates.push(t=>rim.rotation.z=.29*t);
  } else if (kind==='dish') {
    const bowl=pivot(0,-.24,0);
    const profile=Array.from({length:13},(_,i)=>new T.Vector2(i*.076,i*i*.0027));
    mesh(new T.LatheGeometry(profile,40,0,5.45),silver,0,0,0,bowl);
    for(let i=0;i<14;i++){
      const a=i*.415;
      link(iron,[0,-.055,0],[.92*Math.sin(a),.38,.92*Math.cos(a)],.026,bowl);
      if(i%4===0) link(iron,[.9*Math.sin(a),.39,.9*Math.cos(a)],[0,.88,0],.018,bowl);
    }
    tube(gold,.88,.095,.14,.095,bowl);
    beacon(0,1,0,bowl);
    tube(iron,-.51,.21,.55);
    tube(rust,-.68,.23,.1);
    updates.push(t=>bowl.rotation.y=.53*t);
  } else if (kind==='scope') {
    tube(silver,0,.315,1.43);
    for(const y of [-.69,-.44,.28,.62]) tube(iron,y,.34,.066);
    tube(black,.744,.29,.06);
    tube(glass,.78,.236,.02);
    tube(gold,-.79,.26,.18);
    const cap=pivot(0,.77,-.31);
    mesh(new T.CylinderGeometry(.32,.32,.028,24),silver,0,0,.31,cap);
    updates.push(t=>cap.rotation.x=1.46+.34*Math.cos(.85*t));
    wing(-.32,-.29); wing(.32,-.29);
  } else if (kind==='cargo') {
    for(let i=0;i<5;i++) {
      const crate=pivot();
      const size=1-i*.095;
      crate.scale.setScalar(size);
      box([rust,silver,gold,iron,rust][i],0,0,0,.65,.41,.42,crate);
      for(let k=-2;k<=2;k++) box(iron,k*.136,0,0,.028,.435,.45,crate);
      box(silver,0,0,.227,.175,.105,.01,crate);
      for(let k=-1;k<=1;k++) box(black,k*.038,0,.235,.016,.067,.01,crate);
      updates.push(t=>{
        const a=i*2.4+.1*t;
        crate.position.set(i ? .84*Math.sin(a):0,i ? .74*Math.cos(a):0,.22*Math.sin(t*.27+i));
        crate.rotation.set(t*.12*(i+1),i+t*.19,t*.21);
      });
    }
  } else if (kind==='tank') {
    tube(rust,0,.335,1.1);
    for(const s of [-1,1]) {
      sphere(silver,0,s*.55,0,.334).scale.y=.224;
      tube(iron,s*.5,.36,.093);
      tube(silver,s*.36,.35,.04);
    }
    tube(iron,.8,.11,.132);
    for(let i=0;i<25;i++) {
      const puff=sphere(ice,0,0,0,.015);
      updates.push(t=>{
        const u=(t*.43+i/25)%1;
        puff.position.set(u*.28*Math.sin(i*31),.86+u*.88,u*.2*Math.cos(i*15));
        puff.scale.setScalar(.019*(1-u));
      });
    }
  } else if (kind==='sail') {
    const foil=coat(0xffce77,.68);
    for(let i=0;i<4;i++) {
      const arm=pivot();
      arm.rotation.z=i*tau/4;
      link(silver,[0,0,0],[1.22,0,0],.026,arm);
      if(i===2) continue;
      // Folded triangular gores. Leave the torn quadrant open.
      for(let j=0;j<12;j++) {
        const a=j/12,b=(j+1)/12;
        const g=new T.BufferGeometry();
        g.setAttribute('position',new T.Float32BufferAttribute([
          .04,.04,0,1.18*a,1.18*(1-a),.04*(j%2),1.18*b,1.18*(1-b),.04*((j+1)%2)
        ],3));
        g.computeVertexNormals();
        mesh(g,foil,0,0,0,arm);
      }
      updates.push(t=>arm.rotation.x=.09*Math.sin(t*.7+i));
    }
    sphere(iron,0,0,0,.14);
    beacon(0,0,.14);
  } else if (kind==='truss') {
    for(const y of [-.17,.17]) for(const z of [-.17,.17]) {
      box(silver,0,y,z,2.2,.033,.033);
      for(let j=0;j<6;j++) {
        const x=-1.08+.36*j;
        link(j%3?iron:gold,[x,y,z],[x+.36,-y,z],.021);
        link(silver,[x,y,z],[x,y,-z],.02);
      }
    }
    box(black,-.74,0,0,.35,.45,.45);
    const panel=pivot(.44,.17,0);
    for(let i=0;i<7;i++) box(silver,0,.06+.082*i,0,.57,.07,.024,panel);
    updates.push(t=>panel.rotation.x=.61*Math.sin(t*.62));
    beacon(-.75,.27,0);
  } else if (kind==='capsule') {
    tube(silver,0,.28,1.04,.68);
    tube(black,-.57,.7,.17,.64);
    tube(rust,.54,.3,.11);
    tube(iron,.66,.23,.14);
    for(let i=0;i<6;i++) {
      const a=tau*i/6;
      const port=pivot(.402*Math.sin(a),.19,.402*Math.cos(a));
      port.rotation.order='YXZ'; port.rotation.y=a; port.rotation.x=-.38;
      hoop(iron,.103,.031,tau,port);
      sphere(glass,0,0,0,.1,port).scale.z=.034;
    }
    for(let i=-2;i<=2;i++) box(iron,.058*i,-.23,.571,.033,.086,.026);
    beacon(0,.75,0);
  } else if (kind==='probe') {
    mesh(new T.IcosahedronGeometry(.39),gold);
    for(let i=0;i<8;i++) {
      const angle=tau*i/8, a=Math.cos(angle), b=Math.sin(angle);
      const s=i%2?.78:1.15;
      link(silver,[0,0,0],[a*s,b*s,0],.016);
      sphere(i%2?ice:iron,a*s,b*s,0,.047);
    }
    const scanner=pivot(0,0,.4);
    box(black,0,0,0,.59,.13,.14,scanner);
    for(let i=-1;i<=1;i++) sphere(ice,i*.16,0,.075,.042,scanner);
    updates.push(t=>scanner.rotation.z=t*.9);
  } else if (kind==='gyro') {
    for(let i=0;i<4;i++) {
      const g=pivot();
      hoop(i%2?gold:silver,1-i*.2,.045,tau,g);
      for(const s of [-1,1]) sphere(ice,s*(1-i*.2),0,0,.056,g);
      updates.push(t=>g.rotation.set(t*(i+1)*.31,t*.39+i,i*.57));
    }
    mesh(new T.OctahedronGeometry(.23),ice);
  } else if (kind==='geode') {
    mesh(new T.DodecahedronGeometry(.59),iron);
    for(let i=0;i<24;i++){
      const a=i*2.4, v=new T.Vector3(Math.cos(a),Math.sin(a),Math.sin(i*13.4)).normalize();
      const crystal=mesh(new T.CylinderGeometry(.046,.152,.55+.39*Math.cos(i),5),coat(i%2?0x297ea4:0x7457cc,.2));
      crystal.position.copy(v).multiplyScalar(.68);
      crystal.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),v);
      updates.push(t=>crystal.material.emissive.setRGB(.02,.23,.53).multiplyScalar(.58+.39*Math.sin(1.4*t+i)));
    }
  } else if (kind==='swarm') {
    const membrane=coat(0x146983,.17);
    membrane.emissive.setRGB(.008,.074,.14);
    for(let i=0;i<8;i++) {
      const ray=pivot();
      sphere(black,0,0,0,.049,ray).scale.x=.17;
      sphere(ice,.12,.026,0,.025,ray);
      const tail=new T.CatmullRomCurve3(Array.from({length:14},(_,j)=>
        new T.Vector3(-.09-j*.036,.04*Math.sin(.5*j+i),.05*Math.cos(.44*j))));
      mesh(new T.TubeGeometry(tail,24,.004,4),ice,0,0,0,ray);
      const fins=[];
      for(const sign of [-1,1]) {
        const fin=new T.Group();
        ray.add(fin);
        const g=new T.PlaneGeometry(1,1,10,14);
        const pos=g.attributes.position;
        for (let k=0;k<pos.count;k++) {
          const u=pos.getX(k), v=pos.getY(k)+.5;
          pos.setXYZ(k,.29*u*(1-v**.8)-.14*v*v,.055*Math.cos(u*Math.PI)-.07*v*v,sign*v*.33);
        }
        g.computeVertexNormals();
        mesh(g,membrane,0,0,0,fin);
        for(let j=1;j<=5;j++) {
          const v=j*.135;
          sphere(ice,-.14*v*v,.055-.07*v*v,sign*v*.33,.009,fin);
        }
        fins.push(fin);
      }
      updates.push(t=>{
        const beat=t*2.7+i*1.2;
        ray.position.set(.72*Math.sin(i*5.7+t*.34),.54*Math.cos(i*4.5+t*.4)+.1*Math.sin(beat),.42*Math.cos(i*2.1));
        ray.rotation.z=.24*Math.cos(beat);
        fins[0].rotation.x=.76*Math.sin(beat);
        fins[1].rotation.x=-fins[0].rotation.x;
      });
    }
  }
  root.userData.animate = t => { for(const update of updates) update(t); };
  return root;
}
