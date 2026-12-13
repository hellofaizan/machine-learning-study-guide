// Foreground objects use a separate perspective pass, in camera space.
import * as THREE from './three/three.module.min.js';

import {buildFlyby} from './fleet.js';

const tau = 2*Math.PI;

// The bell and arms share a pulse. Contraction travels down the arms with a lag.
function leviathan(clock) {
  const group = new THREE.Group();
  const bellMaterial = new THREE.ShaderMaterial({
    uniforms:{clock}, transparent:true, depthWrite:false, side:THREE.DoubleSide,
    vertexShader:`
      uniform float clock;
      varying vec2 st;
      varying vec3 point;
      void main(){
        st=uv;
        float a=uv.x*6.283185;
        float v=uv.y;
        float pulse=sin(clock*1.48-1.7*v);
        float lat=v*1.88;
        float lobe=cos(a*12.+v*.37);
        float r=sin(lat)*(.97+.085*pulse+.038*lobe*v);
        float y=cos(lat)*.82+.09*pulse+.08*lobe*pow(v,6.);
        vec3 p=vec3(r*cos(a),y,r*sin(a));
        point=(modelViewMatrix*vec4(p,1.)).xyz;
        gl_Position=projectionMatrix*vec4(point,1.);
      }`,
    fragmentShader:`
      uniform float clock;
      varying vec2 st;
      varying vec3 point;
      void main(){
        float a=st.x*6.283185, v=st.y;
        vec3 normal=normalize(cross(dFdx(point),dFdy(point)));
        float edge=pow(1.-abs(dot(normal,normalize(point))),2.3);
        float rib=pow(.5+.5*cos(a*12.+.37*v),24.);
        float veins=pow(.5+.5*cos(a*84.+sin(v*25.+a*12.)*1.6),9.);
        float pulse=pow(.5+.5*sin(14.*v-clock*1.48),6.);
        float lip=smoothstep(.954,1.,v);
        float flecks=pow(.5+.5*sin(178.*v+sin(a*25.)*5.),10.)*veins;
        float sheen=rib*(.18+.74*pulse)+veins*.16+flecks*.8;
        vec3 color=mix(vec3(.018,.012,.058),vec3(.09,.15,.31),v);
        color+=vec3(.32,.08,.51)*(1.-v+sheen);
        color+=vec3(.21,.92,1.)*(edge+.62*lip+sheen*v);
        // A dozen deep, slow bioluminescent organs under the membrane.
        vec2 sac=vec2(sin(6.*a+.185*v)*.23,(v-.74)*1.8);
        float organ=length(sac)*11.;
        float beat=.62+.35*sin(clock*1.48+a*2.);
        color*=1.-.84*exp(-organ*organ);
        color+=vec3(.13,.92,.94)*beat*exp(-abs(organ-.76)*12.);
        color+=vec3(.12,.87,1.)*beat*exp(-organ*organ*29.);
        gl_FragColor=vec4(color,.78+.21*edge+.12*lip);
      }`
  });
  group.add(new THREE.Mesh(new THREE.PlaneGeometry(1,1,288,64),bellMaterial));

  // One indexed mesh for the long translucent filaments and ruffled oral arms.
  const vertices=[], indices=[];
  const segments=94;
  for (let i=0; i<92; i++) {
    const start=vertices.length/3;
    for (let j=0; j<=segments; j++) {
      vertices.push(i,j/segments,-1,i,j/segments,1);
      const k=start+2*j;
      if (j<segments) indices.push(k,k+1,k+2,k+1,k+3,k+2);
    }
  }
  const arms = new THREE.BufferGeometry();
  arms.setAttribute('position',new THREE.Float32BufferAttribute(vertices,3));
  arms.setIndex(indices);
  const silk = new THREE.ShaderMaterial({
    uniforms:{clock},transparent:true,side:THREE.DoubleSide,depthWrite:false,
    vertexShader:`
      uniform float clock;
      varying vec4 info;
      void main(){
        float i=position.x, v=position.y, side=position.z;
        float a=2.39996*i;
        float broad=1.-step(9.,i);
        float seed=fract(sin(i*42.3)*735.);
        float len=mix(1.6+3.5*seed,2.75+.85*seed,broad);
        float s=v*len;
        float phase=clock*1.48-s*2.5-1.7;
        float r=mix(.85,.29,broad)+.08*sin(phase);
        float dist=r*(1.-.44*sin(v*3.14));
        float sway=sin(s*3.8-clock*.89+a)*(.045+.1*v)+.075*sin(s*6.-clock*1.1);
        vec3 p=vec3(cos(a)*dist+sway,-.14-s+.09*sin(phase),sin(a)*dist+.17*sin(s*3.+a-clock*.7));
        p.x-=.17*s*s;
        float frill=sin(s*27.+a*3.+clock)*.5+.5;
        float width=mix(.0025+.005*seed,.038+.085*frill,broad)*(1.-v*v);
        vec4 view=modelViewMatrix*vec4(p,1.);
        view.xy+=vec2(.88,-.45)*width*side;
        info=vec4(v,side,broad,seed);
        gl_Position=projectionMatrix*view;
      }`,
    fragmentShader:`
      varying vec4 info;
      uniform float clock;
      void main(){
        float v=info.x, edge=abs(info.y), seed=info.w;
        float wave=pow(.5+.5*cos(v*17.-clock*1.48+seed*4.),6.);
        vec3 c=mix(vec3(.34,.12,.55),vec3(.19,.92,1.),seed);
        c*=.45+.72*wave;
        c+=info.z*vec3(.39,.27,.55)*pow(edge,3.);
        gl_FragColor=vec4(c,(.66-.26*info.z+.22*wave)*(1.-smoothstep(.62,1.,v)));
      }`
  });
  const strands=new THREE.Mesh(arms,silk);
  strands.frustumCulled=false;
  strands.renderOrder=-1;
  group.add(strands);
  return group;
}

