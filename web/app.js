/*!
 * Lumen — automated statistical reports
 * Vanilla JavaScript SPA. No frameworks, no build step, no external requests.
 * All API-supplied text is inserted with textContent / DOM nodes (never innerHTML),
 * except for authored, static SVG artwork and icons in this file.
 */
(function () {
  'use strict';

  /* ======================================================================
   *  DOM helpers
   * ==================================================================== */
  function el(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const key of Object.keys(attrs)) {
        const value = attrs[key];
        if (value === null || value === undefined || value === false) continue;
        if (key === 'class') node.className = value;
        else if (key === 'text') node.textContent = String(value);
        else if (key === 'html') node.innerHTML = value; // authored static markup only
        else if (key === 'dataset') Object.assign(node.dataset, value);
        else if (key === 'style') {
          for (const prop of Object.keys(value)) {
            if (prop.startsWith('--')) node.style.setProperty(prop, String(value[prop]));
            else node.style[prop] = String(value[prop]);
          }
        } else if (key.startsWith('on') && typeof value === 'function') {
          node.addEventListener(key.slice(2), value);
        } else if (value === true) node.setAttribute(key, '');
        else node.setAttribute(key, String(value));
      }
    }
    appendKids(node, kids);
    return node;
  }

  function appendKids(node, kids) {
    for (const kid of kids.flat(Infinity)) {
      if (kid === null || kid === undefined || kid === false) continue;
      node.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return node;
  }

  function clear(node) {
    while (node && node.firstChild) node.removeChild(node.firstChild);
    return node;
  }

  function pad2(n) {
    return String(n).padStart(2, '0');
  }

  /* ======================================================================
   *  Icons & authored static artwork
   * ==================================================================== */
  const ICON_PATHS = {
    upload: '<path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M4 16v2.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V16"/>',
    download: '<path d="M12 4v11"/><path d="m7 10 5 5 5-5"/><path d="M4 17v1.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V17"/>',
    arrowRight: '<path d="M4 12h16"/><path d="m13 5 7 7-7 7"/>',
    arrowLeft: '<path d="M20 12H4"/><path d="m11 5-7 7 7 7"/>',
    arrowDown: '<path d="M12 4v16"/><path d="m5 13 7 7 7-7"/>',
    arrowUp: '<path d="M12 20V4"/><path d="m5 11 7-7 7 7"/>',
    chevronDown: '<path d="m6 9 6 6 6-6"/>',
    chevronRight: '<path d="m9 6 6 6-6 6"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    check: '<path d="m5 12.6 4.4 4.4L19 7.4"/>',
    alert: '<path d="M10.3 4.4 2.6 18a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 4.4a2 2 0 0 0-3.4 0Z"/><path d="M12 9.4v4.5"/><path d="M12 17.2h.01"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 7.4h.01"/>',
    file: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/>',
    sheet: '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M3.5 9.5h17M3.5 14.5h17M9.5 9.5v10"/>',
    trash: '<path d="M4 7h16"/><path d="M9 7V4.8A.8.8 0 0 1 9.8 4h4.4a.8.8 0 0 1 .8.8V7"/><path d="m6.5 7 .8 12.1a1.5 1.5 0 0 0 1.5 1.4h6.4a1.5 1.5 0 0 0 1.5-1.4L17.5 7"/><path d="M10 11v5.5M14 11v5.5"/>',
    lock: '<rect x="4" y="10.5" width="16" height="10" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/><path d="M12 14.5v2.5"/>',
    spark: '<path d="M12 3.2c.5 4.7 3.5 7.7 8.2 8.2-4.7.5-7.7 3.5-8.2 8.2-.5-4.7-3.5-7.7-8.2-8.2 4.7-.5 7.7-3.5 8.2-8.2Z"/>',
    flask: '<path d="M9.5 3.5h5"/><path d="M10.5 3.5v5.2L5.2 18a2 2 0 0 0 1.8 2.9h10a2 2 0 0 0 1.8-2.9l-5.3-9.3V3.5"/><path d="M7.7 14.5h8.6"/>',
    chart: '<path d="M4 20V4"/><path d="M4 20h16"/><rect x="7.5" y="11" width="3" height="6" rx=".8"/><rect x="13" y="7" width="3" height="10" rx=".8"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
    refresh: '<path d="M20 11a8 8 0 0 0-14.5-4.2L4 8.5"/><path d="M4 4v4.5h4.5"/><path d="M4 13a8 8 0 0 0 14.5 4.2L20 15.5"/><path d="M20 20v-4.5h-4.5"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/>',
    zoom: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/><path d="M11 8.5v5M8.5 11h5"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    book: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5V5.5Z"/><path d="M20 18v3H6.5A2.5 2.5 0 0 1 4 18.5"/>',
  };

  function icon(name, size = 18, cls = '') {
    const span = document.createElement('span');
    span.className = 'ico' + (cls ? ' ' + cls : '');
    span.setAttribute('aria-hidden', 'true');
    span.innerHTML =
      '<svg viewBox="0 0 24 24" width="' + size + '" height="' + size +
      '" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' +
      (ICON_PATHS[name] || '') + '</svg>';
    return span;
  }

  function rayPaths(cx, cy, r1, r2, count) {
    let out = '';
    for (let i = 0; i < count; i += 1) {
      const a = (Math.PI * 2 * i) / count;
      const x1 = (cx + Math.cos(a) * r1).toFixed(1);
      const y1 = (cy + Math.sin(a) * r1).toFixed(1);
      const x2 = (cx + Math.cos(a) * r2).toFixed(1);
      const y2 = (cy + Math.sin(a) * r2).toFixed(1);
      out += '<path d="M' + x1 + ' ' + y1 + 'L' + x2 + ' ' + y2 + '"/>';
    }
    return out;
  }

  const ART = {
    heroSun:
      '<svg viewBox="0 0 580 580" fill="none" aria-hidden="true">' +
      '<g stroke="currentColor" stroke-width="1"><circle cx="300" cy="230" r="206" opacity=".2"/><circle cx="300" cy="230" r="158" opacity=".28"/><circle cx="300" cy="230" r="110" opacity=".36"/></g>' +
      '<g stroke="#E26449" stroke-width="1.6" stroke-linecap="round" opacity=".42">' + rayPaths(300, 230, 120, 198, 16) + '</g>' +
      '<circle cx="300" cy="230" r="46" fill="#C99534" opacity=".16"/><circle cx="300" cy="230" r="24" fill="#E26449" opacity=".26"/>' +
      '</svg>',
    roundel:
      '<svg viewBox="0 0 120 120" fill="none" aria-hidden="true">' +
      '<defs><path id="roundelArc" d="M 60,60 m -43,0 a 43,43 0 1,1 86,0 a 43,43 0 1,1 -86,0"/></defs>' +
      '<circle cx="60" cy="60" r="58" fill="#F7F3EC" stroke="rgba(20,33,61,.18)"/>' +
      '<g class="spin"><text font-family="Manrope, Segoe UI, sans-serif" font-size="8.2" font-weight="700" letter-spacing="1.7" fill="#14213D"><textPath href="#roundelArc" startOffset="0">PROCESSED LOCALLY · PRIVATE BY DESIGN · </textPath></text></g>' +
      '<g stroke="#E26449" stroke-width="2.4" stroke-linecap="round">' + rayPaths(60, 60, 8.5, 17, 8) + '</g>' +
      '<circle cx="60" cy="60" r="4.2" fill="#C99534"/>' +
      '</svg>',
    methodSun:
      '<svg viewBox="0 0 540 540" fill="none" aria-hidden="true">' +
      '<g stroke="currentColor" stroke-width="1.1"><circle cx="270" cy="270" r="212" opacity=".3"/><circle cx="270" cy="270" r="162" opacity=".4"/><circle cx="270" cy="270" r="114" opacity=".5"/></g>' +
      '<g stroke="currentColor" stroke-width="1.5" stroke-linecap="round" opacity=".5">' + rayPaths(270, 270, 122, 226, 24) + '</g>' +
      '<circle cx="270" cy="270" r="34" fill="#E26449" opacity=".22"/>' +
      '</svg>',
    mastheadSun:
      '<svg viewBox="0 0 460 460" fill="none" aria-hidden="true">' +
      '<g stroke="currentColor" stroke-width="1.1"><circle cx="300" cy="170" r="200" opacity=".26"/><circle cx="300" cy="170" r="146" opacity=".34"/><circle cx="300" cy="170" r="94" opacity=".42"/></g>' +
      '<g stroke="#E26449" stroke-width="1.6" stroke-linecap="round" opacity=".5">' + rayPaths(300, 170, 100, 200, 16) + '</g>' +
      '<circle cx="300" cy="170" r="24" fill="#E26449" opacity=".3"/>' +
      '</svg>',
    planArt:
      '<div class="art-paper"><div class="plan-rows">' +
      '<div class="plan-row"><span class="plan-role role-outcome">Outcome</span><span class="plan-val">Systolic BP <small>· numeric</small></span></div>' +
      '<div class="plan-row"><span class="plan-role role-group">Group</span><span class="plan-val">Treatment <small>· Drug vs Placebo</small></span></div>' +
      '<div class="plan-row"><span class="plan-role role-test">Test</span><span class="plan-val">Welch\'s t-test <small>· two-sided</small></span></div>' +
      '</div>' +
      '<div class="plan-foot"><span class="ok"><svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12.6 4.4 4.4L19 7.4"/></svg>Planned locally</span><span>Validated against your table</span></div>' +
      '</div>',
    chartArt:
      '<div class="art-chart">' +
      '<svg viewBox="0 0 320 100" fill="none" aria-hidden="true">' +
      '<path d="M8 90h304" stroke="#14213D" stroke-opacity=".18"/>' +
      '<path d="M8 40h304" stroke="#E26449" stroke-opacity=".45" stroke-dasharray="3 5"/>' +
      '<rect x="34" y="54" width="30" height="36" rx="3" fill="#C99534" fill-opacity=".75"/>' +
      '<rect x="92" y="32" width="30" height="58" rx="3" fill="#0F7C7A" fill-opacity=".85"/>' +
      '<rect x="150" y="46" width="30" height="44" rx="3" fill="#E26449" fill-opacity=".8"/>' +
      '<rect x="208" y="18" width="30" height="72" rx="3" fill="#0F7C7A" fill-opacity=".85"/>' +
      '<rect x="266" y="62" width="30" height="28" rx="3" fill="#C99534" fill-opacity=".7"/>' +
      '<circle cx="107" cy="32" r="3.5" fill="#FBFAF6" stroke="#0F7C7A" stroke-width="2"/>' +
      '<circle cx="223" cy="18" r="3.5" fill="#FBFAF6" stroke="#0F7C7A" stroke-width="2"/>' +
      '</svg>' +
      '<div class="art-chart-cap"><span>FIG. 02 — Between-group comparison</span><span>Two-sided · n = 178</span></div>' +
      '</div>',
    pdfArt:
      '<div class="art-pdf">' +
      '<div class="pdf-sheet" aria-hidden="true">' +
      '<div class="pdf-line dark"></div><div class="pdf-line coral"></div><div class="pdf-line" style="width:86%"></div><div class="pdf-line" style="width:70%"></div>' +
      '<div class="pdf-bars"><span style="height:48%"></span><span style="height:72%"></span><span style="height:38%"></span><span style="height:92%"></span><span style="height:58%"></span></div>' +
      '</div>' +
      '<div class="pdf-caption"><strong>Board-ready in a click</strong><span>The full report — typeset, paginated, and saved right here on this machine.</span></div>' +
      '</div>',
  };

  /* ======================================================================
   *  Formatting helpers
   * ==================================================================== */
  const NF_INT = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
  const DATE_FMT = {
    short: new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' }),
    long: new Intl.DateTimeFormat('en-US', { month: 'long', day: 'numeric', year: 'numeric' }),
    full: new Intl.DateTimeFormat('en-US', { month: 'long', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit' }),
  };

  function isTrueNumber(value) {
    return value !== null && value !== undefined && value !== '' && typeof value !== 'boolean' && Number.isFinite(Number(value));
  }

  function num(value, digits = 2) {
    if (!isTrueNumber(value)) return '—';
    const n = Number(value);
    if (n === 0) return '0';
    const abs = Math.abs(n);
    let formatted;
    if (abs < 0.01) {
      formatted = Number(n.toPrecision(2)).toString();
      if (/e/i.test(formatted)) formatted = n.toFixed(5).replace(/0+$/, '').replace(/\.$/, '');
      if (formatted === '0' || formatted === '-0') formatted = abs < 0.005 ? '0' : (n < 0 ? '-0.01' : '0.01');
    } else {
      formatted = new Intl.NumberFormat('en-US', { maximumFractionDigits: digits }).format(n);
    }
    return formatted.replace('-', '\u2212');
  }

  function int(value) {
    if (!isTrueNumber(value)) return '—';
    return NF_INT.format(Math.round(Number(value)));
  }

  function pct(value, digits = 1) {
    if (!isTrueNumber(value)) return '—';
    return num(value, digits) + '%';
  }

  // Fixed-decimal number with thousands separators and a true minus sign.
  function fixedNum(value, digits = 3) {
    if (!isTrueNumber(value)) return '—';
    const n = Number(value);
    if (!Number.isFinite(n)) return '—';
    const parts = Math.abs(n).toFixed(digits).split('.');
    const whole = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    const body = parts.length > 1 ? whole + '.' + parts[1] : whole;
    const isZero = Number(Math.abs(n).toFixed(digits)) === 0;
    return (n < 0 && !isZero ? '\u2212' : '') + body;
  }

  // Mirrors the model-report formatter: percent = fraction, percent_plain = already a %.
  function formatMetricValue(value, format) {
    if (!isTrueNumber(value)) return '—';
    const n = Number(value);
    if (!Number.isFinite(n)) return '—';
    if (format === 'percent') return fixedNum(n * 100, 1) + '%';
    if (format === 'percent_plain') return fixedNum(n, 1) + '%';
    if (format === 'decimal3') return fixedNum(n, 3);
    if (format === 'number') {
      const abs = Math.abs(n);
      if (abs >= 1000) return fixedNum(n, 0);
      if (abs >= 10) return fixedNum(n, 2);
      return fixedNum(n, 3);
    }
    return fixedNum(n, 3);
  }

  function fmtBytes(bytes) {
    if (!isTrueNumber(bytes)) return '—';
    const n = Number(bytes);
    if (n < 1024) return int(n) + ' B';
    if (n < 1024 * 1024) return num(n / 1024, 1) + ' KB';
    return num(n / (1024 * 1024), 1) + ' MB';
  }

  function parseDateValue(value) {
    if (value === null || value === undefined || value === '') return null;
    if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
    const s = String(value);
    const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}(?:\.\d+)?))?)?/.exec(s);
    if (m) {
      const hasZone = /([zZ]|[+-]\d{2}:?\d{2})$/.test(s);
      if (m[4] !== undefined && hasZone) {
        const zoned = new Date(s);
        return Number.isNaN(zoned.getTime()) ? null : zoned;
      }
      const d = m[4] !== undefined
        ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4]), Number(m[5]), Number(m[6] || 0))
        : new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
      return Number.isNaN(d.getTime()) ? null : d;
    }
    const fallback = new Date(s);
    return Number.isNaN(fallback.getTime()) ? null : fallback;
  }

  function fmtDate(value, style = 'short') {
    if (value === null || value === undefined || value === '') return '—';
    const d = parseDateValue(value);
    if (!d) return String(value);
    return (DATE_FMT[style] || DATE_FMT.short).format(d);
  }

  function pValueText(p) {
    if (!isTrueNumber(p)) return '—';
    const n = Number(p);
    if (n < 0.001) return '< 0.001';
    if (n > 0.999) return '> 0.999';
    return n.toFixed(3);
  }

  function fmtP(p, symbol = 'p') {
    if (!isTrueNumber(p)) return symbol + ' = —';
    const n = Number(p);
    if (n < 0.001) return symbol + ' < 0.001';
    if (n > 0.999) return symbol + ' > 0.999';
    return symbol + ' = ' + n.toFixed(3);
  }

  function fmtLatency(ms) {
    if (!isTrueNumber(ms)) return null;
    const n = Number(ms);
    if (n < 1000) return Math.round(n) + ' ms';
    return num(n / 1000, 1) + ' s';
  }

  function alphaPct(alpha) {
    const a = isTrueNumber(alpha) ? Number(alpha) : 0.05;
    return num(a * 100, 2).replace(/\.0+$/, '');
  }

  function plural(count, one, many) {
    return Number(count) === 1 ? one : (many || one + 's');
  }

  function str(value, fallback = '') {
    if (value === null || value === undefined) return fallback;
    return String(value);
  }

  function nonEmpty(value) {
    return typeof value === 'string' && value.trim().length > 0;
  }

  function arr(value) {
    return Array.isArray(value) ? value : [];
  }

  function obj(value) {
    return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
  }

  function safeLocalUrl(url) {
    if (typeof url !== 'string') return null;
    const trimmed = url.trim();
    if (!trimmed || /[\s\\]/.test(trimmed)) return null;
    if (trimmed.startsWith('//')) return null;
    if (trimmed.startsWith('/') || trimmed.startsWith('#/')) return trimmed;
    return null;
  }

  const TEST_NAMES = {
    welch_t: "Welch's t-test",
    student_t: "Student's t-test",
    mann_whitney: 'Mann–Whitney U test',
    anova: 'One-way ANOVA',
    kruskal_wallis: 'Kruskal–Wallis test',
    chi_square: 'Chi-square test of independence',
    fisher_exact: "Fisher's exact test",
    pearson: 'Pearson correlation',
    spearman: 'Spearman rank correlation',
  };
  const KIND_NAMES = { group: 'Group comparison', association: 'Association', correlation: 'Correlation' };
  const COLUMN_KIND_NAMES = { numeric: 'Numeric', categorical: 'Categorical', datetime: 'Date / time', date: 'Date / time', text: 'Text', boolean: 'Boolean' };
  const TASK_LABELS = { classification: 'Classification', regression: 'Regression' };
  const TASK_SOURCE_LABELS = { ai: 'AI-detected', user: 'Your choice', heuristic: 'Rules heuristic' };
  const MODELS_SOURCE_LABELS = { ai: 'Local model', 'ai+fallback': 'Model + rules fallback', rules: 'Rules shortlist' };

  function taskLabel(task) {
    return TASK_LABELS[str(task).toLowerCase()] || (nonEmpty(task) ? str(task) : '');
  }

  function taskSourceLabel(source) {
    return TASK_SOURCE_LABELS[str(source).toLowerCase()] || (nonEmpty(source) ? str(source) : 'Not recorded');
  }

  function modelsSourceLabel(source) {
    return MODELS_SOURCE_LABELS[str(source).toLowerCase()] || (nonEmpty(source) ? str(source) : 'Not recorded');
  }

  function plannerSourceLabel(source) {
    const s = str(source).toLowerCase();
    if (s === 'ollama') return 'Local model';
    if (s === 'ollama+fallback') return 'Local model + rules fallback';
    if (s === 'rules') return 'Rules fallback';
    return nonEmpty(source) ? str(source) : 'Rules fallback';
  }

  function mlKindLabel(kind) {
    return COLUMN_KIND_NAMES[str(kind).toLowerCase()] || (nonEmpty(kind) ? str(kind) : 'Column');
  }

  /* ---------- Predictive modelling: options helpers -------------------------- */
  function mlOptionsShape(data) {
    const o = obj(data);
    const columns = arr(o.columns)
      .filter((c) => c && typeof c === 'object' && nonEmpty(c.name))
      .map((c) => Object.assign({}, c, {
        eligible_tasks: arr(c.eligible_tasks).filter((t) => t === 'classification' || t === 'regression'),
        classes: arr(c.classes),
      }));
    return {
      rows: o.rows,
      columns,
      ml_ready: o.ml_ready === true,
      suggested_target: nonEmpty(o.suggested_target) ? o.suggested_target : '',
      suggested_task: nonEmpty(o.suggested_task) ? o.suggested_task : '',
      notes: arr(o.notes).filter(nonEmpty),
    };
  }

  function mlEligibleColumns(options) {
    return arr(obj(options).columns)
      .filter((c) => c.eligible !== false && arr(c.eligible_tasks).length > 0)
      .slice()
      .sort((a, b) => {
        const ra = isTrueNumber(a.suggestion_rank) ? Number(a.suggestion_rank) : Number.MAX_SAFE_INTEGER;
        const rb = isTrueNumber(b.suggestion_rank) ? Number(b.suggestion_rank) : Number.MAX_SAFE_INTEGER;
        return ra - rb;
      });
  }

  function mlColumnFor(options, name) {
    if (!nonEmpty(name)) return null;
    return arr(obj(options).columns).find((c) => c.name === name) || null;
  }

  function mlRecommendedTask(col) {
    if (!col) return null;
    const eligible = arr(col.eligible_tasks);
    if (eligible.length === 1) return eligible[0];
    if (eligible.includes('classification') && eligible.includes('regression')) {
      return str(col.kind).toLowerCase() === 'numeric' ? 'regression' : 'classification';
    }
    return eligible[0] || null;
  }

  function mlDefaultSelection(options) {
    const eligible = mlEligibleColumns(options);
    const suggested = mlColumnFor(options, options.suggested_target);
    const col = suggested && eligible.includes(suggested) ? suggested : (eligible[0] || null);
    return { target: col ? col.name : '', task: 'auto', positiveClass: '' };
  }

  function mlPositiveClassRelevant(col, task) {
    if (!col) return false;
    const effective = task === 'auto' ? mlRecommendedTask(col) : task;
    return effective === 'classification' && arr(col.eligible_tasks).includes('classification') && arr(col.classes).length === 2;
  }

  function mlNormalizeSelection(options, selection) {
    const s = obj(selection);
    const eligible = mlEligibleColumns(options);
    let col = mlColumnFor(options, s.target);
    if (col && !eligible.includes(col)) col = null;
    if (!col) col = eligible[0] || null;
    let task = str(s.task, 'auto');
    if (task !== 'auto' && (!col || !arr(col.eligible_tasks).includes(task))) task = 'auto';
    let positiveClass = str(s.positiveClass);
    if (!mlPositiveClassRelevant(col, task) || !arr(col.classes).includes(positiveClass)) positiveClass = '';
    return { target: col ? col.name : '', task, positiveClass };
  }

  function mlInfoCopy(task) {
    const scope = 'The target is predicted from the remaining columns, and final scores are measured on a held-out test set.';
    if (task === 'classification') {
      return 'Lumen compares classifiers by cross-validated ROC AUC, then reports accuracy, ROC AUC, F1 and a confusion matrix. ' + scope;
    }
    if (task === 'regression') {
      return 'Lumen compares regressors by cross-validated R², then reports R², RMSE, MAE, predicted-vs-actual and residual plots. ' + scope;
    }
    return 'Lumen compares classifiers by cross-validated ROC AUC or regressors by cross-validated R², depending on the target, then reports held-out test metrics. ' + scope;
  }

  function mlNotesList(notes, cls = '') {
    return el('ul', { class: 'ml-notes' + (cls ? ' ' + cls : '') },
      arr(notes).filter(nonEmpty).map((note) => el('li', {}, icon('info', 13), el('span', { text: note })))
    );
  }

  function mlColumnOptionText(col) {
    const label = nonEmpty(col.label) ? col.label : str(col.name);
    const rawDiffers = nonEmpty(col.name) && label.toLowerCase() !== str(col.name).toLowerCase();
    return rawDiffers ? label + ' (' + col.name + ')' : label;
  }

  // Shared target/task/positive-class chooser, used on the home card and in report training forms.
  function buildMlChooser(prefix, options, selection, onChange, opts = {}) {
    const sel = mlNormalizeSelection(options, selection);
    const eligible = mlEligibleColumns(options);
    const col = mlColumnFor(options, sel.target);
    const recommended = mlRecommendedTask(col);
    const effective = sel.task === 'auto' ? recommended : sel.task;
    const ids = {
      target: prefix + '-target',
      task: prefix + '-task',
      positive: prefix + '-positive-class',
      reason: prefix + '-target-reason',
      taskHelp: prefix + '-task-help',
      positiveHelp: prefix + '-positive-help',
      info: prefix + '-info',
    };

    const targetSelect = el('select', {
      class: 'ml-select', id: ids.target, name: 'target', 'aria-describedby': ids.reason,
    });
    if (!eligible.length) targetSelect.append(el('option', { value: '', text: 'No eligible targets' }));
    for (const c of eligible) targetSelect.append(el('option', { value: c.name, text: mlColumnOptionText(c) }));
    targetSelect.value = sel.target;
    targetSelect.addEventListener('change', () => {
      const nextTarget = targetSelect.value;
      const nextCol = mlColumnFor(options, nextTarget);
      const keepTask = sel.task !== 'auto' && nextCol && arr(nextCol.eligible_tasks).includes(sel.task);
      onChange({ target: nextTarget, task: keepTask ? sel.task : 'auto', positiveClass: '' });
    });

    const taskSelect = el('select', {
      class: 'ml-select', id: ids.task, name: 'task', 'aria-describedby': ids.taskHelp + ' ' + ids.info,
    });
    taskSelect.append(el('option', {
      value: 'auto',
      text: 'Auto (recommended) — ' + (taskLabel(recommended) || 'let Lumen decide'),
    }));
    for (const task of arr(col && col.eligible_tasks)) {
      taskSelect.append(el('option', { value: task, text: taskLabel(task) }));
    }
    taskSelect.value = arr(col && col.eligible_tasks).includes(sel.task) ? sel.task : 'auto';
    taskSelect.addEventListener('change', () => {
      const nextTask = taskSelect.value;
      const keepPositive = mlPositiveClassRelevant(col, nextTask) ? sel.positiveClass : '';
      onChange({ target: sel.target, task: nextTask, positiveClass: keepPositive });
    });

    const reason = el('p', { class: 'ml-reason', id: ids.reason },
      col && col.suggested === true ? el('span', { class: 'ml-flag', text: 'Suggested' }) : null,
      el('span', { class: 'ml-kind', text: col ? mlKindLabel(col.kind) : 'Target' }),
      el('span', { text: col && nonEmpty(col.reason) ? col.reason : 'Eligible prediction target.' })
    );

    const taskHelp = el('p', { class: 'field-help ml-help', id: ids.taskHelp, text: recommended
      ? 'Auto uses the recommended task for this target: ' + taskLabel(recommended) + '.'
      : 'Auto lets Lumen choose a task the target supports.' });

    const fieldRow = el('div', { class: 'ml-field-row' },
      el('div', { class: 'ml-field' },
        el('label', { class: 'field-label', for: ids.task, text: 'Task' }),
        taskSelect,
        taskHelp
      )
    );

    if (col && mlPositiveClassRelevant(col, sel.task)) {
      const suggestedClass = nonEmpty(col.suggested_positive_class) ? str(col.suggested_positive_class) : '';
      const positiveSelect = el('select', {
        class: 'ml-select', id: ids.positive, name: 'positive_class', 'aria-describedby': ids.positiveHelp,
      });
      positiveSelect.append(el('option', {
        value: '',
        text: suggestedClass ? 'Auto — ' + suggestedClass : 'Auto',
      }));
      for (const cls of arr(col.classes)) positiveSelect.append(el('option', { value: cls, text: str(cls) }));
      positiveSelect.value = arr(col.classes).includes(sel.positiveClass) ? sel.positiveClass : '';
      positiveSelect.addEventListener('change', () => {
        onChange({ target: sel.target, task: sel.task, positiveClass: positiveSelect.value });
      });
      fieldRow.append(el('div', { class: 'ml-field' },
        el('label', { class: 'field-label', for: ids.positive, text: 'Positive class' }),
        positiveSelect,
        el('p', { class: 'field-help ml-help', id: ids.positiveHelp, text: suggestedClass
          ? 'Auto uses the suggested positive class: ' + suggestedClass + '.'
          : 'Choose which class the binary metrics describe.' })
      ));
    }
    fieldRow.classList.toggle('is-single', fieldRow.children.length < 2);

    const info = el('div', { class: 'ml-info', id: ids.info },
      el('span', { class: 'ml-info-icon', 'aria-hidden': 'true' }, icon('info', 15)),
      el('p', { text: mlInfoCopy(effective) })
    );

    const node = el('div', { class: 'ml-form' },
      el('div', { class: 'ml-field' },
        el('label', { class: 'field-label', for: ids.target, text: 'Target' }),
        targetSelect,
        reason
      ),
      fieldRow,
      info,
      opts.showNotes && arr(options.notes).length ? mlNotesList(options.notes) : null
    );
    return node;
  }

  function originInfo(source) {
    const s = str(source).toLowerCase();
    if (s === 'ai' || s === 'ollama' || s === 'llm') return { label: 'AI planned', cls: 'origin-ai' };
    if (s === 'fallback' || s === 'rules' || s === 'rule' || s === 'ollama+fallback') return { label: 'Rule fallback', cls: 'origin-rule' };
    return { label: nonEmpty(source) ? str(source) : 'Planned', cls: 'origin-rule' };
  }

  function originTag(source) {
    const info = originInfo(source);
    return el('span', { class: 'origin-tag ' + info.cls, text: info.label });
  }

  function plannerMode(source) {
    const s = str(source).toLowerCase();
    if (s === 'ollama') return 'Local LLM + validation';
    if (s === 'ollama+fallback') return 'LLM + rules fallback';
    if (s === 'rules') return 'Rules fallback';
    return nonEmpty(source) ? str(source) : 'Rules fallback';
  }

  function plannerModelLabel(report) {
    const model = obj(report && report.model);
    if (model.name) return model.name;
    return 'Rules-based planner';
  }

  function isFallbackModel(report) {
    const model = obj(report && report.model);
    const s = str(model.source || (report && report.plan && report.plan.source)).toLowerCase();
    return Boolean(model.fallback) || (s !== '' && s !== 'ollama') || !model.name;
  }

  function motionOK() {
    return !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function focusMain() {
    const main = document.getElementById('main');
    if (main) {
      try { main.focus({ preventScroll: true }); } catch (e) { /* older browsers */ }
    }
  }

  /* ======================================================================
   *  API
   * ==================================================================== */
  async function fetchJson(url, options = {}, signal) {
    let res;
    try {
      res = await fetch(url, Object.assign({}, options, {
        signal,
        headers: Object.assign({ Accept: 'application/json' }, options.headers || {}),
      }));
    } catch (err) {
      if (err && err.name === 'AbortError') throw err;
      const e = new Error("Couldn't reach the local Lumen service. Make sure it's running on this machine, then try again.");
      e.kind = 'network';
      throw e;
    }
    let data = null;
    const contentType = res.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      try { data = await res.json(); } catch (e) { data = null; }
    }
    if (!res.ok) {
      let detail = '';
      if (data && typeof data.detail === 'string' && data.detail.trim()) detail = data.detail.trim();
      else if (data && data.detail) detail = 'The request was missing fields or used an unsupported format.';
      else if (res.status === 413) detail = 'The file is larger than the upload limit.';
      else if (res.status === 404) detail = 'The requested item could not be found.';
      else if (res.status >= 500) detail = 'The local service hit an unexpected error while processing that. Please try again.';
      else detail = 'The local service responded with an error (HTTP ' + res.status + ').';
      const e = new Error(detail);
      e.status = res.status;
      e.kind = 'http';
      throw e;
    }
    if (data === null) {
      const e = new Error('The local service returned an unexpected response.');
      e.kind = 'bad-response';
      throw e;
    }
    return data;
  }

  /* ======================================================================
   *  Application state
   * ==================================================================== */
  const state = {
    route: { name: 'home', id: null, section: null },
    routeToken: 0,
    pendingSection: null,
    health: null,
    healthStatus: 'loading',
    healthFetchedAt: 0,
    healthLoading: false,
    samples: null,
    samplesStatus: 'idle',
    report: { controller: null, scrollCleanup: null, data: null, id: null, mlOptions: null, mlOptionsFor: null },
    home: {
      recentController: null,
      samplesController: null,
      file: null,
      selectedSample: null,
      preview: null,
      previewStatus: 'idle',
      previewError: '',
      previewSeq: 0,
      previewController: null,
      previewSheet: '',
      ml: { enabled: false, target: '', task: 'auto', positiveClass: '' },
      recentReports: [],
      timers: [],
    },
    overlay: null,
  };

  /* ======================================================================
   *  Header, brand, health pill
   * ==================================================================== */
  function logoMarkSvg(size) {
    return (
      '<svg viewBox="0 0 36 36" width="' + size + '" height="' + size + '" fill="none">' +
      '<g stroke="#E26449" stroke-width="2.7" stroke-linecap="round">' +
      '<path d="M18 6.8V3.5M18 29.2v3.3M6.8 18H3.5M29.2 18h3.3M10.2 10.2 7.6 7.6M25.8 25.8l2.6 2.6M10.2 25.8l-2.6 2.6M25.8 10.2l2.6-2.6"/>' +
      '</g><circle cx="18" cy="18" r="3.6" fill="#C99534"/></svg>'
    );
  }

  function brandLink() {
    return el('a', { class: 'brand', href: '#/', 'data-brand': '', 'aria-label': 'Lumen — home' },
      el('span', { class: 'brand-mark', 'aria-hidden': 'true', html: logoMarkSvg(34) }),
      el('span', { class: 'brand-word', text: 'LUMEN' })
    );
  }

  function statusPill() {
    return el('div', { class: 'ai-status', 'data-ai-status': '', 'data-state': 'loading', role: 'status', title: 'Checking local AI…' },
      el('span', { class: 'ai-dot', 'aria-hidden': 'true' }),
      el('span', { class: 'ai-text', text: 'Checking local AI…' })
    );
  }

  function applyHealthToPill() {
    const pills = document.querySelectorAll('[data-ai-status]');
    if (!pills.length) return;
    let mode = 'loading';
    let label = 'Checking local AI…';
    let model = '';
    let title = 'Checking whether the local AI planner is available…';

    if (state.healthStatus === 'error' && !state.health) {
      mode = 'offline';
      label = 'Service offline';
      title = "Couldn't reach the local Lumen service. Make sure it's running on this machine.";
    } else if (state.health) {
      const ollama = obj(state.health.ollama);
      if (ollama.ready) {
        mode = 'ready';
        label = 'Local AI ready';
        model = ollama.model ? '· ' + str(ollama.model) : '';
        title = 'Local AI is ready' + (ollama.model ? ' (' + str(ollama.model) + ' via Ollama)' : '') + '. Planning and analysis run entirely on this machine.';
      } else {
        mode = 'fallback';
        label = 'Rules fallback ready';
        const why = nonEmpty(ollama.error) ? ' (' + str(ollama.error).slice(0, 160) + ')' : '';
        title = "Local AI isn't available right now" + why + '. Reports still work using the transparent rules-based planner.';
      }
    }

    for (const pill of pills) {
      pill.dataset.state = mode;
      pill.title = title;
      const parts = [
        el('span', { class: 'ai-dot', 'aria-hidden': 'true' }),
        el('span', { class: 'ai-text', text: label }),
      ];
      if (model) parts.push(el('span', { class: 'ai-model', text: model }));
      pill.replaceChildren(...parts);
    }
    updateUploadCopy();
  }

  async function loadHealth(force = false) {
    if (state.healthLoading) return;
    if (!force && state.healthFetchedAt && Date.now() - state.healthFetchedAt < 20000) {
      applyHealthToPill();
      return;
    }
    if (!state.health) {
      state.healthStatus = 'loading';
      applyHealthToPill();
    }
    state.healthLoading = true;
    try {
      const data = await fetchJson('/api/health');
      state.health = obj(data);
      state.healthStatus = 'ok';
      state.healthFetchedAt = Date.now();
    } catch (err) {
      state.healthStatus = 'error';
      state.healthFetchedAt = Date.now() - 10000;
    } finally {
      state.healthLoading = false;
      applyHealthToPill();
    }
  }

  function renderHeader(kind) {
    const bar = document.getElementById('topbar');
    if (!bar) return;
    clear(bar);
    const left = el('div', { class: 'topbar-left' }, brandLink());
    const right = el('div', { class: 'topbar-right' });

    if (kind === 'report') {
      left.append(
        el('span', { class: 'topbar-sep', 'aria-hidden': 'true' }),
        el('a', { class: 'topbar-back', href: '#/' }, icon('arrowLeft', 16), 'All reports')
      );
      right.append(
        el('div', { class: 'topbar-actions' },
          el('a', { class: 'btn btn-ghost btn-sm', href: '#/', 'data-new-analysis': '', title: 'New analysis', 'aria-label': 'New analysis' },
            icon('plus', 16), el('span', { class: 'btn-label', text: 'New analysis' })),
          el('span', { class: 'nav-pdf-slot', 'data-nav-pdf': '' })
        )
      );
      const slot = right.querySelector('[data-nav-pdf]');
      if (slot) {
        slot.append(el('span', { class: 'btn btn-ghost btn-sm is-disabled', role: 'link', tabindex: '-1', 'aria-disabled': 'true', title: 'Loading report…', 'aria-label': 'Download PDF' },
          icon('download', 16), el('span', { class: 'btn-label', text: 'Download PDF' })));
      }
    } else {
      right.append(
        el('nav', { class: 'topbar-links', 'aria-label': 'Primary' },
          el('a', { class: 'nav-link', href: '#method', 'data-scroll': 'method', 'data-home': '' }, 'Method'),
          el('a', { class: 'nav-link', href: '#privacy', 'data-scroll': 'privacy', 'data-home': '' }, 'Privacy')
        ),
        statusPill()
      );
    }

    bar.append(el('div', { class: 'container topbar-inner' }, left, right));
    if (kind === 'home') applyHealthToPill();
  }

  function updateNavPdf(report) {
    const slot = document.querySelector('[data-nav-pdf]');
    if (!slot) return;
    clear(slot);
    const pdfUrl = safeLocalUrl(report && report.pdf_url);
    if (report && report.pdf_available && pdfUrl) {
      slot.append(el('a', { class: 'btn btn-ink btn-sm', href: pdfUrl, download: '', title: 'Download PDF', 'aria-label': 'Download PDF' },
        icon('download', 16), el('span', { class: 'btn-label', text: 'Download PDF' })));
    } else {
      slot.append(el('span', { class: 'btn btn-ghost btn-sm is-disabled', role: 'link', tabindex: '-1', 'aria-disabled': 'true', 'aria-label': 'Download PDF unavailable', title: "A PDF isn't available for this report" },
        icon('download', 16), el('span', { class: 'btn-label', text: 'Download PDF' })));
    }
  }

  /* ======================================================================
   *  Routing & global navigation
   * ==================================================================== */
  function parseRoute() {
    const raw = location.hash || '';
    if (raw.startsWith('#/report/')) {
      let id = raw.slice('#/report/'.length);
      const q = id.indexOf('?');
      if (q >= 0) id = id.slice(0, q);
      id = id.replace(/\/+$/, '');
      try { id = decodeURIComponent(id); } catch (e) { /* keep raw */ }
      return { name: 'report', id, section: null };
    }
    if (raw === '' || raw === '#' || raw.startsWith('#/')) {
      return { name: 'home', id: null, section: null };
    }
    // A plain in-page anchor (e.g. /#method): render home and scroll there.
    return { name: 'home', id: null, section: raw.replace(/^#/, '') };
  }

  function scrollToId(id) {
    const target = document.getElementById(id);
    if (!target) return;
    target.scrollIntoView({ behavior: motionOK() ? 'smooth' : 'auto', block: 'start' });
  }

  function goHome() {
    if (location.hash && location.hash !== '#/') {
      location.hash = '#/';
    } else {
      route();
    }
  }

  function closeDialogs() {
    const root = document.getElementById('dialog-root');
    if (!root) return;
    for (const dialog of Array.from(root.querySelectorAll('dialog[open]'))) {
      try { dialog.close('cleanup'); } catch (e) { /* ignore */ }
      dialog.remove();
    }
  }

  function cleanupRoute() {
    if (state.report.controller) {
      try { state.report.controller.abort(); } catch (e) { /* ignore */ }
      state.report.controller = null;
    }
    if (typeof state.report.scrollCleanup === 'function') {
      try { state.report.scrollCleanup(); } catch (e) { /* ignore */ }
    }
    state.report.scrollCleanup = null;
    state.report.data = null;
    state.report.id = null;
    state.report.mlOptions = null;
    state.report.mlOptionsFor = null;

    if (state.home.recentController) {
      try { state.home.recentController.abort(); } catch (e) { /* ignore */ }
      state.home.recentController = null;
    }
    if (state.home.samplesController) {
      try { state.home.samplesController.abort(); } catch (e) { /* ignore */ }
      state.home.samplesController = null;
    }
    if (state.home.previewController) {
      try { state.home.previewController.abort(); } catch (e) { /* ignore */ }
      state.home.previewController = null;
    }
    state.home.previewSeq += 1;
    for (const t of state.home.timers) clearTimeout(t);
    state.home.timers = [];
    state.home.file = null;
    state.home.selectedSample = null;
    state.home.preview = null;
    state.home.previewStatus = 'idle';
    state.home.previewError = '';
    state.home.ml = { enabled: false, target: '', task: 'auto', positiveClass: '' };
    state.home.recentReports = [];
    closeDialogs();
  }

  function route() {
    cleanupRoute();
    const r = parseRoute();
    state.route = r;
    state.routeToken += 1;
    const token = state.routeToken;
    closeDialogs();

    if (r.name === 'report') {
      renderHeader('report');
      renderReport(r.id, token);
    } else {
      renderHeader('home');
      const target = state.pendingSection || r.section || null;
      state.pendingSection = null;
      renderHome(token, target);
    }
  }

  function onGlobalClick(event) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;

    const brand = target.closest('[data-brand]');
    if (brand) {
      event.preventDefault();
      if (state.route.name === 'home') {
        window.scrollTo({ top: 0, behavior: motionOK() ? 'smooth' : 'auto' });
      } else {
        goHome();
      }
      return;
    }

    const scrollLink = target.closest('[data-scroll]');
    if (scrollLink) {
      event.preventDefault();
      const id = scrollLink.getAttribute('data-scroll');
      if (!id) return;
      const needsHome = scrollLink.hasAttribute('data-home');
      if (needsHome && state.route.name !== 'home') {
        state.pendingSection = id;
        goHome();
      } else {
        scrollToId(id);
      }
      return;
    }

    const newAnalysis = target.closest('[data-new-analysis]');
    if (newAnalysis) {
      event.preventDefault();
      if (state.route.name === 'home') {
        scrollToId('upload');
      } else {
        state.pendingSection = 'upload';
        goHome();
      }
    }
  }

  /* ======================================================================
   *  Home page — static structure
   * ==================================================================== */
  function buildHero() {
    const form = el('form', { id: 'upload-form', novalidate: true, autocomplete: 'off' },
      el('div', {
        class: 'dropzone', id: 'dropzone', role: 'button', tabindex: '0',
        'aria-label': 'Upload a data file: drop it here or press Enter to browse',
        'aria-describedby': 'dropzone-meta',
      },
        el('span', { class: 'dz-icon', 'aria-hidden': 'true', html: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M4 16v2.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V16"/></svg>' }),
        el('span', { class: 'dz-title', text: 'Drop your data here' }),
        el('span', { class: 'dz-or' }, 'or ', el('span', { class: 'browse', text: 'browse files' })),
      el('span', { class: 'dz-meta', id: 'dropzone-meta', text: 'CSV, TSV, XLSX or XLS · up to 250 MB' })
      ),
      el('input', { type: 'file', id: 'file-input', class: 'visually-hidden', tabindex: '-1', 'aria-label': 'Choose a data file', accept: '.csv,.tsv,.xlsx,.xls,text/csv,text/tab-separated-values,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel' }),
      el('div', { class: 'file-ready', id: 'file-ready', hidden: true },
        el('span', { class: 'file-ready-icon', id: 'file-ready-icon', 'aria-hidden': 'true' }),
        el('div', { class: 'file-ready-body' },
          el('div', { class: 'file-ready-name', id: 'file-ready-name' }),
          el('div', { class: 'file-ready-meta', id: 'file-ready-meta' })
        ),
        el('div', { class: 'file-ready-actions' },
          el('button', { type: 'button', class: 'text-btn', id: 'file-replace', title: 'Choose a different file' }, 'Replace'),
          el('button', { type: 'button', class: 'icon-btn', id: 'file-remove', title: 'Remove selected file', 'aria-label': 'Remove selected file' }, icon('close', 16))
        )
      ),
      el('details', { class: 'advanced', id: 'excel-options' },
        el('summary', {}, 'Excel options ', el('span', { class: 'adv-hint', text: '· optional' })),
        el('div', { class: 'adv-body' },
          el('label', { class: 'field-label', for: 'sheet-input', text: 'Excel sheet (optional)' }),
          el('input', { class: 'text-input', id: 'sheet-input', name: 'sheet', type: 'text', placeholder: 'e.g. Enrollment', maxlength: '120', 'aria-describedby': 'sheet-help' }),
          el('p', { class: 'field-help', id: 'sheet-help', text: "For .xlsx and .xls files. Leave blank to use the workbook's first sheet." })
        )
      ),
      el('div', { class: 'ml-setup', id: 'ml-setup', hidden: true, 'aria-labelledby': 'ml-setup-label' }),
      el('p', { class: 'sample-note', id: 'sample-note', hidden: true }),
      el('p', { class: 'form-error', id: 'upload-error', role: 'alert', hidden: true }),
      el('button', { type: 'submit', id: 'run-btn', class: 'btn btn-ink btn-lg btn-block', disabled: true },
        icon('spark', 18), el('span', { class: 'btn-label', text: 'Run analysis' }))
    );

    const uploadCard = el('section', { class: 'upload-card', 'aria-labelledby': 'upload-title' },
      el('div', { class: 'upload-head' },
        el('div', {},
          el('p', { class: 'eyebrow', text: 'NEW ANALYSIS' }),
          el('h2', { class: 'upload-title', id: 'upload-title', text: 'Bring your data to light.' })
        )
      ),
      form,
      el('div', { class: 'sample-block', id: 'sample-block' },
        el('div', { class: 'sample-head' },
          el('p', {}, 'No data handy? ', el('strong', { text: 'Try a sample' })),
          el('span', { class: 'sample-kicker', text: 'Synthetic data' })
        ),
        el('div', { class: 'sample-list', id: 'sample-list', 'aria-live': 'polite', role: 'group',
          'aria-label': 'Sample datasets' }, sampleSkeleton())
      ),
      el('p', { class: 'privacy-note' }, icon('lock', 14), 'Processed locally · nothing is uploaded to a cloud')
    );

    return el('section', { class: 'hero', id: 'top', 'aria-labelledby': 'hero-title' },
      el('div', { class: 'container hero-grid' },
        el('div', { class: 'hero-copy' },
          el('p', { class: 'eyebrow', text: 'AUTOMATED STATISTICAL REPORTS' }),
          el('h1', { class: 'hero-title', id: 'hero-title' },
            el('span', { class: 'line', text: 'From spreadsheet' }),
            el('span', { class: 'line' }, 'to statistical'),
            el('span', { class: 'line' }, el('em', { class: 'accent', text: 'clarity.' }))
          ),
          el('p', { class: 'hero-lede', text: "Upload a CSV or Excel file. A local AI plans the analysis, Lumen runs assumption-aware tests and builds the figures, then composes a clear, board-ready report — right here on your machine. Add an optional predictive model when you want one." }),
          el('div', { class: 'hero-actions' },
            el('a', { class: 'btn btn-coral btn-lg', href: '#upload', 'data-scroll': 'upload' }, 'Start an analysis', icon('arrowDown', 18)),
            el('a', { class: 'link-arrow', href: '#method', 'data-scroll': 'method' }, 'See how it works', icon('arrowDown', 16))
          ),
          el('ul', { class: 'proof-points', 'aria-label': 'What makes Lumen different' },
            el('li', {}, icon('spark', 16), 'Local AI planner'),
            el('li', {}, icon('flask', 16), 'Assumption-aware tests'),
            el('li', {}, icon('file', 16), 'Board-ready PDF')
          )
        ),
        el('div', { class: 'hero-upload', id: 'upload' },
          el('div', { class: 'upload-art', 'aria-hidden': 'true', html: ART.heroSun }),
          el('div', { class: 'roundel', 'aria-hidden': 'true', html: ART.roundel }),
          uploadCard,
          el('p', { class: 'hero-caption', 'aria-hidden': 'true', text: 'Fig. 01 — From rows to reasoning.' })
        )
      )
    );
  }

  function sampleSkeleton() {
    return el('div', { class: 'sample-loading', 'aria-hidden': 'true' },
      el('div', { class: 'skeleton sample-skeleton' }),
      el('div', { class: 'skeleton sample-skeleton' })
    );
  }

  function featureCard(opts) {
    return el('article', { class: 'feature-card ' + opts.cls },
      el('div', { class: 'feature-top' },
        el('span', { class: 'feature-icon ' + opts.iconCls, 'aria-hidden': 'true' }, icon(opts.icon, 21)),
        el('span', { class: 'feature-num', text: opts.num })
      ),
      el('h3', { class: 'feature-title', text: opts.title }),
      el('p', { class: 'feature-copy', text: opts.copy }),
      el('div', { class: 'feature-art', 'aria-hidden': 'true', html: opts.art })
    );
  }

  function buildFeatures() {
    return el('section', { class: 'section features', id: 'inside', 'aria-labelledby': 'inside-title' },
      el('div', { class: 'container' },
        el('header', { class: 'section-head' },
          el('div', {},
            el('p', { class: 'eyebrow', text: "WHAT'S INSIDE" }),
            el('h2', { class: 'section-title', id: 'inside-title' }, 'Every report does the ', el('em', { text: 'thinking' }), ' — and shows it.')
          ),
          el('p', { class: 'section-lede', text: 'Not a chart dump. A structured, defensible analysis with the plan, the assumptions, and the reasoning left in plain sight.' })
        ),
        el('div', { class: 'feature-grid' },
          featureCard({
            cls: 'fc-1', num: '01', icon: 'spark', iconCls: 'icon-coral',
            title: 'Planned by a local model',
            copy: "Lumen reads column names, types, and distributions, then a local model proposes roles, comparisons, and tests — with a transparent rules fallback if it can't.",
            art: ART.planArt,
          }),
          featureCard({
            cls: 'fc-2', num: '02', icon: 'flask', iconCls: 'icon-teal',
            title: 'Statistics that show their work',
            copy: 'Assumption checks, effect sizes, sensitivity tests and Benjamini–Hochberg q-values sit beside every test — so you can defend the result, not just read it.',
            art: '<div class="art-stats">' +
              '<div class="mini-stat"><span class="k">p-value</span><span class="v">p &lt; .001</span></div>' +
              '<div class="mini-stat is-hot"><span class="k">FDR q</span><span class="v">0.004</span></div>' +
              '<div class="mini-stat"><span class="k">Cohen\'s d</span><span class="v">0.62</span></div>' +
              '<div class="mini-stat"><span class="k">Complete n</span><span class="v">178</span></div>' +
              '</div>',
          }),
          featureCard({
            cls: 'fc-3', num: '03', icon: 'chart', iconCls: 'icon-gold',
            title: 'Figures that explain',
            copy: 'Publication-minded charts drawn from your cleaned data, each paired with a plain-language caption that tells you what to notice.',
            art: ART.chartArt,
          }),
          featureCard({
            cls: 'fc-4', num: '04', icon: 'file', iconCls: 'icon-ink',
            title: 'A finished PDF, ready to share',
            copy: 'One click turns the web report into a typeset PDF with the same findings, figures, and methods — no exports or reformatting.',
            art: ART.pdfArt,
          })
        )
      )
    );
  }

  function buildHowItWorks() {
    const steps = [
      { n: '01', title: 'Upload your table', copy: 'Drop in a CSV, TSV, or Excel workbook up to 250 MB. Files are read by the local service — never sent to a cloud.' },
      { n: '02', title: 'Lumen plans the analysis', copy: 'A local model reads types, labels, and distributions, then proposes roles, comparisons, and tests. Conservative rules fill any gaps.' },
      { n: '03', title: 'Rigour, run', copy: 'Lumen screens assumptions, computes effect sizes and sensitivity checks, and controls false discoveries with Benjamini–Hochberg. Opt in to compare predictive models and explain the winner.' },
      { n: '04', title: 'Read, download, share', copy: 'Scan the findings and figures on screen, then take the typeset PDF with you. Reports stay on this machine until you remove them.' },
    ];
    return el('section', { class: 'section method-section', id: 'method', 'aria-labelledby': 'method-title' },
      el('div', { class: 'container' },
        el('div', { class: 'method-band' },
          el('div', { class: 'method-glow', 'aria-hidden': 'true' }),
          el('div', { class: 'method-sun', 'aria-hidden': 'true', html: ART.methodSun }),
          el('header', { class: 'method-head' },
            el('div', {},
              el('p', { class: 'eyebrow eyebrow-light', text: 'HOW IT WORKS' }),
              el('h2', { class: 'section-title section-title-light', id: 'method-title' }, 'From file to finding, ', el('br'), el('em', { text: 'in four calm steps.' }))
            ),
            el('p', { class: 'method-lede', text: "No black box and no cloud queue. Here's exactly what happens between dropping a file and holding the finished report." })
          ),
          el('ol', { class: 'steps' },
            steps.map((s) => el('li', { class: 'step' },
              el('span', { class: 'step-no', text: s.n }),
              el('h3', { text: s.title }),
              el('p', { text: s.copy })
            ))
          )
        )
      )
    );
  }

  function buildRecentShell() {
    return el('section', { class: 'section recent', id: 'recent', 'aria-labelledby': 'recent-title' },
      el('div', { class: 'container' },
        el('header', { class: 'section-head' },
          el('div', {},
            el('p', { class: 'eyebrow', text: 'YOUR LIBRARY' }),
            el('h2', { class: 'section-title', id: 'recent-title', text: 'Recent reports' })
          ),
          el('p', { class: 'section-lede', id: 'recent-meta', text: 'Stored on this machine. Newest first.' })
        ),
        el('div', { class: 'recent-list', id: 'recent-list', 'aria-live': 'polite', 'aria-busy': 'true' }, recentSkeleton())
      )
    );
  }

  function recentSkeleton() {
    const rows = [];
    for (let i = 0; i < 3; i += 1) {
      rows.push(el('div', { class: 'sk-row', 'aria-hidden': 'true' },
        el('div', { class: 'skeleton sk-circle' }),
        el('div', { class: 'sk-lines' },
          el('div', { class: 'skeleton', style: { height: '17px', width: '46%' } }),
          el('div', { class: 'skeleton', style: { height: '12px', width: '72%' } }),
          el('div', { class: 'skeleton', style: { height: '11px', width: '56%' } })
        )
      ));
    }
    return rows;
  }

  /* ======================================================================
   *  Home page — rendering & data
   * ==================================================================== */
  function renderHome(token, targetSection) {
    const main = document.getElementById('main');
    if (!main) return;
    clear(main);
    main.removeAttribute('aria-busy');
    document.title = 'Lumen — Automated statistical reports';

    const wrap = el('div', { class: 'home page-fade' },
      buildHero(), buildFeatures(), buildHowItWorks(), buildRecentShell()
    );
    main.append(wrap);

    initUpload();
    applyHealthToPill();
    loadHealth(false);

    loadSamples(token, false);
    const recentController = new AbortController();
    state.home.recentController = recentController;
    loadRecent(token, recentController);

    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        if (token !== state.routeToken) return;
        if (targetSection) scrollToId(targetSection);
        else window.scrollTo(0, 0);
      });
    });
    focusMain();
  }

  /* ---------- Upload form ---------------------------------------------------- */
  function uploadLimits() {
    const health = obj(state.health);
    const mb = isTrueNumber(health.max_upload_mb) && Number(health.max_upload_mb) > 0 ? Number(health.max_upload_mb) : 250;
    const exts = arr(health.accepted_extensions)
      .filter((x) => typeof x === 'string' && /^\.[a-z0-9]+$/i.test(x))
      .map((x) => x.toLowerCase());
    return { mb, exts: exts.length ? exts : ['.csv', '.tsv', '.xlsx', '.xls'] };
  }

  function updateUploadCopy() {
    // Keeps the dropzone hint in sync with /api/health limits (defaults to 250 MB until it loads).
    const meta = document.getElementById('dropzone-meta');
    if (!meta) return;
    const { mb, exts } = uploadLimits();
    meta.textContent = exts.map((x) => x.slice(1).toUpperCase()).join(', ') + ' · up to ' + num(mb, 0) + ' MB';
  }

  function fileExtension(name) {
    const s = str(name);
    const dot = s.lastIndexOf('.');
    return dot > 0 ? s.slice(dot).toLowerCase() : '';
  }

  function isExcelFile(name) {
    const ext = fileExtension(name);
    return ext === '.xlsx' || ext === '.xls';
  }

  function validateFile(file) {
    const { mb, exts } = uploadLimits();
    const ext = fileExtension(file && file.name);
    if (!ext || !exts.includes(ext)) {
      return "That file type isn't supported. Choose a " + exts.map((x) => x.slice(1).toUpperCase()).join(', ') + ' file.';
    }
    if (!file.size) {
      return 'That file is empty. Choose a file with a header row and at least one row of data.';
    }
    if (file.size > mb * 1024 * 1024) {
      return 'That file is ' + fmtBytes(file.size) + ', which is over the ' + num(mb, 0) + ' MB limit. Try splitting or aggregating it first.';
    }
    return null;
  }

  function hideUploadError() {
    const box = document.getElementById('upload-error');
    if (!box) return;
    box.hidden = true;
    clear(box);
  }

  function showUploadError(message) {
    const box = document.getElementById('upload-error');
    if (!box) {
      openMessageDialog({ title: "The report couldn't be composed", message: message || 'Please try again.', tone: 'error' });
      return;
    }
    clear(box);
    box.append(icon('alert', 16), el('span', { text: message || 'Something went wrong. Please try again.' }));
    box.hidden = false;
    box.setAttribute('tabindex', '-1');
    try {
      const rect = box.getBoundingClientRect();
      if (rect.top < 90 || rect.bottom > window.innerHeight - 16) {
        box.scrollIntoView({ behavior: motionOK() ? 'smooth' : 'auto', block: 'center' });
      }
      box.focus({ preventScroll: true });
    } catch (e) { /* ignore */ }
  }

  function currentSheetValue() {
    const input = document.getElementById('sheet-input');
    return input ? input.value.trim() : '';
  }

  function updateRunButton() {
    const runBtn = document.getElementById('run-btn');
    if (!runBtn) return;
    runBtn.disabled = !(state.home.file || state.home.selectedSample);
  }

  function renderFileReady(file) {
    const dropzone = document.getElementById('dropzone');
    const ready = document.getElementById('file-ready');
    if (!dropzone || !ready) return;
    if (file) {
      dropzone.hidden = true;
      ready.hidden = false;
      const nameEl = document.getElementById('file-ready-name');
      const metaEl = document.getElementById('file-ready-meta');
      const iconEl = document.getElementById('file-ready-icon');
      if (nameEl) nameEl.textContent = str(file.name, 'Selected file');
      if (metaEl) {
        const ext = fileExtension(file.name).replace('.', '').toUpperCase();
        metaEl.textContent = fmtBytes(file.size) + (ext ? ' · ' + ext : '') + ' · Ready to analyse';
      }
      if (iconEl) {
        clear(iconEl);
        iconEl.append(icon(isExcelFile(file.name) ? 'sheet' : 'file', 20));
      }
    } else {
      dropzone.hidden = false;
      ready.hidden = true;
    }
    updateRunButton();
  }

  function syncSampleSelectionUI() {
    const selected = state.home.selectedSample;
    const list = document.getElementById('sample-list');
    if (list) {
      for (const card of Array.from(list.querySelectorAll('.sample-card'))) {
        const isSelected = Boolean(selected && card.getAttribute('data-sample') === selected.key);
        card.classList.toggle('is-selected', isSelected);
        card.setAttribute('aria-pressed', isSelected ? 'true' : 'false');
        const go = card.querySelector('.sample-go');
        if (go) {
          clear(go);
          go.append(icon(isSelected ? 'check' : 'arrowRight', 17));
        }
      }
    }
    const note = document.getElementById('sample-note');
    if (note) {
      clear(note);
      if (selected) {
        note.append(icon('check', 15), el('span', { text: 'Sample selected: ' + selected.title + '. Run analysis to generate its report.' }));
        note.hidden = false;
      } else {
        note.hidden = true;
      }
    }
  }

  function clearSelectedSample() {
    state.home.selectedSample = null;
    syncSampleSelectionUI();
    updateRunButton();
  }

  function cancelPreviewRequest() {
    if (state.home.previewController) {
      try { state.home.previewController.abort(); } catch (e) { /* ignore */ }
      state.home.previewController = null;
    }
  }

  function clearSheetList() {
    const input = document.getElementById('sheet-input');
    const old = document.getElementById('sheet-list');
    if (old) old.remove();
    if (input) input.removeAttribute('list');
  }

  function updateSheetList(sheets) {
    clearSheetList();
    const names = arr(sheets).filter(nonEmpty);
    const input = document.getElementById('sheet-input');
    if (!input || names.length < 2) return;
    const list = el('datalist', { id: 'sheet-list' });
    for (const name of names) list.append(el('option', { value: name }));
    input.setAttribute('list', 'sheet-list');
    if (input.parentElement) input.parentElement.append(list);
  }

  function resetPreviewState() {
    cancelPreviewRequest();
    state.home.previewSeq += 1;
    state.home.preview = null;
    state.home.previewStatus = 'idle';
    state.home.previewError = '';
    state.home.previewSheet = '';
    state.home.ml = { enabled: false, target: '', task: 'auto', positiveClass: '' };
    clearSheetList();
    renderMlPanel();
  }

  function requestPreview() {
    const file = state.home.file;
    const sample = state.home.selectedSample;
    const token = state.routeToken;
    cancelPreviewRequest();
    const controller = new AbortController();
    state.home.previewController = controller;
    const seq = state.home.previewSeq + 1;
    state.home.previewSeq = seq;
    state.home.preview = null;
    state.home.previewError = '';
    state.home.previewStatus = 'loading';
    state.home.previewSheet = '';
    state.home.ml = { enabled: false, target: '', task: 'auto', positiveClass: '' };
    clearSheetList();
    if (!file && !sample) {
      state.home.previewStatus = 'idle';
      renderMlPanel();
      return;
    }
    renderMlPanel();

    let url;
    let options;
    if (file) {
      const formData = new FormData();
      formData.append('file', file, file.name);
      const sheet = currentSheetValue();
      if (sheet) formData.append('sheet', sheet);
      state.home.previewSheet = sheet;
      url = '/api/preview';
      options = { method: 'POST', body: formData };
    } else {
      url = '/api/samples/' + encodeURIComponent(sample.key) + '/preview';
      options = {};
    }

    fetchJson(url, options, controller.signal)
      .then((data) => {
        if (state.home.previewController === controller) state.home.previewController = null;
        if (seq !== state.home.previewSeq || token !== state.routeToken) return;
        if (!data || typeof data !== 'object') throw new Error('The local service returned an incomplete preview.');
        state.home.previewStatus = 'ok';
        state.home.preview = obj(data);
        state.home.ml = Object.assign({ enabled: false }, mlDefaultSelection(mlOptionsShape(data)));
        if (file) updateSheetList(data.sheets);
        renderMlPanel();
      })
      .catch((err) => {
        if (err && err.name === 'AbortError') return;
        if (seq !== state.home.previewSeq || token !== state.routeToken) return;
        if (state.home.previewController === controller) state.home.previewController = null;
        if (err && err.status === 404 && sample) {
          clearSelectedSample();
          state.home.previewSeq += 1;
          state.home.preview = null;
          state.home.previewStatus = 'idle';
          state.home.ml = { enabled: false, target: '', task: 'auto', positiveClass: '' };
          renderMlPanel();
          showUploadError("That sample isn't available any more. Choose another sample or upload a file.");
          return;
        }
        state.home.previewStatus = 'error';
        state.home.previewError = err && err.message ? err.message : 'The preview could not be loaded.';
        renderMlPanel();
      });
  }

  function collectHomeMlRequest() {
    const preview = state.home.preview;
    if (!preview || state.home.previewStatus !== 'ok' || state.home.ml.enabled !== true) return null;
    const options = mlOptionsShape(preview);
    if (!options.ml_ready) return null;
    const sel = mlNormalizeSelection(options, state.home.ml);
    const col = mlColumnFor(options, sel.target);
    if (!col) return null;
    return {
      target: sel.target,
      task: sel.task || 'auto',
      positiveClass: mlPositiveClassRelevant(col, sel.task) && sel.positiveClass ? sel.positiveClass : null,
    };
  }

  function homeMlOverlayNote(mlReq) {
    const options = mlOptionsShape(state.home.preview);
    const col = mlColumnFor(options, mlReq.target);
    const label = col && nonEmpty(col.label) ? col.label : mlReq.target;
    const task = mlReq.task === 'auto' ? (taskLabel(mlRecommendedTask(col)) || 'Auto') : taskLabel(mlReq.task);
    return 'Predictive model · target: ' + label + ' · ' + task + ' · comparing candidates can take a few minutes.';
  }

  function restorePanelFocus(activeId, preferTarget) {
    const setup = document.getElementById('ml-setup');
    if (!setup) return;
    let node = null;
    if (preferTarget) node = document.getElementById('ml-target');
    if (!node && activeId) node = document.getElementById(activeId);
    if (node && setup.contains(node) && !node.disabled && typeof node.focus === 'function') {
      try { node.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
    }
  }

  function renderMlPanel(preferTargetFocus) {
    const setup = document.getElementById('ml-setup');
    if (!setup) return;
    const active = document.activeElement;
    const activeId = active && active.id && setup.contains(active) ? active.id : null;
    const hasSource = Boolean(state.home.file || state.home.selectedSample);
    clear(setup);
    if (!hasSource || state.home.previewStatus === 'idle') {
      setup.hidden = true;
      return;
    }
    setup.hidden = false;

    const status = state.home.previewStatus;
    const options = state.home.previewStatus === 'ok' ? mlOptionsShape(state.home.preview) : null;

    const toggle = el('input', { type: 'checkbox', id: 'ml-enabled', class: 'ml-switch-input', 'aria-describedby': 'ml-setup-status' });
    toggle.checked = Boolean(options && options.ml_ready && state.home.ml.enabled);
    toggle.disabled = !options || !options.ml_ready;
    if (status === 'loading') toggle.title = 'Checking whether this table can be modelled…';
    else if (status === 'error') toggle.title = 'Predictive modelling options could not be prepared.';
    else if (options && !options.ml_ready) toggle.title = "Predictive modelling isn't available for this table.";
    toggle.addEventListener('change', () => {
      if (!state.home.preview || state.home.previewStatus !== 'ok') {
        toggle.checked = false;
        return;
      }
      const current = mlOptionsShape(state.home.preview);
      if (!current.ml_ready) {
        toggle.checked = false;
        return;
      }
      const on = Boolean(toggle.checked);
      const next = mlNormalizeSelection(current, state.home.ml);
      state.home.ml = { enabled: on, target: next.target, task: next.task, positiveClass: next.positiveClass };
      if (on) hideUploadError();
      renderMlPanel(on);
    });

    setup.append(el('div', { class: 'ml-setup-top' },
      el('label', { class: 'ml-switch' },
        toggle,
        el('span', { class: 'ml-switch-track', 'aria-hidden': 'true' }, el('span', { class: 'ml-switch-knob' })),
        el('span', { class: 'ml-switch-text', id: 'ml-setup-label', text: 'Train a predictive model' })
      ),
      el('span', { class: 'ml-setup-tag', text: 'Optional' })
    ));

    const statusHost = el('div', { class: 'ml-setup-status', id: 'ml-setup-status' });

    if (status === 'loading') {
      statusHost.append(el('p', { class: 'ml-status', role: 'status' },
        el('span', { class: 'ml-spinner', 'aria-hidden': 'true' }),
        el('span', { text: 'Reading columns and checking what can be predicted…' })
      ));
      setup.append(statusHost);
      restorePanelFocus(activeId, false);
      return;
    }

    if (status === 'error' || !options) {
      const retry = el('button', { type: 'button', class: 'text-btn', text: 'Try again' });
      retry.addEventListener('click', requestPreview);
      statusHost.append(el('div', { class: 'ml-status ml-status-error', role: 'alert' },
        icon('alert', 15),
        el('span', { text: (nonEmpty(state.home.previewError) ? state.home.previewError : 'The preview could not be loaded.') + ' You can still run the analysis without a model.' }),
        retry
      ));
      setup.append(statusHost);
      restorePanelFocus(activeId, false);
      return;
    }

    const eligible = mlEligibleColumns(options);
    setup.append(el('p', { class: 'ml-setup-meta', text: [
      isTrueNumber(options.rows) ? int(options.rows) + ' rows' : '',
      int(options.columns.length) + ' ' + plural(options.columns.length, 'column'),
      eligible.length + ' eligible ' + plural(eligible.length, 'target'),
    ].filter(Boolean).join(' · ') }));
    setup.append(statusHost);

    if (!options.ml_ready) {
      statusHost.append(el('div', { class: 'ml-status ml-status-muted', role: 'status' },
        icon('info', 15),
        el('span', { text: "Predictive modelling isn't available for this table." })
      ));
      if (options.notes.length) statusHost.append(mlNotesList(options.notes));
      else statusHost.append(el('p', { class: 'field-help', text: "Lumen couldn't find a suitable target column in this table." }));
      restorePanelFocus(activeId, false);
      return;
    }

    if (!eligible.length) {
      statusHost.append(el('div', { class: 'ml-status ml-status-muted', role: 'status' },
        icon('info', 15),
        el('span', { text: 'No column has enough usable values to model.' })
      ));
      if (options.notes.length) statusHost.append(mlNotesList(options.notes));
      restorePanelFocus(activeId, false);
      return;
    }

    const normalized = mlNormalizeSelection(options, state.home.ml);
    if (state.home.ml.enabled) {
      setup.append(buildMlChooser('ml', options, normalized, (next) => {
        const nextSel = mlNormalizeSelection(options, next);
        state.home.ml = { enabled: true, target: nextSel.target, task: nextSel.task, positiveClass: nextSel.positiveClass };
        renderMlPanel();
      }, { showNotes: true }));
    }
    restorePanelFocus(activeId, Boolean(preferTargetFocus));
  }

  function setSelectedFile(file) {
    if (file) clearSelectedSample();
    state.home.file = file || null;
    renderFileReady(state.home.file);
    resetPreviewState();
    if (state.home.file && !state.home.selectedSample) requestPreview();
  }

  function handleFileChoice(file) {
    hideUploadError();
    clearSelectedSample();
    const problem = validateFile(file);
    if (problem) {
      setSelectedFile(null);
      showUploadError(problem);
      return;
    }
    setSelectedFile(file);
  }

  function initUpload() {
    state.home.file = null;
    state.home.selectedSample = null;
    const form = document.getElementById('upload-form');
    const dropzone = document.getElementById('dropzone');
    const input = document.getElementById('file-input');
    if (!form || !dropzone || !input) return;
    renderFileReady(null);
    syncSampleSelectionUI();
    resetPreviewState();

    const openPicker = () => {
      input.value = '';
      input.click();
    };
    dropzone.addEventListener('click', openPicker);
    dropzone.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        openPicker();
      }
    });
    input.addEventListener('change', () => {
      const file = input.files && input.files[0];
      if (file) handleFileChoice(file);
      input.value = '';
    });

    const replaceBtn = document.getElementById('file-replace');
    if (replaceBtn) replaceBtn.addEventListener('click', openPicker);
    const removeBtn = document.getElementById('file-remove');
    if (removeBtn) {
      removeBtn.addEventListener('click', () => {
        setSelectedFile(null);
        hideUploadError();
        input.value = '';
        dropzone.focus({ preventScroll: true });
      });
    }

    const sheetInput = document.getElementById('sheet-input');
    if (sheetInput) {
      const refreshSheetPreview = () => {
        if (state.overlay) return;
        const file = state.home.file;
        if (!file || !isExcelFile(file.name)) return;
        if (state.home.previewSheet === sheetInput.value.trim() && state.home.previewStatus !== 'error') return;
        requestPreview();
      };
      sheetInput.addEventListener('change', refreshSheetPreview);
      let sheetTimer = null;
      sheetInput.addEventListener('input', () => {
        if (sheetTimer) clearTimeout(sheetTimer);
        sheetTimer = window.setTimeout(refreshSheetPreview, 500);
        state.home.timers.push(sheetTimer);
      });
    }

    const hasFiles = (event) => Boolean(event.dataTransfer && Array.from(event.dataTransfer.types || []).includes('Files'));
    let dragDepth = 0;
    form.addEventListener('dragenter', (event) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      dragDepth += 1;
      dropzone.classList.add('is-dragging');
    });
    form.addEventListener('dragover', (event) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'copy';
    });
    form.addEventListener('dragleave', (event) => {
      if (!hasFiles(event)) return;
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) dropzone.classList.remove('is-dragging');
    });
    form.addEventListener('drop', (event) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      dragDepth = 0;
      dropzone.classList.remove('is-dragging');
      const file = event.dataTransfer.files && event.dataTransfer.files[0];
      if (file) handleFileChoice(file);
    });

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (state.overlay) return;
      hideUploadError();
      const file = state.home.file;
      const sample = state.home.selectedSample;
      if (!file && !sample) {
        showUploadError('Choose a CSV, TSV, or Excel file first, or select a sample.');
        return;
      }

      if (file) {
        const problem = validateFile(file);
        if (problem) {
          clearSelectedSample();
          setSelectedFile(null);
          showUploadError(problem);
          return;
        }
        const sheet = currentSheetValue();
        if (state.home.ml.enabled && state.home.previewSheet !== sheet) {
          showUploadError('The preview is still updating for that sheet. Wait a moment, then run the analysis again.');
          return;
        }
        const mlReq = collectHomeMlRequest();
        const formData = new FormData();
        formData.append('file', file, file.name);
        if (sheet) formData.append('sheet', sheet);
        if (mlReq) {
          formData.append('ml_enabled', 'true');
          formData.append('ml_target', mlReq.target);
          formData.append('ml_task', mlReq.task);
          if (mlReq.positiveClass) formData.append('ml_positive_class', mlReq.positiveClass);
        }
        await runGeneration({
          fileName: file.name,
          note: sheet ? 'Sheet: ' + sheet : '',
          mode: mlReq ? 'generate-ml' : 'generate',
          mlNote: mlReq ? homeMlOverlayNote(mlReq) : '',
          request: () => fetchJson('/api/reports', { method: 'POST', body: formData }),
        });
        return;
      }

      const mlReq = collectHomeMlRequest();
      const mlBody = mlReq
        ? Object.assign({ ml_enabled: true, ml_target: mlReq.target, ml_task: mlReq.task },
            mlReq.positiveClass ? { ml_positive_class: mlReq.positiveClass } : {})
        : null;
      const sampleOptions = mlBody
        ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(mlBody) }
        : { method: 'POST' };
      await runGeneration({
        fileName: sample.fileName,
        note: nonEmpty(sample.title) ? 'Sample dataset · ' + sample.title : 'Sample dataset',
        mode: mlReq ? 'generate-ml' : 'generate',
        mlNote: mlReq ? homeMlOverlayNote(mlReq) : '',
        request: () => fetchJson('/api/samples/' + encodeURIComponent(sample.key) + '/reports', sampleOptions),
      });
    });
  }

  /* ---------- Sample datasets ------------------------------------------------ */
  function loadSamples(token, force) {
    const list = document.getElementById('sample-list');
    if (!list) return;
    if (!force && state.samples) {
      renderSamples(list, state.samples, token);
      return;
    }
    if (state.home.samplesController) {
      try { state.home.samplesController.abort(); } catch (e) { /* ignore */ }
    }
    clear(list);
    list.append(sampleSkeleton());
    const controller = new AbortController();
    state.home.samplesController = controller;
    state.samplesStatus = 'loading';
    fetchJson('/api/samples', {}, controller.signal)
      .then((data) => {
        if (token !== state.routeToken) return;
        state.samples = arr(obj(data).samples);
        state.samplesStatus = 'ok';
        renderSamples(list, state.samples, token);
      })
      .catch((err) => {
        if (err && err.name === 'AbortError') return;
        if (token !== state.routeToken) return;
        state.samplesStatus = 'error';
        renderSamplesUnavailable(list, token);
      });
  }

  function renderSamplesUnavailable(list, token, message) {
    clear(list);
    const retry = el('button', { type: 'button', class: 'text-btn', text: 'Try again' });
    retry.addEventListener('click', () => loadSamples(token, true));
    list.append(el('p', { class: 'sample-unavailable' },
      icon('info', 15),
      el('span', { text: message || "Samples couldn't be loaded right now. You can still upload a file." }),
      retry
    ));
  }

  function renderSamples(list, samples, token) {
    clear(list);
    const items = arr(samples).filter((s) => s && typeof s === 'object' && typeof s.key === 'string' && s.key);
    if (!items.length) {
      renderSamplesUnavailable(list, token, 'No sample datasets are available right now. You can still upload a file.');
      return;
    }
    for (const sample of items) {
      const typeText = str(sample.file_type).toLowerCase();
      const title = nonEmpty(sample.try_label)
        ? sample.try_label
        : (str(sample.title, 'Sample') + (typeText ? ' · ' + typeText.toUpperCase() : ''));
      const desc = nonEmpty(sample.description)
        ? sample.description
        : arr(sample.highlights).filter((x) => nonEmpty(x)).join(' · ');
      const btn = el('button', {
        type: 'button', class: 'sample-card', 'data-sample': sample.key,
        'aria-label': 'Select sample: ' + title, 'aria-pressed': 'false',
      },
        el('span', { class: 'sample-icon', 'aria-hidden': 'true' }, icon(typeText === 'xlsx' || typeText === 'xls' ? 'sheet' : 'file', 19)),
        el('span', { class: 'sample-body' },
          el('span', { class: 'sample-title' }, el('span', { text: title })),
          desc ? el('span', { class: 'sample-desc', text: desc }) : null
        ),
        el('span', { class: 'sample-go', 'aria-hidden': 'true' }, icon('arrowRight', 17))
      );
      btn.addEventListener('click', () => chooseSample(sample));
      list.append(btn);
    }
    syncSampleSelectionUI();
  }

  function chooseSample(sample) {
    if (state.overlay) return;
    if (!sample || !nonEmpty(sample.key)) return;
    hideUploadError();
    const title = nonEmpty(sample.title) ? str(sample.title) : 'Sample';
    state.home.file = null;
    state.home.selectedSample = {
      key: sample.key,
      title,
      fileName: nonEmpty(sample.file_name) ? str(sample.file_name) : title + ' (sample)',
    };
    renderFileReady(null);
    syncSampleSelectionUI();
    resetPreviewState();
    requestPreview();
    updateRunButton();
  }

  /* ---------- Recent reports ------------------------------------------------- */
  function loadRecent(token, controller) {
    const list = document.getElementById('recent-list');
    if (!list) return;
    clear(list);
    list.append(...recentSkeleton());
    list.setAttribute('aria-busy', 'true');
    fetchJson('/api/reports', {}, controller.signal)
      .then((data) => {
        if (token !== state.routeToken) return;
        const payload = obj(data);
        state.home.recentReports = arr(payload.reports).filter((r) => r && typeof r === 'object' && typeof r.id === 'string' && r.id);
        state.home.recentTotal = isTrueNumber(payload.total) ? Number(payload.total) : state.home.recentReports.length;
        renderRecent(token);
      })
      .catch((err) => {
        if (err && err.name === 'AbortError') return;
        if (token !== state.routeToken) return;
        renderRecentError(token, err);
      });
  }

  function updateRecentMeta() {
    const meta = document.getElementById('recent-meta');
    if (!meta) return;
    const items = state.home.recentReports || [];
    const total = isTrueNumber(state.home.recentTotal) ? Number(state.home.recentTotal) : items.length;
    if (!items.length) meta.textContent = 'Stored on this machine. Newest first.';
    else if (total > items.length) meta.textContent = 'Showing the latest ' + items.length + ' of ' + int(total) + ' stored reports. Newest first.';
    else meta.textContent = items.length + ' ' + plural(items.length, 'report') + ' on this machine. Newest first.';
  }

  function buildEmptyRecent() {
    return el('div', { class: 'empty-panel' },
      el('span', { class: 'empty-mark', 'aria-hidden': 'true' }, icon('sun', 24)),
      el('p', { class: 'empty-title', text: 'A clean slate' }),
      el('p', { class: 'empty-copy', text: "No reports yet. Your first analysis will land here once it's composed — start with a file or one of the samples above." }),
      el('a', { class: 'btn btn-outline btn-sm', href: '#upload', 'data-scroll': 'upload' }, 'Start an analysis', icon('arrowDown', 15))
    );
  }

  function reportHrefFor(item) {
    const fromApi = safeLocalUrl(item && item.report_url);
    if (fromApi && (fromApi.startsWith('/#/') || fromApi.startsWith('#/'))) return fromApi;
    return '#/report/' + encodeURIComponent(str(item && item.id));
  }

  function recentModelLabel(item) {
    const source = str(item && item.source).toLowerCase();
    const model = nonEmpty(item && item.model) ? str(item.model) : '';
    if (source === 'rules' || (!model && source !== 'ollama')) return 'Rules fallback';
    if (model) return model + (source === 'ollama+fallback' ? ' + rules fallback' : '');
    return 'Local planner';
  }

  function buildReportRow(item, token) {
    const title = nonEmpty(item.report_title) ? item.report_title : 'Untitled report';
    const href = reportHrefFor(item);
    const typeText = (nonEmpty(item.file_type) ? item.file_type : fileExtension(item.file_name).replace('.', '') || 'data').toUpperCase();
    const created = item.created_at || item.generated_at;
    const nTests = isTrueNumber(item.n_tests) ? Number(item.n_tests) : 0;
    const nSig = isTrueNumber(item.n_significant) ? Number(item.n_significant) : 0;
    const testsText = nTests > 0
      ? int(nSig) + ' of ' + int(nTests) + ' ' + plural(nTests, 'test') + ' significant'
      : 'No eligible tests';
    const modelText = recentModelLabel(item);
    const isFallback = str(item.source).toLowerCase() !== 'ollama';
    let mlChip = null;
    if (item.has_ml) {
      const best = nonEmpty(item.ml_best_model) ? str(item.ml_best_model) : 'model';
      const bits = [
        taskLabel(item.ml_task),
        nonEmpty(item.ml_target_label) ? 'target: ' + item.ml_target_label : (nonEmpty(item.ml_target) ? 'target: ' + item.ml_target : ''),
      ].filter(Boolean).join(' · ');
      mlChip = el('span', { class: 'ml-mini', title: 'Predictive model' + (bits ? ' · ' + bits : '') },
        icon('spark', 13), el('span', { text: 'ML · ' + best }));
    }

    const main = el('div', { class: 'report-row-main' },
      el('a', { class: 'report-row-title', href }, title),
      nonEmpty(item.headline) ? el('p', { class: 'report-headline', text: item.headline }) : null,
      el('div', { class: 'report-meta' },
        el('span', { class: 'type-tag', text: typeText }),
        el('time', { datetime: str(created), title: created ? fmtDate(created, 'full') : '', text: fmtDate(created, 'short') }),
        el('span', { class: 'meta-dot', 'aria-hidden': 'true' }),
        el('span', { text: int(item.rows_analyzed) + ' records × ' + int(item.columns_analyzed) + ' variables' }),
        el('span', { class: 'meta-dot', 'aria-hidden': 'true' }),
        el('span', { class: 'tests-mini' + (nSig > 0 ? ' is-yes' : '') },
          el('span', { class: 'mini-dot', 'aria-hidden': 'true' }), testsText),
        item.has_ml ? el('span', { class: 'meta-dot', 'aria-hidden': 'true' }) : null,
        mlChip,
        el('span', { class: 'meta-dot', 'aria-hidden': 'true' }),
        el('span', { class: 'meta-model', title: isFallback ? 'This report used the rules-based planner' : 'Planned by the local AI model' },
          icon(isFallback ? 'alert' : 'spark', 13), el('span', { text: modelText }))
      )
    );

    const actions = el('div', { class: 'report-row-actions' });
    actions.append(el('a', { class: 'btn btn-outline btn-sm', href, 'aria-label': 'Open report: ' + title }, 'Open report', icon('arrowRight', 15)));

    const pdfHref = safeLocalUrl(item.pdf_url);
    if (pdfHref) {
      actions.append(el('a', { class: 'icon-btn', href: pdfHref, download: '', title: 'Download PDF', 'aria-label': 'Download PDF for ' + title }, icon('download', 17)));
    } else {
      actions.append(el('span', { class: 'icon-btn is-disabled', role: 'link', tabindex: '-1', 'aria-disabled': 'true', title: "PDF isn't available for this report", 'aria-label': 'PDF unavailable for ' + title }, icon('download', 17)));
    }

    const removeBtn = el('button', { type: 'button', class: 'icon-btn icon-btn-danger', title: 'Remove report', 'aria-label': 'Remove report: ' + title }, icon('trash', 17));
    actions.append(removeBtn);

    const row = el('article', { class: 'report-row', 'data-report-id': str(item.id), 'aria-label': title }, main, actions);
    removeBtn.addEventListener('click', () => requestRemoveReport(item, row, token));
    return row;
  }

  function renderRecent(token) {
    const list = document.getElementById('recent-list');
    if (!list) return;
    clear(list);
    list.setAttribute('aria-busy', 'false');
    const items = state.home.recentReports || [];
    updateRecentMeta();
    if (!items.length) {
      list.append(buildEmptyRecent());
      return;
    }
    for (const item of items) list.append(buildReportRow(item, token));
  }

  function renderRecentError(token, err) {
    const list = document.getElementById('recent-list');
    if (!list) return;
    clear(list);
    list.setAttribute('aria-busy', 'false');
    const retry = el('button', { type: 'button', class: 'btn btn-outline btn-sm' }, icon('refresh', 15), 'Retry');
    retry.addEventListener('click', () => {
      if (state.overlay) return;
      const controller = new AbortController();
      state.home.recentController = controller;
      loadRecent(token, controller);
    });
    const copy = err && err.message ? "Couldn't load recent reports. " + err.message : "Couldn't load recent reports right now.";
    list.append(el('div', { class: 'recent-error' },
      el('div', { class: 'err-copy' }, icon('alert', 17), el('span', { text: copy })),
      retry
    ));
    const meta = document.getElementById('recent-meta');
    if (meta) meta.textContent = 'Stored on this machine. Newest first.';
  }

  async function requestRemoveReport(item, row, token) {
    if (state.overlay) return;
    const title = nonEmpty(item.report_title) ? item.report_title : 'this report';
    const confirmed = await openConfirmDialog({
      title: 'Remove this report?',
      message: 'This permanently deletes ',
      strong: title,
      messageAfter: ' — along with its charts and PDF — from this machine. This can’t be undone.',
      confirmLabel: 'Remove report',
      cancelLabel: 'Keep report',
      tone: 'danger',
    });
    if (!confirmed) return;
    row.setAttribute('aria-busy', 'true');
    for (const button of row.querySelectorAll('button')) button.disabled = true;
    try {
      await fetchJson('/api/reports/' + encodeURIComponent(item.id), { method: 'DELETE' });
      state.home.recentReports = (state.home.recentReports || []).filter((r) => r.id !== item.id);
      if (isTrueNumber(state.home.recentTotal)) {
        state.home.recentTotal = Math.max(0, Number(state.home.recentTotal) - 1);
      }
      row.classList.add('is-removing');
      await new Promise((resolve) => {
        const timer = setTimeout(resolve, motionOK() ? 240 : 0);
        state.home.timers.push(timer);
      });
      row.remove();
      updateRecentMeta();
      const list = document.getElementById('recent-list');
      if (list && !(state.home.recentReports || []).length && token === state.routeToken) {
        list.append(buildEmptyRecent());
      }
    } catch (err) {
      row.removeAttribute('aria-busy');
      for (const button of row.querySelectorAll('button')) button.disabled = false;
      openMessageDialog({
        title: "The report couldn't be removed",
        message: err && err.message ? err.message : 'The local service did not remove the report. Please try again.',
        tone: 'error',
      });
    }
  }

  /* ======================================================================
   *  Dialogs
   * ==================================================================== */
  function openConfirmDialog(opts) {
    return new Promise((resolve) => {
      const root = document.getElementById('dialog-root');
      if (!root) { resolve(false); return; }
      closeDialogs();
      let settled = false;
      const finish = (value) => {
        if (settled) return;
        settled = true;
        resolve(value);
      };
      const dialog = el('dialog', { class: 'modal', 'aria-labelledby': 'confirm-title', 'aria-describedby': 'confirm-copy' },
        el('div', { class: 'modal-inner' },
          el('span', { class: 'modal-icon', 'aria-hidden': 'true' }, icon(opts.tone === 'danger' ? 'trash' : 'info', 21)),
          el('h2', { class: 'modal-title', id: 'confirm-title', text: opts.title }),
          el('p', { class: 'modal-copy', id: 'confirm-copy' },
            opts.message || '',
            opts.strong ? el('strong', { text: opts.strong }) : null,
            opts.messageAfter || ''
          ),
          el('div', { class: 'modal-actions' },
            el('button', { type: 'button', class: 'btn btn-outline', 'data-act': 'cancel', text: opts.cancelLabel || 'Cancel' }),
            el('button', { type: 'button', class: opts.tone === 'danger' ? 'btn btn-danger' : 'btn btn-ink', 'data-act': 'confirm', text: opts.confirmLabel || 'Confirm' })
          )
        )
      );
      root.append(dialog);
      dialog.addEventListener('click', (event) => {
        const target = event.target instanceof Element ? event.target : null;
        const action = target ? target.closest('[data-act]') : null;
        if (action) {
          dialog.close(action.getAttribute('data-act') === 'confirm' ? 'confirm' : 'cancel');
        } else if (event.target === dialog) {
          dialog.close('cancel');
        }
      });
      dialog.addEventListener('cancel', () => finish(false));
      dialog.addEventListener('close', () => {
        finish(dialog.returnValue === 'confirm');
        dialog.remove();
      });
      dialog.showModal();
    });
  }

  function openMessageDialog(opts) {
    const root = document.getElementById('dialog-root');
    if (!root) return;
    closeDialogs();
    const dialog = el('dialog', { class: 'modal', 'aria-labelledby': 'msg-title', 'aria-describedby': 'msg-copy' },
      el('div', { class: 'modal-inner' },
        el('span', { class: 'modal-icon', 'aria-hidden': 'true' }, icon(opts.tone === 'error' ? 'alert' : 'info', 21)),
        el('h2', { class: 'modal-title', id: 'msg-title', text: opts.title || 'Something went wrong' }),
        el('p', { class: 'modal-copy', id: 'msg-copy', text: opts.message || 'Please try again.' }),
        el('div', { class: 'modal-actions' },
          el('button', { type: 'button', class: 'btn btn-ink', 'data-close': '', text: 'Close' })
        )
      )
    );
    root.append(dialog);
    dialog.addEventListener('click', (event) => {
      const target = event.target instanceof Element ? event.target : null;
      if (event.target === dialog || (target && target.closest('[data-close]'))) dialog.close();
    });
    dialog.addEventListener('close', () => dialog.remove());
    dialog.showModal();
  }

  /* ======================================================================
   *  Analysis loading overlay
   * ==================================================================== */
  const OVERLAY_STAGES = [
    'Reading your table',
    'Profiling columns',
    'Local AI is choosing comparisons',
    'Running tests & assumption checks',
    'Composing figures & PDF',
  ];
  const STAGE_START_MS = [0, 2300, 5400, 9800, 15500];
  const ML_OVERLAY_STAGES = [
    'Reading your table',
    'Profiling columns',
    'Local AI is choosing comparisons',
    'Running tests & assumption checks',
    'Comparing predictive models',
    'Evaluating the winner',
    'Composing figures & PDF',
  ];
  const ML_STAGE_START_MS = [0, 2300, 5400, 9800, 17000, 40000, 76000];
  const TRAIN_OVERLAY_STAGES = [
    'Preparing the modelling table',
    'Choosing candidate models',
    'Comparing predictive models',
    'Evaluating the winner',
    'Writing the model report',
  ];
  const TRAIN_STAGE_START_MS = [0, 1800, 5000, 18000, 40000];
  const OVERLAY_MODES = {
    generate: {
      stages: OVERLAY_STAGES,
      starts: STAGE_START_MS,
      title: 'Composing your report',
      eyebrow: 'ANALYSIS IN PROGRESS',
      slowAt: 20000,
      slow: 'Taking a little longer than usual — larger tables and local models can need a few minutes. Your data is still being processed locally. Keep this tab open.',
      successTitle: 'Your report is ready',
      successEyebrow: 'COMPLETE',
      successLive: 'Your report is ready. Opening it now.',
    },
    'generate-ml': {
      stages: ML_OVERLAY_STAGES,
      starts: ML_STAGE_START_MS,
      title: 'Composing your report',
      eyebrow: 'ANALYSIS IN PROGRESS',
      slowAt: 35000,
      slow: 'Training and comparing models takes longer than a plain analysis — usually one to three minutes, and longer for large tables. Your data is still being processed locally. Keep this tab open.',
      successTitle: 'Your report is ready',
      successEyebrow: 'COMPLETE',
      successLive: 'Your report is ready. Opening it now.',
    },
    train: {
      stages: TRAIN_OVERLAY_STAGES,
      starts: TRAIN_STAGE_START_MS,
      title: 'Training a predictive model',
      eyebrow: 'MODEL TRAINING IN PROGRESS',
      slowAt: 25000,
      slow: 'Training and comparing candidate models can take several minutes, especially for larger tables. Keep this tab open — your data is still being processed locally.',
      successTitle: 'Your model is ready',
      successEyebrow: 'COMPLETE',
      successLive: 'Your model is ready. Updating the report now.',
    },
  };

  function formatElapsed(ms) {
    const total = Math.max(0, Math.floor(ms / 1000));
    return pad2(Math.floor(total / 60)) + ':' + pad2(total % 60);
  }

  function openOverlay(opts) {
    if (state.overlay) return;
    const root = document.getElementById('overlay-root');
    if (!root) return;
    clear(root);
    const mode = OVERLAY_MODES[opts.mode] || OVERLAY_MODES.generate;

    const stageEls = [];
    const stagesList = el('ol', { class: 'overlay-stages', 'aria-label': 'Analysis progress' });
    mode.stages.forEach((label) => {
      const li = el('li', { class: 'stage' },
        el('span', { class: 'stage-marker', 'aria-hidden': 'true' }, el('span', { class: 'stage-dot' }), icon('check', 12)),
        el('span', { class: 'stage-label', text: label })
      );
      stageEls.push(li);
      stagesList.append(li);
    });

    const timerEl = el('span', { class: 'overlay-timer-value', text: '00:00' });
    const liveEl = el('p', { class: 'visually-hidden', role: 'status', 'aria-live': 'polite' });
    const slowEl = el('p', { class: 'overlay-slow', hidden: true, text: mode.slow });
    const fileLine = el('p', { class: 'overlay-file', id: 'overlay-desc' },
      icon('file', 16),
      el('span', {},
        el('span', { text: opts.fileName || 'your data' }),
        opts.note ? el('span', { class: 'overlay-file-note', text: ' · ' + opts.note }) : null
      )
    );

    const card = el('div', { class: 'overlay-card', tabindex: '-1' },
      el('div', { class: 'overlay-top' },
        el('span', { class: 'overlay-mark', 'aria-hidden': 'true', html: '<svg viewBox="0 0 46 46" fill="none"><g stroke="#E26449" stroke-width="3.2" stroke-linecap="round">' + rayPaths(23, 23, 9.5, 18.5, 8) + '</g><circle cx="23" cy="23" r="5" fill="#C99534"/></svg>' }),
        el('div', { class: 'overlay-timer' },
          el('span', { class: 'overlay-timer-label', text: 'Elapsed' }),
          timerEl
        )
      ),
      el('p', { class: 'eyebrow no-rule overlay-eyebrow', text: mode.eyebrow }),
      el('h2', { class: 'overlay-title', id: 'overlay-title', text: mode.title }),
      fileLine,
      opts.mlNote ? el('p', { class: 'overlay-ml' }, icon('chart', 15), el('span', { text: opts.mlNote })) : null,
      stagesList,
      slowEl,
      el('p', { class: 'overlay-foot' }, icon('lock', 15), el('span', { text: 'Processed locally · nothing leaves this machine. Keep this tab open while Lumen works.' })),
      liveEl
    );

    const dialog = el('dialog', { class: 'overlay-dialog', 'aria-labelledby': 'overlay-title', 'aria-describedby': 'overlay-desc' },
      el('div', { class: 'overlay' }, card)
    );
    root.append(dialog);
    dialog.addEventListener('cancel', (event) => event.preventDefault());
    try { dialog.showModal(); } catch (e) { dialog.setAttribute('open', ''); }
    document.body.classList.add('no-scroll');

    const overlay = {
      dialog, card, timerEl, slowEl, liveEl, stageEls,
      mode,
      stages: mode.stages,
      stageStarts: mode.starts,
      slowAt: mode.slowAt,
      startedAt: performance.now(),
      activeIndex: -1,
      timerId: null,
      complete: false,
    };
    state.overlay = overlay;

    setOverlayStage(0);
    try { card.focus({ preventScroll: true }); } catch (e) { /* ignore */ }

    overlay.timerId = window.setInterval(() => {
      if (state.overlay !== overlay) return;
      const elapsed = performance.now() - overlay.startedAt;
      timerEl.textContent = formatElapsed(elapsed);
      if (elapsed >= overlay.slowAt) slowEl.hidden = false;
      if (!overlay.complete) {
        let index = 0;
        for (let i = 0; i < overlay.stageStarts.length; i += 1) {
          if (elapsed >= overlay.stageStarts[i]) index = i;
        }
        if (index !== overlay.activeIndex) setOverlayStage(index);
      }
    }, 250);
  }

  function setOverlayStage(index) {
    const overlay = state.overlay;
    if (!overlay) return;
    const bounded = Math.max(0, Math.min(overlay.stageEls.length - 1, index));
    overlay.activeIndex = bounded;
    overlay.stageEls.forEach((li, i) => {
      li.classList.toggle('is-active', i === bounded);
      li.classList.remove('is-done');
    });
    overlay.liveEl.textContent = 'Step ' + (bounded + 1) + ' of ' + overlay.stageEls.length + ': ' + overlay.stages[bounded];
  }

  function finishOverlaySuccess() {
    const overlay = state.overlay;
    if (!overlay) return Promise.resolve();
    overlay.complete = true;
    if (overlay.timerId) {
      clearInterval(overlay.timerId);
      overlay.timerId = null;
    }
    overlay.timerEl.textContent = formatElapsed(performance.now() - overlay.startedAt);
    overlay.slowEl.hidden = true;
    overlay.card.classList.add('is-complete');
    for (const li of overlay.stageEls) {
      li.classList.remove('is-active');
      li.classList.add('is-done');
    }
    const title = overlay.card.querySelector('.overlay-title');
    if (title) title.textContent = overlay.mode.successTitle;
    const eyebrow = overlay.card.querySelector('.overlay-eyebrow');
    if (eyebrow) eyebrow.textContent = overlay.mode.successEyebrow;
    overlay.liveEl.textContent = overlay.mode.successLive;
    return new Promise((resolve) => setTimeout(resolve, motionOK() ? 700 : 200));
  }

  function closeOverlay() {
    const overlay = state.overlay;
    if (!overlay) return;
    if (overlay.timerId) clearInterval(overlay.timerId);
    state.overlay = null;
    try { overlay.dialog.close('done'); } catch (e) { /* ignore */ }
    overlay.dialog.remove();
    document.body.classList.remove('no-scroll');
  }

  async function runGeneration(opts) {
    if (state.overlay) return;
    hideUploadError();
    openOverlay({ fileName: opts.fileName, note: opts.note, mode: opts.mode, mlNote: opts.mlNote });
    try {
      let report;
      try {
        report = await opts.request();
      } catch (err) {
        throw err;
      }
      if (!report || typeof report !== 'object' || typeof report.id !== 'string' || !report.id) {
        throw new Error('The local service returned an incomplete report. Please try again.');
      }
      await finishOverlaySuccess();
      closeOverlay();
      const hash = '#/report/' + encodeURIComponent(report.id);
      if (location.hash === hash) route();
      else location.hash = hash;
    } catch (err) {
      closeOverlay();
      const message = err && err.message ? err.message : 'Something went wrong while composing the report. Please try again.';
      showUploadError(message);
    }
  }

  /* ======================================================================
   *  Report view — loading, errors & orchestration
   * ==================================================================== */
  function buildReportSkeleton() {
    const cards = [];
    for (let i = 0; i < 4; i += 1) cards.push(el('div', { class: 'skeleton rsk-card' }));
    return el('div', { class: 'report-skeleton' },
      el('div', { class: 'container' },
        el('div', { class: 'rsk-top' },
          el('div', { class: 'skeleton', style: { height: '14px', width: '128px' } }),
          el('div', { class: 'skeleton', style: { height: '16px', width: '320px', maxWidth: '74%' } }),
          el('div', { class: 'skeleton', style: { height: '58px', width: 'min(640px, 88%)', borderRadius: '12px', marginTop: '8px' } }),
          el('div', { class: 'skeleton', style: { height: '16px', width: 'min(440px, 62%)' } }),
          el('div', { class: 'skeleton', style: { height: '46px', width: '248px', borderRadius: '999px', marginTop: '10px' } })
        ),
        el('div', { class: 'rsk-grid' }, cards),
        el('div', { class: 'skeleton rsk-block' }),
        el('div', { class: 'skeleton rsk-block', style: { height: '230px' } })
      ),
      el('span', { class: 'visually-hidden', role: 'status', text: 'Loading report…' })
    );
  }

  function renderReportError(err, token) {
    const main = document.getElementById('main');
    if (!main) return;
    clear(main);
    main.removeAttribute('aria-busy');
    document.title = 'Report unavailable · Lumen';
    updateNavPdf(null);

    const status = err && err.status;
    let eyebrow = 'REPORT UNAVAILABLE';
    let title = "That report couldn't be opened.";
    let copy = err && err.message ? err.message : 'Something went wrong while loading the report. Please try again.';
    let retry = true;
    if (status === 404) {
      eyebrow = 'REPORT NOT FOUND';
      retry = false;
      title = "We couldn't find that report.";
      copy = (err && err.message ? err.message + ' ' : '') + 'It may have been removed from this machine. Head back to your reports and choose another.';
    } else if (err && err.kind === 'network') {
      eyebrow = 'CONNECTION PROBLEM';
      title = "We couldn't reach Lumen.";
      copy = err.message;
    }

    const actions = el('div', { class: 'state-actions' });
    if (retry) {
      const again = el('button', { type: 'button', class: 'btn btn-ink' }, icon('refresh', 18), 'Try again');
      again.addEventListener('click', () => route());
      actions.append(again);
    }
    actions.append(el('a', { class: 'btn ' + (retry ? 'btn-outline' : 'btn-ink'), href: '#/' }, icon('arrowLeft', 17), 'Back to all reports'));
    if (status === 404) {
      actions.append(el('a', { class: 'btn btn-outline', href: '#/', 'data-new-analysis': '' }, icon('plus', 17), 'New analysis'));
    }

    main.append(el('div', { class: 'container' },
      el('div', { class: 'state-wrap' },
        el('div', { class: 'state-card' },
          el('span', { class: 'state-mark', 'aria-hidden': 'true' }, icon(status === 404 ? 'sun' : 'alert', 26)),
          el('p', { class: 'eyebrow', text: eyebrow }),
          el('h1', { class: 'state-title', text: title }),
          el('p', { class: 'state-copy', text: copy }),
          actions
        )
      )
    ));
    focusMain();
  }

  async function renderReport(id, token) {
    const main = document.getElementById('main');
    if (!main) return;
    clear(main);
    document.title = 'Loading report · Lumen';
    main.setAttribute('aria-busy', 'true');
    main.append(buildReportSkeleton());
    window.scrollTo(0, 0);

    if (!/^[A-Za-z0-9_-]{1,80}$/.test(id)) {
      renderReportError({ status: 404, message: "That report link doesn't look right. Head back to your reports and choose one from the list." }, token);
      return;
    }

    const controller = new AbortController();
    state.report.controller = controller;
    state.report.id = id;
    try {
      const data = await fetchJson('/api/reports/' + encodeURIComponent(id), {}, controller.signal);
      if (token !== state.routeToken) return;
      if (!data || typeof data !== 'object' || typeof data.id !== 'string' || !data.id) {
        throw new Error('The local service returned an incomplete report.');
      }
      state.report.data = data;
      buildReportView(main, data);
    } catch (err) {
      if (err && err.name === 'AbortError') return;
      if (token !== state.routeToken) return;
      renderReportError(err, token);
    }
  }

  /* ======================================================================
   *  Report view — small building blocks
   * ==================================================================== */
  function statCard(label, value, note, ink = false) {
    return el('div', { class: 'stat-card' + (ink ? ' stat-card-ink' : '') },
      el('span', { class: 'stat-label', text: label }),
      el('span', { class: 'stat-value' }, value),
      el('span', { class: 'stat-note', text: note })
    );
  }

  function metaChip(iconNode, text, cls = '') {
    return el('span', { class: 'meta-chip' + (cls ? ' ' + cls : '') }, iconNode, el('span', { text }));
  }

  function statTile(label, value, sub, hot = false) {
    return el('div', { class: 'stat-tile' + (hot ? ' is-sig' : '') },
      el('span', { class: 'tile-k', text: label }),
      el('span', { class: 'tile-v', text: value || '—' }),
      sub ? el('span', { class: 'tile-sub', text: sub }) : null
    );
  }

  function labelLookup(report) {
    const map = new Map();
    for (const d of arr(report.data_dictionary)) {
      if (d && typeof d === 'object' && typeof d.name === 'string') map.set(d.name, d);
    }
    return function labelFor(name) {
      if (name === null || name === undefined || name === '') return '—';
      const entry = map.get(String(name));
      return entry && nonEmpty(entry.label) ? entry.label : String(name);
    };
  }

  function validCharts(report) {
    return arr(report.charts).filter((c) => c && typeof c === 'object' && safeLocalUrl(c.url));
  }

  /* ======================================================================
   *  Report view — masthead & subnav
   * ==================================================================== */
  function buildMasthead(report) {
    const file = obj(report.file);
    const model = obj(report.model);
    const plan = obj(report.plan);
    const ds = obj(report.dataset);
    const generated = report.generated_at || report.created_at;
    const title = nonEmpty(report.report_title) ? report.report_title : 'Untitled report';
    const ext = (nonEmpty(file.file_type) ? file.file_type : (fileExtension(file.name).replace('.', '') || 'data')).toUpperCase();
    const source = str(model.source || plan.source).toLowerCase();
    const fallbackAll = isFallbackModel(report) && source !== 'ollama+fallback';
    const partialFallback = source === 'ollama+fallback';

    const meta = el('div', { class: 'report-file' },
      el('span', { class: 'file-name' }, icon('file', 16), el('span', { text: str(file.name, 'Uploaded data') })),
      el('span', { class: 'badge badge-type', text: ext })
    );
    if (nonEmpty(file.sheet)) meta.append(el('span', { class: 'badge' }, icon('sheet', 13), el('span', { text: 'Sheet: ' + file.sheet })));
    if (isTrueNumber(ds.rows_analyzed) && isTrueNumber(ds.columns_analyzed)) {
      meta.append(el('span', { class: 'badge', text: int(ds.rows_analyzed) + ' rows × ' + int(ds.columns_analyzed) + ' variables' }));
    }
    if (fallbackAll) {
      meta.append(el('span', { class: 'badge badge-fallback' }, icon('alert', 13), el('span', { text: 'Rules-based fallback' })));
    } else if (model.name) {
      meta.append(el('span', { class: 'badge badge-model' }, icon('spark', 13), el('span', { text: str(model.name) + ' · local' })));
    }
    if (partialFallback) {
      meta.append(el('span', { class: 'badge badge-fallback' }, icon('alert', 13), el('span', { text: 'Partial rules fallback' })));
    }
    if (report.is_sample) meta.append(el('span', { class: 'badge badge-sample', text: 'Sample dataset' }));

    const pdfUrl = safeLocalUrl(report.pdf_url);
    const hasPdf = Boolean(report.pdf_available && pdfUrl);
    const actions = el('div', { class: 'report-actions' });
    if (hasPdf) {
      actions.append(el('a', { class: 'btn btn-ink', href: pdfUrl, download: '', title: 'Download the typeset PDF' }, icon('download', 18), 'Download PDF'));
    } else {
      actions.append(el('span', { class: 'btn btn-outline is-disabled', 'aria-disabled': 'true', role: 'link', title: "A PDF isn't available for this report. Everything is available to read below." },
        icon('download', 18), 'Download PDF'));
    }
    actions.append(el('a', { class: 'btn btn-outline', href: '#/', 'data-new-analysis': '' }, icon('plus', 18), 'New analysis'));

    let fallbackNote = null;
    if (source === 'rules' || (!partialFallback && fallbackAll)) {
      fallbackNote = "The local AI planner wasn't available for this run, so Lumen used its transparent rules-based planner. The plan, analyses, and validation notes are shown below.";
    } else if (partialFallback) {
      fallbackNote = 'Lumen completed part of the analysis plan with transparent rules when the local model left some slots unfilled. Every analysis used is listed below.';
    } else if (source && source !== 'ollama') {
      fallbackNote = 'Lumen completed part of the analysis plan with transparent rules when the local model left some slots unfilled. Every analysis used is listed below.';
    }

    return el('header', { class: 'report-masthead' },
      el('div', { class: 'masthead-art', 'aria-hidden': 'true', html: ART.mastheadSun }),
      el('div', { class: 'container masthead-inner' },
        el('nav', { class: 'crumbs', 'aria-label': 'Breadcrumb' },
          el('a', { href: '#/' }, icon('arrowLeft', 15), 'All reports')
        ),
        el('p', { class: 'eyebrow' },
          el('span', { text: 'AUTOMATED REPORT' }),
          el('span', { class: 'masthead-sep', 'aria-hidden': 'true', text: '·' }),
          el('time', { class: 'masthead-date', datetime: str(generated), text: fmtDate(generated, 'long') })
        ),
        el('h1', { class: 'report-title', text: title }),
        meta,
        actions,
        hasPdf ? null : el('p', { class: 'report-pdf-note' }, icon('info', 15), el('span', { text: "A PDF isn't available for this run. The full report is still here to read on screen." })),
        fallbackNote ? el('div', { class: 'fallback-note' }, icon('info', 16), el('span', { text: fallbackNote })) : null
      )
    );
  }

  function buildSubnav(defs) {
    const scroller = el('div', { class: 'subnav-scroller' });
    defs.forEach((def, i) => {
      scroller.append(el('a', {
        class: 'subnav-pill', href: '#' + def.id, 'data-scroll': def.id,
        'aria-current': i === 0 ? 'true' : null, text: def.label,
      }));
    });
    return el('nav', { class: 'report-subnav', 'aria-label': 'Report sections' },
      el('div', { class: 'container report-subnav-inner' }, scroller)
    );
  }

  /* ======================================================================
   *  Report view — sections
   * ==================================================================== */
  function buildSummary(report) {
    const ds = obj(report.dataset);
    const sig = obj(report.significance);
    const narrative = obj(report.narrative);
    const findings = arr(report.findings).filter((f) => f && typeof f === 'object');
    const tests = arr(report.tests);
    const wrap = el('div', { class: 'summary' });

    let overview = nonEmpty(narrative.overview) ? narrative.overview : '';
    if (!overview && (isTrueNumber(ds.rows_analyzed) || isTrueNumber(ds.columns_analyzed))) {
      overview = 'Lumen examined ' + int(ds.rows_analyzed) + ' records across ' + int(ds.columns_analyzed) + ' variables and composed this report from the cleaned table.';
    }
    if (overview) wrap.append(el('p', { class: 'overview-lead', text: overview }));

    const rawRows = isTrueNumber(ds.raw_rows) ? Number(ds.raw_rows) : null;
    const rowsRemoved = isTrueNumber(ds.rows_removed) ? Number(ds.rows_removed) : 0;
    const rowNote = rowsRemoved > 0
      ? int(rowsRemoved) + ' ' + plural(rowsRemoved, 'row') + ' removed in cleaning'
      : (rawRows !== null ? 'From ' + int(rawRows) + ' raw ' + plural(rawRows, 'row') : 'No rows removed');
    const varBits = [];
    if (isTrueNumber(ds.numeric_columns)) varBits.push(int(ds.numeric_columns) + ' numeric');
    if (isTrueNumber(ds.categorical_columns)) varBits.push(int(ds.categorical_columns) + ' categorical');
    const totalCells = isTrueNumber(ds.total_cells) ? Number(ds.total_cells) : null;
    const missingCells = isTrueNumber(ds.missing_cells) ? Number(ds.missing_cells) : 0;
    const completeness = isTrueNumber(ds.completeness_pct)
      ? Number(ds.completeness_pct)
      : (totalCells ? 100 * (1 - missingCells / totalCells) : null);
    const completeCount = totalCells !== null ? Math.max(0, totalCells - missingCells) : null;
    const nTests = isTrueNumber(sig.n_tests) ? Number(sig.n_tests) : tests.length;
    const nSig = isTrueNumber(sig.n_significant) ? Number(sig.n_significant) : findings.length;

    wrap.append(el('div', { class: 'stat-grid' },
      statCard('Records analysed', int(ds.rows_analyzed), rowNote),
      statCard('Variables', int(ds.columns_analyzed), varBits.join(' · ') || 'After cleaning'),
      statCard('Complete cells', isTrueNumber(completeness) ? num(completeness, 1) + '%' : '—',
        completeCount !== null && totalCells !== null ? int(completeCount) + ' of ' + int(totalCells) + ' cells' : 'Non-missing cells'),
      statCard('Significant tests',
        nTests > 0 ? [String(nSig), ' ', el('small', { text: 'of ' + nTests })] : '—',
        nTests > 0 ? 'At ' + alphaPct(sig.alpha) + '% FDR' : 'No eligible tests', true)
    ));

    let headline = nonEmpty(narrative.headline) ? narrative.headline : (findings[0] && nonEmpty(findings[0].title) ? findings[0].title : '');
    const headlineNote = nonEmpty(narrative.headline_note) ? narrative.headline_note : '';
    if (!headline && isTrueNumber(ds.rows_analyzed)) headline = 'A careful first look at the data';
    if (headline) {
      const callout = el('div', { class: 'headline-callout' },
        el('span', {
          class: 'headline-mark', 'aria-hidden': 'true',
          html: '<svg viewBox="0 0 28 28" width="26" height="26" fill="none"><g stroke="currentColor" stroke-width="2.2" stroke-linecap="round">' + rayPaths(14, 14, 5.5, 11, 8) + '</g><circle cx="14" cy="14" r="3" fill="#C99534"/></svg>',
        }),
        el('p', { class: 'eyebrow', text: 'HEADLINE' }),
        el('h3', { class: 'headline-title', text: headline }),
        headlineNote ? el('p', { class: 'headline-note', text: headlineNote }) : null
      );
      if (findings.length) {
        const jump = el('button', { type: 'button', class: 'link-inline', style: { marginTop: '14px' } }, 'Read the findings ', icon('arrowDown', 14));
        jump.addEventListener('click', () => scrollToId('sec-findings'));
        callout.append(jump);
      }
      wrap.append(callout);
    }
    return wrap;
  }

  function buildPlan(report) {
    const plan = obj(report.plan);
    const model = obj(report.model);
    const cleaning = obj(report.cleaning);
    const warnings = arr(report.warnings).filter(nonEmpty);
    const analyses = arr(plan.analyses).filter((a) => a && typeof a === 'object');
    const roles = arr(plan.column_roles).filter((r) => r && typeof r === 'object');
    const validationNotes = arr(plan.validation_notes).filter(nonEmpty);
    const flags = obj(plan.cleaning_flags);
    const labelFor = labelLookup(report);
    const source = str(plan.source || model.source);
    const wrap = el('div', { class: 'plan' });

    const meta = el('div', { class: 'plan-meta' });
    const planSourceKey = str(plan.source || model.source).toLowerCase();
    const showModelChip = nonEmpty(model.name) && planSourceKey !== 'rules';
    if (showModelChip) meta.append(metaChip(icon('spark', 14), str(model.name), 'is-teal'));
    else meta.append(metaChip(icon('alert', 14), 'Rules-based planner', 'is-amber'));
    meta.append(metaChip(icon('book', 14), plannerMode(source)));
    const latency = fmtLatency(model.latency_ms !== null && model.latency_ms !== undefined ? model.latency_ms : plan.latency_ms);
    if (latency) meta.append(metaChip(icon('clock', 14), 'Planned in ' + latency));
    if (analyses.length) meta.append(metaChip(icon('flask', 14), analyses.length + ' planned ' + plural(analyses.length, 'analysis', 'analyses')));
    wrap.append(meta);

    if (nonEmpty(plan.focus)) {
      wrap.append(el('p', { class: 'mini-label plan-focus-label', text: 'THE FOCUS' }));
      wrap.append(el('blockquote', { class: 'plan-focus', text: plan.focus }));
    }

    const grid = el('div', { class: 'pd-grid' });

    if (nonEmpty(plan.planner_note)) {
      grid.append(el('div', { class: 'pd-block' },
        el('h3', { class: 'pd-h', text: "PLANNER'S NOTE" }),
        el('p', { text: plan.planner_note })
      ));
    }

    if (analyses.length) {
      const list = el('ol', { class: 'plan-analysis-list' });
      analyses.forEach((a, i) => {
        const cols = arr(a.columns).filter((c) => c !== null && c !== undefined);
        let title;
        if (a.kind === 'group') title = labelFor(cols[0]) + ' by ' + labelFor(a.group);
        else if (cols.length >= 2) title = labelFor(cols[0]) + ' vs. ' + labelFor(cols[1]);
        else title = cols.map((c) => labelFor(c)).join(', ') || 'Analysis';
        const vars = [
          TEST_NAMES[a.test] || (nonEmpty(a.test) ? str(a.test).replace(/_/g, ' ') : ''),
          KIND_NAMES[a.kind] || (nonEmpty(a.kind) ? str(a.kind).replace(/_/g, ' ') : ''),
        ].filter(Boolean).join(' · ');
        list.append(el('li', { class: 'pa-item' },
          el('div', { class: 'pa-head' },
            el('span', { class: 'pa-num', text: pad2(i + 1) }),
            el('span', { class: 'pa-title', text: title }),
            originTag(a.origin)
          ),
          vars ? el('p', { class: 'pa-vars', text: vars }) : null,
          nonEmpty(a.question) ? el('p', { class: 'pa-q', text: a.question }) : null,
          nonEmpty(a.rationale) ? el('p', { class: 'pa-why', text: 'Why: ' + a.rationale }) : null
        ));
      });
      grid.append(el('div', { class: 'pd-block' }, el('h3', { class: 'pd-h', text: 'SELECTED ANALYSES' }), list));
    }

    const actions = arr(cleaning.actions).filter((a) => a && typeof a === 'object');
    if (actions.length || Object.keys(flags).length) {
      const block = el('div', { class: 'pd-block' }, el('h3', { class: 'pd-h', text: 'CLEANING & PREPARATION' }));
      if (actions.length) {
        const ul = el('ul', { class: 'pd-list' });
        for (const a of actions) {
          const count = isTrueNumber(a.count) ? Number(a.count) : 0;
          ul.append(el('li', {},
            el('strong', { text: str(a.label, 'Cleaning step') }),
            count > 0 ? el('span', { class: 'pd-count', text: int(count) }) : null,
            nonEmpty(a.detail) ? ' — ' + a.detail : ''
          ));
        }
        block.append(ul);
      }
      const flagRow = el('div', { class: 'flag-row' });
      if (flags.drop_footer_rows) flagRow.append(el('span', { class: 'chip chip-gold', text: 'Footer rows reviewed' }));
      if (flags.drop_sparse_columns) flagRow.append(el('span', { class: 'chip chip-gold', text: 'Mostly-missing columns removed' }));
      if (!flagRow.children.length) flagRow.append(el('span', { class: 'chip chip-muted', text: 'No extra model-guided cleaning' }));
      block.append(flagRow);
      grid.append(block);
    }

    if (validationNotes.length) {
      grid.append(el('div', { class: 'pd-block' },
        el('h3', { class: 'pd-h', text: 'PLANNER VALIDATION' }),
        el('ul', { class: 'pd-list' }, validationNotes.map((note) => el('li', { text: note })))
      ));
    }

    if (warnings.length) {
      grid.append(el('div', { class: 'pd-block pd-wide' },
        el('h3', { class: 'pd-h', text: 'DATA NOTES & ADJUSTMENTS' }),
        el('ul', { class: 'pd-list' }, warnings.map((w) => el('li', { text: w })))
      ));
    }

    if (roles.length) {
      const groups = new Map();
      for (const r of roles) {
        const key = nonEmpty(r.role_label) ? r.role_label : (nonEmpty(r.role) ? str(r.role).replace(/_/g, ' ') : 'Other');
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(r);
      }
      const roleWrap = el('div', { class: 'role-groups' });
      for (const [roleName, items] of groups) {
        const ul = el('ul', { class: 'role-list' });
        for (const r of items) {
          const label = nonEmpty(r.label) ? r.label : str(r.column, 'Column');
          const raw = str(r.column);
          ul.append(el('li', {},
            el('span', { class: 'role-col', text: label }),
            raw && raw !== label ? el('span', { class: 'role-colname', text: raw }) : null,
            originTag(r.source)
          ));
        }
        roleWrap.append(el('div', { class: 'plan-role-group' },
          el('div', { class: 'role-head' },
            el('span', { class: 'role-name', text: roleName }),
            el('span', { class: 'role-count', text: items.length + ' ' + plural(items.length, 'column') })
          ),
          ul
        ));
      }
      grid.append(el('div', { class: 'pd-block pd-wide' }, el('h3', { class: 'pd-h', text: 'COLUMN ROLES' }), roleWrap));
    }

    const body = el('div', { class: 'pd-body' },
      grid.children.length ? grid : el('p', { style: { margin: '14px 0 0', fontSize: '0.85rem', color: 'var(--muted)' }, text: 'No planning details were recorded for this report.' })
    );

    wrap.append(el('details', { class: 'plan-details' },
      el('summary', {},
        el('span', { class: 'pd-icon', 'aria-hidden': 'true' }, icon('book', 17)),
        el('span', { class: 'pd-label' },
          el('span', { class: 'pd-title', text: 'Open the working papers' }),
          el('span', { class: 'pd-sub', text: 'Planner notes, selected analyses, cleaning, column roles & data notes' })
        ),
        icon('chevronDown', 18, 'pd-chevron')
      ),
      body
    ));
    return wrap;
  }

  function buildFindings(report) {
    const findings = arr(report.findings).filter((f) => f && typeof f === 'object');
    const tests = arr(report.tests);
    const sig = obj(report.significance);
    const charts = validCharts(report);
    const alpha = alphaPct(sig.alpha);

    if (!findings.length) {
      const nTests = isTrueNumber(sig.n_tests) ? Number(sig.n_tests) : tests.length;
      const skipped = isTrueNumber(sig.n_skipped) ? Number(sig.n_skipped) : 0;
      let title = 'A descriptive report';
      let copy = 'No eligible group or association tests were planned for this table, so this report focuses on careful description. The summaries and data dictionary below still tell you a lot about what you have.';
      if (nTests > 0) {
        title = 'No tests survived FDR correction';
        copy = 'At the ' + alpha + '% false-discovery threshold, none of the ' + nTests + ' planned ' + plural(nTests, 'test') + ' passed Benjamini–Hochberg correction. That is a legitimate result, not a failure — it usually means the signal is not strong enough to separate from noise at this sample size. The descriptive patterns and figures below remain useful.';
      }
      if (skipped > 0) {
        copy += ' ' + skipped + ' planned ' + plural(skipped, 'test') + " couldn't be computed; the details are in the data notes.";
      }
      const content = el('div', {},
        el('h3', { class: 'calm-title', text: title }),
        el('p', { class: 'calm-copy', text: copy })
      );
      if (tests.length) {
        const link = el('button', { type: 'button', class: 'link-inline', style: { marginTop: '12px' } }, 'Read the tests ', icon('arrowDown', 14));
        link.addEventListener('click', () => scrollToId('sec-tests'));
        content.append(link);
      }
      return el('div', { class: 'calm-callout' },
        el('span', { class: 'calm-icon', 'aria-hidden': 'true' }, icon(nTests > 0 ? 'sun' : 'book', 22)),
        content
      );
    }

    const chartIndex = new Map(charts.map((c, i) => [str(c.id), i]));
    const grid = el('div', { class: 'findings-grid' });
    findings.forEach((f, i) => {
      const top = el('div', { class: 'finding-top' });
      const kind = KIND_NAMES[f.kind] || (nonEmpty(f.kind) ? str(f.kind).replace(/_/g, ' ') : '');
      if (kind) top.append(el('span', { class: 'finding-chip chip-test', text: kind }));
      if (nonEmpty(f.test_label)) top.append(el('span', { class: 'finding-chip chip-test', text: f.test_label }));

      const chips = el('div', { class: 'finding-chips' });
      if (nonEmpty(f.p_display)) chips.append(el('span', { class: 'finding-chip', text: f.p_display }));
      if (nonEmpty(f.q_display)) chips.append(el('span', { class: 'finding-chip chip-q', text: f.q_display }));
      if (nonEmpty(f.effect_display)) chips.append(el('span', { class: 'finding-chip chip-effect', text: f.effect_display }));
      if (f.chart_id && chartIndex.has(str(f.chart_id))) {
        const ci = chartIndex.get(str(f.chart_id));
        const link = el('button', { type: 'button', class: 'finding-chip chip-link link-inline' }, 'See Figure ' + pad2(ci + 1), icon('arrowDown', 13));
        link.addEventListener('click', () => {
          const target = document.getElementById('figure-' + pad2(ci + 1));
          if (target) target.scrollIntoView({ behavior: motionOK() ? 'smooth' : 'auto', block: 'center' });
        });
        chips.append(link);
      }

      grid.append(el('article', { class: 'finding-card' },
        el('span', { class: 'finding-num', 'aria-hidden': 'true', text: pad2(i + 1) }),
        el('div', { class: 'finding-main' },
          top.children.length ? top : null,
          el('h3', { class: 'finding-title', text: nonEmpty(f.title) ? f.title : 'Finding' }),
          nonEmpty(f.summary) ? el('p', { class: 'finding-summary', text: f.summary }) : null,
          chips.children.length ? chips : null
        )
      ));
    });
    return grid;
  }

  function buildFigureGrid(charts, opts = {}) {
    const idPrefix = opts.idPrefix || 'figure-';
    const labelPrefix = opts.labelPrefix || 'Figure';
    const a11yPrefix = opts.a11yPrefix || 'figure';
    const grid = el('div', { class: (opts.gridClass || 'figures-grid') + (charts.length === 1 ? ' is-single' : '') });
    charts.forEach((chart, i) => {
      const num = pad2(i + 1);
      const title = nonEmpty(chart.title) ? chart.title : labelPrefix + ' ' + num;
      const subtitle = nonEmpty(chart.subtitle) ? chart.subtitle : '';
      const url = safeLocalUrl(chart.url);
      const img = el('img', { src: url, alt: title + (subtitle ? '. ' + subtitle : ''), loading: 'lazy', decoding: 'async', draggable: 'false' });
      const openBtn = el('button', { type: 'button', class: 'chart-open', 'aria-label': 'Open ' + a11yPrefix + ' ' + num + ' at full size: ' + title },
        img, el('span', { class: 'chart-zoom', 'aria-hidden': 'true' }, icon('zoom', 16)));
      img.addEventListener('error', () => {
        clear(openBtn);
        openBtn.disabled = true;
        openBtn.style.cursor = 'default';
        openBtn.removeAttribute('aria-label');
        openBtn.append(el('span', { class: 'chart-fallback', text: "This figure couldn't be loaded. The report text and tables are unaffected." }));
      });
      openBtn.addEventListener('click', () => openLightbox(charts, i, { labelPrefix, a11yPrefix }));

      grid.append(el('article', { class: 'chart-card', id: idPrefix + num },
        el('div', { class: 'chart-head' },
          el('div', {},
            el('span', { class: 'fig-no', text: labelPrefix + ' ' + num }),
            el('h3', { class: 'chart-title', text: title }),
            subtitle ? el('p', { class: 'chart-sub', text: subtitle }) : null
          )
        ),
        openBtn,
        el('div', { class: 'chart-foot' },
          el('p', { class: 'chart-caption', text: nonEmpty(chart.caption) ? chart.caption : 'Select the figure to enlarge it.' })
        )
      ));
    });
    return grid;
  }

  function buildFigures(report, charts) {
    return buildFigureGrid(charts, { idPrefix: 'figure-', labelPrefix: 'Figure', a11yPrefix: 'figure' });
  }

  function openLightbox(charts, index, opts = {}) {
    const root = document.getElementById('dialog-root');
    if (!root) return;
    const current = Math.max(0, Math.min(charts.length - 1, index));
    const chart = charts[current];
    const url = safeLocalUrl(chart.url);
    if (!url) return;
    closeDialogs();
    const num = pad2(current + 1);
    const labelPrefix = opts.labelPrefix || 'Figure';
    const a11yPrefix = opts.a11yPrefix || 'figure';
    const title = nonEmpty(chart.title) ? chart.title : labelPrefix + ' ' + num;
    const subtitle = nonEmpty(chart.subtitle) ? chart.subtitle : '';
    const img = el('img', { src: url, alt: title + (subtitle ? '. ' + subtitle : ''), decoding: 'async' });
    const figure = el('figure', { class: 'lightbox-figure' }, img);
    img.addEventListener('error', () => {
      clear(figure);
      figure.append(el('span', { class: 'chart-fallback', text: "This figure couldn't be loaded right now." }));
    });

    const dialog = el('dialog', { class: 'lightbox', 'aria-labelledby': 'lightbox-title' },
      el('div', { class: 'lightbox-inner' },
        el('div', { class: 'lightbox-head' },
          el('div', {},
            el('span', { class: 'fig-no', text: labelPrefix + ' ' + num }),
            el('h2', { class: 'lightbox-title', id: 'lightbox-title', text: title }),
            subtitle ? el('p', { class: 'chart-sub', text: subtitle }) : null
          ),
          el('button', { type: 'button', class: 'icon-btn', 'aria-label': 'Close ' + a11yPrefix, 'data-lightbox-close': '' }, icon('close', 18))
        ),
        figure,
        el('div', { class: 'lightbox-caption' },
          nonEmpty(chart.caption) ? el('p', { text: chart.caption }) : null
        )
      )
    );
    root.append(dialog);
    dialog.addEventListener('click', (event) => {
      const target = event.target instanceof Element ? event.target : null;
      if (event.target === dialog || (target && target.closest('[data-lightbox-close]'))) dialog.close();
    });
    dialog.addEventListener('close', () => dialog.remove());
    try { dialog.showModal(); } catch (e) { dialog.setAttribute('open', ''); }
    const closeBtn = dialog.querySelector('[data-lightbox-close]');
    if (closeBtn) {
      try { closeBtn.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
    }
  }

  function buildTests(report) {
    const tests = arr(report.tests).filter((t) => t && typeof t === 'object');
    const stack = el('div', { class: 'tests-stack' });

    tests.forEach((t, i) => {
      const index = isTrueNumber(t.index) ? Number(t.index) : i + 1;
      const significant = Boolean(t.significant);
      const effect = obj(t.effect);

      const head = el('div', { class: 'test-head' },
        el('span', { class: 'test-id' },
          el('span', { class: 'test-no', text: 'Test ' + pad2(index) }),
          el('span', { text: nonEmpty(t.test_label) ? t.test_label : 'Statistical test' })
        ),
        el('div', { class: 'test-chips' },
          isTrueNumber(t.n) ? el('span', { class: 'chip chip-muted', text: 'n = ' + int(t.n) }) : null,
          originTag(t.origin),
          el('span', { class: 'status-chip ' + (significant ? 'status-sig' : 'status-ns') },
            el('span', { class: 'status-dot', 'aria-hidden': 'true' }),
            significant ? 'Significant' : 'Not significant'
          )
        )
      );

      const body = el('div', { class: 'test-body' },
        el('h3', { class: 'test-title', text: nonEmpty(t.title) ? t.title : (nonEmpty(t.test_label) ? t.test_label : 'Statistical test') }),
        nonEmpty(t.question) ? el('p', { class: 'test-question', text: t.question }) : null,
        nonEmpty(t.summary) ? el('p', { class: 'test-summary', text: t.summary }) : null
      );

      const effectValue = nonEmpty(t.effect_display)
        ? t.effect_display
        : (effect.name && isTrueNumber(effect.value) ? effect.name + ': ' + num(effect.value, 2) : '—');
      body.append(el('div', { class: 'stat-tiles' },
        statTile('Test statistic', nonEmpty(t.statistic_display) ? t.statistic_display : num(t.statistic, 2), nonEmpty(t.test_label) ? t.test_label : (TEST_NAMES[t.test] || '')),
        statTile('p-value', nonEmpty(t.p_display) ? t.p_display : fmtP(t.p_value), 'Two-sided'),
        statTile('FDR q-value', nonEmpty(t.q_display) ? t.q_display : fmtP(t.q_value, 'q'), 'Benjamini–Hochberg', significant),
        statTile('Effect size', effectValue, nonEmpty(effect.name) ? effect.name : 'Effect estimate')
      ));

      if (nonEmpty(t.adaptation_note)) {
        body.append(el('div', { class: 'note-callout note-amber' }, icon('info', 16), el('span', { text: t.adaptation_note })));
      } else if (t.test_changed) {
        body.append(el('div', { class: 'note-callout note-plain' }, icon('info', 16),
          el('span', { text: 'The test was adjusted from the original plan to suit this table. The reported result reflects the adjusted test.' })));
      }

      const assumptions = arr(t.assumptions).filter((a) => a && typeof a === 'object');
      if (assumptions.length) {
        const list = el('ul', { class: 'assumption-list' });
        for (const a of assumptions) {
          let cls = 'ass-info';
          let label = 'Info';
          let iconName = 'info';
          if (a.passed === true) { cls = 'ass-pass'; label = 'Pass'; iconName = 'check'; }
          else if (a.passed === false) { cls = 'ass-review'; label = 'Review'; iconName = 'alert'; }
          list.append(el('li', { class: 'assumption' },
            el('span', { class: 'assumption-status ' + cls }, icon(iconName, 12), el('span', { text: label })),
            el('div', {},
              el('div', { class: 'assumption-name', text: str(a.name, 'Assumption check') }),
              nonEmpty(a.detail) ? el('div', { class: 'assumption-detail', text: a.detail }) : null
            )
          ));
        }
        body.append(el('div', { class: 'test-block' },
          el('p', { class: 'test-block-title' }, icon('flask', 13), el('span', { text: 'ASSUMPTION CHECKS' })),
          list
        ));
      }

      const sensitivity = obj(t.sensitivity);
      if (Object.keys(sensitivity).length) {
        const label = nonEmpty(sensitivity.label) ? sensitivity.label : (TEST_NAMES[sensitivity.test] || str(sensitivity.test, 'Sensitivity check'));
        const bits = [];
        if (isTrueNumber(sensitivity.statistic)) bits.push('Statistic ' + num(sensitivity.statistic, 2));
        if (isTrueNumber(sensitivity.p_value)) bits.push(fmtP(sensitivity.p_value));
        body.append(el('div', { class: 'sensitivity-box' },
          el('div', { class: 'sens-title' },
            el('span', { class: 'sens-label', text: 'Sensitivity check' }),
            el('span', { text: label })
          ),
          bits.length ? el('p', { class: 'sens-result', text: bits.join(' · ') }) : null,
          nonEmpty(sensitivity.note) ? el('p', { class: 'sens-note', text: sensitivity.note }) : null
        ));
      }

      const ph = obj(t.posthoc);
      const comps = arr(ph.comparisons).filter((c) => c && typeof c === 'object');
      if (significant && comps.length) {
        const hasMean = comps.some((c) => isTrueNumber(c.mean_difference));
        const table = el('table', { class: 'mini-table' },
          el('thead', {}, el('tr', {},
            el('th', { scope: 'col', text: 'Comparison' }),
            el('th', { scope: 'col', class: 'num', text: hasMean ? 'Mean diff.' : 'Median diff.' }),
            el('th', { scope: 'col', class: 'num', text: 'Adj. p' }),
            el('th', { scope: 'col', text: 'Effect' }),
            el('th', { scope: 'col', text: 'Result' })
          )),
          el('tbody', {}, comps.map((c) => {
            const diffVal = isTrueNumber(c.mean_difference) ? c.mean_difference : (isTrueNumber(c.median_difference) ? c.median_difference : null);
            const eff = obj(c.effect);
            const effText = eff.name
              ? eff.name + (isTrueNumber(eff.value) ? ' = ' + num(eff.value, 2) : '')
              : (isTrueNumber(eff.value) ? num(eff.value, 2) : '—');
            return el('tr', {},
              el('td', { text: str(c.group_a, 'Group A') + ' vs. ' + str(c.group_b, 'Group B') }),
              el('td', { class: 'num', text: num(diffVal, 2) }),
              el('td', { class: 'num ' + (c.significant ? 'sig-yes' : 'sig-no'), text: pValueText(c.p_adjusted) }),
              el('td', { text: effText }),
              el('td', { class: c.significant ? 'sig-yes' : 'sig-no', text: c.significant ? 'Significant' : 'Not significant' })
            );
          }))
        );
        const metaBits = [
          nonEmpty(ph.method) ? ph.method + ' adjustment' : '',
          nonEmpty(ph.pairwise_test) ? 'Pairwise: ' + ph.pairwise_test : '',
          isTrueNumber(ph.n_significant) ? int(ph.n_significant) + ' of ' + comps.length + ' significant' : '',
        ].filter(Boolean).join(' · ');
        body.append(el('div', { class: 'posthoc' },
          el('div', { class: 'posthoc-head' },
            el('span', { class: 'posthoc-title', text: 'Post-hoc comparisons' }),
            metaBits ? el('span', { class: 'posthoc-meta', text: metaBits }) : null
          ),
          el('div', { class: 'table-scroll', tabindex: '0', role: 'region', 'aria-label': 'Post-hoc comparisons table' }, table)
        ));
      }

      if (nonEmpty(t.rationale)) {
        body.append(el('div', { class: 'why-this' },
          el('p', { class: 'mini-label', text: 'WHY THIS TEST' }),
          el('p', { text: t.rationale })
        ));
      }

      stack.append(el('article', { class: 'test-card' }, head, body));
    });
    return stack;
  }

  /* ---------- Descriptives & data dictionary --------------------------------- */
  function varCell(label, raw, roleLabel) {
    const display = nonEmpty(label) ? label : str(raw, '—');
    const rawText = raw === null || raw === undefined ? '' : str(raw);
    return el('div', { class: 'var-cell' },
      el('span', { class: 'var-label', text: display }),
      rawText && rawText !== display ? el('span', { class: 'var-raw', text: rawText }) : null,
      nonEmpty(roleLabel) ? el('span', { class: 'var-role', text: roleLabel }) : null
    );
  }

  function descriptiveTable(cls, cols, rows) {
    return el('table', { class: 'data-table ' + cls },
      el('thead', {}, el('tr', {}, cols.map(([label, numeric]) => el('th', { scope: 'col', class: numeric ? 'num' : null, text: label })))),
      el('tbody', {}, rows)
    );
  }

  function buildDescriptiveTable(group, roleLabels) {
    if (group.key === 'numeric') {
      const cols = [['Variable', false], ['n', true], ['Mean', true], ['SD', true], ['Median', true], ['IQR', true], ['Min', true], ['Max', true], ['Skew', true]];
      const rows = group.rows.filter((r) => r && typeof r === 'object').map((r) => {
        const iqr = isTrueNumber(r.iqr) ? r.iqr : (isTrueNumber(r.q3) && isTrueNumber(r.q1) ? Number(r.q3) - Number(r.q1) : null);
        return el('tr', {},
          el('td', {}, varCell(r.label, r.column, roleLabels.get(str(r.column)) || '')),
          el('td', { class: 'num', text: int(r.n) }),
          el('td', { class: 'num', text: num(r.mean) }),
          el('td', { class: 'num', text: num(r.std) }),
          el('td', { class: 'num', text: num(r.median) }),
          el('td', { class: 'num', text: num(iqr) }),
          el('td', { class: 'num', text: num(r.min) }),
          el('td', { class: 'num', text: num(r.max) }),
          el('td', { class: 'num', text: num(r.skewness) })
        );
      });
      return descriptiveTable('numeric-table', cols, rows);
    }

    if (group.key === 'categorical') {
      const cols = [['Variable', false], ['n', true], ['Categories', true], ['Most common', false], ['Top levels', false]];
      const rows = group.rows.filter((r) => r && typeof r === 'object').map((r) => {
        const top = arr(r.top_levels).filter((t) => t && typeof t === 'object').slice(0, 4);
        const dist = el('div', { class: 'dist-cell' });
        if (!top.length) {
          dist.append(el('span', { class: 'dist-pct', text: '—' }));
        } else {
          for (const level of top) {
            const share = isTrueNumber(level.share_pct) ? Number(level.share_pct) : 0;
            const value = str(level.value, '(blank)');
            const width = Math.max(3, Math.min(100, share)) + '%';
            dist.append(el('div', { class: 'dist-row' },
              el('span', { class: 'dist-name', title: value + (isTrueNumber(level.count) ? ' — ' + int(level.count) + ' records' : ''), text: value }),
              el('span', { class: 'dist-track', 'aria-hidden': 'true' }, el('span', { class: 'dist-fill', style: { width } })),
              el('span', { class: 'dist-pct', text: num(share, 1) + '%' })
            ));
          }
        }
        return el('tr', {},
          el('td', {}, varCell(r.label, r.column, roleLabels.get(str(r.column)) || '')),
          el('td', { class: 'num', text: int(r.n) }),
          el('td', { class: 'num', text: int(r.unique) }),
          el('td', {}, el('div', { class: 'mode-cell' },
            el('div', { class: 'mode-value', text: nonEmpty(r.mode) ? r.mode : '—' }),
            isTrueNumber(r.mode_pct) ? el('div', { class: 'mode-pct', text: num(r.mode_pct, 1) + '% of available cases' }) : null
          )),
          el('td', {}, dist)
        );
      });
      return descriptiveTable('categorical-table', cols, rows);
    }

    const cols = [['Variable', false], ['n', true], ['Earliest', false], ['Latest', false]];
    const rows = group.rows.filter((r) => r && typeof r === 'object').map((r) => el('tr', {},
      el('td', {}, varCell(r.label, r.column, roleLabels.get(str(r.column)) || '')),
      el('td', { class: 'num', text: int(r.n) }),
      el('td', { text: fmtDate(r.min, 'short') }),
      el('td', { text: fmtDate(r.max, 'short') })
    ));
    return descriptiveTable('datetime-table', cols, rows);
  }

  function buildDictionaryTable(dict) {
    const rows = dict.map((d) => {
      const kindKey = str(d.kind).toLowerCase();
      const kind = COLUMN_KIND_NAMES[kindKey] || (nonEmpty(d.kind) ? str(d.kind).replace(/_/g, ' ') : 'Unknown');
      const roleKey = str(d.role).toLowerCase();
      const roleChip = el('span', { class: 'role-chip role-' + (roleKey || 'other'), text: nonEmpty(d.role_label) ? d.role_label : (nonEmpty(d.role) ? str(d.role).replace(/_/g, ' ') : 'Unassigned') });
      const missing = isTrueNumber(d.missing) ? Number(d.missing) : null;
      const missingText = missing === null ? '—' : (missing === 0 ? '0' : int(missing) + ' (' + num(d.missing_pct, 1) + '%)');
      return el('tr', {},
        el('td', {}, varCell(d.label, d.name, null)),
        el('td', {}, el('span', { class: 'kind-chip', text: kind })),
        el('td', {}, el('div', { class: 'dict-role' }, roleChip, nonEmpty(d.role_source) ? originTag(d.role_source) : null)),
        el('td', { class: 'num', text: int(d.unique) }),
        el('td', { class: 'num', text: missingText }),
        el('td', {}, el('div', { class: 'why-cell', text: nonEmpty(d.role_reason) ? d.role_reason : 'No reason was recorded for this role.' }))
      );
    });
    return el('table', { class: 'data-table dict-table' },
      el('thead', {}, el('tr', {},
        el('th', { scope: 'col', text: 'Column' }),
        el('th', { scope: 'col', text: 'Type' }),
        el('th', { scope: 'col', text: 'Role' }),
        el('th', { scope: 'col', class: 'num', text: 'Unique' }),
        el('th', { scope: 'col', class: 'num', text: 'Missing' }),
        el('th', { scope: 'col', text: 'Why this role' })
      )),
      el('tbody', {}, rows)
    );
  }

  function hasDescriptives(report) {
    const d = obj(report.descriptives);
    return arr(d.numeric).length + arr(d.categorical).length + arr(d.datetime).length > 0;
  }

  function buildData(report) {
    const wrap = el('div', { class: 'data' });
    const d = obj(report.descriptives);
    const groups = [
      { key: 'numeric', label: 'Numeric', rows: arr(d.numeric) },
      { key: 'categorical', label: 'Categorical', rows: arr(d.categorical) },
      { key: 'datetime', label: 'Dates', rows: arr(d.datetime) },
    ].filter((g) => g.rows.length > 0);
    const dict = arr(report.data_dictionary).filter((x) => x && typeof x === 'object');
    const roleLabels = new Map();
    for (const entry of dict) {
      if (typeof entry.name === 'string' && nonEmpty(entry.role_label)) roleLabels.set(entry.name, entry.role_label);
    }

    if (groups.length) {
      const tablist = el('div', { class: 'tabs-bar', role: 'tablist', 'aria-label': 'Descriptive statistics' });
      const panel = el('div', { class: 'tabs-panel' });
      const buttons = [];
      const panels = [];

      groups.forEach((g, i) => {
        const selected = i === 0;
        const btn = el('button', {
          type: 'button', class: 'tab', role: 'tab', id: 'tab-' + g.key,
          'aria-controls': 'panel-' + g.key, 'aria-selected': selected ? 'true' : 'false',
          tabindex: selected ? '0' : '-1',
        },
          el('span', { text: g.label }),
          ' ',
          el('span', { class: 'tab-count', text: String(g.rows.length) })
        );
        buttons.push(btn);
        tablist.append(btn);
        const tabPanel = el('div', {
          class: 'tab-panel', role: 'tabpanel', id: 'panel-' + g.key,
          'aria-labelledby': 'tab-' + g.key, tabindex: '0', hidden: !selected,
        }, el('div', { class: 'data-table-wrap', tabindex: '0', role: 'region', 'aria-label': g.label + ' descriptive statistics table' }, buildDescriptiveTable(g, roleLabels)));
        panels.push(tabPanel);
        panel.append(tabPanel);
      });
      panel.prepend(tablist);
      panel.append(el('p', { class: 'table-note', text: 'SD uses n − 1 (sample standard deviation). IQR = Q3 − Q1. n counts non-missing values; percentages use the available cases for each column.' }));

      const select = (idx, focus = false) => {
        buttons.forEach((b, j) => {
          b.setAttribute('aria-selected', j === idx ? 'true' : 'false');
          b.tabIndex = j === idx ? 0 : -1;
        });
        panels.forEach((p, j) => { p.hidden = j !== idx; });
        if (focus) buttons[idx].focus();
      };
      buttons.forEach((b, idx) => b.addEventListener('click', () => select(idx)));
      tablist.addEventListener('keydown', (event) => {
        const currentIdx = buttons.indexOf(document.activeElement);
        if (currentIdx < 0) return;
        let next = -1;
        if (event.key === 'ArrowRight') next = (currentIdx + 1) % buttons.length;
        else if (event.key === 'ArrowLeft') next = (currentIdx - 1 + buttons.length) % buttons.length;
        else if (event.key === 'Home') next = 0;
        else if (event.key === 'End') next = buttons.length - 1;
        if (next >= 0) {
          event.preventDefault();
          select(next, true);
        }
      });
      wrap.append(panel);
    }

    if (dict.length) {
      wrap.append(el('div', { class: 'subsection', id: 'sec-dictionary' },
        el('div', { class: 'subsection-head' },
          el('p', { class: 'eyebrow', text: 'DATA DICTIONARY' }),
          el('h3', { class: 'subsection-title', id: 'sec-dictionary-title', text: 'What each column is, and how it was used' }),
          el('p', { class: 'subsection-lede', text: 'Column type, assigned role, missingness, and the reason behind each role. AI-planned roles were validated against the cleaned table; rule-based roles fill any gaps.' })
        ),
        el('div', { class: 'tabs-panel' }, el('div', { class: 'data-table-wrap', tabindex: '0', role: 'region', 'aria-label': 'Data dictionary table' }, buildDictionaryTable(dict)))
      ));
    }
    return wrap;
  }

  function buildMethod(report) {
    const narrative = obj(report.narrative);
    const caveats = arr(narrative.caveats).filter(nonEmpty);
    const nextSteps = arr(narrative.next_steps).filter(nonEmpty);
    const wrap = el('div', { class: 'method' });
    if (caveats.length || nextSteps.length) {
      const grid = el('div', { class: 'method-grid' });
      if (caveats.length) {
        grid.append(el('div', { class: 'method-card' },
          el('p', { class: 'mini-label', text: 'CAVEATS & LIMITATIONS' }),
          el('ul', { class: 'caveat-list' }, caveats.map((c) => el('li', { text: c })))
        ));
      }
      if (nextSteps.length) {
        grid.append(el('div', { class: 'method-card' },
          el('p', { class: 'mini-label', text: 'SUGGESTED NEXT STEPS' }),
          el('ol', { class: 'next-list' }, nextSteps.map((s) => el('li', { text: s })))
        ));
      }
      wrap.append(grid);
    } else {
      wrap.append(el('p', { class: 'rs-lede', text: 'No additional caveats or next steps were recorded for this report.' }));
    }
    const model = obj(report.model);
    const plan = obj(report.plan);
    wrap.append(el('div', { class: 'method-foot' },
      icon('info', 16),
      el('span', { text: 'Lumen is an automated analysis assistant. This report is exploratory and should be reviewed with domain expertise before decisions are made. Planner: ' + plannerModelLabel(report) + ' (' + plannerMode(plan.source || model.source) + ').' })
    ));
    return wrap;
  }

  /* ---------- Predictive modelling: report section ---------------------------- */
  function mlChip(text, iconName, cls = '') {
    return el('span', { class: 'meta-chip ml-chip' + (cls ? ' ' + cls : '') }, icon(iconName, 14), el('span', { text }));
  }

  function mlIsTrained(ml) {
    const m = obj(ml);
    if (m.enabled === false) return false;
    const best = obj(m.best_model);
    return Boolean(nonEmpty(best.name) || nonEmpty(best.id) || arr(m.leaderboard).length || arr(m.metrics_cards).length);
  }

  function mlBestIdentity(ml) {
    const b = obj(ml.best_model);
    const top = arr(ml.leaderboard).find((x) => x && typeof x === 'object') || {};
    const id = nonEmpty(b.id) ? str(b.id) : str(top.id);
    let name = nonEmpty(b.name) ? str(b.name) : (nonEmpty(top.name) ? str(top.name) : '');
    if (!name && id) name = id.replace(/_/g, ' ');
    return { id, name: name || 'Selected model', family: nonEmpty(b.family) ? str(b.family) : str(top.family) };
  }

  function mlDetailSummary(iconName, title, sub) {
    return el('summary', {},
      el('span', { class: 'pd-icon', 'aria-hidden': 'true' }, icon(iconName, 17)),
      el('span', { class: 'pd-label' },
        el('span', { class: 'pd-title', text: title }),
        sub ? el('span', { class: 'pd-sub', text: sub }) : null
      ),
      icon('chevronDown', 18, 'pd-chevron')
    );
  }

  function mlFallbackCards(task, metrics) {
    const m = obj(metrics);
    if (task === 'regression') {
      return [
        { label: 'R²', value: m.r2, format: 'decimal3', hint: 'Held-out test set' },
        { label: 'RMSE', value: m.rmse, format: 'number', hint: 'Root mean squared error' },
        { label: 'MAE', value: m.mae, format: 'number', hint: 'Mean absolute error' },
        { label: 'MAPE', value: m.mape, format: 'percent_plain', hint: 'Mean absolute percentage error' },
      ];
    }
    const positive = nonEmpty(m.positive_class) ? str(m.positive_class) : '';
    const hint = positive ? 'Positive class: ' + positive : 'Macro average across classes';
    return [
      { label: 'Accuracy', value: m.accuracy, format: 'percent', hint: 'Held-out test set' },
      { label: 'ROC AUC', value: m.roc_auc, format: 'decimal3', hint },
      { label: 'F1 score', value: m.f1, format: 'decimal3', hint },
      { label: 'Balanced accuracy', value: m.balanced_accuracy, format: 'percent', hint: 'Mean recall across classes' },
    ];
  }

  function mlMetricCards(ml, task) {
    const metrics = obj(ml.metrics);
    let cards = arr(ml.metrics_cards).filter((c) => c && typeof c === 'object');
    if (cards.length < 4) {
      const seen = new Set(cards.map((c) => str(c.label).toLowerCase()));
      for (const c of mlFallbackCards(task, metrics)) {
        if (cards.length >= 4) break;
        if (!seen.has(c.label.toLowerCase())) {
          cards.push(c);
          seen.add(c.label.toLowerCase());
        }
      }
    }
    return cards.slice(0, 4).map((card) => el('div', { class: 'ml-metric' },
      el('span', { class: 'ml-metric-label', text: nonEmpty(card.label) ? str(card.label) : 'Metric' }),
      el('span', { class: 'ml-metric-value', text: formatMetricValue(card.value, card.format) }),
      nonEmpty(card.hint) ? el('span', { class: 'ml-metric-hint', text: card.hint }) : null
    ));
  }

  function mlCollectNotes(ml) {
    const planner = obj(ml.planner);
    const out = [];
    const seen = new Set();
    const add = (value) => {
      if (!nonEmpty(value)) return;
      const text = str(value).trim();
      if (seen.has(text)) return;
      seen.add(text);
      out.push(text);
    };
    arr(ml.validation_notes).forEach(add);
    arr(ml.warnings).forEach(add);
    if (nonEmpty(planner.error)) add('Planner note: ' + str(planner.error));
    return out;
  }

  function mlChoicePanel(ml, task, isRegression) {
    const ds = obj(ml.dataset);
    const selMetric = obj(ml.selection_metric);
    const planner = obj(ml.planner);
    const lb = arr(ml.leaderboard).filter((x) => x && typeof x === 'object');
    const families = new Set(lb.map((x) => str(x.family)).filter(nonEmpty));
    const facts = [];
    const pushFact = (label, value) => facts.push([label, value]);
    if (isTrueNumber(ds.rows_used)) {
      pushFact('Rows used', int(ds.rows_used)
        + (isTrueNumber(ds.rows_total) && Number(ds.rows_total) !== Number(ds.rows_used) ? ' of ' + int(ds.rows_total) : ''));
    }
    pushFact('Training rows', int(ds.n_train));
    pushFact('Test rows', int(ds.n_test));
    pushFact('Test size', isTrueNumber(ds.test_size) ? num(Number(ds.test_size) * 100, 1) + '%' : '—');
    pushFact('CV folds', int(ds.cv_folds));
    pushFact('Models compared', lb.length
      ? int(lb.length) + (families.size ? ' · ' + families.size + ' ' + plural(families.size, 'family', 'families') : '')
      : '—');
    pushFact('Rows dropped for missing target', int(ds.rows_dropped_missing_target));
    if (ds.sampled === true || ds.sampled) pushFact('Sampled rows', int(ds.rows_used) + ' of ' + int(ds.rows_total));
    if (isTrueNumber(ml.training_seconds)) pushFact('Training time', fmtLatency(Number(ml.training_seconds) * 1000));

    const factsNode = el('div', { class: 'ml-facts' }, facts.map(([label, value]) => el('div', { class: 'ml-fact' },
      el('span', { class: 'ml-fact-k', text: label }),
      el('span', { class: 'ml-fact-v', text: value })
    )));

    const defs = el('dl', { class: 'ml-defs' });
    const addDef = (term, value) => {
      if (!nonEmpty(value)) return;
      defs.append(el('div', { class: 'ml-def' }, el('dt', { text: term }), el('dd', { text: value })));
    };

    const metricLabel = nonEmpty(selMetric.label) ? str(selMetric.label) : (isRegression ? 'Cross-validated R²' : 'Cross-validated ROC AUC');
    let metricText = metricLabel;
    if (selMetric.direction === 'higher') metricText += ' · higher is better';
    else if (selMetric.direction === 'lower') metricText += ' · lower is better';
    else if (nonEmpty(selMetric.direction)) metricText += ' · ' + str(selMetric.direction);
    addDef('Selection metric', metricText);
    addDef('Task', (nonEmpty(ml.task_label) ? str(ml.task_label) : (isRegression ? 'Regression' : 'Classification')) + ' · ' + taskSourceLabel(ml.task_source));
    if (nonEmpty(ml.task_reason)) addDef('Why this task', str(ml.task_reason));
    addDef('Model shortlist', modelsSourceLabel(ml.models_source));
    if (task === 'classification') {
      const classCounts = arr(ds.class_counts)
        .filter((c) => c && typeof c === 'object')
        .map((c) => str(c.label, '—') + ': ' + int(c.count));
      if (classCounts.length) addDef('Class counts', classCounts.join(' · '));
    }
    const latency = fmtLatency(planner.latency_ms);
    let plannerText = '';
    if (planner.used_llm) {
      plannerText = (nonEmpty(planner.name) ? str(planner.name) : 'Local model') + ' · '
        + plannerSourceLabel(planner.source) + (latency ? ' · ' + latency : '');
    } else if (nonEmpty(planner.source) || nonEmpty(planner.name)) {
      plannerText = plannerSourceLabel(planner.source) + (latency ? ' · ' + latency : '') + ' · no language model used';
    }
    addDef('Planner', plannerText);

    const notes = mlCollectNotes(ml);
    return el('section', { class: 'ml-panel ml-choice', 'aria-labelledby': 'ml-choice-title' },
      el('div', { class: 'ml-panel-head' },
        el('p', { class: 'mini-label', text: 'MODEL SELECTION' }),
        el('h3', { class: 'ml-panel-title', id: 'ml-choice-title', text: 'How this model was chosen' })
      ),
      factsNode,
      defs.children.length ? defs : null,
      notes.length ? el('div', { class: 'ml-notes-wrap' },
        el('p', { class: 'mini-label', text: 'NOTES & VALIDATION' }),
        mlNotesList(notes)
      ) : null
    );
  }

  function mlLeaderboardPanel(ml, task) {
    const lb = arr(ml.leaderboard).filter((x) => x && typeof x === 'object');
    if (!lb.length) return null;
    const bestId = str(obj(ml.best_model).id);
    const metric = obj(ml.selection_metric);
    const metricLabel = nonEmpty(metric.label) ? str(metric.label) : (task === 'regression' ? 'Cross-validated R²' : 'Cross-validated ROC AUC');
    const columns = task === 'regression'
      ? [{ label: 'Test R²', key: 'r2' }, { label: 'Test RMSE', key: 'rmse' }, { label: 'Test MAE', key: 'mae' }]
      : [{ label: 'Test accuracy', key: 'accuracy' }, { label: 'Test ROC AUC', key: 'roc_auc' }, { label: 'Test F1', key: 'f1' }];
    const table = el('table', { class: 'mini-table ml-board-table' },
      el('caption', { class: 'visually-hidden', text: 'Model leaderboard, ranked by cross-validated score' }),
      el('thead', {}, el('tr', {},
        el('th', { scope: 'col', text: 'Rank' }),
        el('th', { scope: 'col', text: 'Model' }),
        el('th', { scope: 'col', text: 'Family' }),
        el('th', { scope: 'col', class: 'num', text: 'CV score (± SD)' }),
        columns.map((c) => el('th', { scope: 'col', class: 'num', text: c.label }))
      )),
      el('tbody', {}, lb.map((row, i) => {
        const isBest = nonEmpty(bestId) && str(row.id) === bestId;
        const tm = obj(row.test_metrics);
        const name = nonEmpty(row.name) ? str(row.name) : (nonEmpty(row.id) ? str(row.id).replace(/_/g, ' ') : 'Model');
        const rank = isTrueNumber(row.rank) ? int(row.rank) : String(i + 1);
        return el('tr', { class: isBest ? 'is-best' : null, 'data-model-id': str(row.id) },
          el('td', { class: 'ml-rank', text: rank }),
          el('td', {},
            el('span', { class: 'ml-model-name', text: name }),
            isBest ? el('span', { class: 'ml-best-tag', text: 'Selected' }) : null
          ),
          el('td', { text: nonEmpty(row.family) ? str(row.family) : '—' }),
          el('td', { class: 'num' },
            el('span', { text: fixedNum(row.cv_mean, 3) }),
            isTrueNumber(row.cv_mean) && isTrueNumber(row.cv_std) ? el('span', { class: 'ml-cv-sd', text: ' ± ' + fixedNum(row.cv_std, 3) }) : null
          ),
          columns.map((c) => el('td', { class: 'num', text: fixedNum(tm[c.key], 3) }))
        );
      }))
    );
    return el('section', { class: 'ml-panel ml-board', 'aria-labelledby': 'ml-board-title' },
      el('div', { class: 'ml-panel-head' },
        el('p', { class: 'mini-label', text: 'LEADERBOARD' }),
        el('h3', { class: 'ml-panel-title', id: 'ml-board-title', text: 'Leaderboard' }),
        el('p', { class: 'ml-panel-sub', text: lb.length + ' ' + plural(lb.length, task === 'regression' ? 'regressor' : 'classifier') + ' evaluated on the same train/test split.' })
      ),
      el('div', { class: 'table-scroll', tabindex: '0', role: 'region', 'aria-label': 'Model leaderboard ranked by ' + metricLabel }, table),
      el('p', { class: 'ml-board-note' }, icon('info', 14),
        el('span', { text: 'Ranked by highest cross-validation mean (' + metricLabel + '). The winner is chosen on cross-validation only; held-out test columns are shown as an independent check and did not influence selection.' })
      )
    );
  }

  function mlPerClassDetails(ml, task) {
    if (task !== 'classification') return null;
    const metrics = obj(ml.metrics);
    const perClass = arr(metrics.per_class).filter((x) => x && typeof x === 'object');
    const cm = obj(metrics.confusion_matrix);
    const labels = arr(cm.labels).filter((x) => x !== null && x !== undefined).map(str);
    const matrix = arr(cm.matrix).filter(Array.isArray);
    if (!perClass.length && !(labels.length && matrix.length)) return null;
    const body = el('div', { class: 'ml-details-body' });
    if (perClass.length) {
      const table = el('table', { class: 'mini-table ml-perclass-table' },
        el('caption', { class: 'visually-hidden', text: 'Per-class metrics on the held-out test set' }),
        el('thead', {}, el('tr', {},
          el('th', { scope: 'col', text: 'Class' }),
          el('th', { scope: 'col', class: 'num', text: 'Precision' }),
          el('th', { scope: 'col', class: 'num', text: 'Recall' }),
          el('th', { scope: 'col', class: 'num', text: 'F1' }),
          el('th', { scope: 'col', class: 'num', text: 'Support' }),
          el('th', { scope: 'col', class: 'num', text: 'ROC AUC' })
        )),
        el('tbody', {}, perClass.map((r) => el('tr', {},
          el('td', { text: str(r.label, '—') }),
          el('td', { class: 'num', text: fixedNum(r.precision, 3) }),
          el('td', { class: 'num', text: fixedNum(r.recall, 3) }),
          el('td', { class: 'num', text: fixedNum(r.f1, 3) }),
          el('td', { class: 'num', text: int(r.support) }),
          el('td', { class: 'num', text: fixedNum(r.roc_auc, 3) })
        )))
      );
      body.append(el('div', { class: 'ml-detail-block' },
        el('p', { class: 'mini-label', text: 'PER-CLASS METRICS · HELD-OUT TEST SET' }),
        el('div', { class: 'table-scroll', tabindex: '0', role: 'region', 'aria-label': 'Per-class test metrics table' }, table)
      ));
    }
    if (labels.length && matrix.length) {
      const cmTable = el('table', { class: 'mini-table ml-confusion-table' },
        el('caption', { class: 'visually-hidden', text: 'Confusion matrix on the held-out test set' }),
        el('thead', {}, el('tr', {},
          el('th', { scope: 'col', text: 'Actual ↓ / predicted →' }),
          labels.map((l) => el('th', { scope: 'col', class: 'num', text: l }))
        )),
        el('tbody', {}, matrix.map((row, ri) => el('tr', {},
          el('td', { class: 'ml-cm-label', text: labels[ri] !== undefined ? labels[ri] : 'Class ' + (ri + 1) }),
          arr(row).map((v) => el('td', { class: 'num', text: int(v) }))
        )))
      );
      body.append(el('div', { class: 'ml-detail-block' },
        el('p', { class: 'mini-label', text: 'CONFUSION MATRIX · HELD-OUT TEST SET' }),
        el('div', { class: 'table-scroll', tabindex: '0', role: 'region', 'aria-label': 'Confusion matrix table' }, cmTable)
      ));
    }
    return el('details', { class: 'ml-details', id: 'ml-per-class' },
      mlDetailSummary('flask', 'Per-class results', 'Precision, recall, F1, support, ROC AUC and the confusion matrix'),
      body
    );
  }

  function mlFeaturesDetails(ml) {
    const included = arr(ml.features).filter((x) => x && typeof x === 'object');
    const excluded = arr(ml.excluded_features).filter((x) => x && typeof x === 'object');
    if (!included.length && !excluded.length) return null;
    const cols = el('div', { class: 'ml-feature-cols' });
    if (included.length) {
      cols.append(el('div', { class: 'ml-feature-col' },
        el('p', { class: 'mini-label', text: 'INCLUDED FEATURES · ' + int(included.length) }),
        el('ul', { class: 'ml-feature-list' }, included.map((f) => {
          const label = nonEmpty(f.label) ? str(f.label) : str(f.name, 'Feature');
          return el('li', { class: 'ml-feature-item' },
            el('div', { class: 'ml-feature-head' },
              el('span', { class: 'ml-feature-name', text: label }),
              nonEmpty(f.name) && f.name !== label && str(f.name).toLowerCase() !== label.toLowerCase() ? el('span', { class: 'ml-feature-raw', text: str(f.name) }) : null,
              el('span', { class: 'ml-kind', text: mlKindLabel(f.kind) })
            )
          );
        }))
      ));
    }
    if (excluded.length) {
      cols.append(el('div', { class: 'ml-feature-col' },
        el('p', { class: 'mini-label', text: 'EXCLUDED · ' + int(excluded.length) }),
        el('ul', { class: 'ml-feature-list ml-feature-excluded' }, excluded.map((f) => {
          const label = nonEmpty(f.label) ? str(f.label) : str(f.name, 'Feature');
          return el('li', { class: 'ml-feature-item' },
            el('div', { class: 'ml-feature-head' },
              el('span', { class: 'ml-feature-name', text: label }),
              nonEmpty(f.name) && f.name !== label && str(f.name).toLowerCase() !== label.toLowerCase() ? el('span', { class: 'ml-feature-raw', text: str(f.name) }) : null
            ),
            el('p', { class: 'ml-feature-reason', text: nonEmpty(f.reason) ? str(f.reason) : 'Not used as a feature.' })
          );
        }))
      ));
    }
    return el('details', { class: 'ml-details', id: 'ml-features' },
      mlDetailSummary('chart', 'Features & exclusions', int(included.length) + ' included · ' + int(excluded.length) + ' excluded, with reasons'),
      el('div', { class: 'ml-details-body' }, cols)
    );
  }

  function mlCaveatsDetails(ml) {
    const narrative = obj(ml.narrative);
    const caveats = arr(narrative.caveats).filter(nonEmpty);
    const nextSteps = arr(narrative.next_steps).filter(nonEmpty);
    if (!caveats.length && !nextSteps.length) return null;
    const grid = el('div', { class: 'method-grid' });
    if (caveats.length) {
      grid.append(el('div', { class: 'method-card' },
        el('p', { class: 'mini-label', text: 'LIMITATIONS' }),
        el('ul', { class: 'caveat-list' }, caveats.map((c) => el('li', { text: c })))
      ));
    }
    if (nextSteps.length) {
      grid.append(el('div', { class: 'method-card' },
        el('p', { class: 'mini-label', text: 'NEXT STEPS' }),
        el('ol', { class: 'next-list' }, nextSteps.map((s) => el('li', { text: s })))
      ));
    }
    return el('details', { class: 'ml-details', id: 'ml-limitations' },
      mlDetailSummary('info', 'Limitations & next steps', 'What this model can and cannot tell you'),
      el('div', { class: 'ml-details-body' }, grid)
    );
  }

  function mlMetricsDetails(ml, task) {
    const test = obj(ml.metrics);
    const train = obj(ml.train_metrics);
    const isRegression = task === 'regression';
    const positive = nonEmpty(ml.positive_class) ? str(ml.positive_class)
      : (nonEmpty(test.positive_class) ? str(test.positive_class) : '');
    const defs = [];
    if (isRegression) {
      defs.push(
        { key: 'r2', label: 'R²', format: 'decimal3' },
        { key: 'explained_variance', label: 'Explained variance', format: 'decimal3' },
        { key: 'rmse', label: 'RMSE', format: 'number' },
        { key: 'mae', label: 'MAE', format: 'number' },
        { key: 'median_ae', label: 'Median absolute error', format: 'number' },
        { key: 'max_error', label: 'Maximum error', format: 'number' },
        { key: 'mape', label: 'MAPE', format: 'percent_plain' },
        { key: 'target_mean', label: 'Target mean', format: 'number' },
        { key: 'target_std', label: 'Target standard deviation', format: 'number' },
        { key: 'residual_mean', label: 'Residual mean', format: 'number' },
        { key: 'residual_std', label: 'Residual standard deviation', format: 'number' },
        { key: 'residual_p05', label: 'Residual 5th percentile', format: 'number' },
        { key: 'residual_p95', label: 'Residual 95th percentile', format: 'number' }
      );
    } else {
      const suffix = positive ? '' : ' (macro)';
      defs.push(
        { key: 'accuracy', label: 'Accuracy', format: 'percent' },
        { key: 'balanced_accuracy', label: 'Balanced accuracy', format: 'percent' },
        { key: 'precision', label: 'Precision' + suffix, format: 'percent' },
        { key: 'recall', label: 'Recall' + suffix, format: 'percent' },
        { key: 'f1', label: 'F1 score' + suffix, format: 'percent' },
        { key: 'roc_auc', label: 'ROC AUC' + suffix, format: 'number' },
        { key: 'average_precision', label: 'Average precision (PR AUC)' + suffix, format: 'number' },
        { key: 'log_loss', label: 'Log loss', format: 'number' }
      );
      if (positive) {
        defs.push(
          { key: 'f1_macro', label: 'F1 (macro)', format: 'percent' },
          { key: 'roc_auc_macro', label: 'ROC AUC (macro)', format: 'number' }
        );
      } else {
        defs.push(
          { key: 'f1_weighted', label: 'F1 (weighted)', format: 'percent' },
          { key: 'roc_auc_weighted', label: 'ROC AUC (weighted)', format: 'number' }
        );
      }
      if (isTrueNumber(test.brier) || isTrueNumber(train.brier)) defs.push({ key: 'brier', label: 'Brier score', format: 'number' });
      if (isTrueNumber(test.specificity) || isTrueNumber(train.specificity)) defs.push({ key: 'specificity', label: 'Specificity', format: 'percent' });
      if (isTrueNumber(test.negative_predictive_value) || isTrueNumber(train.negative_predictive_value)) {
        defs.push({ key: 'negative_predictive_value', label: 'Negative predictive value', format: 'percent' });
      }
      defs.push(
        { key: 'mcc', label: 'Matthews correlation coefficient', format: 'number' },
        { key: 'cohen_kappa', label: "Cohen's kappa", format: 'number' }
      );
    }
    const rows = defs.filter((d) => isTrueNumber(test[d.key]) || isTrueNumber(train[d.key]));
    if (!rows.length) return null;
    const hasTrain = Object.keys(train).length > 0;
    const table = el('table', { class: 'mini-table ml-metrics-table' },
      el('caption', { class: 'visually-hidden', text: 'Additional evaluation metrics for training and the held-out test set' }),
      el('thead', {}, el('tr', {},
        el('th', { scope: 'col', text: 'Metric' }),
        hasTrain ? el('th', { scope: 'col', class: 'num', text: 'Training' }) : null,
        el('th', { scope: 'col', class: 'num', text: 'Held-out test' })
      )),
      el('tbody', {}, rows.map((d) => el('tr', {},
        el('td', { text: d.label }),
        hasTrain ? el('td', { class: 'num', text: formatMetricValue(train[d.key], d.format) }) : null,
        el('td', { class: 'num', text: formatMetricValue(test[d.key], d.format) })
      )))
    );
    let meaning = '';
    if (isRegression) {
      meaning = 'Errors are on the original target scale. MAPE is omitted when too many target values are zero.';
    } else if (positive) {
      meaning = 'Precision, recall, F1, ROC AUC and PR AUC describe the positive class “' + positive + '”. Macro variants are listed separately.';
    } else {
      meaning = 'No positive class was selected, so precision, recall, F1, ROC AUC and PR AUC are macro averages across classes. Weighted variants are listed separately.';
    }
    return el('details', { class: 'ml-details', id: 'ml-all-metrics' },
      mlDetailSummary('chart', 'All evaluation metrics', 'Additional performance, probability and error statistics'),
      el('div', { class: 'ml-details-body' },
        el('div', { class: 'ml-detail-block' },
          el('p', { class: 'mini-label', text: 'COMPLETE METRIC SET' }),
          el('div', { class: 'table-scroll', tabindex: '0', role: 'region', 'aria-label': 'Additional model evaluation metrics' }, table),
          el('p', { class: 'ml-board-note' }, icon('info', 14), el('span', { text: meaning }))
        ),
        hasTrain ? el('p', { class: 'ml-scope' }, icon('info', 14), el('span', { text: 'Training values score the fitted winner on the rows it learned from and are optimistic by construction. Prefer the held-out column when judging generalisation.' })) : null
      )
    );
  }

  function mlCvDetails(ml) {
    const rows = arr(ml.leaderboard).filter((row) => row && typeof row === 'object' && arr(row.cv_scores).length);
    if (!rows.length) return null;
    const foldCount = Math.max(...rows.map((row) => arr(row.cv_scores).length));
    const headers = [el('th', { scope: 'col', text: 'Model' })];
    for (let i = 1; i <= foldCount; i += 1) headers.push(el('th', { scope: 'col', class: 'num', text: 'Fold ' + i }));
    headers.push(el('th', { scope: 'col', class: 'num', text: 'Mean ± SD' }));
    const table = el('table', { class: 'mini-table ml-cv-table' },
      el('caption', { class: 'visually-hidden', text: 'Cross-validation fold scores for every compared model' }),
      el('thead', {}, el('tr', {}, headers)),
      el('tbody', {}, rows.map((row) => {
        const scores = arr(row.cv_scores);
        const cells = [el('td', { text: nonEmpty(row.name) ? str(row.name) : str(row.id, 'Model') })];
        for (let i = 0; i < foldCount; i += 1) cells.push(el('td', { class: 'num', text: fixedNum(scores[i], 3) }));
        cells.push(el('td', { class: 'num', text: fixedNum(row.cv_mean, 3) + (isTrueNumber(row.cv_std) ? ' ± ' + fixedNum(row.cv_std, 3) : '') }));
        return el('tr', {}, cells);
      }))
    );
    return el('details', { class: 'ml-details', id: 'ml-cv-folds' },
      mlDetailSummary('chart', 'Cross-validation fold scores', 'Every fold used to select the winning model'),
      el('div', { class: 'ml-details-body' },
        el('div', { class: 'ml-detail-block' },
          el('div', { class: 'table-scroll', tabindex: '0', role: 'region', 'aria-label': 'Cross-validation fold scores by model' }, table),
          el('p', { class: 'ml-board-note' }, icon('info', 14), el('span', { text: 'Each fold holds out a different part of the training split. Mean and SD summarise these fold scores; the held-out test set is not included here.' }))
        )
      )
    );
  }

  function buildMlResults(report, ml) {
    const isRegression = str(ml.task).toLowerCase() === 'regression';
    const task = isRegression ? 'regression' : 'classification';
    const isClassification = !isRegression;
    const ds = obj(ml.dataset);
    const metrics = obj(ml.metrics);
    const best = mlBestIdentity(ml);
    const targetText = nonEmpty(ml.target_label) ? str(ml.target_label) : str(ml.target, 'the target');
    const positive = isClassification
      ? (nonEmpty(ml.positive_class) ? str(ml.positive_class) : (nonEmpty(metrics.positive_class) ? str(metrics.positive_class) : ''))
      : '';
    const wrap = el('div', { class: 'ml ml-results' });

    const chips = el('div', { class: 'ml-chips' });
    chips.append(mlChip('Best model · ' + best.name + (best.family ? ' · ' + best.family : ''), 'spark', 'is-teal'));
    chips.append(mlChip('Task · ' + (taskLabel(ml.task) || (isRegression ? 'Regression' : 'Classification')), 'flask'));
    chips.append(mlChip('Target · ' + targetText, 'chart'));
    if (positive) chips.append(mlChip('Positive class · ' + positive, 'check'));
    chips.append(mlChip('Task source · ' + taskSourceLabel(ml.task_source), 'book'));
    chips.append(mlChip('Shortlist · ' + modelsSourceLabel(ml.models_source), 'spark'));
    const planner = obj(ml.planner);
    const latency = fmtLatency(planner.latency_ms);
    if (planner.used_llm && (nonEmpty(planner.name) || latency || nonEmpty(planner.source))) {
      chips.append(mlChip('Planner · ' + (nonEmpty(planner.name) ? str(planner.name) : plannerSourceLabel(planner.source)) + (latency ? ' · ' + latency : ''), 'clock'));
    }

    const narrative = obj(ml.narrative);
    const headline = nonEmpty(narrative.headline) ? str(narrative.headline) : 'Predicting ' + targetText + ' with ' + best.name;
    let summary = nonEmpty(narrative.summary) ? str(narrative.summary) : '';
    if (!summary) {
      const nModels = arr(ml.leaderboard).length;
      const sel = obj(ml.selection_metric);
      const noun = isRegression ? 'regressor' : 'classifier';
      summary = (nModels ? 'Lumen compared ' + int(nModels) + ' ' + plural(nModels, noun) + ' on ' + int(ds.rows_used) + ' records and selected ' : 'Lumen selected ')
        + best.name + (nonEmpty(sel.label) ? ' by ' + str(sel.label).charAt(0).toLowerCase() + str(sel.label).slice(1) : ' by cross-validation')
        + '. The metrics above describe its performance on the held-out test set.';
    }

    const actions = el('div', { class: 'ml-actions' });
    actions.append(
      el('button', { type: 'button', class: 'btn btn-teal', onclick: focusMlTry, title: 'Enter feature values and run the saved model' },
        icon('flask', 18), 'Try the model')
    );
    const pdfUrl = safeLocalUrl(ml.model_report_url);
    if (ml.model_report_available && pdfUrl) {
      actions.append(el('a', { class: 'btn btn-ink', href: pdfUrl, download: '', title: 'Download the model report PDF' },
        icon('download', 18), 'Download model report PDF'));
    } else {
      actions.append(el('span', { class: 'btn btn-outline is-disabled', role: 'link', 'aria-disabled': 'true', title: "The model report PDF isn't available for this report." },
        icon('download', 18), 'Download model report PDF'));
    }
    const modelFile = obj(ml.model_file);
    const modelUrl = safeLocalUrl(modelFile.url);
    if (modelUrl) {
      actions.append(el('a', {
        class: 'btn btn-outline', href: modelUrl,
        download: nonEmpty(modelFile.name) ? str(modelFile.name) : 'model.joblib',
        title: 'Download the fitted model' + (nonEmpty(modelFile.format) ? ' · ' + str(modelFile.format) : ''),
      }, icon('download', 18), 'Download model (.joblib)'));
    } else {
      actions.append(el('span', { class: 'btn btn-outline is-disabled', role: 'link', 'aria-disabled': 'true', title: "A downloadable model file isn't available for this report." },
        icon('download', 18), 'Download model (.joblib)'));
    }
    const fileBits = [];
    if (nonEmpty(modelFile.name)) fileBits.push(str(modelFile.name));
    if (isTrueNumber(modelFile.size_bytes)) fileBits.push(fmtBytes(modelFile.size_bytes));
    if (nonEmpty(modelFile.format)) fileBits.push(str(modelFile.format));
    const pickleWarning = nonEmpty(obj(ml.how_to_use).warning)
      ? str(obj(ml.how_to_use).warning)
      : 'Only load the .joblib file from a source you trust — pickle-based model files can run code.';

    wrap.append(el('div', { class: 'ml-hero' },
      el('div', { class: 'ml-hero-copy' },
        chips,
        el('h3', { class: 'ml-headline', text: headline }),
        el('p', { class: 'ml-summary', text: summary })
      ),
      el('div', { class: 'ml-actions-wrap' },
        actions,
        fileBits.length ? el('p', { class: 'ml-download-meta' }, icon('file', 14), el('span', { text: fileBits.join(' · ') })) : null,
        el('p', { class: 'ml-pickle-note' }, icon('lock', 14), el('span', { text: pickleWarning }))
      )
    ));

    wrap.append(el('div', { class: 'ml-metrics' }, mlMetricCards(ml, task)));

    if (isClassification) {
      const scope = str(metrics.metric_scope).toLowerCase();
      const nClasses = arr(metrics.per_class).length || arr(ds.class_counts).length;
      let scopeText = '';
      if (positive) {
        scopeText = 'Positive class: “' + positive + '”. Precision, recall, F1 and ROC AUC on this page describe that class.';
      } else if (scope.includes('macro')) {
        scopeText = 'No positive class was selected, so precision, recall, F1 and ROC AUC are macro averages across ' + (nClasses ? 'the ' + int(nClasses) + ' classes' : 'the classes') + '.';
      } else if (nonEmpty(scope)) {
        scopeText = 'No positive class was selected. Metric scope: ' + str(metrics.metric_scope) + '.';
      } else {
        scopeText = 'No positive class was selected, so metrics are averaged across classes.';
      }
      wrap.append(el('p', { class: 'ml-scope' }, icon('info', 14), el('span', { text: scopeText })));
    }

    wrap.append(buildMlTryPanel(report));
    wrap.append(mlChoicePanel(ml, task, isRegression));
    const board = mlLeaderboardPanel(ml, task);
    if (board) wrap.append(board);

    const mlCharts = arr(ml.charts).filter((c) => c && typeof c === 'object' && safeLocalUrl(c.url));
    if (mlCharts.length) {
      wrap.append(el('section', { class: 'ml-charts-block', 'aria-labelledby': 'ml-charts-title' },
        el('div', { class: 'ml-block-head' },
          el('p', { class: 'mini-label', text: 'MODEL FIGURES' }),
          el('h3', { class: 'ml-panel-title', id: 'ml-charts-title', text: 'What the model learned' })
        ),
        buildFigureGrid(mlCharts, {
          idPrefix: 'ml-figure-', labelPrefix: 'Model figure', a11yPrefix: 'model figure', gridClass: 'figures-grid ml-figures',
        })
      ));
    }

    const details = [
      mlMetricsDetails(ml, task),
      mlPerClassDetails(ml, task),
      mlCvDetails(ml),
      mlFeaturesDetails(ml),
      mlCaveatsDetails(ml),
    ].filter(Boolean);
    if (details.length) wrap.append(el('div', { class: 'ml-details-stack' }, details));

    wrap.append(mlRetrainDetails(report));
    return wrap;
  }

  function focusMlTry() {
    const panel = document.getElementById('ml-try');
    if (!panel) return;
    const details = panel.querySelector('.ml-try-details');
    if (details) details.open = true;
    else panel.dataset.openRequested = '1';
    panel.scrollIntoView({ behavior: motionOK() ? 'smooth' : 'auto', block: 'start' });
    const first = panel.querySelector('.ml-try-input');
    if (first) {
      try { first.focus({ preventScroll: true }); } catch (e) { /* older browsers */ }
    }
  }

  function mlTryNumberText(value) {
    if (!isTrueNumber(value)) return '';
    const n = Number(value);
    if (!Number.isFinite(n)) return '';
    if (n === 0) return '0';
    const abs = Math.abs(n);
    if (abs >= 1e15 || abs < 0.000001) return String(n);
    return String(Number(n.toFixed(6)));
  }

  function mlTryFact(label, value) {
    return el('div', { class: 'ml-try-fact' },
      el('span', { class: 'ml-try-fact-k', text: label }),
      el('span', { class: 'ml-try-fact-v', text: value })
    );
  }

  function buildMlTryPanel(report) {
    const root = el('section', { class: 'ml-try', id: 'ml-try', 'aria-labelledby': 'ml-try-title' });
    root.append(
      el('div', { class: 'ml-try-head' },
        el('div', { class: 'ml-try-heading' },
          el('p', { class: 'mini-label', text: 'TRY A PREDICTION' }),
          el('h3', { class: 'ml-panel-title', id: 'ml-try-title', text: 'Try the model' }),
          el('p', { class: 'ml-panel-sub', text: 'Edit the feature values for a hypothetical record, then run the saved model to see its prediction.' })
        ),
        el('span', { class: 'ml-try-local' }, icon('lock', 13), el('span', { text: 'Runs locally · not saved' }))
      )
    );
    const body = el('div', { class: 'ml-try-body', 'aria-busy': 'true' });
    root.append(body);

    const token = state.routeToken;
    const url = '/api/reports/' + encodeURIComponent(report.id) + '/model/inputs';
    let loadSeq = 0;

    function fail(message, retry) {
      body.removeAttribute('aria-busy');
      clear(body);
      const box = el('div', { class: 'ml-status ml-status-error', role: 'alert' },
        icon('alert', 15), el('span', { text: message }));
      if (retry) {
        box.append(el('button', { type: 'button', class: 'text-btn', onclick: retry }, icon('refresh', 14), 'Try again'));
      }
      body.append(box);
    }

    function load() {
      loadSeq += 1;
      const seq = loadSeq;
      body.setAttribute('aria-busy', 'true');
      clear(body);
      body.append(el('div', { class: 'ml-loading' },
        el('span', { class: 'ml-spinner', 'aria-hidden': 'true' }),
        el('span', { text: 'Preparing the input form…' })
      ));
      fetchJson(url).then((options) => {
        if (!root.isConnected || seq !== loadSeq || token !== state.routeToken) return;
        const fields = arr(obj(options).features).filter((field) => field && typeof field === 'object'
          && nonEmpty(field.name) && (field.kind === 'numeric' || field.kind === 'categorical'));
        if (!fields.length) {
          fail("Lumen couldn't prepare any inputs for this model. Retrain it and try again.", load);
          return;
        }
        renderMlTryForm(body, options, fields, report.id);
      }).catch((err) => {
        if (!root.isConnected || seq !== loadSeq || token !== state.routeToken) return;
        fail((err && err.message) || "The model inputs couldn't be prepared.", load);
      });
    }

    load();
    return root;
  }

  function renderMlTryForm(body, options, fields, reportId) {
    body.removeAttribute('aria-busy');
    clear(body);
    const schema = obj(options);
    const targetLabel = nonEmpty(schema.target_label) ? schema.target_label
      : (nonEmpty(schema.target) ? schema.target : 'the target');
    const model = obj(schema.model);
    const modelName = nonEmpty(model.name) ? str(model.name) : 'the saved model';
    const panel = body.closest ? body.closest('#ml-try') : null;
    const openRequested = Boolean(panel && panel.dataset.openRequested === '1');
    if (openRequested && panel) delete panel.dataset.openRequested;

    const form = el('form', { class: 'ml-try-form', novalidate: true, autocomplete: 'off', 'aria-describedby': 'ml-try-note' });
    const grid = el('div', { class: 'ml-try-grid' });
    const models = [];
    fields.forEach((field, index) => {
      const id = 'ml-try-field-' + index;
      const name = str(field.name);
      const fieldLabel = nonEmpty(field.label) ? str(field.label) : name;
      let control;
      let defaultValue = '';
      if (field.kind === 'numeric') {
        defaultValue = mlTryNumberText(field.default);
        control = el('input', {
          type: 'text', id, name, class: 'text-input ml-try-input', inputmode: 'decimal',
          autocomplete: 'off', spellcheck: 'false', maxlength: '80', value: defaultValue,
          placeholder: 'Leave blank to impute', 'data-ml-try-field': name,
        });
      } else {
        control = el('select', {
          class: 'ml-select ml-try-input', id, name, 'data-ml-try-field': name,
        }, el('option', { value: '', text: 'Leave blank (impute)' }));
        const wanted = field.default === null || field.default === undefined ? '' : str(field.default);
        let found = false;
        for (const option of arr(field.options)) {
          const optionLabel = typeof option === 'string' ? option : str(obj(option).label);
          if (!optionLabel) continue;
          control.append(el('option', { value: optionLabel, text: optionLabel }));
          if (optionLabel === wanted) found = true;
        }
        control.value = found ? wanted : '';
        defaultValue = control.value;
      }
      models.push({ name, label: fieldLabel, control, defaultValue });
      grid.append(el('div', { class: 'ml-try-field' },
        el('label', { class: 'field-label', for: id, text: fieldLabel }),
        control
      ));
    });

    const note = el('p', { class: 'ml-try-form-note', id: 'ml-try-note', text: 'Defaults are medians and most common levels from the data. Leave a field blank and the model applies its learned imputation.' });
    const labelSpan = el('span', { text: 'Predict' });
    const predictBtn = el('button', { type: 'submit', class: 'btn btn-ink' }, icon('spark', 17), labelSpan);
    const resetBtn = el('button', { type: 'button', class: 'btn btn-ghost btn-sm' }, icon('refresh', 15), 'Reset to typical values');
    const actions = el('div', { class: 'ml-try-actions' }, predictBtn, resetBtn);
    const errorHost = el('div', { class: 'ml-try-errors' });
    const resultHost = el('div', { class: 'ml-try-result-host', role: 'region', 'aria-live': 'polite', 'aria-label': 'Prediction result' });
    const live = el('p', { class: 'visually-hidden', role: 'status', 'aria-live': 'polite' });

    form.append(
      el('p', { class: 'ml-try-lead', text: 'Using ' + modelName + ' to predict ' + targetLabel + ' from the feature values below.' }),
      note, grid, actions, errorHost, resultHost, live
    );
    const details = el('details', { class: 'ml-try-details', open: openRequested || fields.length <= 12 ? true : null });
    details.append(
      el('summary', { class: 'ml-try-summary' },
        el('span', { class: 'ml-try-summary-main' }, icon('spark', 15), el('span', { text: 'Feature inputs' })),
        el('span', { class: 'ml-try-summary-hint', text: fields.length + ' ' + plural(fields.length, 'field') + ' · defaults pre-filled' }),
        icon('chevronDown', 16, 'pd-chevron')
      ),
      form
    );
    body.append(details);

    let busy = false;
    let controller = null;
    let requestSeq = 0;
    const firstInput = models.length ? models[0].control : null;
    if (openRequested && firstInput) {
      requestAnimationFrame(() => {
        if (!form.isConnected) return;
        try { firstInput.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
      });
    }

    function setBusy(next) {
      busy = next;
      predictBtn.disabled = next;
      resetBtn.disabled = next;
      labelSpan.textContent = next ? 'Predicting…' : 'Predict';
    }

    function showError(message) {
      clear(errorHost);
      errorHost.append(el('div', { class: 'ml-status ml-status-error', role: 'alert' },
        icon('alert', 15), el('span', { text: message })));
    }

    async function runPrediction() {
      if (busy) return;
      requestSeq += 1;
      const seq = requestSeq;
      if (controller) {
        try { controller.abort(); } catch (e) { /* ignore */ }
      }
      controller = new AbortController();
      clear(errorHost);
      clear(resultHost);
      resultHost.setAttribute('aria-busy', 'true');
      resultHost.append(el('div', { class: 'ml-loading' },
        el('span', { class: 'ml-spinner', 'aria-hidden': 'true' }),
        el('span', { text: 'Running the saved model…' })
      ));
      setBusy(true);
      live.textContent = 'Running the saved model.';
      const values = {};
      for (const item of models) values[item.name] = String(item.control.value).trim();
      try {
        const payload = await fetchJson('/api/reports/' + encodeURIComponent(reportId) + '/model/predict', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ values }),
        }, controller.signal);
        if (!form.isConnected || seq !== requestSeq) return;
        clear(resultHost);
        renderMlTryResult(resultHost, schema, payload);
        live.textContent = 'Prediction ready.';
      } catch (err) {
        if (err && err.name === 'AbortError') return;
        if (!form.isConnected || seq !== requestSeq) return;
        clear(resultHost);
        showError((err && err.message) || "The model couldn't produce a prediction. Try again.");
        live.textContent = 'The prediction could not be completed.';
      } finally {
        if (seq === requestSeq) {
          if (form.isConnected) {
            resultHost.removeAttribute('aria-busy');
            setBusy(false);
          }
          controller = null;
        }
      }
    }

    form.addEventListener('submit', (event) => {
      event.preventDefault();
      if (!busy) runPrediction();
    });

    resetBtn.addEventListener('click', () => {
      if (busy) return;
      requestSeq += 1;
      for (const item of models) item.control.value = item.defaultValue;
      clear(errorHost);
      clear(resultHost);
      resultHost.removeAttribute('aria-busy');
      resultHost.removeAttribute('tabindex');
      live.textContent = 'Fields reset to typical values.';
      if (firstInput) {
        try { firstInput.focus(); } catch (e) { /* ignore */ }
      }
    });
  }

  function renderMlTryResult(host, schema, result) {
    const data = obj(result);
    const task = str(data.task || schema.task).toLowerCase() === 'regression' ? 'regression' : 'classification';
    const targetLabel = nonEmpty(data.target_label) ? str(data.target_label)
      : (nonEmpty(schema.target_label) ? str(schema.target_label)
        : (nonEmpty(data.target) ? str(data.target) : 'the target'));
    const box = el('div', { class: 'ml-try-result' });
    const primary = el('div', { class: 'ml-try-result-primary' });
    const side = el('div', { class: 'ml-try-result-side' });
    let hasSide = false;

    if (task === 'regression') {
      primary.append(
        el('p', { class: 'mini-label', text: 'PREDICTION' }),
        el('p', { class: 'ml-try-prediction', text: num(data.prediction, 2) }),
        el('p', { class: 'ml-try-prediction-note', text: 'Predicted value for ' + targetLabel + '.' })
      );
      const summary = obj(schema.target_summary);
      const facts = [];
      if (isTrueNumber(summary.min) && isTrueNumber(summary.max)) {
        facts.push(mlTryFact('Observed range', num(summary.min, 2) + ' – ' + num(summary.max, 2)));
      }
      if (isTrueNumber(summary.median)) facts.push(mlTryFact('Observed median', num(summary.median, 2)));
      if (isTrueNumber(summary.n)) facts.push(mlTryFact('Eligible records', int(summary.n)));
      if (facts.length) {
        side.append(el('div', { class: 'ml-try-facts' }, facts));
        hasSide = true;
      }
    } else {
      const rawPrediction = data.predicted_class !== undefined && data.predicted_class !== null
        ? data.predicted_class : data.prediction;
      const predicted = rawPrediction === undefined || rawPrediction === null || rawPrediction === ''
        ? '—' : String(rawPrediction);
      const predProb = isTrueNumber(data.predicted_probability) ? Number(data.predicted_probability) : null;
      let note = 'Model prediction for ' + targetLabel;
      note += predProb === null ? '.' : ' · ' + fixedNum(predProb * 100, 1) + '% probability for this class.';
      primary.append(
        el('p', { class: 'mini-label', text: 'PREDICTED CLASS' }),
        el('p', { class: 'ml-try-prediction', text: predicted }),
        el('p', { class: 'ml-try-prediction-note', text: note })
      );
      const probabilities = arr(data.probabilities).filter((item) => item && typeof item === 'object' && isTrueNumber(item.probability));
      if (probabilities.length) {
        const positive = nonEmpty(data.positive_class) ? str(data.positive_class)
          : (nonEmpty(schema.positive_class) ? str(schema.positive_class) : '');
        const list = el('div', { class: 'ml-try-probs', role: 'list', 'aria-label': 'Class probabilities' });
        for (const item of probabilities) {
          const label = str(item.label, '—');
          const probability = Math.min(1, Math.max(0, Number(item.probability)));
          const labelNode = el('span', { class: 'ml-try-prob-label' }, el('span', { text: label }));
          if (positive && label === positive) labelNode.append(el('span', { class: 'ml-try-pos-tag', text: 'positive' }));
          list.append(el('div', { class: 'ml-try-prob' + (label === predicted ? ' is-predicted' : ''), role: 'listitem' },
            el('div', { class: 'ml-try-prob-top' },
              labelNode,
              el('span', { class: 'ml-try-prob-val', text: fixedNum(probability * 100, 1) + '%' })
            ),
            el('div', { class: 'ml-try-prob-track', 'aria-hidden': 'true' },
              el('span', { class: 'ml-try-prob-fill', style: { width: (probability * 100).toFixed(2) + '%' } })
            )
          ));
        }
        side.append(
          el('p', { class: 'ml-try-side-title', text: 'Class probabilities' }),
          list
        );
        hasSide = true;
      } else {
        primary.append(el('p', { class: 'ml-try-prediction-note', text: 'This model does not expose class probabilities.' }));
      }
    }

    box.append(el('div', { class: 'ml-try-result-main' + (hasSide ? '' : ' is-single') }, primary, hasSide ? side : null));
    const warnings = arr(data.warnings).filter((warning) => nonEmpty(str(warning)));
    if (warnings.length) {
      box.append(el('div', { class: 'ml-try-notes', role: 'note' },
        warnings.map((warning) => el('p', {}, icon('info', 14), el('span', { text: str(warning) })))
      ));
    }
    box.append(el('p', { class: 'ml-try-caveat' },
      icon('info', 14),
      el('span', { text: task === 'regression'
        ? 'A point estimate, not a prediction interval — actual outcomes will vary.'
        : 'A model estimate, not a guarantee of the outcome.' })
    ));
    host.append(box);
    requestAnimationFrame(() => {
      if (!host.isConnected) return;
      host.setAttribute('tabindex', '-1');
      const rect = host.getBoundingClientRect();
      if (rect.top < 0 || rect.top > window.innerHeight - 140) {
        host.scrollIntoView({ behavior: motionOK() ? 'smooth' : 'auto', block: 'nearest' });
      }
      try { host.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
    });
  }

  function buildModelSection(report) {
    const ml = obj(report.ml);
    if (mlIsTrained(ml)) return buildMlResults(report, ml);
    return buildMlTrainPrompt(report);
  }

  function buildMlTrainPrompt(report) {
    return el('div', { class: 'ml ml-empty' },
      el('div', { class: 'ml-promo' },
        el('span', { class: 'ml-promo-icon', 'aria-hidden': 'true' }, icon('chart', 21)),
        el('div', { class: 'ml-promo-copy' },
          el('h3', { class: 'ml-promo-title', text: 'Train an optional predictive model' }),
          el('p', { text: "Lumen can compare classifiers or regressors on this report's cleaned data, choose the strongest by cross-validation, and measure it on a held-out test set. The model, its figures and a downloadable model report are added here and to the main PDF." })
        )
      ),
      buildMlTrainPanel(report, { variant: 'fresh' })
    );
  }

  function buildMlTrainPanel(report, opts = {}) {
    const variant = opts.variant === 'retrain' ? 'retrain' : 'fresh';
    const prefix = variant === 'retrain' ? 'ml-retrain' : 'ml-train';
    const reportId = str(report && report.id);
    const root = el('div', { class: 'ml-train-panel', 'data-ml-train': variant });
    let options = null;
    let selection = null;
    let requestSeq = 0;

    function initialOptions() {
      const own = report && report.ml_options;
      if (own && typeof own === 'object' && (typeof own.ml_ready === 'boolean' || arr(own.columns).length)) return own;
      if (state.report.id === reportId && state.report.mlOptionsFor === reportId && state.report.mlOptions) {
        return state.report.mlOptions;
      }
      return null;
    }

    function renderLoading() {
      clear(root);
      root.append(el('div', { class: 'ml-loading', role: 'status' },
        el('span', { class: 'ml-spinner', 'aria-hidden': 'true' }),
        el('span', { text: 'Loading modelling options…' })
      ));
    }

    function renderOptionsError(message) {
      clear(root);
      const retry = el('button', { type: 'button', class: 'btn btn-outline btn-sm' }, icon('refresh', 15), 'Try again');
      retry.addEventListener('click', loadOptions);
      root.append(el('div', { class: 'ml-options-error', role: 'alert' },
        icon('alert', 16),
        el('div', { class: 'ml-options-error-copy' },
          el('p', { text: "Predictive modelling options couldn't be loaded." }),
          el('p', { class: 'ml-options-error-detail', text: message || 'Please try again.' })
        ),
        retry
      ));
    }

    function renderUnavailable(o, message) {
      clear(root);
      const notes = arr(o.notes).filter(nonEmpty);
      root.append(el('div', { class: 'ml-unavailable' },
        el('div', { class: 'ml-status ml-status-muted', role: 'status' },
          icon('info', 15),
          el('span', { text: message || "Predictive modelling isn't available for this table." })
        ),
        notes.length ? mlNotesList(notes) : null,
        el('button', { type: 'button', class: 'btn btn-outline', id: prefix + '-submit', disabled: true, title: 'Predictive modelling is unavailable for this table' },
          icon('flask', 17), el('span', { text: 'Train predictive model' }))
      ));
    }

    function showError(message) {
      const box = document.getElementById(prefix + '-error');
      const submit = document.getElementById(prefix + '-submit');
      if (submit) {
        submit.disabled = false;
        submit.classList.remove('is-loading');
      }
      if (!box) return;
      clear(box);
      box.append(icon('alert', 16), el('span', { text: message || 'The model could not be trained. Please try again.' }));
      box.hidden = false;
      try {
        const rect = box.getBoundingClientRect();
        if (rect.top < 90 || rect.bottom > window.innerHeight - 16) {
          box.scrollIntoView({ behavior: motionOK() ? 'smooth' : 'auto', block: 'center' });
        }
        box.focus({ preventScroll: true });
      } catch (e) { /* ignore */ }
    }

    function renderForm(focusId) {
      clear(root);
      options = mlOptionsShape(options);
      selection = mlNormalizeSelection(options, selection);
      if (!options.ml_ready) {
        renderUnavailable(options, "Predictive modelling isn't available for this table.");
        return;
      }
      if (!mlEligibleColumns(options).length) {
        renderUnavailable(options, 'No column has enough usable values to model.');
        return;
      }

      const form = el('form', { class: 'ml-train-form', novalidate: true });
      const chooser = buildMlChooser(prefix, options, selection, (next) => {
        const activeId = document.activeElement && document.activeElement.id && root.contains(document.activeElement)
          ? document.activeElement.id
          : prefix + '-target';
        selection = mlNormalizeSelection(options, next);
        renderForm(activeId);
      }, { showNotes: true });
      const errorBox = el('p', { class: 'form-error ml-train-error', id: prefix + '-error', role: 'alert', tabindex: '-1', hidden: true });
      const statusEl = el('p', { class: 'visually-hidden', role: 'status', 'aria-live': 'polite' });
      const submit = el('button', { type: 'submit', class: 'btn btn-ink', id: prefix + '-submit' },
        icon('flask', 17), el('span', { text: 'Train predictive model' }));

      form.append(chooser, errorBox,
        el('div', { class: 'ml-train-actions' },
          submit,
      el('p', { class: 'ml-train-hint' }, icon('clock', 14), el('span', { text: 'Runs locally · can take several minutes for large tables' }))
        ),
        statusEl
      );
      form.addEventListener('submit', (event) => {
        event.preventDefault();
        if (state.overlay) return;
        errorBox.hidden = true;
        clear(errorBox);
        const sel = mlNormalizeSelection(options, selection);
        const col = mlColumnFor(options, sel.target);
        if (!col || !arr(col.eligible_tasks).length) {
          showError('Choose a target column first.');
          return;
        }
        const payload = { target: sel.target, task: sel.task || 'auto' };
        if (mlPositiveClassRelevant(col, sel.task) && sel.positiveClass) payload.positive_class = sel.positiveClass;
        const taskText = taskLabel(sel.task === 'auto' ? mlRecommendedTask(col) : sel.task) || 'Auto';
        submit.disabled = true;
        submit.classList.add('is-loading');
        submitModelTraining(report, payload, {
          targetLabel: nonEmpty(col.label) ? col.label : col.name,
          taskText,
          showError,
        });
      });

      root.append(form);
      if (focusId) {
        const node = document.getElementById(focusId);
        if (node && root.contains(node) && typeof node.focus === 'function' && !node.disabled) {
          try { node.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
        }
      }
    }

    function loadOptions() {
      const own = initialOptions();
      if (own) {
        options = mlOptionsShape(own);
        selection = mlDefaultSelection(options);
        renderForm();
        return;
      }
      clear(root);
      renderLoading();
      const seq = ++requestSeq;
      const token = state.routeToken;
      fetchJson('/api/reports/' + encodeURIComponent(reportId) + '/ml-options')
        .then((data) => {
          if (seq !== requestSeq || token !== state.routeToken || state.report.id !== reportId || !root.isConnected) return;
          const shaped = mlOptionsShape(data);
          state.report.mlOptions = shaped;
          state.report.mlOptionsFor = reportId;
          options = shaped;
          selection = mlDefaultSelection(options);
          renderForm();
        })
        .catch((err) => {
          if (seq !== requestSeq || token !== state.routeToken || state.report.id !== reportId || !root.isConnected) return;
          renderOptionsError(err && err.message ? err.message : '');
        });
    }

    loadOptions();
    return root;
  }

  async function submitModelTraining(report, payload, ui) {
    if (state.overlay) return;
    const reportId = str(report && report.id) || state.report.id;
    const token = state.routeToken;
    const file = obj(report.file);
    const subject = nonEmpty(report.report_title) ? str(report.report_title) : (nonEmpty(file.name) ? str(file.name) : 'this report');
    openOverlay({
      fileName: subject,
      note: 'Target: ' + (ui && nonEmpty(ui.targetLabel) ? ui.targetLabel : payload.target) + ' · ' + (ui && ui.taskText ? ui.taskText : 'Auto'),
      mode: 'train',
      mlNote: 'Lumen is comparing candidate models, then evaluating the winner on a held-out test set. This can take several minutes, especially for larger tables.',
    });
    try {
      const updated = await fetchJson('/api/reports/' + encodeURIComponent(reportId) + '/model', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!updated || typeof updated !== 'object' || typeof updated.id !== 'string' || !updated.id) {
        throw new Error('The local service returned an incomplete report. Please try again.');
      }
      await finishOverlaySuccess();
      closeOverlay();
      if (token !== state.routeToken || state.report.id !== reportId) return;
      state.report.data = updated;
      state.report.mlOptions = null;
      state.report.mlOptionsFor = null;
      const main = document.getElementById('main');
      if (main) buildReportView(main, updated, { focusSection: 'sec-model' });
    } catch (err) {
      closeOverlay();
      if (token !== state.routeToken || state.report.id !== reportId) return;
      const message = err && err.message ? err.message : 'The model could not be trained. Please try again.';
      if (ui && typeof ui.showError === 'function') ui.showError(message);
      else openMessageDialog({ title: "The model couldn't be trained", message, tone: 'error' });
    }
  }

  function mlRetrainDetails(report) {
    const slot = el('div', { class: 'ml-details-body', id: 'ml-retrain-body' });
    const details = el('details', { class: 'ml-details ml-retrain', id: 'ml-retrain' },
      mlDetailSummary('refresh', 'Train a different target', 'Replace this model with one trained on another column'),
      slot
    );
    let loaded = false;
    details.addEventListener('toggle', () => {
      if (!details.open || loaded) return;
      loaded = true;
      slot.append(el('p', { class: 'ml-retrain-intro', text: "Choose another target and Lumen will train a new model on this report's cleaned data, replacing the current model. The report and its PDF update when it finishes." }));
      slot.append(buildMlTrainPanel(report, { variant: 'retrain' }));
    });
    return details;
  }

  function buildReportCta(report) {
    const pdfUrl = safeLocalUrl(report.pdf_url);
    const hasPdf = Boolean(report.pdf_available && pdfUrl);
    const actions = el('div', { class: 'cta-actions' });
    if (hasPdf) {
      actions.append(el('a', { class: 'btn btn-ink', href: pdfUrl, download: '', title: 'Download the typeset PDF' }, icon('download', 18), 'Download PDF'));
    }
    actions.append(el('a', { class: 'btn ' + (hasPdf ? 'btn-outline' : 'btn-ink'), href: '#/', 'data-new-analysis': '' }, icon('plus', 18), 'New analysis'));
    return el('div', { class: 'report-cta' },
      el('div', { class: 'container' },
        el('div', { class: 'cta-band' },
          el('div', {},
            el('p', { class: 'eyebrow', text: 'KEEP GOING' }),
            el('h2', { class: 'cta-title' }, 'Another table, ', el('em', { text: 'another question?' })),
            el('p', { class: 'cta-copy', text: 'Start a fresh analysis in seconds, or take this one with you as a typeset PDF.' })
          ),
          actions
        )
      )
    );
  }

  /* ======================================================================
   *  Report view — scroll spy & assembly
   * ==================================================================== */
  function setupReportScrollSpy(ids) {
    if (!ids.length) return;
    const scroller = document.querySelector('.report-subnav .subnav-scroller');
    const pills = new Map();
    document.querySelectorAll('.report-subnav .subnav-pill').forEach((p) => {
      pills.set(p.getAttribute('data-scroll'), p);
    });
    let ticking = false;

    function update() {
      ticking = false;
      const subnav = document.querySelector('.report-subnav');
      const offset = (subnav ? subnav.getBoundingClientRect().bottom : 0) + 28;
      let active = ids[0];
      for (const id of ids) {
        const node = document.getElementById(id);
        if (!node) continue;
        if (node.getBoundingClientRect().top - offset <= 0) active = id;
        else break;
      }
      const doc = document.documentElement;
      if (window.innerHeight + window.scrollY >= doc.scrollHeight - 4) active = ids[ids.length - 1];

      for (const [id, pill] of pills) {
        if (id === active) pill.setAttribute('aria-current', 'true');
        else pill.removeAttribute('aria-current');
      }
      const pill = pills.get(active);
      if (pill && scroller) {
        const pRect = pill.getBoundingClientRect();
        const sRect = scroller.getBoundingClientRect();
        const target = scroller.scrollLeft + (pRect.left - sRect.left) - (scroller.clientWidth - pRect.width) / 2;
        if (Math.abs(target - scroller.scrollLeft) > 4) {
          scroller.scrollTo({ left: Math.max(0, target), behavior: motionOK() ? 'smooth' : 'auto' });
        }
      }
    }

    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(update);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    state.report.scrollCleanup = () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
    };
    update();
  }

  function buildReportView(main, report, opts = {}) {
    if (typeof state.report.scrollCleanup === 'function') {
      try { state.report.scrollCleanup(); } catch (e) { /* ignore */ }
      state.report.scrollCleanup = null;
    }
    const charts = validCharts(report);
    const tests = arr(report.tests).filter((t) => t && typeof t === 'object');
    const dict = arr(report.data_dictionary).filter((x) => x && typeof x === 'object');
    const findings = arr(report.findings).filter((f) => f && typeof f === 'object');
    const sig = obj(report.significance);
    const alpha = alphaPct(sig.alpha);
    const ml = obj(report.ml);

    const defs = [];
    defs.push({
      id: 'sec-summary', label: 'Summary', eyebrow: 'EXECUTIVE SUMMARY', title: 'The report at a glance', lede: null,
      content: buildSummary(report),
    });
    defs.push({
      id: 'sec-plan', label: 'Plan', eyebrow: 'ANALYSIS PLAN', title: 'How Lumen read your data',
      lede: 'A transparent record of what was planned, what was cleaned, and why each column was used the way it was.',
      content: buildPlan(report),
    });
    defs.push({
      id: 'sec-findings', label: 'Findings', eyebrow: 'FINDINGS', title: 'What stood out',
      lede: findings.length ? 'Results that survived Benjamini–Hochberg correction at the ' + alpha + '% false-discovery threshold.' : null,
      content: buildFindings(report),
    });
    if (charts.length) {
      defs.push({
        id: 'sec-figures', label: 'Figures', eyebrow: 'FIGURES', title: 'What the data looks like',
        lede: 'Each figure is drawn from your cleaned data. Select one to open it at full size.',
        content: buildFigures(report, charts),
      });
    }
    if (tests.length) {
      defs.push({
        id: 'sec-tests', label: 'Tests', eyebrow: 'STATISTICAL TESTS', title: 'The tests, in full',
        lede: 'Each test is two-sided at a ' + alpha + '% significance threshold. Multiple comparisons are controlled with the Benjamini–Hochberg false discovery rate; q-values are FDR-adjusted p-values.',
        content: buildTests(report),
      });
    }
    defs.push({
      id: 'sec-model', label: 'Model', eyebrow: 'PREDICTIVE MODELLING', title: 'Predictive modelling',
      lede: mlIsTrained(ml)
        ? 'How Lumen chose, tested and explained a predictive model — and how you can try it on your own inputs.'
        : 'Optional — train a predictive model on this report’s cleaned data without starting over.',
      content: buildModelSection(report),
    });
    if (hasDescriptives(report) || dict.length) {
      defs.push({
        id: 'sec-data', label: 'Data', eyebrow: 'DATA & DESCRIPTIVES', title: 'The numbers behind the report',
        lede: 'Univariate summaries for every analysed column' + (dict.length ? ', plus a data dictionary explaining each role' : '') + '. Missing values are excluded per variable.',
        content: buildData(report),
      });
    }
    defs.push({
      id: 'sec-method', label: 'Method', eyebrow: 'METHOD & LIMITATIONS', title: 'What to keep in mind',
      lede: 'Every automated analysis has edges. These are the ones that matter most when reading this report.',
      content: buildMethod(report),
    });

    const sectionEls = defs.map((def, i) => el('section', {
      class: 'report-section', id: def.id, 'aria-labelledby': def.id + '-title',
    },
      el('header', { class: 'rs-head' },
        el('p', { class: 'eyebrow' }, el('span', { class: 'rs-num', text: pad2(i + 1) }), el('span', { text: def.eyebrow })),
        el('h2', { class: 'rs-title', id: def.id + '-title', text: def.title }),
        def.lede ? el('p', { class: 'rs-lede', text: def.lede }) : null
      ),
      def.content
    ));

    const root = el('div', { class: 'report page-fade' },
      buildMasthead(report),
      buildSubnav(defs),
      el('div', { class: 'container report-body' }, sectionEls),
      buildReportCta(report)
    );

    clear(main);
    main.removeAttribute('aria-busy');
    main.append(root);
    document.title = (nonEmpty(report.report_title) ? report.report_title : 'Report') + ' · Lumen';
    updateNavPdf(report);
    setupReportScrollSpy(defs.map((d) => d.id));
    focusMain();
    if (opts && opts.focusSection) {
      const target = document.getElementById(opts.focusSection);
      const heading = target ? target.querySelector('.rs-title') : null;
      const focusSection = opts.focusSection;
      requestAnimationFrame(() => {
        if (!target || !document.body.contains(target)) return;
        if (heading) {
          heading.setAttribute('tabindex', '-1');
          try { heading.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
        }
        scrollToId(focusSection);
      });
    }
  }

  /* ======================================================================
   *  Boot
   * ==================================================================== */
  function init() {
    const year = document.getElementById('footer-year');
    if (year) year.textContent = String(new Date().getFullYear());

    document.addEventListener('click', onGlobalClick);
    window.addEventListener('hashchange', route);
    window.addEventListener('dragover', (event) => {
      if (event.dataTransfer && Array.from(event.dataTransfer.types || []).includes('Files')) event.preventDefault();
    });
    window.addEventListener('drop', (event) => {
      const target = event.target instanceof Element ? event.target : null;
      if (!target || !target.closest('#upload-form')) event.preventDefault();
    });

    loadHealth(true);
    route();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
