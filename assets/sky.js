'use strict';

// One canvas follows the active cover. Project a moving height field back-to-front
// so nearer ridges occlude the lines and points on more distant slopes.
function createSky(motion, reducedMotion) {
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  canvas.className = 'sky';
  const ctx = canvas.getContext('2d');
  const tau = Math.PI * 2;
  const stars = Array.from({length:160}, () => [Math.random(), Math.random(), Math.random()]);
  let visible = false, frame, last = 0, time = 0, night;
  let pan = 0, target = 0;
  const disc = (x, y, r, fill) => {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, tau);
    ctx.fillStyle = fill;
    ctx.fill();
  };

  function planet(x, y, r) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(-.28 + .04 * Math.sin(time / 8));
    const glow = ctx.createRadialGradient(0, 0, r * .6, 0, 0, r * 2.6);
    glow.addColorStop(0, night ? '#6c72ffab' : '#ffb388b0');
    glow.addColorStop(1, night ? '#6c72ff00' : '#ffb38800');
    disc(0, 0, r * 2.6, glow);
    // The back half of the ring passes behind the sphere.
    for (let side = 1; side >= 0; side--) {
      for (const scale of [1.42, 1.53, 1.6, 1.95]) {
        ctx.beginPath();
        ctx.ellipse(0, 0, r * scale, r * scale * .21, 0, side * Math.PI, (side + 1) * Math.PI);
        ctx.strokeStyle = night ? '#becbffb0' : '#ffffffed';
        ctx.lineWidth = scale === 1.53 ? r * .065 : .9;
        ctx.stroke();
      }
      const phase = (time * .26 + .7) % tau;
      if (Math.floor(phase / Math.PI) === side) {
        disc(r * 1.95 * Math.cos(phase), r * .41 * Math.sin(phase), r * .075, night ? '#a9f6ff' : '#a16070');
      }
      if (side) {
        const light = ctx.createRadialGradient(-r*.54, -r*.72, 0, -r*.3, -r*.42, r*1.47);
        const palette = night ? ['#edffff','#99b6ff','#6a62eb','#302778','#100f33'] :
          ['#fffdec','#ffdda5','#ff9a70','#ea7380','#ab6194'];
        palette.forEach((color, i) => light.addColorStop(i/4, color));
        disc(0, 0, r, light);
        ctx.save();
        ctx.clip();
        for (let i = 0; i < 60; i++) {
          ctx.beginPath();
          ctx.ellipse(0, r * (i / 27 - 1.46), r * 1.3, r * .38, 0, 0, Math.PI);
          ctx.strokeStyle = 'rgba(255,255,255,' + (.06 + .05*Math.sin(i*2 + time*.3)) + ')';
          ctx.lineWidth = 1 + Math.sin(i * 12);
          ctx.stroke();
        }
        ctx.restore();
      }
    }
    ctx.restore();
  }

  function draw() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h || !ctx) return;
    const ratio = Math.min(devicePixelRatio, 1.6);
    if (canvas.width !== Math.round(w*ratio) || canvas.height !== Math.round(h*ratio)) {
      canvas.width = Math.round(w*ratio);
      canvas.height = Math.round(h*ratio);
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    }
    ctx.clearRect(0, 0, w, h);
    pan += (target - pan) * .07;
    for (const [x,y,z] of stars) {
      ctx.globalAlpha = .55 + .4*Math.sin(time * (z+.4) + x*80);
      disc(((x + time*.002*z) % 1)*w + pan*z*7, y*h, z*1.15+.23, night ? '#e0faff' : '#ffffff');
    }
    ctx.globalAlpha = 1;
    planet(w*.67 + pan*8, h*(.375 + .025*Math.sin(time*.65)), Math.min(h*.24,w*.137));

    const cols = Math.ceil(w / 13);
    const sky = night ? [12,21,51] : [234,242,255];
    const tint = night ? [118,174,255] : [46,87,181];
    for (let row = 0; row < 38; row++) {
      const depth = 4.8 - row*.104;
      const scale = 1 / depth;
      const light = row / 38;
      const ridge = new Path2D();
      const points = [];
      for (let col = -cols; col <= cols; col++) {
        const x = col * 3 / cols;
        const u = w*(.5 + (x - pan*.04)*scale);
        if (u < -w*.1 || u > w*1.1) continue;
        const height = .28*Math.sin(x*4 + depth*1.5 + time*.42)
          + .18*Math.sin(x*7 - depth*2 + time*.57) + .07*Math.cos(13*x + depth*4 - time*.51);
        const v = h*(.46 + (.83+height)*scale);
        ridge.lineTo(u, v);
        points.push([u,v]);
      }
      const surface = new Path2D(ridge);
      surface.lineTo(w*1.2,h*2);
      surface.lineTo(-w*.2,h*2);
      const color = sky.map((base,i) => Math.round(base + (tint[i]-base)*(.12 + .36*light)));
      ctx.fillStyle = 'rgb(' + color.join(',') + ')';
      ctx.fill(surface);
      ctx.strokeStyle = night ? 'rgba(135,222,255,'+(.22+.48*light)+')' : 'rgba(64,97,196,'+(.18+.34*light)+')';
      ctx.lineWidth = .75;
      ctx.stroke(ridge);
      if (row % 3 === 0) for (const [u,v] of points) disc(u,v,.45+light,night ? '#a1f4ff' : '#fff');
    }
  }

  function tick(now) {
    if (now - last >= 1000/30) {
      time += Math.min(.08, (now-last)/1000);
      last = now;
      draw();
    }
    frame = requestAnimationFrame(tick);
  }
  function refresh() {
    cancelAnimationFrame(frame);
    document.documentElement.classList.toggle('still', !motion.checked);
    if (!canvas.isConnected || !visible || document.hidden || document.querySelector('dialog[open]')) return;
    draw();
    if (motion.checked) frame = requestAnimationFrame(tick);
  }
  const observer = new IntersectionObserver(entries => {
    visible = entries.at(-1).isIntersecting;
    refresh();
  });
  new ResizeObserver(refresh).observe(canvas);
  document.addEventListener('visibilitychange', refresh);
  document.addEventListener('pointermove', event => {
    if (visible && motion.checked) target = event.clientX/innerWidth*2 - 1;
  }, {passive:true});
  motion.checked = !reducedMotion.matches;
  reducedMotion.addEventListener('change', () => {
    motion.checked = !reducedMotion.matches;
    refresh();
  });
  motion.addEventListener('change', refresh);
  return {refresh, mount(theme, cover) {
    observer.disconnect();
    visible = false;
    canvas.remove();
    if (ctx && cover && (theme === 'orbit' || theme === 'dawn')) {
      night = theme === 'orbit';
      cover.prepend(canvas);
      observer.observe(canvas);
    }
    refresh();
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
    nextCall = context.currentTime + 1.2;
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
        envelope.gain.exponentialRampToValueAtTime(.083/harmonic,start+1.9);
        envelope.gain.exponentialRampToValueAtTime(.00001,start+6);
        voice.connect(envelope).connect(pan);
        voice.start(start);
        voice.stop(start+6.1);
      }
      nextCall = start+7+Math.random()*8;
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
function createEclipse(motion) {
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
    renderer.draw(time, cx+radius*x*.105, cy+radius*y*.075,
      radius*(1+.018*Math.sin(time*.52)),x,y);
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
    if (!renderer || document.hidden || document.querySelector('dialog[open]')) return;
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
    motionButton.textContent = motion.checked ? 'Pause' : 'Play';
    soundButton.textContent = sound.checked ? 'Sound on' : 'Sound off';
    soundButton.setAttribute('aria-pressed',String(sound.checked));
  }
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

function eclipseFallback(canvas) {
  const ctx = canvas.getContext('2d');
  const stars = Array.from({length:1200}, () => [Math.random(),Math.random(),Math.random()]);
  return {reduce(){}, dispose(){}, draw(t,x,y,r) {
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
  }};
}
