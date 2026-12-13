'use strict';

// A shared timeline drives both renderers and the soundscape. Distances are
// in shadow radii. These are cinematic trajectories, not a relativity solver.
const encounters = {
  leviathan: {seconds:38},
  wreck: {seconds:21},
  blue:   {color:[.16,.57,1], size:.23, seconds:13, pitch:168},
  red:    {color:[1,.12,.035], size:.36, seconds:16, pitch:92},
  white:  {color:[.68,.81,1], size:.115, seconds:10, pitch:260},
  binary: {color:[.25,.67,1], size:.51, seconds:21, pitch:52}
};

function encounterAt(kind, age, direction, offset) {
  const spec = encounters[kind];
  const u = Math.max(0,Math.min(1,age/spec.seconds));
  const smooth = (a,b) => {
    const f = Math.min(1,Math.max(0,(u-a)/(b-a)));
    return f*f*(3-2*f);
  };
  if (kind === 'leviathan' || kind === 'wreck') {
    return {visitor:kind, phase:u, direction};
  }
  const binary = kind === 'binary';
  const approach = Math.min(1,u/.76);
  const winding = kind === 'red' ? 3.1 : kind === 'white' ? 6.8 : 4.5;
  const sweep = binary ? 4.2*approach+12*approach**4 : 1.1*approach+winding*approach**3;
  const angle = offset + direction*sweep;
  const separation = binary ? 1.66+2.75*(1-approach)**2-1.66*smooth(.64,.76)
    : .84 + 3.35*(1-approach)**.72;
  const strength = smooth(0,.1)*(1-smooth(.92,1));
  const fade = smooth(0,.11)*(1-smooth(binary ? .70 : .62,.76));
  const shock = Math.max(0,(u-.71)/.29);
  const burst = smooth(.67,.77)*(1-smooth(.77,1));
  const stretch = binary ? 0 : smooth(kind === 'white' ? .47 : kind === 'red' ? .2 : .3,.74);
  const x = separation*Math.cos(angle), y = separation*Math.sin(angle)*.83;
  return {...spec,binary,direction,x,y,angle:Math.atan2(y,x),fade,shock,burst,stretch,
    zoom:1-.23*strength+.12*burst, pull:binary ? .23*fade : .04*fade,
    pitch:spec.pitch*(1+(binary ? 5 : 1.4)*approach**5)*(1-.76*smooth(.73,.91))};
}

function encounterSequence() {
  // Large encounters and quiet foreground passes have separate clocks.
  const quiet = () => 150+Math.random()*150;
  let major = quiet(), drift = 12+Math.random()*18;
  let start, kind, last, direction, offset;
  const queue = [];
  function trigger(name, now) {
    start = now;
    kind = name;
    direction = Math.random() < .5 ? -1 : 1;
    offset = Math.PI - direction*(.7+Math.random()*.75);
  }
  return {trigger, sample(now) {
    if (kind && now-start >= encounters[kind].seconds) {
      if (kind !== 'wreck') {
        major = now+quiet();
        last = kind;
      }
      drift = now+65+Math.random()*55;
      kind = null;
    }
    if (!kind && now >= major) {
      if (!queue.length) {
        const remaining = Object.keys(encounters).filter(key => key !== 'wreck');
        while (remaining.length) {
          queue.push(remaining.splice(Math.floor(Math.random()*remaining.length),1)[0]);
        }
      }
      if (queue[0] === last && queue.length>1) queue.reverse();
      trigger(queue.shift(),now);
    }
    if (!kind && now >= drift && major-now > encounters.wreck.seconds+15) trigger('wreck',now);
    return kind ? encounterAt(kind,now-start,direction,offset) : null;
  }};
}

