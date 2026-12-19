'use strict';

// A lattice of line segments. Quantize direction, length and opacity separately
// so the texture stays crisp at window and screen scaling boundaries.
const lineField = (() => {
  const canvas = document.getElementById('field');
  const ctx = canvas.getContext('2d');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const tau = Math.PI * 2;
  const quantize = (x, step) => Math.round(x / step) * step;
  const bell = (x) => Math.exp(-x * x);
  let width = 0,
    height = 0,
    frame = 0,
    last = 0,
    phase = 0,
    elapsed = 0,
    busy = false,
    dark = false;
  const pointer = { x: -200, y: -200, weight: 0, over: false };

  function resize() {
    const dpr = Math.min(devicePixelRatio || 1, 3);
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw();
  }
  function draw() {
    if (!width || !height) return;
    ctx.clearRect(0, 0, width, height);
    ctx.lineCap = 'round';
    const dx = width > 500 ? 8.6 : 7.5;
    const dy = dx;
    const colors = dark
      ? ['#136f6a', '#10bba4', '#11d59a', '#72e8ae', '#ffbe30']
      : ['#69b6a3', '#008e80', '#00b282', '#40cc86', '#f0b125'];
    // Two curved ridges intersect. The shorter gold ridge echoes the play mark.
    for (let x = dx / 2; x < width; x += dx) {
      const u = x / width;
      const rim = Math.pow(Math.sin(Math.PI * u), 0.52);
      const a = tau * (1.08 * u + 0.05) + phase;
      const b = tau * (1.5 * u - 0.08) - phase * 0.6;
      const mid = 0.485 + 0.212 * Math.sin(a) + 0.049 * Math.sin(b);
      const back = 0.545 - 0.18 * Math.sin(b);
      const slopeA = (height / width) * (1.44 * Math.cos(a) + 0.46 * Math.cos(b));
      const slopeB = (height / width) * (-1.7 * Math.cos(b));
      for (let y = dy / 2; y < height; y += dy) {
        const v = y / height;
        const spread = 0.15 + 0.085 * Math.sin(Math.PI * u);
        const edge = Math.min(1, (1 - Math.abs(2 * v - 1)) * 4);
        const front = bell((v - mid) / spread),
          rear = 0.67 * bell((v - back) / 0.15);
        const gold = bell((v - (mid - 0.14)) / 0.06) * bell((u - 0.745) / 0.115);
        const energy = Math.min(1, (front + rear * 0.58) * 1.07 + gold * 0.25);
        let angle =
          (front * slopeA + rear * slopeB) / (front + rear + 0.01) +
          0.55 * Math.sin((u * 1.42 + v * 0.55) * tau + phase);
        let weight = rim * edge * (0.14 + 0.92 * energy);
        if (pointer.weight > 0) {
          const ax = x - pointer.x,
            ay = y - pointer.y;
          const nudge = pointer.weight * bell(Math.hypot(ax, ay) / 66);
          angle += nudge * 1.45;
          weight += nudge * 0.22;
        }
        if (weight < 0.065) continue;
        const direction = quantize(angle, Math.PI / 15);
        const len = quantize(Math.max(0, (weight - 0.075) * dx * 0.43), 0.55);
        const px = len * Math.cos(direction),
          py = len * Math.sin(direction);
        const index = gold > 0.42 ? 4 : rear > front ? 3 : v < mid - 0.045 ? 2 : energy < 0.3 ? 0 : 1;
        ctx.strokeStyle = colors[index];
        ctx.globalAlpha = Math.min(1, quantize(0.14 + weight, 0.1));
        ctx.lineWidth = quantize(0.95 + 1.28 * weight, 0.25);
        ctx.beginPath();
        ctx.moveTo(x - px, y - py);
        ctx.lineTo(x + px, y + py);
        ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;
  }
  function tick(time) {
    frame = 0;
    if (!reduce.matches && !document.hidden) {
      const dt = Math.min(64, time - last);
      if (dt < 32) {
        request();
        return;
      }
      last = time;
      if (busy) {
        elapsed += dt * 0.00092;
        phase = 1.05 * Math.sin(elapsed);
      } else {
        phase *= 0.84;
        if (Math.abs(phase) < 0.005) phase = 0;
      }
      pointer.weight = pointer.over ? Math.min(1, pointer.weight + 0.22) : pointer.weight * 0.78;
      if (pointer.weight < 0.02) pointer.weight = 0;
      if (busy || phase || (!pointer.over && pointer.weight) || (pointer.over && pointer.weight < 1))
        request();
    } else {
      phase = 0;
      pointer.weight = 0;
    }
    draw();
  }
  function request() {
    if (!frame) frame = requestAnimationFrame(tick);
  }
  canvas.addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'mouse' || reduce.matches) return;
    pointer.x = e.offsetX;
    pointer.y = e.offsetY;
    pointer.over = true;
    request();
  });
  canvas.addEventListener('pointerleave', () => {
    pointer.over = false;
    request();
  });
  document.addEventListener('visibilitychange', request);
  reduce.addEventListener('change', request);
  new ResizeObserver(resize).observe(canvas);
  return {
    theme(value) {
      dark = value;
      draw();
    },
    processing(value) {
      busy = value;
      elapsed = Math.asin(phase / 1.05);
      request();
    },
    redraw: resize,
  };
})();
