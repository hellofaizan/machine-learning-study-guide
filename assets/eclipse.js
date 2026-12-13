// Three.js r180, vendored for offline use. Units on the image plane are shadow radii.
import * as THREE from './three/three.module.min.js';

import {createForeground} from './drifters.js';

const fragmentShader = `
uniform float t;
uniform vec2 resolution;
uniform vec3 hole;
uniform vec2 pan;
uniform vec4 body;   // position, radius, opacity
uniform vec4 effect; // tidal stretch, ripple age, burst strength, binary flag
uniform vec4 tint;   // emitted light and direction of orbit
uniform sampler2D grain;
uniform sampler2D stars;
float noise(vec2 uv) { return texture2D(grain, uv/256.).r; }
float clouds(vec2 uv) {
  float sum = 0.;
  mat2 turn = mat2(1.67,1.21,-1.21,1.67);
  float weight = .54;
  for (int i=0; i<6; i++) {
    sum += weight*noise(uv);
    uv = turn*uv+18.7;
    weight *= .51;
  }
  return sum;
}
vec3 space(vec2 uv) {
  vec2 q = uv*4. + vec2(t*.007,0.);
  float n = clouds(q);
  float filaments = clouds(q*2.4 + 4.*n);
  float fog = max(0.,n + .54*filaments - .56);
  vec3 dust = mix(vec3(.2,.32,.64), vec3(.56,.22,.17), smoothstep(.51,.74,filaments));
  vec3 sky = vec3(.007,.009,.025) + dust*fog*fog*1.9;
  vec3 field = texture2D(stars, uv).rgb;
  return sky + field*(.76+.27*sin(5.*t+78.*n));
}
// Map a differentially rotating, finely striated disk into its direct and lensed images.
vec3 plasma(float d, float angle, float side) {
  float radial = max(d,1.45);
  float phase = angle*3. + 3.3*radial - t*3.6/pow(radial,1.3);
  vec2 swirl = vec2(cos(phase),sin(phase));
  float bands = noise(vec2(d*24.,.04*t));
  float turbulence = clouds(swirl*1.7 + vec2(d*1.2,d*10.+bands*.3));
  float threads = noise(vec2(d*105.+2.*turbulence, swirl.x + t*.13));
  float density = (.24 + 1.6*bands*bands + .8*threads)*turbulence*turbulence*3.9;
  float falloff = smoothstep(1.53,1.95,d)*exp(-.56*max(0.,d-2.));
  // Rotating fissures and a hotter inner rim ride the Keplerian flow.
  float shear = phase*2. + 11.*d + 2.5*turbulence;
  float fissure = pow(.5+.5*cos(shear),9.);
  float embers = pow(.5+.5*cos(phase*7.+threads*2.8+d*12.),5.);
  float heat = density*falloff*(1.08-.39*side)*(.57+.83*bands+.52*embers);
  heat *= 1.-.75*fissure;
  heat += exp(-abs(d-1.65)*30.)*(1.1+sin(phase*5.));
  return vec3(1.45,.39,.092)*heat + vec3(.23,.46,.41)*heat*heat*.35;
}
// A star loses its outer layers first. Unwrap the orbital angle into a curved
// ribbon, then vary its width, temperature and density across the stream.
vec3 disruption(vec2 p) {
  float dist = length(body.xy);
  vec2 normal = body.xy/max(.001,dist);
  vec2 tangent = tint.w*vec2(-normal.y,normal.x);
  vec2 local = vec2(dot(p,normal)-dist,dot(p,tangent));
  float torn = effect.x;
  float core = body.z*(1.-.8*torn);
  vec2 q = local/vec2(core,core*(1.+2.*torn));
  float d = length(q);
  vec3 color = tint.rgb;
  vec3 light = color*(.9*exp(-1.25*d)+.12*exp(-.22*d));
  if (d<1.8) {
    float cells = clouds(q*3.+vec2(.22*t,-.49*t));
    float corona = exp(-abs(d-.91)*4.)*cells;
    light += color*corona*2.;
    float limb = 1.-smoothstep(.77,1.03,d);
    light += (color*3.2+vec3(.3))*limb*(.3+cells);
    light += vec3(1.4)*exp(-d*d*4.);
  }
  float tail = mod(atan(-local.y,local.x+dist)+6.36,6.283185)-.077;
  float extent = .04+4.4*torn;
  if (tail>-.07 && tail<extent && torn>.001) {
    float a = tail/extent;
    float offset = length(p)-dist-.27*tail;
    float width = .033 + body.z*(1.-a)*.43;
    float strand = offset/width;
    float gas = noise(vec2(tail*11.+t,strand*4.+t*.45));
    light += (color+.18)*torn*exp(-abs(strand)*1.55)*(.45+gas*3.)*
      (1.-smoothstep(.2,1.,a))*smoothstep(-.07,.02,tail);
  }
  return light;
}

vec3 companion(vec3 col, vec2 relative) {
  vec2 q = relative/body.z;
  float r = length(q);
  if (r>7.) return col;
  float w = abs(r-1.);
  vec2 axis = mat2(.94,.342,-.342,.94)*q;
  float slope = axis.y>0. ? .16 : .075;
  float bent = max(0.,r-1./max(.01,r))*abs(axis.y)/max(.01,r);
  float image = length(vec2(axis.x,bent/slope));
  vec3 glow = vec3(0.);
  if (r>1. && image<10.) glow += plasma(image,atan(bent,axis.x),-axis.x/r).bgr;
  float plane = length(vec2(axis.x,axis.y/.16));
  if (axis.y<0. && plane<10.) glow += plasma(plane,atan(axis.y,axis.x),0.).bgr;
  vec3 rim = tint.rgb*(.33*exp(-w*3.)+3.*exp(-w*65.));
  return col*mix(1.,smoothstep(.95,1.,r),body.w) +
         (rim+glow)*body.w*(1.-smoothstep(4.,7.,r));
}

vec3 eruption(vec2 p, float r) {
  // Light from disturbed plasma and a short jet, with a damped outward ripple.
  float pulse = exp(-abs(r-1.-effect.y*5.)*12.);
  float height = abs(p.y);
  float spine = p.x + .07*sin(7.*height-10.*t)*height;
  float gas = noise(vec2(spine*17.,height*6.-t*3.));
  float jet = exp(-abs(spine)/(.022+.085*height)) * smoothstep(.91,1.24,height)
    * (1.-smoothstep(1.,1.01+7.*effect.y,height)) * (.5+gas);
  float halo = exp(-abs(r-1.)*5.);
  if (effect.w>.5) {
    // Ringdown: closely spaced ripples recede while the merged shadow settles.
    float wave = .5+.5*cos(19.*r-87.*effect.y);
    return tint.rgb*effect.z*(halo+.58*pulse+.29*wave*exp(-abs(r-1.-4.*effect.y)));
  }
  if (body.z>.3) {
    float ejecta = clouds(p*4./(1.+effect.y)+t*.14);
    return tint.rgb*effect.z*(halo+ejecta*ejecta*1.8*exp(-abs(r-1.-effect.y*3.)));
  }
  return (vec3(.38,.62,1.)*jet*(body.z<.15 ? .55 : 2.) + tint.rgb*(.27*pulse+.63*halo))*effect.z;
}
void main() {
  vec2 pixel = gl_FragCoord.xy;
  vec2 delta = (pixel-hole.xy)/hole.z;
  vec2 relative = delta-body.xy;
  if (effect.w>.5 && body.w>0.) {
    // Deflect rays near the secondary and pull the primary disk out of round.
    float d2 = max(dot(relative,relative),.24);
    delta -= body.w*body.z*body.z*(relative/d2 + body.xy/max(.24,dot(body.xy,body.xy)));
  }
  if (effect.z>0.) {
    float wave = length(delta)-1.-5.*effect.y;
    delta *= 1.+effect.z*.055*cos(wave*16.)*exp(-abs(wave)*3.);
  }
  if (effect.w>.5 && effect.z>0.) {
    float vibration = .078*effect.z*exp(-effect.y*3.)*sin(effect.y*31.);
    delta *= vec2(1.+vibration,1.-vibration);
  }
  float tilt = -.205 + .032*sin(.14*t) + pan.y*.025;
  vec2 p = mat2(cos(tilt),sin(tilt),-sin(tilt),cos(tilt))*delta;
  float r = max(.001,length(p));
  vec2 dir = p/r;
  float radius = r - 1./r;
  vec2 uv = (pixel - delta*hole.z/max(r*r,.2))/resolution.y*.71;
  uv += pan*.022 + vec2(t*.0017,0.);
  vec3 col = space(uv);
  float horizon = smoothstep(.975,1.,r);
  col *= horizon;
  float inclination = .145 + .021*sin(.32*t);
  // A torn, filamentary corona drifts just outside the photon ring.
  if (r>.98 && r<1.52) {
    vec2 spin = mat2(cos(.23*t),sin(.23*t),-sin(.23*t),cos(.23*t))*dir;
    float knots = clouds(spin*4.3+vec2(t*.12,r*6.));
    float tendril = abs(r-1.016-.14*pow(knots,2.));
    col += vec3(2.,.33,.045)*pow(knots,3.)*exp(-tendril*38.);
  }
  // Far side bends over the shadow. A thinner secondary image wraps underneath.
  float h = max(0.,radius)*abs(dir.y)/(p.y>0. ? inclination : .059);
  float farD = length(vec2(p.x,h));
  if (r>1. && farD<13.) {
    col += plasma(farD,atan(h,p.x),dir.x)*(p.y>0. ? .96 : .53);
  }
  float edge = abs(r-1.);
  float flare = .84-.37*dir.x + .1*sin(t*.6);
  col += vec3(1.,.46,.17)*flare*(.24*exp(-edge*6.) + .7*exp(-edge*42.) + 2.4*exp(-edge*190.));
  float plane = p.y/inclination;
  float nearD = length(vec2(p.x,plane));
  if (p.y<0. && nearD<13.) col += plasma(nearD,atan(plane,p.x),p.x/max(nearD,.1));
  col += vec3(.5,.128,.026)*exp(-abs(p.y)*2.5-.25*abs(p.x))*smoothstep(.75,1.4,r);
  col += vec3(.36,.12,.04)*exp(-abs(p.y)*44.-abs(p.x)*.22)*smoothstep(1.,1.85,r);
  // Fleeting blue-white meteors at different depths, with staggered passes.
  for (int i=0; i<3; i++) {
    float k = float(i);
    float clock = t*(.12+.014*k)+.361*k;
    float life = fract(clock);
    float seed = fract(sin(floor(clock)*8.2+k*51.2)*914.1);
    vec2 pos = pixel/resolution;
    vec2 head = vec2(1.14-life*3.,.26+seed*.8-life*(.65+k*.33));
    vec2 offset = pos-head;
    float tail = offset.y-offset.x*(.65+k*.33)/3.;
    float intensity = exp(-abs(tail)*620.-abs(offset.x)*24.)*smoothstep(-.004,0.,offset.x);
    col += vec3(.54,.74,1.)*intensity*horizon;
  }
  if (body.w>0.) {
    if (effect.w>.5) col = companion(col,relative);
    else col += disruption(delta)*body.w*horizon;
  }
  if (effect.z>0.) col += eruption(p,r);
  col = 1.-exp(-col);
  gl_FragColor = vec4(pow(col,vec3(.82)),1.);
}`;

