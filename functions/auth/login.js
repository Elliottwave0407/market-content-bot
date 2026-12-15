export async function onRequest({ request, env }) {
  if (!env.GOOGLE_CLIENT_ID) return new Response("Sign-in is not set up.", { status: 503 });
  const url = new URL(request.url);
  const state = crypto.randomUUID();
  const q = new URLSearchParams({ client_id: env.GOOGLE_CLIENT_ID, redirect_uri: url.origin + "/auth/callback", response_type: "code", scope: "openid email", state, prompt: "select_account" });
  const nx = url.searchParams.get("next") || "";
  const next = /^\/(?![\/\\])[\w\-./?=&%]*$/.test(nx) ? nx : "/";
  const h = new Headers({ Location: "https://accounts.google.com/o/oauth2/v2/auth?" + q, "Cache-Control": "no-store" });
  h.append("Set-Cookie", `fg_state=${state}; Path=/auth; HttpOnly; Secure; SameSite=Lax; Max-Age=600`);
  h.append("Set-Cookie", `fg_next=${encodeURIComponent(next)}; Path=/auth; HttpOnly; Secure; SameSite=Lax; Max-Age=600`);
  return new Response(null, { status: 302, headers: h });
}