// A torn orbital service section: insulated pressure vessel, engine bell,
// exposed ribs, severed cables and a partly missing photovoltaic wing.
function wreckage() {
  const group=new THREE.Group();
  const metal=new THREE.MeshStandardMaterial({color:0x6b7481,metalness:.62,roughness:.55});
  const black=new THREE.MeshStandardMaterial({color:0x252934,metalness:.5});
  const gold=new THREE.MeshStandardMaterial({color:0xd18b47,metalness:.48});
  const ceramic=new THREE.MeshStandardMaterial({color:0xbbc3ce});
  const cell=new THREE.MeshStandardMaterial({color:0x243466,metalness:.45,roughness:.24});
  const box=new THREE.BoxGeometry();
  function part(geometry,material,x,y,z) {
    const mesh=new THREE.Mesh(geometry,material);
    mesh.position.set(x,y,z);
    group.add(mesh);
    return mesh;
  }
  function beam(x,y,z,w,h,d,material=metal) {
    const mesh=part(box,material,x,y,z);
    mesh.scale.set(w,h,d);
    return mesh;
  }
  function barrel(y,top,bottom,length,material) {
    part(new THREE.CylinderGeometry(top,bottom,length,24),material,0,y,0);
  }
  barrel(0,.34,.34,.79,ceramic);
  barrel(.38,.29,.36,.13,black);
  barrel(.5,.19,.29,.16,gold);
  barrel(-.45,.32,.22,.19,metal);
  barrel(-.7,.105,.295,.36,black);
  for (let i=0;i<11;i++) barrel(-.54-i*.032,.128+i*.017,.135+i*.017,.009,metal);
  for (const y of [-.36,-.29,.19,.31]) barrel(y,.35,.35,.035,black);
  for(let i=0;i<16;i++){
    const a=tau*i/16;
    beam(.34*Math.cos(a),-.04,.34*Math.sin(a),.03,.38,.025,i%3 ? metal : gold);
  }
  beam(.36,.13,0,1.92,.046,.05);
  for (let i=0;i<7;i++) {
    const x=.59+i*.206;
    beam(x,.14,0,.014,.86,.025);
    for(let j=0;j<4;j++) if(i<5 || j>1) beam(x+.103,j*.21-.17,0,.195,.198,.018,cell);
  }
  for(let j=0;j<=4;j++) beam(1.10,j*.21-.275,0,1.05,.013,.024);
  for(let i=0;i<8;i++){
    const points=[];
    for(let k=0;k<12;k++) points.push(new THREE.Vector3(-.32-k*.047,.13+k*.028*Math.sin(i)+.04*Math.sin(i+k),.1*Math.cos(i+k*.53)));
    part(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points),24,.006,4),i%3 ? metal : gold,0,0,0);
  }
  // Narrow foil seams and retention straps around the docking collar.
  for(let i=0;i<12;i++){
    const a=tau*i/12;
    beam(.237*Math.cos(a),.515,.237*Math.sin(a),.027,.132,.026,metal);
  }
  for(let i=0;i<4;i++) {
    beam(-.15+i*.1,.04,.35,.075,.23,.022,i===0 ? gold : black);
    for(let k=0;k<4;k++) beam(-.15+i*.1,.115-k*.046,.365,.062,.009,.014,metal);
  }
  for(let i=0;i<5;i++) beam(.66+i*.204,.14,.014,.004,.825,.004,ceramic);
  const lamp=new THREE.MeshBasicMaterial({color:0xff351c});
  part(new THREE.SphereGeometry(.027,10,8),lamp,0,.59,0);
  return group;
}