// Both mixes share one output. Schedule evolving calls on the audio clock so
// suspending for a lecture pauses the score instead of queuing missed events.
function createAmbience(control, player) {
  const volume = document.getElementById('volume');
  let context, master, calm, abyss, timer, nextCall;
  function level() {
    if (!context) return;
    master.gain.setTargetAtTime((Number(volume?.value ?? 35)/100)**1.5, context.currentTime, .08);
  }
  function drone(bus, pitch, amplitude, drift, beat) {
    const voice = context.createOscillator(), gain = context.createGain();
    const lfo = context.createOscillator(), depth = context.createGain();
    voice.frequency.value = pitch;
    gain.gain.value = amplitude;
    lfo.frequency.value = beat;
    depth.gain.value = amplitude*.74;
    lfo.connect(depth).connect(gain.gain);
    const detune = context.createGain();
    detune.gain.value = drift;
    lfo.connect(detune).connect(voice.detune);
    voice.connect(gain).connect(bus);
    lfo.start();
    voice.start();
  }
  function build() {
    context = new AudioContext();
    master = context.createGain();
    master.gain.value = 0;
    master.connect(context.destination);
    calm = context.createGain();
    abyss = context.createGain();
    calm.gain.value = abyss.gain.value = 0;
    calm.connect(master);
    abyss.connect(master);
    level();
    [146.83,147.02,220,293.66,369.99,440].forEach((hz,i) =>
      drone(calm,hz,.037/(1+i*.5),0,.033+i*.007));
    // A beating pedal tone, minor ninth and a slow, receding dual pulse.
    drone(abyss,43.65,.19,19,.073);
    drone(abyss,44.05,.12,12,.047);
    drone(abyss,87.31,.065,22,.125);
    drone(abyss,130.81,.047,9,.031);
    drone(abyss,185,.023,11,.052);
    // A rising chirp follows orbital acceleration, then decays into a low rumble.
    const chirp = context.createOscillator(), rumble = context.createOscillator();
    const tone = context.createGain(), bass = context.createGain(), position = context.createStereoPanner();
    tone.gain.value = bass.gain.value = 0;
    chirp.connect(tone).connect(position).connect(abyss);
    rumble.connect(bass).connect(abyss);
    chirp.start();
    rumble.start();
    sync.encounter = event => {
      const now = context.currentTime;
      chirp.frequency.setTargetAtTime(event?.pitch ?? 60,now,.09);
      tone.gain.setTargetAtTime(event ? event.fade*(event.binary ? .1 : .055) : 0,now,.16);
      position.pan.setTargetAtTime(Math.tanh((event?.x ?? 0)*.5),now,.1);
      rumble.frequency.setTargetAtTime(78-45*(event?.shock ?? 0),now,.15);
      bass.gain.setTargetAtTime((event?.burst ?? 0)*.23,now,.16);
    };
    const noise = context.createBuffer(2,context.sampleRate*6,context.sampleRate);
    for (let i=0; i<2; i++) {
      const data = noise.getChannelData(i);
      for (let j=0; j<data.length; j++) data[j] = Math.random()*2-1;
    }
    const wind = context.createBufferSource();
    wind.buffer = noise;
    wind.loop = true;
    const filter = context.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.value = 370;
    filter.Q.value = 3;
    const breath = context.createOscillator(), range = context.createGain();
    breath.frequency.value = .061;
    range.gain.value = 245;
    breath.connect(range).connect(filter.frequency);
    const air = context.createGain();
    air.gain.value = .34;
    wind.connect(filter).connect(air).connect(abyss);
    breath.start();
    wind.start();

    const delay = context.createDelay(2), echo = context.createGain();
    delay.delayTime.value = .81;
    echo.gain.value = .51;
    delay.connect(echo).connect(delay);
    echo.connect(abyss);
    nextCall = context.currentTime + 65 + Math.random()*55;
    function schedule() {
      if (context.state !== 'running' || document.documentElement.dataset.theme !== 'eclipse') return;
      const now = context.currentTime;
      if (nextCall > now+.8) return;
      const start = Math.max(now+.07,nextCall);
      const pan = context.createStereoPanner();
      const side = Math.random() < .5 ? -1 : 1;
      pan.pan.setValueAtTime(-.8*side,start);
      pan.pan.linearRampToValueAtTime(.8*side,start+6);
      pan.connect(delay);
      pan.connect(abyss);
      const root = [65.41,87.31,92.5,130.81][Math.floor(Math.random()*4)];
      for (const harmonic of [1,2,3.01,4.98]) {
        const voice = context.createOscillator(), envelope = context.createGain();
        voice.frequency.setValueAtTime(root*harmonic*.91,start);
        voice.frequency.exponentialRampToValueAtTime(root*harmonic,start+2.2);
        voice.frequency.exponentialRampToValueAtTime(root*harmonic*.75,start+6);
        envelope.gain.setValueAtTime(.00001,start);
        envelope.gain.exponentialRampToValueAtTime(.052/harmonic,start+1.9);
        envelope.gain.exponentialRampToValueAtTime(.00001,start+6);
        voice.connect(envelope).connect(pan);
        voice.start(start);
        voice.stop(start+6.1);
      }
      nextCall = start+95+Math.random()*105;
    }
    timer = setInterval(schedule,400);
  }
  function sync() {
    if (!context) return;
    const dark = document.documentElement.dataset.theme === 'eclipse';
    calm.gain.setTargetAtTime(dark ? 0 : 1,context.currentTime,.35);
    abyss.gain.setTargetAtTime(dark ? 1 : 0,context.currentTime,.35);
    if (!control.checked || document.hidden || player.open) context.suspend();
    else context.resume().catch(() => { control.checked = false; });
  }
  control.addEventListener('change', () => {
    try {
      if (!context) build();
      sync();
    } catch {
      control.checked = false;
      control.disabled = true;
      clearInterval(timer);
      context?.close();
      context = null;
    }
  });
  volume?.addEventListener('input',level);
  document.addEventListener('visibilitychange',sync);
  return sync;
}

