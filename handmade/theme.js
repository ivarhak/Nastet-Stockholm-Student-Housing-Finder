// Light or dark by daylight — the handmade look's theme (see build_handmade.py).
//
// Three modes, saved under nastet-theme:
//   auto  — light from civil dawn to civil dusk where the visitor is (the
//           sun less than 6° below the horizon), dark the rest of the time.
//           In a Stockholm December that's dark from about half past three,
//           much like outside; someone looking from California gets their own
//           afternoon. The default.
//   light, dark — fixed, until changed.
// Every click changes what you see. From auto it goes to the opposite of what
// auto shows; from that, back to auto. A fixed choice that matches what auto
// shows right now goes to the other one, since auto would look the same.
//
// It also keeps <meta name="theme-color"> in step, so a phone's browser bar
// matches the page.
//
// Loaded in <head>, before the page's own script, which calls hmTheme.resolve()
// for the theme to start with; setting data-theme here as well means the page
// never paints in the wrong one first.
(function () {
  const KEY = 'nastet-theme';
  const DAWN = -6;   // civil twilight, in degrees of sun altitude

  // Where the visitor is, roughly, from the time zone their device is set to (no
  // location permission needed): a few common zones by name, otherwise the
  // clock's offset from UTC as longitude (15° an hour) at a middling latitude,
  // south if summer time falls in January. Close enough for dusk to the hour.
  const ZONES = {
    'Europe/Stockholm': [59.33, 18.07], 'Europe/Oslo': [59.91, 10.75], 'Europe/Copenhagen': [55.68, 12.57],
    'Europe/Helsinki': [60.17, 24.94], 'Europe/London': [51.51, -0.13], 'Europe/Dublin': [53.35, -6.26],
    'Europe/Berlin': [52.52, 13.40], 'Europe/Paris': [48.86, 2.35], 'Europe/Amsterdam': [52.37, 4.90],
    'Europe/Madrid': [40.42, -3.70], 'Europe/Rome': [41.90, 12.50], 'Europe/Warsaw': [52.23, 21.01],
    'America/New_York': [40.71, -74.01], 'America/Chicago': [41.88, -87.63], 'America/Denver': [39.74, -104.99],
    'America/Phoenix': [33.45, -112.07], 'America/Los_Angeles': [37.77, -122.42], 'America/Vancouver': [49.28, -123.12],
    'America/Toronto': [43.65, -79.38], 'America/Sao_Paulo': [-23.55, -46.63], 'Asia/Tokyo': [35.68, 139.69],
    'Asia/Seoul': [37.57, 126.98], 'Asia/Shanghai': [31.23, 121.47], 'Asia/Singapore': [1.35, 103.82],
    'Asia/Kolkata': [19.08, 72.88], 'Asia/Dubai': [25.20, 55.27], 'Australia/Sydney': [-33.87, 151.21],
    'Australia/Melbourne': [-37.81, 144.96], 'Australia/Brisbane': [-27.47, 153.03], 'Pacific/Auckland': [-36.85, 174.76],
  };
  function findPlace() {
    let tz = '';
    try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { /* very old browser */ }
    if (ZONES[tz]) return ZONES[tz];
    const y = new Date().getFullYear();
    const jan = -new Date(y, 0, 1).getTimezoneOffset(), jul = -new Date(y, 6, 1).getTimezoneOffset();
    const south = jan > jul || /^(Australia|Antarctica)\/|^Pacific\/(Auckland|Fiji)|^America\/(Argentina|Santiago|Montevideo|Asuncion|Lima|La_Paz)|^Africa\/(Johannesburg|Maputo|Harare|Windhoek)/.test(tz);
    return [south ? -35 : 45, Math.min(jan, jul) / 60 * 15];
  }
  const HERE = findPlace();
  const place = () => HERE;

  // The sun's altitude in degrees, from the usual low-precision solar formulas
  // (good to a few minutes, which is plenty for a colour scheme).
  function sunAltitude(date, lat, lon) {
    const rad = Math.PI / 180;
    const d = date.getTime() / 86400000 - 10957.5;            // days since J2000.0
    const g = rad * (357.529 + 0.98560028 * d);               // mean anomaly
    const q = 280.459 + 0.98564736 * d;                       // mean longitude
    const L = rad * (q + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g));
    const e = rad * (23.439 - 0.00000036 * d);                // obliquity
    const dec = Math.asin(Math.sin(e) * Math.sin(L));
    const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L));
    const gmst = 18.697374558 + 24.06570982441908 * d;        // hours
    const ha = rad * (gmst * 15 + lon) - ra;
    return Math.asin(Math.sin(lat * rad) * Math.sin(dec) + Math.cos(lat * rad) * Math.cos(dec) * Math.cos(ha)) / rad;
  }

  const daylight = (date = new Date()) => { const [lat, lon] = place(); return sunAltitude(date, lat, lon) > DAWN; };

  // When auto next switches, to the minute or so: for the tooltip.
  function nextSwitch(now = new Date()) {
    const was = daylight(now);
    for (let m = 5; m <= 36 * 60; m += 5) {
      const t = new Date(now.getTime() + m * 60000);
      if (daylight(t) !== was) {
        let lo = m - 5, hi = m;
        while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (daylight(new Date(now.getTime() + mid * 60000)) !== was) hi = mid; else lo = mid; }
        return new Date(now.getTime() + hi * 60000);
      }
    }
    return null;   // midsummer or midwinter far north: no switch in sight
  }

  function savedMode() {
    try { const v = localStorage.getItem(KEY); if (v === 'light' || v === 'dark' || v === 'auto') return v; } catch (e) { /* private window */ }
    return 'auto';
  }

  let mode = savedMode();
  const autoNow = () => (daylight() ? 'light' : 'dark');
  const resolve = () => (mode === 'auto' ? autoNow() : mode);
  // The mode a click goes to: never one that looks the same as now.
  const nextMode = () => {
    const a = autoNow(), other = a === 'light' ? 'dark' : 'light';
    return mode === 'auto' || mode === a ? other : 'auto';
  };

  const CHROME = { light: '#F4EFE3', dark: '#151C15' };
  function paintChrome(theme) {
    let meta = document.querySelector('meta[name="theme-color"]');
    if (!meta) {
      meta = document.createElement('meta');
      meta.name = 'theme-color';
      document.head.appendChild(meta);
    }
    meta.content = CHROME[theme] || CHROME.light;
  }

  const sv = () => typeof lang !== 'undefined' && lang === 'sv';
  const hhmm = d => d.toLocaleTimeString(sv() ? 'sv-SE' : 'en-GB', { hour: '2-digit', minute: '2-digit' });

  window.hmTheme = {
    get mode() { return mode; },
    sunAltitude, daylight, nextSwitch,
    resolve,
    // One click: the new theme to show, with the mode saved.
    cycle(current) {
      mode = nextMode();
      try { localStorage.setItem(KEY, mode); } catch (e) { /* not saved, still applied */ }
      return resolve();
    },
    // The toggle's label and tooltip, after the page has written its own.
    // The tooltip, and the button's name, start with what the button shows.
    decorate(btn, light) {
      const label = document.getElementById('themeToggleLabel');
      const at = mode === 'auto' && nextSwitch();
      const next = nextMode();
      const word = sv() ? (light ? 'Ljust' : 'Mörkt') : (light ? 'Light' : 'Dark');
      const shown = mode === 'auto' ? 'Auto' : word;
      const click = sv()
        ? (next === 'auto' ? `Klicka för auto, som följer dagsljuset (${autoNow() === 'light' ? 'ljust' : 'mörkt'} nu).` : `Klicka för ${next === 'light' ? 'ljust' : 'mörkt'}.`)
        : (next === 'auto' ? `Click for auto, which follows daylight (${autoNow()} now).` : `Click for ${next}.`);
      const tip = mode === 'auto'
        ? (sv()
          ? `Auto: följer dagsljuset där du är${at ? `, ${light ? 'mörkt' : 'ljust'} från ${hhmm(at)}` : ''}. ${click}`
          : `Auto: follows daylight where you are${at ? `, ${light ? 'dark' : 'light'} from ${hhmm(at)}` : ''}. ${click}`)
        : (sv() ? `${word}, alltid. ${click}` : `${word}, always. ${click}`);
      btn.title = tip;
      btn.setAttribute('aria-label', tip);
      btn.dataset.mode = mode;
      if (label) label.textContent = shown;
      paintChrome(light ? 'light' : 'dark');
    },
    // Calls back with the new theme when auto crosses dawn or dusk: checked
    // every few minutes, and straight away when the tab comes back.
    watch(apply) {
      const check = () => {
        const t = resolve();
        if (t !== document.documentElement.getAttribute('data-theme')) { apply(t); return; }
        // Same theme, but what the next click does may have changed at dusk.
        const btn = document.getElementById('themeToggle');
        if (btn) window.hmTheme.decorate(btn, t === 'light');
      };
      setInterval(check, 5 * 60000);
      document.addEventListener('visibilitychange', () => { if (!document.hidden) check(); });
    },
  };

  document.documentElement.setAttribute('data-theme', resolve());
  paintChrome(resolve());
})();
