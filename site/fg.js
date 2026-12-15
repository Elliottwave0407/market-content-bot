/* FinGod shared top bar: back link, Share (company pages), Light/Dark buttons.
   Script tag options: data-back="/path" data-label="Name" data-share="1" data-charts="1" (charts redraw by reloading on theme change) */
(function () {
  var S = document.currentScript, root = document.documentElement, K = 'fg_theme';
  var back = S && S.dataset.back, label = S && S.dataset.label, share = S && S.dataset.share, charts = S && S.dataset.charts;
  function get() { try { return localStorage.getItem(K); } catch (e) { return null; } }
  function put(v) { try { localStorage.setItem(K, v); } catch (e) {} }
  var t = get(); if (t === 'light' || t === 'dark') root.setAttribute('data-theme', t);
  function eff() { var a = root.getAttribute('data-theme'); return a || (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function build() {
    if (document.querySelector('.fgbar')) return;
    var css = document.createElement('style');
    css.textContent = '.fgbar{display:flex;align-items:center;gap:8px;position:sticky;top:env(safe-area-inset-top,0px);z-index:50;background:var(--bg);padding:6px 0;margin:0 0 10px;border-bottom:1px solid var(--line);font:14px system-ui,sans-serif;color:var(--fg,var(--ink))}' +
      '.fgbar a,.fgbar button{font:inherit;color:inherit}.fgback{display:inline-flex;align-items:center;min-height:40px;padding:0 6px 0 0;color:var(--acc,var(--fg,var(--ink)));text-decoration:none;font-weight:600;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}' +
      '.fgsp{flex:1}.fgb2{background:var(--card,var(--panel));border:1px solid var(--line);border-radius:8px;min-height:36px;padding:0 12px;cursor:pointer}' +
      '.fgth{display:inline-flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}.fgth button{background:var(--card,var(--panel));border:0;min-height:34px;padding:0 10px;cursor:pointer;color:var(--mut)}.fgth button.on{background:var(--fg,var(--ink));color:var(--bg);font-weight:600}' +
      '.fgpop{position:absolute;right:0;top:100%;margin-top:6px;background:var(--card,var(--panel));border:1px solid var(--line);border-radius:10px;padding:8px;display:grid;gap:6px;min-width:230px;box-shadow:0 8px 24px rgba(0,0,0,.25)}' +
      '.fgpop a,.fgpop button{display:block;text-align:left;background:none;border:1px solid var(--line);border-radius:8px;padding:10px 12px;text-decoration:none;cursor:pointer;color:var(--fg,var(--ink))}' +
      '.fgpop p{margin:2px 2px 0;font-size:12px;color:var(--mut)}.fgbar{position:sticky}.fgsw{position:relative}';
    document.head.appendChild(css);
    var bar = document.createElement('div'); bar.className = 'fgbar';
    var h = '';
    if (back) h += '<a class="fgback" href="' + esc(back) + '">← ' + esc(label || 'Back') + '</a>';
    h += '<span class="fgsp"></span>';
    if (share) h += '<span class="fgsw"><button class="fgb2" id="fgsh" type="button">Share</button></span>';
    h += '<span class="fgth"><button type="button" data-t="light">Light</button><button type="button" data-t="dark">Dark</button></span>';
    bar.innerHTML = h;
    document.body.insertBefore(bar, document.body.firstChild);
    // back: if we came from the target page, go back in history so its search and scroll are kept
    var bk = bar.querySelector('.fgback');
    if (bk) bk.addEventListener('click', function (e) {
      try { var r = new URL(document.referrer); if (r.origin === location.origin && history.length > 1 && r.pathname.replace(/index\.html$/, '') === new URL(back, location.href).pathname.replace(/index\.html$/, '')) { e.preventDefault(); history.back(); } } catch (x) {}
    });
    function mark() { var e = eff(); bar.querySelectorAll('.fgth button').forEach(function (b) { b.classList.toggle('on', b.dataset.t === e); }); }
    mark();
    bar.querySelectorAll('.fgth button').forEach(function (b) {
      b.addEventListener('click', function () {
        if (b.dataset.t === eff() && root.getAttribute('data-theme')) return;
        put(b.dataset.t); root.setAttribute('data-theme', b.dataset.t); mark();
        if (charts) location.reload();
      });
    });
    var sh = bar.querySelector('#fgsh');
    if (sh) sh.addEventListener('click', function (e) {
      e.stopPropagation();
      var old = bar.querySelector('.fgpop'); if (old) { old.remove(); return; }
      var url = location.origin + location.pathname + location.search;
      var name = document.title.replace(/\s*·\s*FinGod\s*$/, '');
      var text = name + ' – company page on FinGod (facts from exchange filings)\n' + url;
      var pop = document.createElement('div'); pop.className = 'fgpop';
      pop.innerHTML = '<a target="_blank" rel="noopener" href="https://wa.me/?text=' + encodeURIComponent(text) + '">Send on WhatsApp</a>' +
        '<a target="_blank" rel="noopener" href="https://t.me/share/url?url=' + encodeURIComponent(url) + '&text=' + encodeURIComponent(name + ' – FinGod') + '">Send on Telegram</a>' +
        '<button type="button" id="fgcp">Copy link</button>' + (navigator.share ? '<button type="button" id="fgmore">More apps…</button>' : '') +
        '<p>Friends need to be on the access list and sign in with Google to open it.</p>';
      bar.querySelector('.fgsw').appendChild(pop);
      pop.querySelector('#fgcp').onclick = function () {
        var b = this, done = function () { b.textContent = 'Link copied'; };
        var fb = function () { var i = document.createElement('input'); i.value = url; i.style.cssText = 'position:fixed;opacity:0;top:0'; document.body.appendChild(i); i.focus(); i.select(); try { document.execCommand('copy'); done(); } catch (x) { b.textContent = url; } i.remove(); };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, fb); else fb();
      };
      var mo = pop.querySelector('#fgmore'); if (mo) mo.onclick = function () { navigator.share({ title: name, text: name + ' – FinGod', url: url }).catch(function () {}); };
    });
    document.addEventListener('click', function (e) { var p = bar.querySelector('.fgpop'); if (p && !p.contains(e.target)) p.remove(); });
  }
  if (document.body) build(); else document.addEventListener('DOMContentLoaded', build);
})();