// Keep the scene alive across course changes, independently of the scrolling panes.
function createEclipse(motion, reducedMotion, audio) {
  const sequence = encounterSequence();
  const picker = document.getElementById('encounter');
  const root = document.documentElement;
  const tools = document.querySelector('.scene-tools');
  const view = document.getElementById('scene-view');
  const back = document.getElementById('scene-back');
  const sound = document.getElementById('ambient');
  const soundButton = document.getElementById('scene-sound');
  const motionButton = document.getElementById('scene-motion');
  let canvas, renderer, frame, time = 0, last = 0, slow = 0;
  let x = 0, y = 0, dx = 0, dy = 0;
  let cx, cy, radius;
  const pane = document.querySelector('main');

  function measure() {
    if (!canvas) return;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    const full = !tools.hidden;
    const bounds = pane.getBoundingClientRect();
    const style = getComputedStyle(pane);
    const narrow = bounds.width - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight) <= 605;
    radius = full ? Math.min(w*.205,h*.218) : Math.min(bounds.width*.116,h*.129,138);
    cx = full ? w*.5 : bounds.left + bounds.width*(narrow ? .54 : .76);
    cy = full ? h*.5 : document.querySelector('header').offsetHeight +
      (w<=650 ? 58 : 0) + (narrow ? 102 : 30 + radius*1.52);
    refresh();
  }
  function draw() {
    x += (dx-x)*.06;
    y += (dy-y)*.06;
    const encounter = sequence.sample(time);
    const event = encounter?.visitor ? null : encounter;
    const size = radius*(1+.018*Math.sin(time*.52))*(event?.zoom ?? 1);
    const px = cx+radius*x*.105 - (event ? size*event.pull*event.x : 0);
    const py = cy+radius*y*.075 + (event ? size*event.pull*event.y : 0);
    renderer.draw(time,px,py,size,x,y,encounter);
    audio?.encounter?.(motion.checked ? event : null);
  }
  function tick(now) {
    const elapsed = now-last;
    if (elapsed >= 32) {
      if (elapsed > 75 && ++slow >= 12) {
        renderer.reduce();
        slow = 0;
      }
      time += Math.min(.1, elapsed/1000);
      last = now;
      draw();
    }
    frame = requestAnimationFrame(tick);
  }
  function refresh() {
    cancelAnimationFrame(frame);
    if (!renderer || document.hidden || document.querySelector('dialog[open]')) {
      audio?.encounter?.(null);
      return;
    }
    draw();
    last = performance.now();
    if (motion.checked) frame = requestAnimationFrame(tick);
  }
  function immersive(on) {
    tools.hidden = !on;
    root.classList.toggle('immersive',on);
    for (const node of document.querySelectorAll('header,.layout')) node.inert = on;
    (on ? back : view).focus({preventScroll:true});
    measure();
  }
  view.addEventListener('click', () => immersive(true));
  back.addEventListener('click', () => immersive(false));
  document.addEventListener('keydown', event => {
    if (!tools.hidden && event.key === 'Escape') immersive(false);
  });
  function labels() {
    root.classList.toggle('still', !motion.checked);
    motionButton.textContent = motion.checked ? 'Pause' : 'Play';
    soundButton.textContent = sound.checked ? 'Sound on' : 'Sound off';
    soundButton.setAttribute('aria-pressed',String(sound.checked));
  }
  motion.checked = !reducedMotion.matches;
  reducedMotion.addEventListener('change', () => {
    motion.checked = !reducedMotion.matches;
    labels();
    refresh();
  });
  picker?.addEventListener('change', () => {
    if (!picker.value) return;
    // Skip the off-screen approach when the viewer explicitly summons a flyby.
    const lead = picker.value === 'leviathan' ? 10 : picker.value === 'wreck' ? 3 : 0;
    sequence.trigger(picker.value,time-lead);
    picker.selectedIndex = 0;
    if (!motion.checked) motion.click();
    refresh();
  });
  soundButton.addEventListener('click', () => sound.click());
  motionButton.addEventListener('click', () => motion.click());
  sound.addEventListener('change',labels);
  motion.addEventListener('change', () => { labels(); refresh(); });
  labels();
  document.addEventListener('visibilitychange',refresh);
  document.addEventListener('pointermove', event => {
    if (!canvas || !motion.checked) return;
    dx = event.clientX/innerWidth*2 - 1;
    dy = event.clientY/innerHeight*2 - 1;
  }, {passive:true});
  const size = new ResizeObserver(measure);
  size.observe(pane);
  size.observe(document.querySelector('header'));
  return {refresh, async select(active) {
    if (active === Boolean(canvas)) return;
    if (!active) {
      cancelAnimationFrame(frame);
      audio?.encounter?.(null);
      renderer?.dispose();
      renderer = null;
      size.unobserve(canvas);
      canvas.remove();
      canvas = null;
      return;
    }
    const surface = document.createElement('canvas');
    canvas = surface;
    surface.className = 'universe';
    surface.setAttribute('aria-hidden','true');
    document.body.prepend(surface);
    size.observe(surface);
    try {
      const {eclipse} = await import('./eclipse.js');
      if (canvas !== surface) return;
      renderer = eclipse(canvas);
    } catch {
      if (canvas !== surface) return;
      // Keep a full-screen animated scene on devices without WebGL 2.
      const flat = surface.cloneNode();
      size.unobserve(surface);
      surface.replaceWith(flat);
      canvas = flat;
      size.observe(flat);
      renderer = eclipseFallback(flat);
    }
    measure();
  }};
}

