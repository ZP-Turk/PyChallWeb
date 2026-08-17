// Shared across every authenticated page - route protection plus thin
// wrappers around fetch that attach the Cognito token. Keeps challenge.html
// and leaderboard.html from each reimplementing the same auth boilerplate.
window.Auth = {
  requireToken() {
    const token = sessionStorage.getItem('idToken');
    if (!token) {
      window.location.href = 'login.html';
      return null;
    }
    return token;
  },
 
  logout() {
    sessionStorage.removeItem('idToken');
    window.location.href = 'login.html';
  },
 
  async apiGet(baseUrl, path) {
    const token = this.requireToken();
    if (!token) return null;
    const res = await fetch(baseUrl + path, {
      headers: { Authorization: 'Bearer ' + token },
    });
    return { ok: res.ok, status: res.status, body: await res.json() };
  },
 
  async apiPost(baseUrl, path, data) {
    const token = this.requireToken();
    if (!token) return null;
    const res = await fetch(baseUrl + path, {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return { ok: res.ok, status: res.status, body: await res.json() };
  },
};
 
// Same shape as Auth above, but deliberately a separate object with its own
// sessionStorage key. Admin and student are different Cognito pools with
// different tokens - keeping them in one shared key would let an admin
// session accidentally get used for student calls or vice versa.
window.AdminAuth = {
  requireToken() {
    const token = sessionStorage.getItem('adminIdToken');
    if (!token) {
      window.location.href = 'admin-login.html';
      return null;
    }
    return token;
  },
 
  logout() {
    sessionStorage.removeItem('adminIdToken');
    window.location.href = 'admin-login.html';
  },
 
  async apiGet(baseUrl, path) {
    const token = this.requireToken();
    if (!token) return null;
    const res = await fetch(baseUrl + path, {
      headers: { Authorization: 'Bearer ' + token },
    });
    return { ok: res.ok, status: res.status, body: await res.json() };
  },
 
  async apiPatch(baseUrl, path, data) {
    const token = this.requireToken();
    if (!token) return null;
    const res = await fetch(baseUrl + path, {
      method: 'PATCH',
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return { ok: res.ok, status: res.status, body: await res.json() };
  },
};

// Same shape as Auth above, but deliberately a separate object with its own
// sessionStorage key. Admin and student are different Cognito pools with
// different tokens - keeping them in one shared key would let an admin
// session accidentally get used for student calls or vice versa.
window.AdminAuth = {
  requireToken() {
    const token = sessionStorage.getItem('adminIdToken');
    if (!token) {
      window.location.href = 'admin-login.html';
      return null;
    }
    return token;
  },
 
  logout() {
    sessionStorage.removeItem('adminIdToken');
    window.location.href = 'admin-login.html';
  },
 
  async apiGet(baseUrl, path) {
    const token = this.requireToken();
    if (!token) return null;
    const res = await fetch(baseUrl + path, {
      headers: { Authorization: 'Bearer ' + token },
    });
    return { ok: res.ok, status: res.status, body: await res.json() };
  },
 
  async apiPatch(baseUrl, path, data) {
    const token = this.requireToken();
    if (!token) return null;
    const res = await fetch(baseUrl + path, {
      method: 'PATCH',
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return { ok: res.ok, status: res.status, body: await res.json() };
  },
};