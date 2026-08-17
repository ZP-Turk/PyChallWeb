/* ============================================================
   Matrix code rain, shared across every page. Injects its own
   canvas as the first element in <body> so it sits behind the
   .screen content (z-index 0 vs 1) without needing a <canvas>
   tag added manually to each page - just include this script.

   Kept deliberately dim (low alpha on the falling characters) so
   it reads as atmosphere behind real form fields and buttons,
   not something competing with them for attention.
   ============================================================ */

(function () {
  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const canvas = document.createElement('canvas');
  canvas.id = 'matrix-rain';
  canvas.style.position = 'fixed';
  canvas.style.inset = '0';
  canvas.style.zIndex = '0';
  canvas.style.pointerEvents = 'none';
  document.body.insertBefore(canvas, document.body.firstChild);

  const ctx = canvas.getContext('2d');
  const CHARS = '01{}[]()<>;=+-*#ABCDEFGHIJKLMNOPQRSTUVWXYZ';
  const FONT_SIZE = 16;

  let columns, drops;

  function resize() {
    canvas.width = window.innerWidth || document.documentElement.clientWidth || 480;
    canvas.height = window.innerHeight || document.documentElement.clientHeight || 800;
    columns = Math.floor(canvas.width / FONT_SIZE);
    drops = new Array(columns).fill(0).map(() => Math.random() * -100);
  }

  function frame() {
    // Low-alpha black wash each frame creates the fading-trail effect
    // instead of clearing the canvas outright.
    ctx.fillStyle = 'rgba(0, 0, 0, 0.08)';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.font = `${FONT_SIZE}px 'Courier New', monospace`;

    for (let i = 0; i < columns; i++) {
      const char = CHARS[Math.floor(Math.random() * CHARS.length)];
      const x = i * FONT_SIZE;
      const y = drops[i] * FONT_SIZE;

      // Occasional brighter "head" character, same restrained trick the
      // password manager used for its glow animation - one accent moment,
      // everything else quiet.
      ctx.fillStyle = Math.random() < 0.02 ? 'rgba(0, 255, 65, 0.7)' : 'rgba(0, 255, 65, 0.25)';
      ctx.fillText(char, x, y);

      if (y > canvas.height && Math.random() > 0.975) {
        drops[i] = 0;
      }
      drops[i]++;
    }
  }

  resize();
  window.addEventListener('resize', resize);

  if (!prefersReducedMotion) {
    setInterval(frame, 60); // deliberately below 60fps - matches the classic rain cadence, not smooth motion
  } else {
    // Single static-ish frame instead of a live animation
    frame();
  }
})();