function starField() {
  const map = document.createElement('canvas');
  map.width = map.height = 1536;
  const ctx = map.getContext('2d');
  ctx.fillStyle = '#000';
  ctx.fillRect(0,0,map.width,map.height);
  for (let i = 0; i < 12500; i++) {
    const x = Math.random()*map.width, y = Math.random()*map.height;
    const size = .28 + Math.pow(Math.random(),8)*1.26;
    ctx.fillStyle = ['#aacdff','#fff4df','#dae2ff'][i%3];
    ctx.globalAlpha = .2+Math.random()*.74;
    if (i < 105) {
      ctx.shadowColor = i%2 ? '#86b7ff' : '#ffbc89';
      ctx.shadowBlur = 7;
      ctx.fillRect(x-4,y,9,.75);
      ctx.fillRect(x,y-4,.75,9);
    }
    ctx.fillRect(x,y,size,size);
    ctx.shadowBlur = 0;
  }
  const texture = new THREE.CanvasTexture(map);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  return texture;
}

// A second pass scatters incandescent debris in inclined Keplerian orbits.
function debris(uniforms) {
  const geometry = new THREE.BufferGeometry();
  const seeds = new Float32Array(3*1600);
  for (let i = 0; i < seeds.length; i++) seeds[i] = Math.random();
  geometry.setAttribute('position', new THREE.BufferAttribute(seeds,3));
  const material = new THREE.ShaderMaterial({
    uniforms, transparent:true, blending:THREE.AdditiveBlending, depthWrite:false,
    vertexShader:`
      uniform float t;
      uniform vec2 resolution;
      uniform vec3 hole;
      uniform vec2 pan;
      varying float glow;
      void main(){
        float a = 1.8 + position.x*7.;
        float phase = position.y*6.283185 + t*1.13/pow(a,1.5);
        float depth = sin(phase);
        float slope = .145+.021*sin(.32*t);
        float bank = .205-.032*sin(.14*t)-pan.y*.025;
        vec2 p = vec2(cos(phase), depth*slope + .095*(position.z-.5)*sin(phase*3.))*a;
        p = mat2(cos(bank),sin(bank),-sin(bank),cos(bank))*p;
        glow = (1.-smoothstep(-.08,.08,depth)) * (.45+.4*sin(phase*8.+t)) * position.z;
        gl_Position = vec4((hole.xy+p*hole.z)/resolution*2.-1.,0.,1.);
        gl_PointSize = 1.+3.*position.z*position.z;
      }`,
    fragmentShader:`
      varying float glow;
      void main(){
        float strength = 1.-smoothstep(0.,.5,length(gl_PointCoord-.5));
        gl_FragColor = vec4(1.,.66,.31,strength*glow);
      }`
  });
  const points = new THREE.Points(geometry,material);
  points.frustumCulled = false;
  return points;
}

