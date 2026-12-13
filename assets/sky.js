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

// Slowly beating fifths with a soft attack. Only start after an explicit gesture.
function createAmbience(control, player) {
  let context;
  function sync() {
    if (!context) return;
    if (!control.checked || document.hidden || player.open) context.suspend();
    else context.resume().catch(() => { control.checked = false; });
  }
  control.addEventListener('change', () => {
    try {
      if (!context) {
        context = new AudioContext();
        for (const [i, hz] of [146.83, 147.02, 220, 293.66, 369.99, 440].entries()) {
          const voice = context.createOscillator(), gain = context.createGain();
          const lfo = context.createOscillator(), depth = context.createGain();
          voice.frequency.value = hz;
          lfo.frequency.value = .033 + i*.007;
          depth.gain.value = .006 / (1+i*.5);
          gain.gain.setValueAtTime(0, context.currentTime);
          gain.gain.linearRampToValueAtTime(depth.gain.value * 1.25, context.currentTime + 2);
          lfo.connect(depth).connect(gain.gain);
          voice.connect(gain).connect(context.destination);
          voice.start();
          lfo.start();
        }
      }
      sync();
    } catch {
      control.checked = false;
      control.disabled = true;
    }
  });
  document.addEventListener('visibilitychange', sync);
  return sync;
}
