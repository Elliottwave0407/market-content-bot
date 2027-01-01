/* FinGod interactive price chart (13 Dec 2026). Progressive enhancement for company pages:
   the static weekly SVG stays if prices/<ISIN>.json or the chart library cannot be loaded.
   Facts only: no signals, no grades. */
(function () {
  var LIB = 'https://cdn.jsdelivr.net/npm/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js';
  function cv(n, d) { var v = getComputedStyle(document.documentElement).getPropertyValue(n).trim(); return v || d; }
  function loadLib() {
    return new Promise(function (res, rej) {
      if (window.LightweightCharts) return res();
      var s = document.createElement('script'); s.src = LIB; s.onload = res; s.onerror = rej; document.head.appendChild(s);
    });
  }
  var css = '.fgb{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:7px;padding:5px 9px;font:13px var(--fb);cursor:pointer}' +
    '.fgb.on{background:var(--acc);color:var(--panel);border-color:var(--acc);font-weight:600}.fgr{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}' +
    '.fgl{min-height:36px;font:12.5px var(--fm);color:var(--mut);margin:2px 0 4px;font-variant-numeric:tabular-nums}.fgl b{color:var(--ink)}';
  function n2(v) { return v == null ? '–' : v.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function n0(v) { return v == null ? '–' : Math.round(v).toLocaleString('en-IN'); }
  function f1(v) { return v == null ? '–' : (v > 0 ? '+' : '') + v.toFixed(1) + '%'; }
  function cl(v) { return v == null ? '' : v > 0 ? 'up' : v < 0 ? 'dn' : ''; }
  function fd(d) { var M = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], p = d.split('-'); return (+p[2]) + ' ' + M[+p[1] - 1] + ' ' + p[0]; }
  function sma(c, n) { var o = [], s = 0; for (var i = 0; i < c.length; i++) { s += c[i].v; if (i >= n) s -= c[i - n].v; if (i >= n - 1) o.push({ time: c[i].time, value: +(s / n).toFixed(2) }); } return o; }
  function build(el, PD, P) {
    var T = PD.t, N = T.length;
    if (!document.getElementById('fgcss')) { var st = document.createElement('style'); st.id = 'fgcss'; st.textContent = css; document.head.appendChild(st); }
    el.innerHTML = '<div class="fgr" id="fgR"></div><div class="fgr"><button class="fgb" id="fgL">Line</button><button class="fgb on" id="fgC">Candles</button><button class="fgb on" id="fgV">Volume</button><button class="fgb on" id="fg50">50-day avg</button><button class="fgb on" id="fg200">200-day avg</button></div><div class="fgl" id="fgG">Touch the chart for daily values. Tap a dot to see how the price moved after that result filing.</div><div id="fgX" style="width:100%;height:340px"></div>';
    var box = el.querySelector('#fgX'), ink = cv('--ink', '#222'), mut = cv('--mut', '#777'), line = cv('--line', '#ddd'), panel = cv('--panel', '#fff'), acc = cv('--acc', '#0f6b6e'), up = cv('--up', '#2e8b57'), dn = cv('--dn', '#c0392b');
    var ch = LightweightCharts.createChart(box, { width: box.clientWidth, height: 340, layout: { background: { color: panel }, textColor: mut }, grid: { vertLines: { color: line }, horzLines: { color: line } }, rightPriceScale: { borderColor: line, scaleMargins: { top: .06, bottom: .24 } }, timeScale: { borderColor: line }, crosshair: { mode: 0 } });
    var bars = T.map(function (t, i) { return { time: t, open: PD.o[i], high: PD.h[i], low: PD.l[i], close: PD.c[i] }; });
    var ln = T.map(function (t, i) { return { time: t, value: PD.c[i] }; });
    var cvv = T.map(function (t, i) { return { time: t, v: PD.c[i] }; });
    var vs = ch.addHistogramSeries({ priceFormat: { type: 'volume' }, priceScaleId: 'vol', lastValueVisible: false, priceLineVisible: false });
    ch.priceScale('vol').applyOptions({ scaleMargins: { top: .8, bottom: 0 } });
    vs.setData(T.map(function (t, i) { return { time: t, value: PD.v[i], color: (i > 0 && PD.c[i] < PD.c[i - 1]) ? dn + '66' : up + '66' }; }));
    var m50 = ch.addLineSeries({ color: '#d4a63c', lineWidth: 1, priceLineVisible: false, lastValueVisible: false, visible: true }); m50.setData(sma(cvv, 50));
    var m200 = ch.addLineSeries({ color: '#b07cc6', lineWidth: 1, priceLineVisible: false, lastValueVisible: false, visible: true }); m200.setData(sma(cvv, 200));
    var idx = {}; T.forEach(function (t, i) { idx[t] = i; });
    // result filing markers: first trading day on or after the filing date
    var mk = [], seen = {};
    (P.ev || []).forEach(function (d) { for (var i = 0; i < N; i++) { if (T[i] >= d) { if (!seen[T[i]]) { seen[T[i]] = 1; mk.push({ time: T[i], position: 'aboveBar', color: acc, shape: 'circle', size: 1.4 }); } break; } } });
    mk.sort(function (a, b) { return a.time < b.time ? -1 : 1; });
    var rxBy = {}; (P.rx || []).forEach(function (r) { for (var i = 0; i < N; i++) { if (T[i] >= r.d) { rxBy[T[i]] = r; break; } } });
    var main = null, style = 'C';
    function mkS() {
      if (main) ch.removeSeries(main);
      if (style === 'C') { main = ch.addCandlestickSeries({ upColor: up, downColor: dn, borderVisible: false, wickUpColor: up, wickDownColor: dn }); main.setData(bars); }
      else { main = ch.addLineSeries({ color: ink, lineWidth: 2 }); main.setData(ln); }
      main.setMarkers(mk);
    }
    mkS();
    var mkIdx = mk.map(function (m) { return idx[m.time]; });
    function show(i, tag) {
      var pr = i > 0 ? PD.c[i - 1] : null, chg = pr ? (PD.c[i] / pr - 1) * 100 : null, r = rxBy[T[i]];
      el.querySelector('#fgG').innerHTML = '<b>' + fd(T[i]) + '</b> &nbsp; O ' + n2(PD.o[i]) + ' &nbsp; H ' + n2(PD.h[i]) + ' &nbsp; L ' + n2(PD.l[i]) + ' &nbsp; C <b>' + n2(PD.c[i]) + '</b> &nbsp; <span class="' + cl(chg) + '">' + f1(chg) + '</span> &nbsp; Vol ' + n0(PD.v[i]) +
        (r ? '<br><b>Results filed ' + fd(r.d) + '</b> (price before ' + n2(r.b) + '): <span class="' + cl(r.r1) + '">+1d ' + f1(r.r1) + '</span> &nbsp; <span class="' + cl(r.r5) + '">+5d ' + f1(r.r5) + '</span> &nbsp; <span class="' + cl(r.r20) + '">+20d ' + f1(r.r20) + '</span>' : '');
    }
    function keyOf(t) { return typeof t === 'string' ? t : t.year + '-' + String(t.month).padStart(2, '0') + '-' + String(t.day).padStart(2, '0'); }
    ch.subscribeCrosshairMove(function (p) { if (!p.time) return; var i = idx[keyOf(p.time)]; if (i != null) show(i); });
    // a finger is wider than a dot: snap a tap to the nearest result-filing dot within 18 px
    ch.subscribeClick(function (p) {
      if (!p.point) return;
      var ts = ch.timeScale(), best = -1, bd = 18;
      mkIdx.forEach(function (j) { var x = ts.timeToCoordinate(T[j]); if (x != null && Math.abs(x - p.point.x) < bd) { bd = Math.abs(x - p.point.x); best = j; } });
      if (best >= 0) { show(best); return; }
      if (p.time) { var i = idx[keyOf(p.time)]; if (i != null) show(i); }
    });
    el._fg = { ch: ch, T: T, mk: mkIdx, show: show };
    var RG = [['1M', 30], ['3M', 91], ['6M', 182], ['1Y', 365], ['3Y', 1095], ['5Y', 1825], ['All', 0]], rb = el.querySelector('#fgR');
    function setR(days, btn) {
      [].forEach.call(rb.children, function (b) { b.classList.toggle('on', b === btn); });
      if (!days) { ch.timeScale().fitContent(); return; }
      var d = new Date(T[N - 1]); d.setDate(d.getDate() - days); var f = d.toISOString().slice(0, 10); if (f < T[0]) f = T[0];
      ch.timeScale().setVisibleRange({ from: f, to: T[N - 1] });
    }
    RG.forEach(function (r) { var b = document.createElement('button'); b.className = 'fgb'; b.textContent = r[0]; b.onclick = function () { setR(r[1], b); }; rb.appendChild(b); if (r[0] === '1Y') setR(r[1], b); });
    el.querySelector('#fgL').onclick = function () { style = 'L'; this.classList.add('on'); el.querySelector('#fgC').classList.remove('on'); mkS(); };
    el.querySelector('#fgC').onclick = function () { style = 'C'; this.classList.add('on'); el.querySelector('#fgL').classList.remove('on'); mkS(); };
    el.querySelector('#fgV').onclick = function () { var on = !this.classList.contains('on'); this.classList.toggle('on', on); vs.applyOptions({ visible: on }); };
    el.querySelector('#fg50').onclick = function () { var on = !this.classList.contains('on'); this.classList.toggle('on', on); m50.applyOptions({ visible: on }); };
    el.querySelector('#fg200').onclick = function () { var on = !this.classList.contains('on'); this.classList.toggle('on', on); m200.applyOptions({ visible: on }); };
    new ResizeObserver(function () { ch.applyOptions({ width: box.clientWidth }); }).observe(box);
    var note = document.createElement('p'); note.className = 'note';
    note.textContent = 'Daily prices from ' + fd(PD.from) + ' to ' + fd(PD.to) + ' (' + N.toLocaleString('en-IN') + ' trading days), adjusted for splits and bonuses. Source: Upstox.';
    var oa = (PD.adj || []).filter(function (x) { return x[2] === 'other'; });      // demergers and similar: say it, the older prices are not what was paid then
    if (oa.length) note.textContent += ' On ' + oa.map(function (x) { return fd(x[0]); }).join(' and ') + ' a company action (a demerger, or an unusual bonus or split) reset the price; earlier prices are scaled to match.';
    el.appendChild(note);
  }
  window.FGprice = {
    mount: function (el, id, P) {
      if (!el) return;
      Promise.all([fetch('prices/' + id + '.json').then(function (r) { if (!r.ok) throw 0; return r.json(); }), loadLib()])
        .then(function (a) { if (a[0] && a[0].t && a[0].t.length > 20) { var old = el.innerHTML; try { build(el, a[0], P); } catch (e) { console.error(e); el.innerHTML = old; } } })
        .catch(function () { /* keep the static chart */ });
    }
  };

  /* ---------- result reaction replay ---------- */
  var MNs = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function qEnd(lbl) { var m = /^([A-Za-z]{3})-(\d\d)$/.exec(lbl || ''); if (!m) return null; var mo = MNs.indexOf(m[1]); if (mo < 0) return null; var y = 2000 + +m[2]; return new Date(Date.UTC(y, mo + 1, 0)).toISOString().slice(0, 10); }
  function daysBetween(a, b) { return (Date.parse(b) - Date.parse(a)) / 864e5; }
  function crore(v) { return v == null ? '–' : '₹' + (Math.abs(v) >= 100 ? Math.round(v).toLocaleString('en-IN') : v.toFixed(1)) + ' Cr'; }
  function yoy(a, b) { return (a == null || b == null || b <= 0) ? null : (a / b - 1) * 100; }
  function quarterFor(d, rows) {
    var best = null;
    (rows || []).forEach(function (r) { var e = qEnd(r.q); if (e && e < d && daysBetween(e, d) <= 140 && (!best || e > best.e)) best = { r: r, e: e }; });
    if (!best) return null;
    var py = best.r.q.slice(0, 4) + String(+best.r.q.slice(4) - 1).padStart(2, '0'), prev = null;
    rows.forEach(function (r) { if (r.q === py) prev = r; });
    return { r: best.r, prev: prev };
  }
  var rcss = '.rrp{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px}.rrk{font:12.5px var(--fm);color:var(--mut);margin:4px 0;min-height:20px;font-variant-numeric:tabular-nums}.rrf{margin:10px 0 2px;font-size:14px;line-height:1.5}.rrs svg{width:100%;height:auto;display:block}';
  function seriesFor(PD, nif, d) {
    var T = PD.t, N = T.length, b = -1;
    for (var i = 0; i < N; i++) { if (T[i] < d) b = i; else break; }
    if (b < 3) return null;
    var lo = Math.max(0, b - 10), hi = Math.min(N - 1, b + 30), pts = [];
    function nval(date) {
      if (!nif || !nif.t || !nif.t.length) return null;
      var t = nif.t, l = 0, h = t.length - 1, r = -1;
      while (l <= h) { var m = (l + h) >> 1; if (t[m] <= date) { r = m; l = m + 1; } else h = m - 1; }
      return r < 0 || daysBetween(t[r], date) > 7 ? null : nif.c[r];
    }
    var nb = nval(T[b]);
    for (var j = lo; j <= hi; j++) { var nv = nval(T[j]); pts.push({ k: j - b, date: T[j], s: PD.c[j] / PD.c[b] * 100, n: (nv != null && nb) ? nv / nb * 100 : null }); }
    return { b: b, pts: pts, base: PD.c[b] };
  }
  function pctTxt(v) { return v == null ? '–' : (v > 0 ? '+' : '') + v.toFixed(1) + '%'; }
  function replay(el, id, D) {
    var P = D.price; if (!el || !P || !P.ev || !P.ev.length) return;
    if (!document.getElementById('fgcss2')) { var st = document.createElement('style'); st.id = 'fgcss2'; st.textContent = rcss; document.head.appendChild(st); }
    if (!document.getElementById('fgcss')) { var st1 = document.createElement('style'); st1.id = 'fgcss'; st1.textContent = css; document.head.appendChild(st1); }
    var Q = D.q || [], Hf = D.half || [], rows = (Q.length >= 2 || !Hf.length) ? Q : Hf;
    Promise.all([fetch('prices/' + id + '.json').then(function (r) { if (!r.ok) throw 0; return r.json(); }), fetch('nifty.json').then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })]).then(function (a) {
      var PD = a[0], nif = a[1];
      if (!PD || !PD.t || PD.t.length < 40) return;
      var evs = P.ev.slice().sort().reverse().filter(function (d) { return seriesFor(PD, nif, d); });
      if (!evs.length) return;
      // scoreboard over all listed filings
      var sc = { n: 0, up5: 0, up20: 0, n20: 0, bt5: 0, bt20: 0, nb5: 0, nb20: 0 };
      evs.forEach(function (d) {
        var S = seriesFor(PD, nif, d), at = function (k) { for (var i = 0; i < S.pts.length; i++) if (S.pts[i].k === k) return S.pts[i]; return null; }, p5 = at(5), p20 = at(20);
        sc.n++; if (p5) { if (p5.s > 100) sc.up5++; if (p5.n != null) { sc.nb5++; if (p5.s > p5.n) sc.bt5++; } }
        if (p20) { sc.n20++; if (p20.s > 100) sc.up20++; if (p20.n != null) { sc.nb20++; if (p20.s > p20.n) sc.bt20++; } }
      });
      el.innerHTML = '<div class="rrp" id="rrP"></div><div class="rrs" id="rrS"></div><div class="rrk" id="rrK">Tap the chart to read a day.</div><div class="fgr"><button class="fgb" id="rrPlay">▶ Replay</button></div><div class="rrf" id="rrF"></div><p class="note" id="rrSc"></p><p class="note">Price is re-based to 100 on the last close before the result was filed; the dashed line is the Nifty 500 over the same days. Day 1 is the first close on or after the filing date. Facts only, not a forecast or advice.</p>';
      var pills = el.querySelector('#rrP'), cur = null, timer = null;
      function draw(d, upto) {
        var S = seriesFor(PD, nif, d), W = 340, H = 210, x0 = 34, x1 = 330, y0 = 16, y1 = 176, pts = S.pts;
        var vals = []; pts.forEach(function (p) { vals.push(p.s); if (p.n != null) vals.push(p.n); });
        var mn = Math.min.apply(null, vals.concat([100])), mx = Math.max.apply(null, vals.concat([100])), pad = Math.max(1.5, (mx - mn) * 0.12); mn -= pad; mx += pad;
        var kmin = pts[0].k, kmax = Math.max(30, pts[pts.length - 1].k);
        function X(k) { return x0 + (k - kmin) / (kmax - kmin) * (x1 - x0); }
        function Y(v) { return y1 - (v - mn) / (mx - mn) * (y1 - y0); }
        var step = (mx - mn) > 40 ? 10 : (mx - mn) > 16 ? 5 : 2, g = '', v;
        for (v = Math.ceil(mn / step) * step; v <= mx; v += step) g += '<line x1="' + x0 + '" x2="' + x1 + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '" stroke="var(--line)" stroke-width="' + (v === 100 ? 1.2 : 0.6) + '"/><text x="' + (x0 - 4) + '" y="' + (Y(v) + 3).toFixed(1) + '" text-anchor="end" font-size="9" style="fill:var(--mut)">' + v + '</text>';
        [kmin, 0, 5, 20, 30].forEach(function (k) { if (k >= kmin && k <= kmax) g += '<text x="' + X(k).toFixed(1) + '" y="' + (y1 + 14) + '" text-anchor="middle" font-size="9" style="fill:var(--mut)">' + (k > 0 ? '+' + k + 'd' : k + 'd') + '</text>'; });
        var fx = X(0.5);
        g += '<line x1="' + fx.toFixed(1) + '" x2="' + fx.toFixed(1) + '" y1="' + y0 + '" y2="' + y1 + '" stroke="var(--acc)" stroke-width="1.2" stroke-dasharray="4 3"/><text x="' + (fx + 3).toFixed(1) + '" y="' + (y0 + 8) + '" font-size="9" style="fill:var(--acc)">result filed</text>';
        var vis = pts.filter(function (p) { return p.k <= upto; });
        var ln = vis.map(function (p) { return X(p.k).toFixed(1) + ',' + Y(p.s).toFixed(1); }).join(' ');
        var nl = vis.filter(function (p) { return p.n != null; }).map(function (p) { return X(p.k).toFixed(1) + ',' + Y(p.n).toFixed(1); }).join(' ');
        var last = vis[vis.length - 1];
        var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Price after the result filing">' + g +
          (nl ? '<polyline points="' + nl + '" fill="none" style="stroke:var(--mut)" stroke-width="1.4" stroke-dasharray="3 3"/>' : '') +
          '<polyline points="' + ln + '" fill="none" style="stroke:var(--acc)" stroke-width="2.2" stroke-linejoin="round"/>' +
          (last ? '<circle cx="' + X(last.k).toFixed(1) + '" cy="' + Y(last.s).toFixed(1) + '" r="4" style="fill:var(--acc)"/>' : '') +
          '<text x="' + x1 + '" y="' + (H - 4) + '" text-anchor="end" font-size="9" style="fill:var(--mut)">days after the last close before filing</text></svg>';
        el.querySelector('#rrS').innerHTML = svg;
        if (last) el.querySelector('#rrK').innerHTML = (last.k === 0 ? 'Last close before filing ' : 'Day +' + last.k + ' (' + fd(last.date) + ')') + ': stock <b class="' + cl(last.s - 100) + '">' + pctTxt(last.s - 100) + '</b>' + (last.n != null ? ' &nbsp; Nifty 500 <b>' + pctTxt(last.n - 100) + '</b>' : '');
        return S;
      }
      function facts(d, S) {
        var q = quarterFor(d, rows), at = function (k) { for (var i = 0; i < S.pts.length; i++) if (S.pts[i].k === k) return S.pts[i]; return null; };
        var bits = [];
        if (q) {
          var r = q.r, p = q.prev, ry = p ? yoy(r.revenue, p.revenue) : null, py = p ? yoy(r.pat, p.pat) : null;
          bits.push('<b>' + r.q + ' results, filed ' + fd(d) + '.</b> Revenue ' + crore(r.revenue) + (ry != null ? ' (' + pctTxt(ry) + ' YoY)' : '') + ', profit after tax ' + crore(r.pat) + (py != null ? ' (' + pctTxt(py) + ' YoY)' : (p && p.pat != null && p.pat <= 0 ? ' (year-ago quarter was a loss or zero)' : '')) + '.');
        } else bits.push('<b>Results filed ' + fd(d) + '.</b> The quarter could not be matched to a figure we hold.');
        var p1 = at(1), p5 = at(5), p20 = at(20), t = [];
        [[p1, '+1d'], [p5, '+5d'], [p20, '+20d']].forEach(function (x) { if (x[0]) t.push(x[1] + ' <span class="' + cl(x[0].s - 100) + '">' + pctTxt(x[0].s - 100) + '</span>' + (x[0].n != null ? ' (Nifty ' + pctTxt(x[0].n - 100) + ')' : '')); });
        if (t.length) bits.push('Stock after filing: ' + t.join(' · ') + '.');
        if (!p20) bits.push('Fewer than 20 trading days have passed since this filing.');
        el.querySelector('#rrF').innerHTML = bits.join('<br>');
      }
      function stop() { if (timer) { cancelAnimationFrame(timer); timer = null; } }
      function play(animate) {
        stop(); var S = seriesFor(PD, nif, cur), kmin = S.pts[0].k, kmax = S.pts[S.pts.length - 1].k;
        facts(cur, S);
        var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
        if (!animate || reduce) { draw(cur, kmax); return; }
        var t0 = null, dur = 3000;
        function frame(ts) { if (t0 == null) t0 = ts; var f = Math.min(1, (ts - t0) / dur), k = Math.round(kmin + f * (kmax - kmin)); draw(cur, k); if (f < 1) timer = requestAnimationFrame(frame); else timer = null; }
        timer = requestAnimationFrame(frame);
      }
      evs.forEach(function (d, i) {
        var b = document.createElement('button'); b.className = 'fgb'; b.textContent = MNs[+d.slice(5, 7) - 1] + ' ' + d.slice(0, 4);
        b.onclick = function () { cur = d; [].forEach.call(pills.children, function (x) { x.classList.toggle('on', x === b); }); play(true); };
        pills.appendChild(b); if (i === 0) { b.classList.add('on'); cur = d; }
      });
      el.querySelector('#rrPlay').onclick = function () { play(true); };
      el.querySelector('#rrS').addEventListener('click', function (e) {
        var S = seriesFor(PD, nif, cur), svg = el.querySelector('#rrS svg'), r = svg.getBoundingClientRect(), vx = (e.clientX - r.left) / r.width * 340, kmin = S.pts[0].k, kmax = Math.max(30, S.pts[S.pts.length - 1].k), k = Math.round(kmin + (vx - 34) / (296) * (kmax - kmin));
        stop(); var q = S.pts.filter(function (p) { return p.k === k; })[0]; if (!q) return;
        draw(cur, S.pts[S.pts.length - 1].k);
        el.querySelector('#rrK').innerHTML = (k === 0 ? 'Last close before filing' : 'Day ' + (k > 0 ? '+' : '') + k) + ' (' + fd(q.date) + '): stock <b class="' + cl(q.s - 100) + '">' + pctTxt(q.s - 100) + '</b>' + (q.n != null ? ' &nbsp; Nifty 500 <b>' + pctTxt(q.n - 100) + '</b>' : '');
      });
      var txt = 'Across the last ' + sc.n + ' result filings we hold: the stock was higher after 5 trading days ' + sc.up5 + ' times' + (sc.n20 ? ' and higher after 20 days ' + sc.up20 + ' of ' + sc.n20 + ' times' : '') + '.';
      if (sc.nb20) txt += ' It did better than the Nifty 500 over the same 20 days ' + sc.bt20 + ' of ' + sc.nb20 + ' times.';
      el.querySelector('#rrSc').textContent = txt + ' Plain counts of what happened, not a pattern to rely on.';
      play(false);
    }).catch(function (e) { console.error(e); });
  }
  window.FGprice.replay = replay;
})();
