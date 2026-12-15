// Access gate for the whole site.
// Preferred: Google sign-in with an allowed-email list (secrets GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, SESSION_SECRET, ALLOWED_EMAILS).
// Backup: shared password via HTTP Basic auth (secret SITE_PASSWORD), used only while Google sign-in is not configured.
// If neither is configured the site stays closed. Free, no card.
const enc = new TextEncoder();
const b64u = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
export async function hmac(secret, data) {
  const k = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return b64u(await crypto.subtle.sign("HMAC", k, enc.encode(data)));
}
export function same(a, b) { const x = enc.encode(a), y = enc.encode(b); let d = x.length ^ y.length; for (let i = 0; i < Math.max(x.length, y.length); i++) d |= (x[i] || 0) ^ (y[i] || 0); return d === 0; }
export const allowed = (env) => (env.ALLOWED_EMAILS || "").toLowerCase().split(/[\s,;]+/).filter(Boolean);
const hdr = { "X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store" };
async function sessionEmail(request, env) {
  const m = (request.headers.get("Cookie") || "").match(/(?:^|;\s*)fg_s=([^;]+)/);
  if (!m || !env.SESSION_SECRET) return null;
  const [p, sig] = m[1].split(".");
  if (!p || !sig || !same(sig, await hmac(env.SESSION_SECRET, p))) return null;
  try {
    const o = JSON.parse(atob(p.replace(/-/g, "+").replace(/_/g, "/")));
    if (o.exp > Date.now() / 1000 && allowed(env).includes(o.e)) return o.e;
  } catch (e) {}
  return null;
}
export async function onRequest(context) {
  const { request, env, next } = context;
  const url = new URL(request.url);
  const pass = async () => { const r = await next(); const res = new Response(r.body, r); for (const k in hdr) res.headers.set(k, hdr[k]); return res; };
  if (url.pathname.startsWith("/auth/")) return next();
  const google = env.GOOGLE_CLIENT_ID && env.GOOGLE_CLIENT_SECRET && env.SESSION_SECRET && env.ALLOWED_EMAILS;
  if (google) {
    if (await sessionEmail(request, env)) return pass();
    const nav = (request.headers.get("Accept") || "").includes("text/html");
    if (nav) return new Response(null, { status: 302, headers: { ...hdr, Location: "/auth/login?next=" + encodeURIComponent(url.pathname + url.search) } });
    return new Response("Sign in needed.", { status: 401, headers: hdr });
  }
  if (!env.SITE_PASSWORD) return new Response("Site is closed.", { status: 503, headers: hdr });
  const h = request.headers.get("Authorization") || "";
  if (h.startsWith("Basic ")) {
    let pw = ""; try { pw = atob(h.slice(6)).split(":").slice(1).join(":"); } catch (e) {}
    if (same(pw, env.SITE_PASSWORD)) return pass();
  }
  return new Response("Password needed.", { status: 401, headers: { ...hdr, "WWW-Authenticate": 'Basic realm="Sector Pulse", charset="UTF-8"' } });
}
