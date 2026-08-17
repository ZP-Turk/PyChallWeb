
// Self-injecting nav bar - include this script and a nav appears, same
// pattern as matrix-rain.js. Highlights the current page and wires logout.
(function () {
  const page = window.location.pathname.split('/').pop();
 
  const nav = document.createElement('div');
  nav.className = 'nav-terminal';
  nav.innerHTML = `
    <span class="nav-brand">◈ CHALLENGE ARENA</span>
    <div style="display:flex; gap:20px; align-items:center;">
      <a class="nav-link${page === 'challenge.html' ? ' active' : ''}" href="challenge.html">CHALLENGE</a>
      <a class="nav-link${page === 'leaderboard.html' ? ' active' : ''}" href="leaderboard.html">LEADERBOARD</a>
      <button class="nav-link" id="nav-logout">LOGOUT</button>
    </div>
  `;
 
  document.addEventListener('DOMContentLoaded', () => {
    document.body.insertBefore(nav, document.body.firstChild);
    document.getElementById('nav-logout').addEventListener('click', () => window.Auth.logout());
  });
})();
 