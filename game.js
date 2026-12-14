
(() => {
  "use strict";

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  // ---------------------------------------------------------------- elements
  const els = {
    board: $("#board"),
    stock: $("#stock"),
    waste: $("#waste"),
    foundations: $$(".pile.foundation"),
    tableau: $$(".pile.tableau"),
    tableauRow: $(".tableau-row"),
    time: $("#stat-time"),
    score: $("#stat-score"),
    moves: $("#stat-moves"),
    statusBox: $("#status-box"),
    statusState: $("#status-state"),
    statusMsg: $("#status-msg"),
    btnNew: $("#btn-new"),
    btnRestart: $("#btn-restart"),
    btnUndo: $("#btn-undo"),
    btnRedo: $("#btn-redo"),
    btnHint: $("#btn-hint"),
    segs: $$(".seg"),
    overlay: $("#win-overlay"),
    confetti: $("#confetti"),
  };

  // ------------------------------------------------------------------- state
  let state = null;          // last state received from the server
  let busy = false;          // a request is in flight
  let selected = null;       // {pile, index, card_id} chosen by clicking
  let drag = null;           // active drag information
  let press = null;          // pointer-down information (to tell click from drag)
  let lastClick = { id: null, t: 0 };
  let hintIndex = 0;
  let hintTimer = null;
  let timerBase = 0;         // server elapsed seconds at last sync
  let timerSyncedAt = 0;     // performance.now() at last sync
  let timerRunning = false;
  let winShown = false;
  let confettiOn = false;

  // Pip positions (x%, y%) inside the centre area of number cards.
  const PIPS = {
    1: [[50, 50]],
    2: [[50, 10], [50, 90]],
    3: [[50, 10], [50, 50], [50, 90]],
    4: [[20, 10], [80, 10], [20, 90], [80, 90]],
    5: [[20, 10], [80, 10], [50, 50], [20, 90], [80, 90]],
    6: [[20, 10], [80, 10], [20, 50], [80, 50], [20, 90], [80, 90]],
    7: [[20, 10], [80, 10], [50, 30], [20, 50], [80, 50], [20, 90], [80, 90]],
    8: [[20, 10], [80, 10], [50, 30], [20, 50], [80, 50], [50, 70], [20, 90], [80, 90]],
    9: [[20, 10], [80, 10], [20, 37], [80, 37], [50, 50], [20, 63], [80, 63], [20, 90], [80, 90]],
    10: [[20, 10], [80, 10], [50, 23], [20, 37], [80, 37], [20, 63], [80, 63], [50, 77], [20, 90], [80, 90]],
  };
  const COURT_EMBLEM = { 11: "♞", 12: "♛", 13: "♚" };
  const TEXT_STYLE = "︎";   // forces text (not emoji) rendering of suit symbols

  // ----------------------------------------------------------- server calls
  async function api(path, method = "GET", body = null) {
    const options = { method, headers: {} };
    if (body !== null) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    const response = await fetch(path, options);
    if (!response.ok) throw new Error("Server error " + response.status);
    return response.json();
  }

  /** Send an action, then redraw from the server's answer. */
  async function act(path, body, renderOptions = {}) {
    if (busy) return null;
    busy = true;
    try {
      const data = await api(path, "POST", body || {});
      if (data.ok) {
        clearSelection();
        clearHint();
        render(data.state, renderOptions);
        setStatus(data.message, "good");
      } else {
        setStatus(data.message, "bad");
        // If the server's board differs from ours, trust the server.
        if (!state || data.state.revision !== state.revision) render(data.state, { noAnim: true });
      }
      return data;
    } catch (error) {
      setStatus("Cannot reach the game server. Is app.py still running?", "bad");
      return null;
    } finally {
      busy = false;
    }
  }

  // ---------------------------------------------------------------- status
  function setStatus(message, kind = "") {
    els.statusMsg.textContent = message || "";
    els.statusBox.classList.remove("good", "bad");
    if (kind) els.statusBox.classList.add(kind);
  }

  function formatTime(seconds) {
    const s = Math.floor(seconds);
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    const mm = String(m).padStart(2, "0");
    const ss = String(sec).padStart(2, "0");
    return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
  }

  function currentElapsed() {
    if (!timerRunning) return timerBase;
    return timerBase + (performance.now() - timerSyncedAt) / 1000;
  }

  function updateInfo() {
    els.time.textContent = formatTime(currentElapsed());
    els.score.textContent = state.score;
    els.moves.textContent = state.moves;
    els.btnUndo.disabled = !state.can_undo;
    els.btnRedo.disabled = !state.can_redo;
    els.segs.forEach((b) => b.classList.toggle("active", Number(b.dataset.draw) === state.draw_count));
    els.statusBox.classList.toggle("won", state.won);
    els.statusState.textContent = state.won ? "Game won!" :
      (state.moves === 0 ? "Ready to play" : "Game in progress") + " · Draw " + state.draw_count;
  }

  // --------------------------------------------------------- card elements
  function faceHTML(c) {
    const sym = c.symbol + TEXT_STYLE;
    let html = `<div class="corner tl"><span class="r">${c.label}</span><span class="s">${sym}</span></div>` +
               `<div class="corner br"><span class="r">${c.label}</span><span class="s">${sym}</span></div>`;
    if (c.rank >= 11) {
      html += `<div class="court"><span class="csuit">${sym}</span>` +
              `<span class="emblem">${COURT_EMBLEM[c.rank] + TEXT_STYLE}</span>` +
              `<span class="csuit down">${sym}</span></div>`;
    } else {
      const big = c.rank === 1 ? " big" : "";
      html += '<div class="pips">';
      for (const [x, y] of PIPS[c.rank]) {
        const down = y > 50 ? " down" : "";
        html += `<span class="pip${big}${down}" style="left:${x}%;top:${y}%">${sym}</span>`;
      }
      html += "</div>";
    }
    return html;
  }

  function makeCard(c, pile, index, pos) {
    const el = document.createElement("div");
    el.className = "card";
    el.dataset.pile = pile;
    el.dataset.index = index;
    el.dataset.pos = pos;
    if (c.face_up) {
      el.classList.add("face", c.color);
      el.dataset.id = c.id;
      el.innerHTML = faceHTML(c);
      el.setAttribute("aria-label", `${c.label} of ${c.suit}`);
    } else {
      el.classList.add("back");
    }
    return el;
  }

  function cardSize() {
    return { w: els.stock.offsetWidth, h: els.stock.offsetHeight };
  }

  // -------------------------------------------------------------- drawing
  function buildStock() {
    els.stock.innerHTML = "";
    const count = state.stock.count;
    els.stock.classList.toggle("empty", count === 0);
    els.stock.classList.toggle("can-recycle", count === 0 && state.waste.length > 0);
    if (count > 0) {
      const el = document.createElement("div");
      el.className = "card back stock-card";
      el.dataset.pile = "stock";
      els.stock.appendChild(el);
      const badge = document.createElement("span");
      badge.className = "badge";
      badge.textContent = count;
      els.stock.appendChild(badge);
    }
  }

  function buildWaste() {
    els.waste.innerHTML = "";
    const cards = state.waste;
    const shown = state.draw_count === 3 ? cards.slice(-3) : cards.slice(-1);
    const offset = cardSize().w * 0.24;
    shown.forEach((c, i) => {
      const pos = cards.length - shown.length + i;
      const el = makeCard(c, "waste", 0, pos);
      el.style.left = (i * offset) + "px";
      el.style.zIndex = i + 1;
      if (i === shown.length - 1) el.classList.add("grab");
      els.waste.appendChild(el);
    });
  }

  function buildFoundations() {
    els.foundations.forEach((pileEl, i) => {
      pileEl.innerHTML = "";
      const f = state.foundations[i];
      pileEl.classList.toggle("has-cards", f.count > 0);
      f.cards.forEach((c, k) => {
        const el = makeCard(c, "foundation", i, f.count - f.cards.length + k);
        el.style.zIndex = k + 1;
        if (k === f.cards.length - 1) el.classList.add("grab");
        pileEl.appendChild(el);
      });
    });
  }

  function buildTableau() {
    els.tableau.forEach((pileEl, i) => {
      pileEl.innerHTML = "";
      const cards = state.tableau[i];
      pileEl.classList.toggle("has-cards", cards.length > 0);
      cards.forEach((c, pos) => {
        const el = makeCard(c, "tableau", i, pos);
        el.style.zIndex = pos + 1;
        if (c.face_up) el.classList.add("grab");
        pileEl.appendChild(el);
      });
    });
  }

  /** Fan out the tableau cards; squeeze the fan if a column would run off the screen. */
  function layoutTableau() {
    const { h } = cardSize();
    const rowTop = els.tableauRow.getBoundingClientRect().top;
    const available = Math.max(h * 2, window.innerHeight - rowTop - 100);
    els.tableau.forEach((pileEl, i) => {
      const cards = state.tableau[i];
      const down = cards.filter((c) => !c.face_up).length;
      const up = cards.length - down;
      let offDown = h * 0.12;
      let offUp = h * 0.27;
      const needed = h + down * offDown + Math.max(0, up - 1) * offUp;
      if (needed > available && cards.length > 1) {
        const factor = Math.max(0.33, (available - h) / (needed - h));
        offDown *= factor;
        offUp *= factor;
      }
      let y = 0;
      $$(".card", pileEl).forEach((el) => {
        el.style.top = y + "px";
        y += el.classList.contains("face") ? offUp : offDown;
      });
      const last = cards.length ? y - (cards[cards.length - 1].face_up ? offUp : offDown) + h : h;
      pileEl.style.height = Math.max(h, last) + "px";
    });
  }

  // ------------------------------------------------------------ animations
  function captureRects() {
    const cards = {};
    $$(".card[data-id]").forEach((el) => { cards[el.dataset.id] = el.getBoundingClientRect(); });
    return { cards, stock: els.stock.getBoundingClientRect() };
  }

  function animateBoard(before, options) {
    const ease = "cubic-bezier(.2,.8,.2,1)";
    if (options.noAnim) return;

    if (options.deal) {                                   // new game: deal from the stock
      const s = before.stock;
      let n = 0;
      els.tableau.forEach((pileEl, col) => {
        $$(".card", pileEl).forEach((el) => {
          const r = el.getBoundingClientRect();
          const dx = s.left - r.left, dy = s.top - r.top;
          const row = Number(el.dataset.pos);
          const delay = Math.min((row * 7 + col) * 28, 1100);
          const z = el.style.zIndex;
          el.style.zIndex = 900 + n++;
          const a = el.animate([{ transform: `translate(${dx}px,${dy}px)` }, { transform: "none" }],
                               { duration: 420, delay, easing: ease, fill: "backwards" });
          a.finished.then(() => { el.style.zIndex = z; }).catch(() => {});
        });
      });
      return;
    }

    $$(".card[data-id]").forEach((el) => {
      const old = before.cards[el.dataset.id];
      const now = el.getBoundingClientRect();
      if (old) {                                           // card moved: glide from old spot
        const dx = old.left - now.left, dy = old.top - now.top;
        if (Math.abs(dx) + Math.abs(dy) < 2) return;
        const z = el.style.zIndex;
        el.style.zIndex = 800;
        const a = el.animate([{ transform: `translate(${dx}px,${dy}px)` }, { transform: "none" }],
                             { duration: 300, easing: ease });
        a.finished.then(() => { el.style.zIndex = z; }).catch(() => {});
      } else if (el.dataset.pile === "waste") {            // drawn card: fly from the stock
        const s = before.stock;
        const dx = s.left - now.left, dy = s.top - now.top;
        const z = el.style.zIndex;
        el.style.zIndex = 800;
        const a = el.animate([{ transform: `translate(${dx}px,${dy}px)` }, { transform: "none" }],
                             { duration: 320, easing: ease });
        a.finished.then(() => { el.style.zIndex = z; }).catch(() => {});
      } else if (el.dataset.pile === "tableau") {          // freshly turned-over card: flip
        el.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }],
                   { duration: 280, delay: 140, easing: "ease-out", fill: "backwards" });
      }
    });
  }

  function render(newState, options = {}) {
    const before = captureRects();
    state = newState;
    timerBase = state.elapsed;
    timerSyncedAt = performance.now();
    timerRunning = state.timer_running;

    buildStock();
    buildWaste();
    buildFoundations();
    buildTableau();
    layoutTableau();
    animateBoard(before, options);
    updateInfo();

    if (state.won) showWin(); else hideWin();
  }

  // ------------------------------------------------- selection and hints
  function sourceOf(el) {
    const pile = el.dataset.pile;
    if (pile === "tableau") return { pile, index: Number(el.dataset.index), card_id: el.dataset.id };
    if (pile === "foundation") return { pile, index: Number(el.dataset.index) };
    return { pile: "waste" };
  }

  /** The card elements that make up a source (a tableau source includes the cards on top of it). */
  function elementsForSource(src) {
    if (src.pile === "waste") return $$(".card", els.waste).slice(-1);
    if (src.pile === "foundation") return $$(".card", els.foundations[src.index]).slice(-1);
    if (src.pile === "tableau") {
      const cards = $$(".card", els.tableau[src.index]);
      const i = cards.findIndex((c) => c.dataset.id === src.card_id);
      return i < 0 ? [] : cards.slice(i);
    }
    return [];
  }

  function pileElementFor(target) {
    if (target.pile === "tableau") return els.tableau[target.index];
    if (target.pile === "foundation") return els.foundations[target.index];
    if (target.pile === "stock") return els.stock;
    return null;
  }

  function clearValidMarks() {
    $$(".pile.valid, .pile.hover-ok, .pile.hover-bad").forEach((p) => p.classList.remove("valid", "hover-ok", "hover-bad"));
  }

  function markTargets(targets) {
    clearValidMarks();
    let foundationMarked = false;
    targets.forEach((t) => {
      const p = pileElementFor(t);
      if (p) p.classList.add("valid");
      if (t.pile === "foundation") foundationMarked = true;
    });
    return foundationMarked;
  }

  async function fetchTargets(source) {
    try {
      const data = await api("/api/targets", "POST", { source });
      return data.ok ? data.targets : [];
    } catch (e) {
      return [];
    }
  }

  async function selectCard(src) {
    clearSelection();
    clearHint();
    selected = src;
    elementsForSource(src).forEach((el) => el.classList.add("selected"));
    const targets = await fetchTargets(src);
    if (selected === src) {
      markTargets(targets);
      if (targets.length === 0) setStatus("That card has nowhere to go right now.", "");
    }
  }

  function clearSelection() {
    selected = null;
    $$(".card.selected").forEach((el) => el.classList.remove("selected"));
    clearValidMarks();
  }

  function clearHint() {
    clearTimeout(hintTimer);
    $$(".hint-src").forEach((el) => el.classList.remove("hint-src"));
    $$(".hint-dst").forEach((el) => el.classList.remove("hint-dst"));
  }

  function showHint(hint) {
    clearHint();
    if (!hint) return;
    if (hint.kind === "draw" || hint.kind === "recycle") {
      els.stock.classList.add("hint-dst");
    } else {
      elementsForSource(hint.source).forEach((el) => el.classList.add("hint-src"));
      const p = pileElementFor(hint.target);
      if (p) p.classList.add("hint-dst");
    }
    hintTimer = setTimeout(clearHint, 6000);
  }

  async function requestHint() {
    if (busy || !state) return;
    try {
      const data = await api("/api/hint?n=" + hintIndex);
      setStatus(data.message + (data.total > 1 ? `  (hint ${hintIndex % data.total + 1}/${data.total}, press again for another)` : ""), "good");
      showHint(data.hint);
      hintIndex++;
    } catch (e) {
      setStatus("Cannot reach the game server.", "bad");
    }
  }

  function shake(elements) {
    elements.forEach((el) => {
      el.classList.remove("shake");
      void el.offsetWidth;                 // restart the animation
      el.classList.add("shake");
      setTimeout(() => el.classList.remove("shake"), 450);
    });
  }

  // -------------------------------------------------- drop-zone detection
  function zoneRects() {
    const { h } = cardSize();
    const zones = [];
    els.foundations.forEach((p) => zones.push({ el: p, rect: p.getBoundingClientRect() }));
    els.tableau.forEach((p) => {
      const r = p.getBoundingClientRect();
      const bottom = Math.max(r.bottom, r.top + h * 3.2);   // easy to hit even for empty columns
      zones.push({ el: p, rect: { left: r.left, right: r.right, top: r.top, bottom, width: r.width, height: bottom - r.top } });
    });
    return zones;
  }

  function zoneAt(x, y, cardRect) {
    const zones = zoneRects();
    for (const z of zones) {                               // 1) pointer inside a zone
      if (x >= z.rect.left && x <= z.rect.right && y >= z.rect.top && y <= z.rect.bottom) return z.el;
    }
    let best = null, bestArea = 0;                         // 2) otherwise biggest overlap
    const cardArea = cardRect.width * cardRect.height;
    for (const z of zones) {
      const w = Math.min(cardRect.right, z.rect.right) - Math.max(cardRect.left, z.rect.left);
      const hh = Math.min(cardRect.bottom, z.rect.bottom) - Math.max(cardRect.top, z.rect.top);
      if (w > 0 && hh > 0 && w * hh > bestArea) { best = z.el; bestArea = w * hh; }
    }
    return bestArea >= cardArea * 0.3 ? best : null;
  }

  function targetOfPile(pileEl) {
    if (!pileEl) return null;
    if (pileEl.dataset.pile === "tableau") return { pile: "tableau", index: Number(pileEl.dataset.index) };
    if (pileEl.dataset.pile === "foundation") return { pile: "foundation" };   // server picks the right pile
    return null;
  }

  function isValidZone(pileEl) {
    if (!drag || !drag.targets) return null;                // unknown yet
    const t = targetOfPile(pileEl);
    if (!t) return false;
    return drag.targets.some((x) => x.pile === t.pile && (t.pile === "foundation" || x.index === t.index));
  }

  // -------------------------------------------------------------- dragging
  function startDrag(cardEl) {
    clearSelection();
    clearHint();
    const source = sourceOf(cardEl);
    const group = elementsForSource(source);
    group.forEach((el) => el.classList.add("dragging"));
    drag = { source, group, targets: null, hover: null };
    fetchTargets(source).then((targets) => {
      if (drag && drag.source === source) {
        drag.targets = targets;
        markTargets(targets);
      }
    });
  }

  function updateDrag(e) {
    const dx = e.clientX - press.x;
    const dy = e.clientY - press.y;
    drag.group.forEach((el) => { el.style.transform = `translate(${dx}px,${dy}px)`; });
    const rect = drag.group[0].getBoundingClientRect();
    const zone = zoneAt(e.clientX, e.clientY, rect);
    if (zone !== drag.hover) {
      if (drag.hover) drag.hover.classList.remove("hover-ok", "hover-bad");
      drag.hover = zone;
      if (zone) {
        const ok = isValidZone(zone);
        if (ok === true) zone.classList.add("hover-ok");
        else if (ok === false) zone.classList.add("hover-bad");
      }
    }
  }

  function snapBack(group) {
    group.forEach((el) => {
      el.style.transition = "transform .22s cubic-bezier(.2,.8,.2,1)";
      el.style.transform = "";
    });
    setTimeout(() => group.forEach((el) => {
      el.style.transition = "";
      el.classList.remove("dragging");
    }), 240);
  }

  async function finishDrag(e) {
    const { source, group } = drag;
    const rect = group[0].getBoundingClientRect();
    const zone = zoneAt(e.clientX, e.clientY, rect);
    drag = null;
    clearValidMarks();

    const target = targetOfPile(zone);
    const samePile = target && target.pile === "tableau" && source.pile === "tableau" && target.index === source.index;
    if (!target || samePile) { snapBack(group); return; }

    const data = await act("/api/move", { source, target });
    if (!data || !data.ok) {
      snapBack(group);
      shake(group);
    }
  }

  // --------------------------------------------------------------- pointer
  function onPointerDown(e) {
    if (busy || (e.pointerType === "mouse" && e.button !== 0)) return;
    const pileEl = e.target.closest(".pile");
    if (!pileEl) return;
    const cardEl = e.target.closest(".card");
    press = { x: e.clientX, y: e.clientY, cardEl, pileEl, moved: false };
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);
    window.addEventListener("pointercancel", onPointerCancel);
    e.preventDefault();
  }

  function onPointerMove(e) {
    if (!press) return;
    if (!drag && !press.moved && Math.hypot(e.clientX - press.x, e.clientY - press.y) > 6) {
      press.moved = true;
      if (press.cardEl && press.cardEl.classList.contains("grab")) startDrag(press.cardEl);
    }
    if (drag) updateDrag(e);
  }

  function endPointer() {
    window.removeEventListener("pointermove", onPointerMove);
    window.removeEventListener("pointerup", onPointerUp);
    window.removeEventListener("pointercancel", onPointerCancel);
  }

  function onPointerCancel() {
    endPointer();
    if (drag) { snapBack(drag.group); clearValidMarks(); drag = null; }
    press = null;
  }

  function onPointerUp(e) {
    endPointer();
    const p = press;
    press = null;
    if (drag) { finishDrag(e); return; }
    if (p && !p.moved) handleClick(p);
  }

  async function moveSelectedTo(target, fallbackCard) {
    const source = selected;
    const elements = elementsForSource(source);
    const data = await act("/api/move", { source, target });
    if (data && !data.ok) {
      shake(elements);
      clearSelection();
      if (fallbackCard) selectCard(sourceOf(fallbackCard));   // clicked another card: select it instead
    }
  }

  function handleClick({ cardEl, pileEl }) {
    // ---- stockpile: draw / recycle
    if (pileEl === els.stock) {
      clearSelection();
      act("/api/draw");
      return;
    }

    // ---- a card that can be moved
    if (cardEl && cardEl.classList.contains("grab")) {
      const src = sourceOf(cardEl);
      const now = performance.now();

      // double-click: send the card to a foundation
      if (lastClick.id === cardEl.dataset.id && now - lastClick.t < 350) {
        lastClick = { id: null, t: 0 };
        clearSelection();
        const els2 = elementsForSource(src);
        act("/api/move", { source: src, target: { pile: "foundation" } }).then((d) => {
          if (d && !d.ok) shake(els2);
        });
        return;
      }
      lastClick = { id: cardEl.dataset.id, t: now };

      if (selected) {
        const same = selected.pile === src.pile && selected.index === src.index && selected.card_id === src.card_id;
        if (same) { clearSelection(); return; }                       // click again = deselect
        const target = targetOfPile(pileEl);
        const samePile = selected.pile === src.pile && selected.index === src.index;
        if (target && !samePile) { moveSelectedTo(target, cardEl); return; }   // clicked a column/foundation card = destination
        selectCard(src);
        return;
      }
      selectCard(src);
      return;
    }

    // ---- empty slot, face-down card or foundation: act as destination
    if (selected) {
      const target = targetOfPile(pileEl);
      if (target) moveSelectedTo(target, null);
      else clearSelection();
    }
  }

  // ----------------------------------------------------------------- win
  function showWin() {
    if (winShown) return;
    winShown = true;
    $("#win-score").textContent = state.score;
    $("#win-time").textContent = formatTime(state.elapsed);
    $("#win-moves").textContent = state.moves;
    setTimeout(() => {
      if (!state || !state.won) return;
      els.overlay.classList.remove("hidden");
      startConfetti();
    }, 600);
  }

  function hideWin() {
    winShown = false;
    els.overlay.classList.add("hidden");
    stopConfetti();
  }

  function startConfetti() {
    const canvas = els.confetti;
    const ctx = canvas.getContext("2d");
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
    const colors = ["#e8c26a", "#c4262e", "#ffffff", "#7dffa8", "#5aa9ff", "#ff9bd2"];
    const pieces = Array.from({ length: 160 }, () => ({
      x: Math.random() * canvas.width,
      y: -20 - Math.random() * canvas.height * 0.6,
      w: 6 + Math.random() * 8, h: 8 + Math.random() * 10,
      vx: -1.5 + Math.random() * 3, vy: 2 + Math.random() * 4,
      rot: Math.random() * 6.28, vr: -0.2 + Math.random() * 0.4,
      color: colors[Math.floor(Math.random() * colors.length)],
    }));
    confettiOn = true;
    const start = performance.now();
    (function frame(t) {
      if (!confettiOn) { ctx.clearRect(0, 0, canvas.width, canvas.height); return; }
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      pieces.forEach((p) => {
        p.x += p.vx; p.y += p.vy; p.rot += p.vr;
        if (p.y > canvas.height + 20 && t - start < 7000) { p.y = -20; p.x = Math.random() * canvas.width; }
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.fillStyle = p.color;
        ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
        ctx.restore();
      });
      if (t - start < 9000) requestAnimationFrame(frame);
      else { confettiOn = false; ctx.clearRect(0, 0, canvas.width, canvas.height); }
    })(start);
  }

  function stopConfetti() { confettiOn = false; }

  // -------------------------------------------------------------- buttons
  function confirmLoss(question) {
    return !(state && state.moves > 0 && !state.won) || window.confirm(question);
  }

  function newGame(drawCount) {
    if (!confirmLoss("Start a new game? Your current progress will be lost.")) return;
    act("/api/new", { draw_count: drawCount || state.draw_count }, { deal: true });
  }

  els.btnNew.addEventListener("click", () => newGame());
  els.btnRestart.addEventListener("click", () => {
    if (!confirmLoss("Restart this deal from the beginning?")) return;
    act("/api/restart", {}, { deal: true });
  });
  els.btnUndo.addEventListener("click", () => act("/api/undo"));
  els.btnRedo.addEventListener("click", () => act("/api/redo"));
  els.btnHint.addEventListener("click", requestHint);
  els.segs.forEach((b) => b.addEventListener("click", () => {
    const mode = Number(b.dataset.draw);
    if (state && mode !== state.draw_count) newGame(mode);
  }));
  $("#win-new").addEventListener("click", () => { hideWin(); act("/api/new", { draw_count: state.draw_count }, { deal: true }); });
  $("#win-close").addEventListener("click", () => { els.overlay.classList.add("hidden"); stopConfetti(); });

  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT") return;
    const key = e.key.toLowerCase();
    if (e.ctrlKey || e.metaKey) {
      if (key === "z" && !e.shiftKey) { e.preventDefault(); if (state && state.can_undo) act("/api/undo"); }
      else if (key === "y" || (key === "z" && e.shiftKey)) { e.preventDefault(); if (state && state.can_redo) act("/api/redo"); }
    } else if (key === "h") {
      requestHint();
    } else if (key === "escape") {
      clearSelection();
    }
  });

  els.board.addEventListener("pointerdown", onPointerDown);
  els.board.addEventListener("dragstart", (e) => e.preventDefault());

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => { if (state && !drag) render(state, { noAnim: true }); }, 120);
  });

  // The timer ticks in the browser; the server stays the source of truth.
  setInterval(() => { if (state) els.time.textContent = formatTime(currentElapsed()); }, 250);

  // ----------------------------------------------------------------- start
  (async function init() {
    try {
      const data = await api("/api/state");
      render(data.state, { deal: true });
      setStatus(state.moves === 0 ? "New game dealt. Good luck!" : "Welcome back! Your game was kept.", "good");
    } catch (e) {
      setStatus("Cannot reach the game server. Start it with:  python app.py", "bad");
    }
  })();
})();
