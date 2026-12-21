/* Paper Airplane Play — main UI controller.
 * Plain ES2020, no frameworks, no build step.
 * Follows /Users/yuema137/paper-airplane-play/API.md.
 */
(function () {
  'use strict';

  const POLL_INTERVAL_MS = 500;
  const LIVE_POLL_INTERVAL_MS = 300;
  const CLOCK_INTERVAL_MS = 100;
  const PROGRESS_CAP = 0.95;
  const DONE_EASE_MS = 280;
  const CLIENT_TIMEOUT_MS = 130000; // slightly above typical server wall-clock cap (90 s) + queueing
  const HEALTH_TIMEOUT_MS = 4000;
  const HEALTH_MAX_WAIT_MS = 180000; // 3 minutes before unavailable state
  const HEALTH_BACKOFF_MS = [2000, 3000, 5000, 8000, 10000];

  const API_BASE = String((window.PLAY_CONFIG && window.PLAY_CONFIG.apiBase) || '').replace(/\/+$/, '');
  const DEFAULTS_DIR = String((window.PLAY_CONFIG && window.PLAY_CONFIG.defaultsDir) || 'play-defaults').replace(/\/+$/, '');
  const defaultCache = new Map();
  function apiUrl(path) {
    return API_BASE + (path.startsWith('/') ? path : '/' + path);
  }

  // Bundled snapshot of /api/examples so cards and sliders render immediately while a hosted Space wakes up.
  const STATIC_EXAMPLES = [
    {
      id: 'v-wing',
      name: 'V-Wing',
      blurb: 'Long-gliding V fold. Best of the three examples when thrown fast.',
      params: [
        { key: 'speed_m_s', label: 'Release speed', unit: 'm/s', min: 1, max: 40, step: 0.5, default: 40 },
        { key: 'elevation_deg', label: 'Throw angle', unit: 'deg', min: -10, max: 60, step: 1, default: 25 },
        { key: 'nose_deg', label: 'Nose up', unit: 'deg', min: -10, max: 60, step: 1, default: 25 },
      ],
      reference: { distance_m: 56.09, note: 'official 5-throw practice mean' },
      typical_wall_s: 6.5,
    },
    {
      id: 'basic-dart',
      name: 'Basic Dart',
      blurb: 'Classic schoolyard dart with a centre keel. Simple and predictable.',
      params: [
        { key: 'speed_m_s', label: 'Release speed', unit: 'm/s', min: 1, max: 40, step: 0.5, default: 40 },
        { key: 'elevation_deg', label: 'Throw angle', unit: 'deg', min: -10, max: 60, step: 1, default: 30 },
        { key: 'nose_deg', label: 'Nose up', unit: 'deg', min: -10, max: 60, step: 1, default: 30 },
      ],
      reference: { distance_m: 35.83, note: 'official 5-throw practice mean' },
      typical_wall_s: 3.2,
    },
    {
      id: 'rapier-5deg',
      name: 'Rapier +5°',
      blurb: 'Symmetric 5° dihedral Rapier. Stable, long-gliding distance dart.',
      params: [
        { key: 'speed_m_s', label: 'Release speed', unit: 'm/s', min: 1, max: 40, step: 0.5, default: 40 },
        { key: 'elevation_deg', label: 'Throw angle', unit: 'deg', min: -10, max: 60, step: 1, default: 30 },
        { key: 'nose_deg', label: 'Nose up', unit: 'deg', min: -10, max: 60, step: 1, default: 30 },
      ],
      reference: { distance_m: 34.45, note: 'official 5-throw practice mean' },
      typical_wall_s: 5.9,
    },
  ];

  const PLANE_ICONS = {
    'v-wing': 'covers/v.svg',
    'basic-dart': 'covers/basic.svg',
    'rapier-5deg': 'covers/raised.svg',
    'rapier-plus-5': 'covers/raised.svg',
    'rapier-5': 'covers/raised.svg',
    rapier: 'covers/raised.svg',
  };

  function getPlaneIcon(id) {
    if (PLANE_ICONS[id]) return PLANE_ICONS[id];
    if (typeof id === 'string' && id.startsWith('rapier')) return 'covers/raised.svg';
    return null;
  }

  const FALLBACK_ICON_SVG =
    '<svg viewBox="0 0 120 80" aria-hidden="true">' +
    '<polygon points="10,48 110,16 62,68 48,46" fill="#cde6df" stroke="#245d5a" stroke-width="2.5" stroke-linejoin="round"/>' +
    '<polyline points="48,46 110,16 36,64" fill="#9ccbc0" stroke="#245d5a" stroke-width="2" stroke-linejoin="round"/>' +
    '</svg>';

  const ADVANCED_AGENT_PROMPT = [
    'Design a new eligible A4 paper airplane for the Paper Airplane Challenge (v1.0.1 rules, Physics Commons accepted problem PC-90348) and try to beat 77.888 m on the 10 public ranking draws — strictly outside the tie rule (difference >= 0.05 m and paired 95% t-interval over the 10 draws not containing zero).',
    '',
    'Context & starting points:',
    '- Best known eligible result: 77.888 m 10-draw ranking mean (from the Physics Commons maintainers\' documented optimization of an eligible V-Wing: https://gist.github.com/Schuture/c0d42abecb21d8449e9fd6088159f61f).',
    '- Reference starting points only (not the target): V-Wing 57.07 m ranking mean (56.09 m practice mean), Basic Dart 35.53 m ranking mean.',
    '',
    '1. Set up the official evaluator (unchanged):',
    '   - Download docs/paper-airplanes-v1.0.zip from https://yuema137.github.io/paper-airplane-challenge/ (SHA-256 b1777a3a64bee1fb2524c79a3bcb10c7d940f6b770976596f3ddc492ab3cae8c).',
    '   - Clone https://github.com/yuema137/paper-airplane-challenge (for tools/shape_guard.py, tools/ranking.py, tools/surface_guard.py, and docs).',
    '   - Extract the zip into a fresh Python 3.12 virtualenv, install requirements.txt, and run `python -I preflight.py`. Never edit evaluator code.',
    '',
    '2. Read the rules before designing:',
    '   - PROBLEM.md, COMMUNITY.md, and the kit README.md.',
    '   - One sheet of 210 x 297 mm, 80 g/m^2 paper (110 um thick). Folds and straight cuts are allowed; keep one connected piece; no tape, glue, ballast, or reattached cuts.',
    '   - Launch: speed in (0, 40] m/s, velocity elevation in [-90, 90] deg, independent nose attitude quaternion (scalar-first wxyz), zero spin, released 1.5 m above ground in still air.',
    '',
    '3. Design and iterate:',
    '   - Create new folds and/or straight cuts in a `design.json` (schema `openphysics:paper-submission-v0`). You can inspect kit examples or docs/inputs/*.json to learn the operation format and use the kit authoring helpers.',
    '   - Run `python -I validate.py design.json` before evaluating.',
    '   - Check mechanical shape eligibility with `python tools/shape_guard.py design.json` (must exit 0 / `eligible`: convex hull surface >= 207.9 cm^2, equiv width >= 35 mm and >= 0.18 * equiv length, not round-section). Any design flagged by shape_guard.py (or unresolved, exit 1) is ineligible and cannot be ranked — there is no manual override.',
    '   - Optionally cross-check with `python tools/surface_guard.py design.json`.',
    '',
    '4. Run the official evaluations:',
    '   - Quick 5-draw practice check (`openphysics-paper-airplane/preview-01`):',
    '     `python -I evaluate.py design.json --output /abs/path/to/new-practice-dir`',
    '   - Verify the saved flights:',
    '     `python -I check_trials.py /abs/path/to/new-practice-dir/source.json /abs/path/to/new-practice-dir/trials`',
    '   - Full 10-draw ranking evaluation (`openphysics-paper-airplane/ranking-v1`):',
    '     `python tools/ranking.py evaluate design.json --output /abs/path/to/new-ranking-dir`',
    '   - Confirm you beat 77.888 m outside the tie rule (all 10 flights must confirm first ground contact within 100 s simulated time).',
    '',
    '5. Prepare the GitHub entry:',
    '   - Write clear human-readable folding and cut instructions (sheet orientation, measured creases, moved layers, fold directions, cuts, discarded parts, final dimensions, and credit for any source designs).',
    '   - Prepare a submission using `.github/ISSUE_TEMPLATE/00-enter.yml` at https://github.com/yuema137/paper-airplane-challenge/issues/new?template=00-enter.yml with: aircraft & configuration number, public credit, folding guide, parameters & throw table with units, exact design.json (and SHA-256), and publication checkbox.',
    '   - Do NOT publish or submit until I review the design, instructions, and scores.',
  ].join('\n');

  const el = (id) => document.getElementById(id);

  const state = {
    examples: [],
    selectedId: null,
    params: {},
    jobId: null,
    pollTimer: null,
    finishTimer: null,
    pollStartedAt: 0,
    clockTimer: null,
    progressRaf: 0,
    progressStatus: 'idle', // 'idle' | 'queued' | 'running' | 'finishing'
    progressBaseElapsedS: 0,
    progressServerElapsedOffset: 0,
    progressLastPollAt: 0,
    progressPolledVal: null,
    progressEstTotalS: null,
    progressDisplayed: 0,
    progressSimTimeS: 0,
    progressQueuePos: 0,
    progressEaseFrom: 0,
    progressEaseStart: 0,
    rateLimitTimer: null,
    rateLimitUntil: 0,
    rateLimitKind: 'rate_limited',
    isBusy: false,
    backendReady: false,
    workers: 2,
    healthTimer: null,
    healthStartedAt: 0,
    healthAttempt: 0,
    lastExportText: '',
    liveActive: false,
    liveStatic: null,
    liveSampleCount: 0,
    liveNeedStatic: false,
    player: null,
    viewerLoadPromise: null,
  };

  async function apiRequest(method, path, body, extraOpts) {
    const opts = { method, headers: {} };
    if (extraOpts && extraOpts.signal) opts.signal = extraOpts.signal;
    if (body !== undefined) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    return fetch(apiUrl(path), opts);
  }

  const VIEWER_SCRIPTS = ['fold_inspect.js', 'flight_view.js', 'flight_close.js', 'play-player.js'];

  function loadScriptOnce(src) {
    return new Promise((resolve, reject) => {
      const existing = document.querySelector('script[data-lazy-src="' + src + '"]');
      if (existing) {
        if (existing.dataset.loaded === '1') { resolve(); return; }
        existing.addEventListener('load', resolve, { once: true });
        existing.addEventListener('error', () => reject(new Error('Failed to load ' + src)), { once: true });
        return;
      }
      const s = document.createElement('script');
      s.src = src;
      s.async = false;
      s.dataset.lazySrc = src;
      s.addEventListener('load', () => { s.dataset.loaded = '1'; resolve(); }, { once: true });
      s.addEventListener('error', () => reject(new Error('Failed to load ' + src)), { once: true });
      document.body.appendChild(s);
    });
  }

  async function ensurePlayerLoaded() {
    if (state.player) return state.player;
    if (!state.viewerLoadPromise) {
      state.viewerLoadPromise = (async () => {
        for (const src of VIEWER_SCRIPTS) {
          await loadScriptOnce(src);
        }
        if (typeof window.createSingleTrackPlayer !== 'function') {
          throw new Error('Viewer script did not expose createSingleTrackPlayer');
        }
        state.player = window.createSingleTrackPlayer();
        return state.player;
      })().catch((err) => {
        state.viewerLoadPromise = null;
        throw err;
      });
    }
    return state.viewerLoadPromise;
  }

  function showNotice(text, isError) {
    const box = el('examples-status');
    box.textContent = text;
    box.classList.toggle('is-error', Boolean(isError));
    box.hidden = !text;
  }

  function setError(text) {
    const box = el('error-box');
    box.textContent = text || '';
    box.hidden = !text;
  }

  function formatNumber(val, step) {
    const n = Number(val);
    if (!Number.isFinite(n)) return String(val);
    if (step && step < 1) {
      const decimals = (String(step).split('.')[1] || '').length;
      return n.toFixed(Math.min(3, decimals));
    }
    return String(Math.round(n * 100) / 100);
  }

  function currentExample() {
    return state.examples.find((x) => x.id === state.selectedId) || null;
  }

  function quantiseParam(raw, p) {
    const min = Number(p.min);
    const max = Number(p.max);
    const step = Number(p.step);
    let val = Number(raw);
    if (!Number.isFinite(val)) return Number(p.default);
    val = Math.max(min, Math.min(max, val));
    if (Number.isFinite(step) && step > 0) {
      const decimals = (String(p.step).split('.')[1] || '').length;
      const snapped = min + Math.round((val - min) / step) * step;
      val = Math.max(min, Math.min(max, Number(snapped.toFixed(Math.min(6, decimals)))));
    }
    return val;
  }

  function isDefaultParams(ex, params) {
    if (!ex || !Array.isArray(ex.params)) return false;
    return ex.params.every((p) => {
      const val = Number(params[p.key]);
      return Number.isFinite(val) && Math.abs(val - Number(p.default)) < 1e-6;
    });
  }

  function updateFlyHint(ex) {
    const hint = el('fly-hint');
    if (!hint) return;
    if (ex && isDefaultParams(ex, state.params)) {
      hint.textContent = 'Default throw — replays instantly, even offline.';
      return;
    }
    const wall = ex && Number(ex.typical_wall_s);
    if (Number.isFinite(wall) && wall > 0) {
      hint.textContent = 'Custom throw with the official v1.0 physics. Takes about ' + Math.max(1, Math.round(wall)) + ' s; the path draws live.';
    } else {
      hint.textContent = 'Custom throw with the official v1.0 physics. Takes a few seconds; the path draws live.';
    }
  }

  async function tryLoadDefaultThrow(ex) {
    const key = ex.id;
    if (defaultCache.has(key)) return defaultCache.get(key);
    try {
      const res = await fetch(DEFAULTS_DIR + '/' + encodeURIComponent(key) + '.json');
      if (!res.ok) return null;
      const data = await res.json();
      if (!data || !data.result) return null;
      defaultCache.set(key, data);
      return data;
    } catch (_) {
      return null;
    }
  }

  function updateFlyButtonState() {
    const btn = el('fly-btn');
    const label = el('fly-btn-label');
    const now = Date.now();
    const rateLeft = Math.max(0, Math.ceil((state.rateLimitUntil - now) / 1000));
    if (state.isBusy) {
      btn.disabled = true;
      label.textContent = 'Flying…';
    } else if (rateLeft > 0) {
      btn.disabled = true;
      label.textContent = rateLeft >= 5 ? 'Wait ' + rateLeft + ' s' : 'Fly';
    } else if (!state.backendReady && !isDefaultParams(currentExample(), state.params)) {
      // Allow clicking Fly to trigger waking the server if the user adjusted sliders.
      btn.disabled = !currentExample();
      label.textContent = 'Fly';
    } else {
      btn.disabled = !currentExample();
      label.textContent = 'Fly';
    }
  }

  function startRateLimitCountdown(seconds, kind) {
    const isBusyLimit = kind === 'busy';
    const isQueueFull = kind === 'queue_full';
    const fallback = isBusyLimit ? 2 : isQueueFull ? 10 : 5;
    const total = Math.max(1, Math.ceil(Number(seconds) || fallback));
    state.rateLimitKind = isQueueFull ? 'queue_full' : isBusyLimit ? 'busy' : 'rate_limited';
    state.rateLimitUntil = Date.now() + total * 1000;
    const box = el('rate-limit-box');
    const txt = el('rate-limit-text');
    box.hidden = false;

    clearInterval(state.rateLimitTimer);
    const tick = () => {
      const left = Math.max(0, Math.ceil((state.rateLimitUntil - Date.now()) / 1000));
      if (left <= 0) {
        clearInterval(state.rateLimitTimer);
        state.rateLimitTimer = null;
        box.hidden = true;
        updateFlyButtonState();
        return;
      }
      if (state.rateLimitKind === 'queue_full') {
        txt.textContent = 'The simulator is busy. Try again in ' + left + ' s.';
      } else if (state.rateLimitKind === 'busy') {
        txt.textContent =
          left >= 5
            ? 'Your previous flight is still running — try again in ' + left + ' s.'
            : 'Your previous flight is still running — try again in a moment.';
      } else {
        const mins = Math.floor(left / 60);
        const secs = left % 60;
        const pretty = mins > 0 ? mins + 'm ' + String(secs).padStart(2, '0') + 's' : left + ' s';
        txt.textContent = 'Just a moment — you can throw again in ' + pretty + '.';
      }
      updateFlyButtonState();
    };
    tick();
    state.rateLimitTimer = setInterval(tick, 500);
  }

  function renderExamples() {
    const grid = el('plane-grid');
    grid.replaceChildren();

    state.examples.forEach((ex) => {
      const card = document.createElement('button');
      card.type = 'button';
      card.className = 'plane-card';
      card.setAttribute('role', 'radio');
      card.setAttribute('aria-checked', String(ex.id === state.selectedId));
      card.dataset.exampleId = ex.id;

      const check = document.createElement('span');
      check.className = 'plane-card-check';
      check.setAttribute('aria-hidden', 'true');
      check.textContent = '✓';

      const thumb = document.createElement('div');
      thumb.className = 'plane-thumb';
      const iconPath = getPlaneIcon(ex.id);
      if (iconPath) {
        const img = document.createElement('img');
        img.src = iconPath;
        img.alt = ex.name + ' illustration';
        thumb.appendChild(img);
      } else {
        thumb.innerHTML = FALLBACK_ICON_SVG;
      }

      const name = document.createElement('h3');
      name.textContent = ex.name;

      const blurb = document.createElement('p');
      blurb.className = 'plane-blurb';
      blurb.textContent = ex.blurb || '';

      card.append(check, thumb, name, blurb);

      if (ex.reference && Number.isFinite(ex.reference.distance_m)) {
        const refRow = document.createElement('div');
        refRow.className = 'plane-ref';
        const refLbl = document.createElement('span');
        refLbl.textContent = 'Reference mean';
        const refVal = document.createElement('strong');
        refVal.textContent = ex.reference.distance_m.toFixed(2) + ' m';
        refRow.append(refLbl, refVal);
        card.appendChild(refRow);
      }

      card.addEventListener('click', () => selectExample(ex.id, true));
      grid.appendChild(card);
    });
  }

  function renderSliders(ex) {
    const wrap = el('sliders');
    wrap.replaceChildren();
    const list = Array.isArray(ex.params) ? ex.params : [];

    list.forEach((p) => {
      const val = state.params[p.key] !== undefined ? state.params[p.key] : p.default;
      const field = document.createElement('div');
      field.className = 'slider-field';

      const top = document.createElement('div');
      top.className = 'slider-top';

      const label = document.createElement('label');
      const inputId = 'param-' + p.key;
      label.htmlFor = inputId;
      label.textContent = p.label || p.key;

      const valWrap = document.createElement('div');
      valWrap.className = 'slider-value-wrap';

      const num = document.createElement('input');
      num.type = 'number';
      num.className = 'slider-num';
      num.min = String(p.min);
      num.max = String(p.max);
      num.step = String(p.step ?? 'any');
      num.value = formatNumber(val, p.step);
      num.setAttribute('aria-label', (p.label || p.key) + ' value');

      const unit = document.createElement('span');
      unit.className = 'slider-unit';
      unit.textContent = p.unit || '';

      valWrap.append(num, unit);
      top.append(label, valWrap);

      const range = document.createElement('input');
      range.type = 'range';
      range.id = inputId;
      range.className = 'slider-range';
      range.min = String(p.min);
      range.max = String(p.max);
      range.step = String(p.step ?? 1);
      range.value = String(val);

      const bounds = document.createElement('div');
      bounds.className = 'slider-bounds';
      const minSpan = document.createElement('span');
      minSpan.textContent = p.min + (p.unit ? ' ' + p.unit : '');
      const defSpan = document.createElement('span');
      defSpan.textContent = 'Default ' + p.default;
      const maxSpan = document.createElement('span');
      maxSpan.textContent = p.max + (p.unit ? ' ' + p.unit : '');
      bounds.append(minSpan, defSpan, maxSpan);

      const syncValue = (raw) => {
        if (!Number.isFinite(Number(raw))) return;
        const parsed = quantiseParam(raw, p);
        state.params[p.key] = parsed;
        range.value = String(parsed);
        num.value = formatNumber(parsed, p.step);
        updateFlyHint(ex);
        updateFlyButtonState();
      };

      range.addEventListener('input', () => syncValue(range.value));
      num.addEventListener('change', () => syncValue(num.value));
      num.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') syncValue(num.value);
      });

      field.append(top, range, bounds);
      wrap.appendChild(field);
    });
  }

  function updateHeroImage(id) {
    const heroImg = el('hero-plane-img');
    const src = getPlaneIcon(id);
    if (src) {
      heroImg.src = src;
      heroImg.hidden = false;
    } else {
      heroImg.hidden = true;
    }
  }

  function selectExample(id, scrollIntoTune) {
    const ex = state.examples.find((x) => x.id === id);
    if (!ex) return;

    state.selectedId = ex.id;
    state.params = {};
    (ex.params || []).forEach((p) => {
      state.params[p.key] = Number(p.default);
    });

    document.querySelectorAll('.plane-card').forEach((card) => {
      card.setAttribute('aria-checked', String(card.dataset.exampleId === id));
    });

    updateHeroImage(ex.id);
    el('selected-summary').textContent = ex.name + ' selected — adjust the sliders, then press Fly.';

    const refBanner = el('ref-banner');
    if (ex.reference && Number.isFinite(ex.reference.distance_m)) {
      refBanner.hidden = false;
      el('ref-distance').textContent = ex.reference.distance_m.toFixed(2) + ' m';
      el('ref-note').textContent = ex.reference.note || 'reference score';
    } else {
      refBanner.hidden = true;
    }

    renderSliders(ex);
    updateFlyHint(ex);
    el('step-tune').hidden = false;
    setError('');
    updateFlyButtonState();

    if (scrollIntoTune && window.innerWidth < 700) {
      el('step-tune').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function stopProgressLoops() {
    if (state.clockTimer) {
      clearInterval(state.clockTimer);
      state.clockTimer = null;
    }
    if (state.progressRaf) {
      cancelAnimationFrame(state.progressRaf);
      state.progressRaf = 0;
    }
  }

  function stopPolling() {
    if (state.pollTimer) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }
    if (state.finishTimer) {
      clearTimeout(state.finishTimer);
      state.finishTimer = null;
    }
    stopProgressLoops();
    state.progressStatus = 'idle';
    state.jobId = null;
    state.isBusy = false;
    updateFlyButtonState();
  }

  function localElapsedS() {
    if (!state.pollStartedAt) return 0;
    return Math.max(0, (Date.now() - state.pollStartedAt) / 1000 + state.progressServerElapsedOffset);
  }

  function updateProgressClockLabels() {
    const simEl = el('stat-sim');
    const elEl = el('stat-elapsed');
    const simS = Number.isFinite(state.progressSimTimeS) ? Math.max(0, state.progressSimTimeS) : 0;
    const elapsedS = localElapsedS();
    const elapsedRounded = Math.round(elapsedS);

    simEl.innerHTML = 'Plane in the air: <strong>' + simS.toFixed(1) + ' s</strong>';
    const hasReliableProg =
      state.progressStatus !== 'queued' &&
      state.progressPolledVal !== null &&
      state.progressPolledVal > 0.05 &&
      Number.isFinite(state.progressEstTotalS) &&
      state.progressEstTotalS > 0;
    if (hasReliableProg) {
      const estTotal = Math.max(elapsedRounded, Math.round(state.progressEstTotalS));
      elEl.innerHTML =
        'Computing: <strong>' + elapsedRounded + ' s of about ' + estTotal + ' s</strong>';
    } else {
      elEl.innerHTML = 'Computing: <strong>' + elapsedRounded + ' s</strong>';
    }
  }

  function renderProgressBarValue(val) {
    const pctEl = el('progress-pct');
    const fill = el('progress-fill');
    const wrap = el('progress-bar-wrap');
    const clamped = Math.max(0, Math.min(1, val));
    const pct = Math.round(clamped * 100);
    fill.classList.remove('is-indeterminate');
    fill.style.width = (clamped * 100).toFixed(2) + '%';
    pctEl.textContent = pct + '%';
    wrap.setAttribute('aria-valuenow', String(pct));
  }

  function progressAnimationFrame(now) {
    state.progressRaf = 0;

    if (state.progressStatus === 'finishing') {
      const t = Math.min(1, (now - state.progressEaseStart) / DONE_EASE_MS);
      const eased = 1 - Math.pow(1 - t, 3);
      state.progressDisplayed = state.progressEaseFrom + (1 - state.progressEaseFrom) * eased;
      renderProgressBarValue(state.progressDisplayed);
      if (t < 1) {
        state.progressRaf = requestAnimationFrame(progressAnimationFrame);
      }
      return;
    }

    if (state.progressStatus === 'running') {
      let target = state.progressPolledVal !== null ? state.progressPolledVal : 0;
      if (
        state.progressPolledVal !== null &&
        state.progressPolledVal > 0 &&
        Number.isFinite(state.progressEstTotalS) &&
        state.progressEstTotalS > 0
      ) {
        const dtSincePollS = Math.max(0, (Date.now() - state.progressLastPollAt) / 1000);
        const extrapolated = state.progressPolledVal + dtSincePollS / state.progressEstTotalS;
        target = Math.max(target, extrapolated);
      }
      target = Math.min(PROGRESS_CAP, Math.max(state.progressDisplayed, target));

      // Smoothly chase target without ever moving backwards.
      const gap = target - state.progressDisplayed;
      if (gap > 0) {
        const step = Math.min(gap, Math.max(gap * 0.14, 0.0005));
        state.progressDisplayed = Math.min(PROGRESS_CAP, state.progressDisplayed + step);
      }
      renderProgressBarValue(state.progressDisplayed);
      state.progressRaf = requestAnimationFrame(progressAnimationFrame);
    }
  }

  function ensureProgressLoops() {
    if (!state.clockTimer) {
      state.clockTimer = setInterval(updateProgressClockLabels, CLOCK_INTERVAL_MS);
    }
    if (!state.progressRaf && (state.progressStatus === 'running' || state.progressStatus === 'finishing')) {
      state.progressRaf = requestAnimationFrame(progressAnimationFrame);
    }
  }

  function resetProgressState() {
    stopProgressLoops();
    state.progressStatus = 'idle';
    state.progressServerElapsedOffset = 0;
    state.progressLastPollAt = Date.now();
    state.progressPolledVal = null;
    state.progressEstTotalS = null;
    state.progressDisplayed = 0;
    state.progressSimTimeS = 0;
    state.progressQueuePos = 0;
  }

  function setProgressUI(info) {
    const card = el('progress-card');
    card.hidden = false;
    card.classList.toggle('is-queued', info.status === 'queued');

    const title = el('progress-title');
    const pctEl = el('progress-pct');
    const fill = el('progress-fill');
    const wrap = el('progress-bar-wrap');
    const qEl = el('stat-queue');
    const sub = el('progress-sub');

    if (Number.isFinite(info.elapsed_s) && state.pollStartedAt) {
      const localSinceStart = Math.max(0, (Date.now() - state.pollStartedAt) / 1000);
      const serverElapsed = Math.max(0, info.elapsed_s);
      // Keep local clock gently aligned to the backend's reported elapsed time.
      state.progressServerElapsedOffset = serverElapsed - localSinceStart;
    }
    if (Number.isFinite(info.sim_time_s)) {
      state.progressSimTimeS = Math.max(state.progressSimTimeS, info.sim_time_s);
    }

    const rawProg =
      info.progress === null || info.progress === undefined ? NaN : Number(info.progress);
    const hasProg = Number.isFinite(rawProg) && rawProg >= 0;

    if (info.status === 'queued') {
      state.progressStatus = 'queued';
      const q = Number.isFinite(info.queue_position) ? info.queue_position : 1;
      state.progressQueuePos = q;
      const ex = currentExample();
      const wallS = ex && Number(ex.typical_wall_s);
      const workers = Math.max(1, state.workers || 2);
      const waitS =
        Number.isFinite(wallS) && wallS > 0 && q > 0
          ? Math.max(1, Math.round(Math.ceil(q / workers) * wallS))
          : null;
      title.textContent = q > 0 ? 'Waiting in queue…' : 'Starting simulator…';
      sub.textContent =
        q > 1
          ? q + ' flights ahead of yours on our ' + workers + '-core simulator.'
          : q === 1
            ? '1 flight ahead of yours on our ' + workers + '-core simulator.'
            : 'We simulate the flight step by step until the plane touches the ground.';
      qEl.hidden = false;
      const posLabel = 'Queue position: <strong>#' + Math.max(1, q) + '</strong>';
      qEl.innerHTML =
        waitS !== null ? posLabel + ' · About <strong>' + waitS + ' s</strong> wait' : posLabel;
      pctEl.textContent = 'Queued';
      fill.classList.add('is-indeterminate');
      fill.style.width = '';
      wrap.setAttribute('aria-valuenow', '0');
    } else {
      state.progressStatus = 'running';
      qEl.hidden = true;
      title.textContent = 'Simulating your flight…';
      if (hasProg) {
        const clampedPolled = Math.min(PROGRESS_CAP, rawProg);
        // Never move backwards.
        state.progressPolledVal =
          state.progressPolledVal === null
            ? clampedPolled
            : Math.max(state.progressPolledVal, clampedPolled);
        state.progressLastPollAt = Date.now();
        const elapsedS = Number.isFinite(info.elapsed_s)
          ? Math.max(0, info.elapsed_s)
          : localElapsedS();
        if (rawProg > 0.05 && elapsedS > 0) {
          state.progressEstTotalS = elapsedS / rawProg;
        }
      }
      sub.textContent = 'We simulate the flight step by step until the plane touches the ground.';
    }

    updateProgressClockLabels();
    ensureProgressLoops();
  }

  function finishProgressAndReveal(job) {
    if (state.pollTimer) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }
    if (state.clockTimer) {
      clearInterval(state.clockTimer);
      state.clockTimer = null;
    }
    if (job.result && Number.isFinite(job.result.flight_time_s)) {
      state.progressSimTimeS = Math.max(state.progressSimTimeS, job.result.flight_time_s);
    }
    state.progressStatus = 'finishing';
    state.progressEaseFrom = state.progressDisplayed;
    state.progressEaseStart = performance.now();
    if (state.progressRaf) cancelAnimationFrame(state.progressRaf);
    state.progressRaf = requestAnimationFrame(progressAnimationFrame);
    updateProgressClockLabels();

    state.finishTimer = setTimeout(() => {
      state.finishTimer = null;
      stopPolling();
      el('progress-card').hidden = true;
      renderResult(job);
    }, DONE_EASE_MS + 40);
  }

  function updateLiveHeader(planeName, simTimeS, liveOutsideFraction) {
    el('uncovered-panel').hidden = true;
    el('result-header').hidden = false;
    el('player-shell').hidden = false;
    el('coverage-line').hidden = true;
    el('result-plane-label').textContent = planeName.toUpperCase() + ' · LIVE PREVIEW';
    el('result-heading').textContent = 'Computing flight…';
    el('res-distance').textContent = '—';
    el('res-time').textContent = Number.isFinite(simTimeS) ? simTimeS.toFixed(1) + ' s' : '0.0 s';
    el('res-contact').textContent = 'In air';
    el('live-badge').hidden = false;
    el('live-badge-text').textContent =
      'Computing live… · ' + (Number.isFinite(simTimeS) ? simTimeS.toFixed(1) : '0.0') + ' s';
    const outsideFrac = Number(liveOutsideFraction);
    const showHint =
      Number.isFinite(outsideFrac) && outsideFrac > 0.5 && Number.isFinite(simTimeS) && simTimeS >= 0.5;
    el('live-coverage-hint').hidden = !showHint;
    el('export-card').hidden = true;
    el('result-meta').replaceChildren();
  }

  function isUncoveredResult(res) {
    return Boolean(
      res &&
        (res.uncovered === true ||
          res.track_reliable === false ||
          (res.coverage && res.coverage.covered === false))
    );
  }

  function showUncoveredResult(res) {
    el('live-badge').hidden = true;
    el('live-coverage-hint').hidden = true;
    el('result-header').hidden = true;
    el('player-shell').hidden = true;
    el('coverage-line').hidden = true;
    el('result-meta').replaceChildren();
    el('export-card').hidden = true;
    state.lastExportText = '';

    const reason =
      (res.coverage && res.coverage.reason) ||
      'This flight spent most of its time outside the gliding regime this model covers.';
    el('uncovered-reason').textContent = reason;
    el('uncovered-panel').hidden = false;
  }

  function populateResultSummary(job, planeName) {
    const res = job.result;
    el('live-badge').hidden = true;
    el('live-coverage-hint').hidden = true;
    el('uncovered-panel').hidden = true;
    el('result-header').hidden = false;
    el('player-shell').hidden = false;
    el('result-plane-label').textContent = planeName.toUpperCase() + ' · PREVIEW THROW';
    el('result-heading').textContent = res.contact ? 'Landed cleanly' : 'Flight finished';

    el('res-distance').textContent = Number.isFinite(res.distance_m)
      ? res.distance_m.toFixed(2) + ' m'
      : '—';
    el('res-time').textContent = Number.isFinite(res.flight_time_s)
      ? res.flight_time_s.toFixed(2) + ' s'
      : '—';
    el('res-contact').textContent = res.contact ? 'Confirmed' : 'Not confirmed';

    const covLine = el('coverage-line');
    const outFrac = res.coverage && Number(res.coverage.outside_fraction);
    if (Number.isFinite(outFrac) && outFrac > 0) {
      const pct = Math.round(outFrac * 100);
      covLine.textContent =
        pct > 0
          ? "Within the model's covered range (" + pct + '% outside)'
          : "Within the model's covered range";
    } else {
      covLine.textContent = "Within the model's covered range";
    }
    covLine.hidden = false;

    const metaParts = [];
    if (res.evaluator && res.evaluator.draw) {
      metaParts.push('Draw: ' + res.evaluator.draw);
    }
    if (res.evaluator && res.evaluator.kit_sha256) {
      metaParts.push('Kit SHA-256: ' + res.evaluator.kit_sha256.slice(0, 12) + '…');
    }
    if (res.design_sha256) {
      metaParts.push('Design SHA-256: ' + res.design_sha256.slice(0, 12) + '…');
    }
    if (Number.isFinite(job.elapsed_s)) {
      metaParts.push('Computed in ' + job.elapsed_s.toFixed(1) + ' s');
    }
    const metaEl = el('result-meta');
    metaEl.replaceChildren();
    metaParts.forEach((part) => {
      const span = document.createElement('span');
      span.className = 'mono';
      span.textContent = part;
      metaEl.appendChild(span);
    });

    state.lastExportText = res.export_text || '';
    el('export-text-pre').textContent = state.lastExportText || '(No export text returned.)';
    el('copy-agent-btn').disabled = !state.lastExportText;
    el('copy-agent-status').textContent = '';
    el('export-card').hidden = !state.lastExportText;
  }

  function renderResult(job, fromLive) {
    const res = job.result;
    if (!res) {
      setError('The simulator finished without returning a result. Please try again.');
      return;
    }

    const section = el('step-result');
    if (isUncoveredResult(res)) {
      if (state.player && state.player.stopLive) state.player.stopLive();
      else if (state.player && state.player.pause) state.player.pause();
      showUncoveredResult(res);
      section.hidden = false;
      section.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }

    const ex = currentExample();
    const planeName = (ex && ex.name) || (res.design && res.design.name) || 'Paper Airplane';
    populateResultSummary(job, planeName);

    section.hidden = false;

    ensurePlayerLoaded()
      .then((player) => {
        if (fromLive && player.isLive && player.isLive()) {
          player.finishLive(res.track, {
            name: planeName,
            speed: state.params.speed_m_s,
            distance_m: res.distance_m,
          });
        } else {
          // Instant / cached / non-live result: stay paused at t = 0 with Play overlay.
          player.loadTrack(res.track, {
            name: planeName,
            speed: state.params.speed_m_s,
            distance_m: res.distance_m,
          });
          section.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      })
      .catch((err) => {
        setError('Could not load the 3D viewer. Please reload the page and try again.');
        console.error(err);
      });
  }

  function handleLiveUpdate(job) {
    const ex = currentExample();
    const planeName = (ex && ex.name) || 'Paper Airplane';
    const live = job.live;
    const hasSamples = live && Array.isArray(live.t) && live.t.length > 0;

    if (job.live_static) {
      state.liveStatic = job.live_static;
      state.liveNeedStatic = false;
    }

    if (!state.liveActive) {
      if (!state.liveStatic) {
        if (hasSamples) state.liveNeedStatic = true;
        return false;
      }
      if (!hasSamples) return false;

      const section = el('step-result');
      section.hidden = false;
      el('uncovered-panel').hidden = true;
      el('result-header').hidden = false;
      el('player-shell').hidden = false;
      if (!state.player) {
        ensurePlayerLoaded().catch(() => {});
        return false;
      }
      const started = state.player.beginLive(state.liveStatic, live, {
        name: planeName,
        speed: state.params.speed_m_s,
      });
      if (!started) return false;

      state.liveActive = true;
      const startIdx = Number.isFinite(live.start) ? live.start : 0;
      state.liveSampleCount = startIdx + live.t.length;
      el('progress-card').hidden = true;
      updateLiveHeader(
        planeName,
        Number.isFinite(job.sim_time_s) ? job.sim_time_s : live.t.at(-1),
        job.live_outside_fraction
      );
      section.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return true;
    }

    if (hasSamples) {
      state.player.appendLive(live);
      const startIdx = Number.isFinite(live.start) ? live.start : state.liveSampleCount;
      state.liveSampleCount = Math.max(state.liveSampleCount, startIdx + live.t.length);
    }
    const simS = Number.isFinite(job.sim_time_s)
      ? job.sim_time_s
      : hasSamples
        ? live.t.at(-1)
        : state.progressSimTimeS;
    updateLiveHeader(planeName, simS, job.live_outside_fraction);
    return true;
  }

  async function pollJob(jobId) {
    if (state.jobId !== jobId) return;

    if (Date.now() - state.pollStartedAt > CLIENT_TIMEOUT_MS) {
      stopPolling();
      el('progress-card').hidden = true;
      el('live-badge').hidden = true;
      setError('This flight took too long and timed out. Try again or adjust the throw angle.');
      return;
    }

    try {
      const qs = new URLSearchParams();
      qs.set('since', String(state.liveSampleCount));
      if (state.liveNeedStatic) qs.set('static', '1');
      const res = await apiRequest(
        'GET',
        '/api/jobs/' + encodeURIComponent(jobId) + '?' + qs.toString()
      );
      if (state.jobId !== jobId) return;

      if (!res.ok) {
        let msg = 'Could not check flight status (HTTP ' + res.status + ').';
        try {
          const data = await res.json();
          if (data && data.detail) msg = data.detail;
          else if (data && data.error) msg = data.error;
        } catch (_) {}
        stopPolling();
        el('progress-card').hidden = true;
        el('live-badge').hidden = true;
        setError(msg);
        return;
      }

      const job = await res.json();
      if (state.jobId !== jobId) return;

      if (job.status === 'queued') {
        setProgressUI(job);
        state.pollTimer = setTimeout(() => pollJob(jobId), POLL_INTERVAL_MS);
        return;
      }

      if (job.status === 'running') {
        const usingLive = handleLiveUpdate(job);
        if (!usingLive) {
          setProgressUI(job);
        } else {
          // Keep elapsed/sim clocks fresh without showing the big progress card.
          if (Number.isFinite(job.sim_time_s)) {
            state.progressSimTimeS = Math.max(state.progressSimTimeS, job.sim_time_s);
          }
          stopProgressLoops();
        }
        state.pollTimer = setTimeout(() => pollJob(jobId), LIVE_POLL_INTERVAL_MS);
        return;
      }

      if (job.status === 'done') {
        if (state.liveActive) {
          stopPolling();
          el('progress-card').hidden = true;
          renderResult(job, true);
        } else {
          finishProgressAndReveal(job);
        }
        return;
      }

      if (job.status === 'failed') {
        stopPolling();
        el('progress-card').hidden = true;
        el('live-badge').hidden = true;
        setError(job.error || 'The flight failed to complete. Try a different throw.');
        return;
      }

      stopPolling();
      el('progress-card').hidden = true;
      el('live-badge').hidden = true;
      setError('Unexpected response status from server: ' + String(job.status));
    } catch (err) {
      if (state.jobId !== jobId) return;
      stopPolling();
      el('progress-card').hidden = true;
      el('live-badge').hidden = true;
      setError(
        'Lost connection while waiting for the flight. Check that the server is running and try again.'
      );
    }
  }

  async function onFly() {
    const ex = currentExample();
    if (!ex || state.isBusy) return;
    if (Date.now() < state.rateLimitUntil) return;

    // Kick off lazy loading of the 3D viewer scripts as soon as the user presses Fly.
    const viewerReady = ensurePlayerLoaded().catch((err) => { console.error(err); return null; });

    if (isDefaultParams(ex, state.params)) {
      setError('');
      resetProgressState();
      state.liveActive = false;
      state.liveStatic = null;
      state.liveSampleCount = 0;
      state.liveNeedStatic = false;
      el('live-badge').hidden = true;
      el('live-coverage-hint').hidden = true;
      el('progress-card').hidden = true;
      el('uncovered-panel').hidden = true;
      el('coverage-line').hidden = true;
      if (state.player && state.player.stopLive) state.player.stopLive();
      else if (state.player && state.player.pause) state.player.pause();
      const cached = await tryLoadDefaultThrow(ex);
      if (cached && cached.result) {
        await viewerReady;
        renderResult({ status: 'done', cached: true, result: cached.result }, false);
        return;
      }
    }

    if (!state.backendReady) {
      setError('');
      setHealthBanner('waking', 'Waking up the simulator… this can take up to a minute.');
      const ok = await checkBackendHealth(true, true);
      if (!ok) return;
    }

    setError('');
    resetProgressState();
    state.liveActive = false;
    state.liveStatic = null;
    state.liveSampleCount = 0;
    state.liveNeedStatic = false;
    el('live-badge').hidden = true;
    el('live-coverage-hint').hidden = true;
    el('step-result').hidden = true;
    el('uncovered-panel').hidden = true;
    el('coverage-line').hidden = true;
    if (state.player && state.player.stopLive) state.player.stopLive();
    else if (state.player && state.player.pause) state.player.pause();
    state.isBusy = true;
    state.pollStartedAt = Date.now();
    updateFlyButtonState();
    setProgressUI({ status: 'queued', queue_position: 0, sim_time_s: 0, elapsed_s: 0 });

    const quantisedParams = {};
    (ex.params || []).forEach((p) => {
      quantisedParams[p.key] = quantiseParam(state.params[p.key], p);
      state.params[p.key] = quantisedParams[p.key];
    });
    const payload = {
      example: ex.id,
      params: quantisedParams,
    };

    try {
      const res = await apiRequest('POST', '/api/jobs', payload);
      let data = null;
      try {
        data = await res.json();
      } catch (_) {}

      if (res.status === 503) {
        stopPolling();
        el('progress-card').hidden = true;
        const retryAfter =
          (data && Number(data.retry_after_s)) ||
          Number(res.headers.get('Retry-After')) ||
          10;
        startRateLimitCountdown(retryAfter, 'queue_full');
        return;
      }

      if (res.status === 429) {
        stopPolling();
        el('progress-card').hidden = true;
        const kind = data && data.error === 'busy' ? 'busy' : 'rate_limited';
        const retryAfter =
          (data && Number(data.retry_after_s)) ||
          Number(res.headers.get('Retry-After')) ||
          (kind === 'busy' ? 2 : 5);
        startRateLimitCountdown(retryAfter, kind);
        return;
      }

      if (res.status === 400) {
        stopPolling();
        el('progress-card').hidden = true;
        setError(
          (data && (data.detail || data.error)) ||
            'One of the throw values is out of range. Reset to reference and try again.'
        );
        return;
      }

      if (!res.ok || !data || !data.job_id) {
        stopPolling();
        el('progress-card').hidden = true;
        setError(
          (data && (data.detail || data.error)) ||
            'Could not start the flight (HTTP ' + res.status + '). Please try again.'
        );
        return;
      }

      state.jobId = data.job_id;
      const queued = (data.queue_position || 0) > 0;
      setProgressUI({
        status: queued ? 'queued' : 'running',
        queue_position: data.queue_position || 0,
        progress: 0,
        sim_time_s: 0,
        elapsed_s: 0,
      });
      state.pollTimer = setTimeout(
        () => pollJob(state.jobId),
        queued ? POLL_INTERVAL_MS : LIVE_POLL_INTERVAL_MS
      );
    } catch (err) {
      stopPolling();
      el('progress-card').hidden = true;
      setError('Could not reach the simulator backend. Is the server running?');
    }
  }

  async function copyText(text, statusEl, buttonEl, idleLabel) {
    if (!text) return;
    let ok = false;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        ok = true;
      }
    } catch (_) {}

    if (!ok) {
      try {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        document.body.appendChild(ta);
        ta.select();
        ok = document.execCommand('copy');
        ta.remove();
      } catch (_) {}
    }

    if (ok) {
      statusEl.textContent = 'Copied to clipboard!';
      statusEl.classList.remove('is-error');
      buttonEl.textContent = 'Copied!';
      setTimeout(() => {
        buttonEl.textContent = idleLabel;
        if (statusEl.textContent === 'Copied to clipboard!') statusEl.textContent = '';
      }, 2400);
    } else {
      statusEl.textContent = 'Copy blocked — open the preview below and copy manually.';
      statusEl.classList.add('is-error');
    }
  }

  function setHealthBanner(mode, text) {
    const banner = el('health-banner');
    const spinner = el('health-spinner');
    const txt = el('health-text');
    const retry = el('health-retry-btn');
    if (mode === 'hidden') {
      banner.hidden = true;
      banner.classList.remove('is-unavailable');
      return;
    }
    banner.hidden = false;
    txt.textContent = text;
    if (mode === 'waking') {
      banner.classList.remove('is-unavailable');
      spinner.hidden = false;
      retry.hidden = true;
    } else if (mode === 'unavailable') {
      banner.classList.add('is-unavailable');
      spinner.hidden = true;
      retry.hidden = false;
    }
  }

  async function refreshExamplesFromApi() {
    try {
      const res = await apiRequest('GET', '/api/examples');
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      if (!Array.isArray(data) || !data.length) throw new Error('No examples returned.');
      const prevId = state.selectedId;
      const prevParams = { ...state.params };
      state.examples = data;
      showNotice('', false);
      renderExamples();
      const targetId = data.some((x) => x.id === prevId) ? prevId : data[0].id;
      selectExample(targetId, false);
      if (targetId === prevId) {
        const ex = currentExample();
        if (ex && Array.isArray(ex.params)) {
          ex.params.forEach((p) => {
            if (prevParams[p.key] !== undefined && Number.isFinite(Number(prevParams[p.key]))) {
              state.params[p.key] = Math.max(Number(p.min), Math.min(Number(p.max), Number(prevParams[p.key])));
            }
          });
          renderSliders(ex);
        }
      }
    } catch (_) {
      // Keep bundled static examples if refresh fails temporarily.
    }
  }

  async function checkBackendHealth(isManualRetry, showBannerOnFail) {
    if (state.healthTimer) {
      clearTimeout(state.healthTimer);
      state.healthTimer = null;
    }
    if (isManualRetry || !state.healthStartedAt) {
      state.healthStartedAt = Date.now();
      state.healthAttempt = 0;
    }
    const ctrl = typeof AbortController === 'function' ? new AbortController() : null;
    const timeoutId = ctrl ? setTimeout(() => ctrl.abort(), HEALTH_TIMEOUT_MS) : null;
    try {
      const res = await apiRequest('GET', '/api/health', undefined, ctrl ? { signal: ctrl.signal } : undefined);
      if (timeoutId) clearTimeout(timeoutId);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      if (!data || data.ok === false) throw new Error('unhealthy');
      if (Number.isFinite(Number(data.workers)) && Number(data.workers) > 0) {
        state.workers = Number(data.workers);
      }
      state.backendReady = true;
      setHealthBanner('hidden', '');
      updateFlyButtonState();
      await refreshExamplesFromApi();
      return true;
    } catch (_) {
      if (timeoutId) clearTimeout(timeoutId);
    }

    state.backendReady = false;
    updateFlyButtonState();
    const elapsedMs = Date.now() - state.healthStartedAt;
    if (showBannerOnFail === false) {
      return false;
    }
    if (elapsedMs >= HEALTH_MAX_WAIT_MS) {
      setHealthBanner('unavailable', 'The simulator is unavailable right now. Please try again later.');
      return false;
    }

    setHealthBanner('waking', 'Waking up the simulator… this can take up to a minute.');
    const delay = HEALTH_BACKOFF_MS[Math.min(state.healthAttempt, HEALTH_BACKOFF_MS.length - 1)];
    state.healthAttempt++;
    state.healthTimer = setTimeout(() => checkBackendHealth(false, true), Math.min(delay, Math.max(500, HEALTH_MAX_WAIT_MS - elapsedMs)));
    return false;
  }

  function loadInitialExamples() {
    state.examples = STATIC_EXAMPLES.slice();
    showNotice('', false);
    renderExamples();
    selectExample(state.examples[0].id, false);
    updateFlyButtonState();
  }

  async function loadTop5() {
    const host = el('top5-list');
    if (!host) return;
    try {
      const res = await fetch('play-top5.json');
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const items = await res.json();
      if (!Array.isArray(items) || !items.length) throw new Error('Empty');
      host.replaceChildren();
      items.slice(0, 5).forEach((r, i) => {
        const a = document.createElement('a');
        a.className = 'top5-row';
        a.href = 'flight.html?run=' + encodeURIComponent(r.key) + '&trial=0&from=rank';
        const rank = document.createElement('span');
        rank.className = 'top5-rank';
        rank.textContent = String(i + 1).padStart(2, '0');
        const img = document.createElement('img');
        img.src = 'covers/' + r.cover + '.svg';
        img.alt = '';
        img.loading = 'lazy';
        const name = document.createElement('span');
        name.className = 'top5-name';
        name.textContent = r.name;
        const meta = document.createElement('span');
        meta.className = 'top5-meta';
        meta.textContent = r.speed + ' m/s · ' + r.elevation + '° / ' + r.pitch + '°';
        const score = document.createElement('span');
        score.className = 'top5-score';
        score.textContent = Number(r.score).toFixed(2) + ' m';
        a.append(rank, img, name, meta, score);
        host.appendChild(a);
      });
    } catch (_) {
      host.innerHTML = '<p class="top5-loading">Open the <a href="board.html#rank">full leaderboard</a> to see covered flights.</p>';
    }
  }

  function init() {
    el('agent-prompt-pre').textContent = ADVANCED_AGENT_PROMPT;

    el('fly-btn').addEventListener('click', onFly);
    el('health-retry-btn').addEventListener('click', () => {
      setHealthBanner('waking', 'Waking up the simulator… this can take up to a minute.');
      checkBackendHealth(true, true);
    });

    el('reset-params').addEventListener('click', () => {
      const ex = currentExample();
      if (!ex) return;
      (ex.params || []).forEach((p) => {
        state.params[p.key] = Number(p.default);
      });
      renderSliders(ex);
      setError('');
    });

    const onCancel = () => {
      stopPolling();
      state.liveActive = false;
      el('progress-card').hidden = true;
      el('live-badge').hidden = true;
      el('live-coverage-hint').hidden = true;
      if (state.player && state.player.stopLive) state.player.stopLive();
      else if (state.player && state.player.pause) state.player.pause();
      setError('Stopped waiting for that flight. You can adjust sliders and fly again.');
    };
    el('cancel-poll-btn').addEventListener('click', onCancel);
    el('live-cancel-btn').addEventListener('click', onCancel);

    el('copy-agent-btn').addEventListener('click', () => {
      copyText(
        state.lastExportText,
        el('copy-agent-status'),
        el('copy-agent-btn'),
        'Copy for your agent'
      );
    });

    el('copy-prompt-btn').addEventListener('click', () => {
      copyText(
        ADVANCED_AGENT_PROMPT,
        el('copy-prompt-status'),
        el('copy-prompt-btn'),
        'Copy example prompt'
      );
    });

    const step2Btn = el('step2-copy-btn');
    if (step2Btn) {
      step2Btn.addEventListener('click', () => {
        if (state.lastExportText) {
          copyText(state.lastExportText, el('copy-agent-status'), step2Btn, 'Copy for your agent');
        } else {
          const det = el('advanced-details');
          if (det) { det.open = true; det.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
        }
      });
    }
    loadTop5();
    loadInitialExamples();
    // Do not show the waking banner on load; only wake when a non-default throw needs the server.
    if (API_BASE) {
      checkBackendHealth(true, false);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