export function createForeground() {
  const camera=new THREE.PerspectiveCamera(50,1,.05,60);
  const world=new THREE.Scene();
  const clock={value:0};
  const alien=leviathan(clock), wreck=wreckage();
  const visitors = new Map([['leviathan',alien],['wreck',wreck]]);
  let current;
  alien.visible = wreck.visible = false;
  const sun=new THREE.DirectionalLight(0xff9b59,4.8);
  sun.position.set(3,2,-2);
  const fill=new THREE.DirectionalLight(0x9cbcff,1.25);
  fill.position.set(-2,3,2);
  world.add(alien,wreck,sun,fill,new THREE.AmbientLight(0x8686ad,.28));

  // Instancing keeps the continuously drifting rubble to one draw call.
  const rock=new THREE.DodecahedronGeometry(1,0);
  const material=new THREE.MeshStandardMaterial({color:0x4b4545,flatShading:true});
  const field=new THREE.InstancedMesh(rock,material,110);
  const obj=new THREE.Object3D();
  field.frustumCulled=false;
  world.add(field);
  const seeds=Array.from({length:field.count},()=>Array.from({length:5},()=>Math.random()));
  return {
    draw(renderer,t,aspect,x,y,event) {
      camera.aspect=aspect;
      camera.updateProjectionMatrix();
      clock.value=t;
      const half=Math.tan(25*Math.PI/180);
      seeds.forEach(([a,b,c,d,e],i)=>{
        const z=2+9*d;
        const span=z*half;
        const size=.008+.059*Math.pow(c,5);
        obj.position.set(((a+t*.032/z)%1-.5)*2.4*span*aspect+x*.12,
          (b-.5)*2.2*span+.11*Math.sin(t*.18+d*12)+y*.09,-z);
        obj.rotation.set(t*.13+a*9,b*7-t*.15,e*7);
        obj.scale.set(size*(.5+e),size*.58,size*.8);
        obj.updateMatrix();
        field.setMatrixAt(i,obj.matrix);
      });
      field.instanceMatrix.needsUpdate=true;
      const key=event?.visitor;
      if (current !== key) {
        if (current) visitors.get(current).visible=false;
        current=key;
        if (key && !visitors.has(key)) {
          const model=buildFlyby(key);
          visitors.set(key,model);
          world.add(model);
        }
        if (key) visitors.get(key).visible=true;
      }
      if (key) {
        const {phase:u,direction:sign,height,roll,spin,depth,age}=event;
        const close=Math.sin(Math.PI*u), pass=u*2-1;
        const z=(alien.visible ? 7.5-5.25*close : 6-4.14*close)*depth;
        const visitor=visitors.get(key);
        const travel=pass*(z*half*aspect+(alien.visible ? 3+3*pass*pass : 1.7));
        visitor.position.set(sign*travel+.12*x,height*z*half+.1*y,-z);
        if (alien.visible) {
          alien.scale.x=sign;
          alien.rotation.set(-.28+.12*Math.sin(.42*t),.22*Math.sin(.36*t),-sign*(.75+.09*roll));
        } else if (key==='swarm') {
          visitor.scale.set(sign*.85,.85,.85);
          visitor.rotation.set(.56+.14*Math.sin(age),.22*spin,height*.52);
        } else {
          const size=key==='wreck' ? .47+.21*close : .46+.15*close;
          visitor.rotation.set(.42+pass*2.7*spin,.45+pass*3.9*spin+.18*roll,roll+pass*2.4*spin);
          visitor.scale.setScalar(size);
        }
        visitor.userData.animate?.(age*spin+roll);
      }
      renderer.autoClear=false;
      renderer.clearDepth();
      renderer.render(world,camera);
      renderer.autoClear=true;
    },
    dispose() {
      const resources=new Set([field]);
      world.traverse(node=>{
        if (node.geometry) resources.add(node.geometry);
        if (node.material) resources.add(node.material);
      });
      for(const item of resources) item.dispose();
    }
  };
}
