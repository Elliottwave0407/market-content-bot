// Password gate for the whole site (HTTP Basic auth). Any user name works; the password is the Pages secret SITE_PASSWORD.
// If the secret is missing the site stays closed (fails closed). Free, no card, no third-party login.
export async function onRequest(context) {
  const { request, env, next } = context;
  const deny = (status, body) => new Response(body, { status, headers: { "WWW-Authenticate": 'Basic realm="Sector Pulse", charset="UTF-8"', "X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store" } });
  if (!env.SITE_PASSWORD) return new Response("Site is closed.", { status: 503, headers: { "X-Robots-Tag": "noindex, nofollow" } });
  const h = request.headers.get("Authorization") || "";
  if (h.startsWith("Basic ")) {
    let pw = "";
    try { pw = atob(h.slice(6)).split(":").slice(1).join(":"); } catch (e) {}
    const enc = new TextEncoder(), a = enc.encode(pw), b = enc.encode(env.SITE_PASSWORD);
    let diff = a.length ^ b.length;
    for (let i = 0; i < Math.max(a.length, b.length); i++) diff |= (a[i] || 0) ^ (b[i] || 0);
    if (diff === 0) { const r = await next(); const res = new Response(r.body, r); res.headers.set("X-Robots-Tag", "noindex, nofollow"); res.headers.set("Cache-Control", "no-store"); return res; }
  }
  return deny(401, "Password needed.");
}