// Lower-cost silhouettes for the Canvas renderer on machines without WebGL.
function drawVisitor(ctx,t,event) {
  const {phase,direction,visitor} = event;
  const jelly = visitor === 'leviathan';
  const w = ctx.canvas.width, h = ctx.canvas.height;
  const size = Math.min(w*.43,h*.44)*(.42+.58*Math.sin(phase*Math.PI));
  const pass = 2*phase-1;
  ctx.save();
  ctx.translate(w/2+direction*pass*(w/2+size*(jelly ? 4 : 2)),h*.48);
  ctx.scale(direction*size,size);
  if (jelly) {
    ctx.rotate(.78);
    for (let i=0; i<58; i++) {
      const base = .88*Math.cos(i*2.4);
      ctx.beginPath();
      for (let j=0; j<60; j++) {
        const v = j/59*(2.45+.85*Math.sin(i*5.2));
        ctx.lineTo(base+.11*Math.sin(4*v-t+i)-.11*v*v,v);
      }
      ctx.strokeStyle = i%3 ? '#84eaffaa' : '#a067ff8a';
      ctx.lineWidth = i%6 ? .006 : .041;
      ctx.stroke();
    }
    const body = ctx.createRadialGradient(0,-.3,.1,0,-.3,1.13);
    body.addColorStop(0,'#412b80ed');
    body.addColorStop(.75,'#20326bea');
    body.addColorStop(1,'#6efbff');
    ctx.beginPath();
    ctx.ellipse(0,0,1+.06*Math.sin(t*1.48),.9,0,Math.PI,2*Math.PI);
    for(let i=0;i<=80;i++) ctx.lineTo((1-i/40)*(1+.06*Math.sin(t*1.48)),.075*Math.sin(i*.63));
    ctx.fillStyle = body;
    ctx.fill();
    ctx.lineWidth=.015;
    ctx.strokeStyle='#69eafe';
    ctx.stroke();
  } else {
    ctx.rotate(t*.33);
    ctx.fillStyle='#161b32';
    ctx.fillRect(.1,-.04,1.15,.07);
    for(let i=0;i<5;i++) for(let j=0;j<3;j++) {
      ctx.fillStyle='#566083';
      ctx.fillRect(.42+i*.17,j*.2-.3,.17,.2);
      ctx.fillStyle='#161b32';
      ctx.fillRect(.43+i*.17,j*.2-.29,.15,.18);
    }
    const foil=ctx.createLinearGradient(-.3,0,.3,0);
    foil.addColorStop(0,'#222b45');
    foil.addColorStop(.7,'#8b8991');
    foil.addColorStop(1,'#ff9847');
    ctx.fillStyle=foil;
    ctx.fillRect(-.3,-.55,.6,.99);
    ctx.fillStyle='#0d1019';
    for(const y of [-.51,-.42,.19,.33]) ctx.fillRect(-.31,y,.62,.06);
    for(let i=0;i<9;i++) ctx.fillRect(-.1-i*.018,.43+i*.042,.2+i*.036,.035);
  }
  ctx.restore();
}

