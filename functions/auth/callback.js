import { hmac, allowed } from "../_middleware.js";
const page = (msg, status) => new Response(`<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><body style="font:16px system-ui;background:#0d1117;color:#e6edf3;padding:24px"><h2>Sector Pulse</h2><p>${msg}</p><p><a style="color:#58a6ff" href="/auth/login">Try again with another account</a></p>`, { status, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" } });
export async function onRequest({ request, env }) {
  const url = new URL(request.url);
  const code = url.searchParams.get("code"), state = url.searchParams.get("state");
  const m = (request.headers.get("Cookie") || "").match(/(?:^|;\s*)fg_state=([^;]+)/);
  if (!code || !state || !m || m[1] !== state) return page("Sign-in expired. Please try again.", 400);
  const r = await fetch("https://oauth2.googleapis.com/token", { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams({ code, client_id: env.GOOGLE_CLIENT_ID, client_secret: env.GOOGLE_CLIENT_SECRET, redirect_uri: url.origin + "/auth/callback", grant_type: "authorization_code" }) });
  if (!r.ok) return page("Google sign-in failed. Please try again.", 400);
  const t = await r.json();
  let c; try { c = JSON.parse(atob(t.id_token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))); } catch (e) { return page("Google sign-in failed.", 400); }
  const email = (c.email || "").toLowerCase();
  if (c.aud !== env.GOOGLE_CLIENT_ID || !c.email_verified || !email) return page("Google sign-in failed.", 400);
  if (!allowed(env).includes(email)) return page(`${email} is not on the access list. Ask Mayank to add you.`, 403);
  const p = btoa(JSON.stringify({ e: email, exp: Math.floor(Date.now() / 1000) + 7 * 86400 })).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const nm = (request.headers.get("Cookie") || "").match(/(?:^|;\s*)fg_next=([^;]+)/);
  let next = "/"; try { const d = decodeURIComponent(nm ? nm[1] : "/"); if (/^\/(?![\/\\])[\w\-./?=&%]*$/.test(d)) next = d; } catch (e) {}
  const h = new Headers({ Location: next, "Cache-Control": "no-store" });
  h.append("Set-Cookie", "fg_next=; Path=/auth; Max-Age=0");
  h.append("Set-Cookie", `fg_s=${p}.${await hmac(env.SESSION_SECRET, p)}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${7 * 86400}`);
  h.append("Set-Cookie", "fg_state=; Path=/auth; Max-Age=0");
  return new Response(null, { status: 302, headers: h });
}