export function eclipse(canvas) {
  const renderer = new THREE.WebGLRenderer({canvas, alpha:false, powerPreference:'low-power'});
  const foreground = createForeground();
  const scene = new THREE.Scene(), camera = new THREE.Camera();
  const bytes = new Uint8Array(256*256);
  for (let i=0; i<bytes.length; i++) bytes[i] = Math.random()*256;
  const grain = new THREE.DataTexture(bytes,256,256,THREE.RedFormat);
  grain.wrapS = grain.wrapT = THREE.RepeatWrapping;
  grain.magFilter = grain.minFilter = THREE.LinearFilter;
  grain.needsUpdate = true;
  const uniforms = {
    body:{value:new THREE.Vector4()}, effect:{value:new THREE.Vector4()}, tint:{value:new THREE.Vector4()},
    grain:{value:grain}, stars:{value:starField()}, t:{value:0},
    hole:{value:new THREE.Vector3()}, resolution:{value:new THREE.Vector2()}, pan:{value:new THREE.Vector2()}
  };
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(2,2),new THREE.ShaderMaterial({
    uniforms, fragmentShader, depthTest:false, depthWrite:false,
    vertexShader:'void main(){gl_Position = vec4(position.xy,0.,1.);}'
  }));
  screen.frustumCulled = false;
  const particles = debris(uniforms);
  scene.add(screen, particles);
  let scale = 1;
  return {
    draw(time, x, y, radius, panX, panY, event) {
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (!w || !h) return;
      const ratio = Math.min(devicePixelRatio,1.4,Math.sqrt(1700000/(w*h))) * scale;
      const width = Math.round(w*ratio), height = Math.round(h*ratio);
      if (canvas.width !== width || canvas.height !== height) renderer.setSize(width,height,false);
      uniforms.resolution.value.set(width,height);
      uniforms.t.value = time;
      uniforms.pan.value.set(panX,panY);
      uniforms.hole.value.set(x*ratio,(h-y)*ratio,radius*ratio);
      if (event && !event.visitor) {
        uniforms.body.value.set(event.x,event.y,event.size,event.fade);
        uniforms.effect.value.set(event.stretch,event.shock,event.burst,Number(event.binary));
        uniforms.tint.value.set(...event.color,event.direction);
      } else {
        uniforms.body.value.w = 0;
        uniforms.effect.value.set(0,0,0,0);
      }
      renderer.render(scene,camera);
      foreground.draw(renderer,time,w/h,panX,panY,event);
    },
    reduce() { scale = Math.max(.5,scale*.83); },
    dispose() {
      for (const mesh of [screen,particles]) {
        mesh.material.dispose();
        mesh.geometry.dispose();
      }
      foreground.dispose();
      grain.dispose();
      uniforms.stars.value.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
    }
  };
}