function eclipseFallback(canvas) {
  const ctx = canvas.getContext('2d');
  const stars = Array.from({length:1200}, () => [Math.random(),Math.random(),Math.random()]);
  return {reduce(){}, dispose(){}, draw(t,x,y,r,panX,panY,event) {
    if (canvas.width !== canvas.clientWidth || canvas.height !== canvas.clientHeight) {
      canvas.width = canvas.clientWidth;
      canvas.height = canvas.clientHeight;
    }
    const shade = ctx.createRadialGradient(x,y,r,x,y,r*5);
    shade.addColorStop(0,'#ae4517');
    shade.addColorStop(.22,'#351a22');
    shade.addColorStop(1,'#060b1b');
    ctx.fillStyle = shade;
    ctx.fillRect(0,0,canvas.width,canvas.height);
    for (const [u,v,k] of stars) {
      ctx.fillStyle = 'rgba(200,218,255,'+ (.55+.4*Math.sin(k*42+t))+')';
      ctx.fillRect((u+t*.001*k)%1*canvas.width,v*canvas.height,k*2,k*2);
    }
    ctx.save();
    ctx.translate(x,y);
    ctx.rotate(-.21);
    for (let i=0;i<2;i++) {
      if (i) {
        ctx.beginPath();
        ctx.arc(0,0,r,0,Math.PI*2);
        ctx.fillStyle = 'black';
        ctx.fill();
        ctx.strokeStyle = '#fff1c7';
        ctx.lineWidth = 2;
        ctx.stroke();
      }
      for (let n=0;n<220;n++) {
        const a = 1.65+n*.022;
        ctx.strokeStyle = 'rgba(255,'+(196-n*.56)+',90,'+(.5+.4*Math.sin(n*4+t))*Math.exp(-n*.013)+')';
        ctx.beginPath();
        ctx.ellipse(0,0,a*r,r*(i ? a*.16 : 1+n*.003),0,i ? 0 : Math.PI,i ? Math.PI : Math.PI*2);
        ctx.stroke();
      }
    }
    ctx.restore();
    if (!event) return;
    if (event.visitor) return drawVisitor(ctx,t,event);
    const {color,fade,binary,angle,stretch,direction,burst,shock} = event;
    ctx.save();
    ctx.translate(x,y);
    ctx.scale(r,-r);
    ctx.strokeStyle = 'rgb(' + color.map(c => Math.round(c*255)).join(',') + ')';
    ctx.globalAlpha = burst*.65;
    ctx.lineWidth = .04;
    ctx.beginPath();
    ctx.arc(0,0,1+shock*5,0,Math.PI*2);
    ctx.stroke();
    ctx.globalAlpha = fade;
    if (!binary) {
      ctx.beginPath();
      for (let i=0; i<120; i++) {
        const a = angle-direction*stretch*i*.035;
        const d = Math.hypot(event.x,event.y)+stretch*i*.008;
        ctx.lineTo(Math.cos(a)*d,Math.sin(a)*d);
      }
      ctx.stroke();
    }
    ctx.translate(event.x,event.y);
    ctx.shadowColor = ctx.strokeStyle;
    ctx.shadowBlur = 17;
    ctx.fillStyle = binary ? '#000' : '#fff';
    ctx.beginPath();
    ctx.arc(0,0,event.size*(1-.72*stretch),0,Math.PI*2);
    ctx.fill();
    ctx.stroke();
    if (binary) {
      ctx.beginPath();
      ctx.ellipse(0,0,event.size*2,event.size*.23,-.3,0,Math.PI*2);
      ctx.stroke();
    }
    ctx.restore();
  }};
}
