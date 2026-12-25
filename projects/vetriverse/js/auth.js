// Google sign-in (only when config.js sets TOWN_GOOGLE_CLIENT_ID). Exploring is free; talking to the people needs a
// signed-in Google account, so each person gets their own fair share and the brain can't be used anonymously.
// The token goes to our brain with each message; the brain checks it with Google. The brain keeps a private
// list for the site's owner: name, email, when they came and for how long (brain/visits.py). The start screen says so.
(function (T) {
  const CID = window.TOWN_GOOGLE_CLIENT_ID || '';
  const A = T.auth = { enabled: !!CID, token: '', name: '', email: '', exp: 0, ready: false, pending: [] };
  A.valid = () => !!A.token && Date.now() < A.exp - 60000;
  A.header = () => (A.valid() ? { Authorization: 'Bearer ' + A.token } : {});
  A.render = el => {
    if (!A.enabled || !el) return;
    if (!A.ready) { A.pending.push(el); return; }
    el.innerHTML = '';
    google.accounts.id.renderButton(el, { theme: 'filled_blue', size: 'large', text: 'signin_with', shape: 'pill' });
  };
  A.prompt = () => { if (A.ready) try { google.accounts.id.prompt(); } catch (e) {} };
  if (!CID) return;
  const s = document.createElement('script');
  s.src = 'https://accounts.google.com/gsi/client'; s.async = true;
  s.onload = () => {
    google.accounts.id.initialize({
      client_id: CID, auto_select: true, cancel_on_tap_outside: false,
      callback: r => {
        A.token = r.credential || '';
        try {
          const p = JSON.parse(decodeURIComponent(escape(atob(A.token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))));
          A.name = p.given_name || p.name || ''; A.email = p.email || ''; A.exp = (p.exp || 0) * 1000;
        } catch (e) { A.exp = Date.now() + 50 * 60000; }
        document.querySelectorAll('.signin-slot').forEach(el => { el.innerHTML = ''; const n = document.createElement('span'); n.className = 'signed-in'; n.textContent = 'Signed in' + (A.name ? ' as ' + A.name : ''); el.appendChild(n); });
        window.dispatchEvent(new CustomEvent('town-signed-in', { detail: { name: A.name } }));
      },
    });
    A.ready = true;
    A.pending.splice(0).forEach(A.render);
  };
  document.head.appendChild(s);
})(window.T);
