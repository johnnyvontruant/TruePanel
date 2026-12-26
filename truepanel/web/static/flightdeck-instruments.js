/*
 * Flightdeck instruments: round gauges and the drive chassis.
 *
 * Presentation only. Everything shown comes from the status snapshot the
 * dashboard already receives; this file calls no API and changes no ids. It
 * does nothing in the classic skin.
 *
 * Gauge rules (docs/FLIGHTDECK_SKIN.md): amber arc = caution, red arc =
 * warning, white needle, and a "NO DATA" flag instead of a needle resting
 * on zero when a reading is missing.
 */
(function () {
  "use strict";

  const SVG = "http://www.w3.org/2000/svg";
  const START = -135;
  const SWEEP = 270;
  const C = 60; // centre of a 120-unit face

  const list = (v) => (Array.isArray(v) ? v : []);
  const number = (v) => {
    const n = typeof v === "string" ? parseFloat(v) : v;
    return typeof n === "number" && Number.isFinite(n) ? n : null;
  };

  function polar(radius, degrees) {
    const t = ((degrees - 90) * Math.PI) / 180;
    return [C + radius * Math.cos(t), C + radius * Math.sin(t)];
  }

  function arc(radius, from, to) {
    const [x1, y1] = polar(radius, from);
    const [x2, y2] = polar(radius, to);
    return `M${x1.toFixed(2)} ${y1.toFixed(2)}A${radius} ${radius} 0 ${to - from > 180 ? 1 : 0} 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`;
  }

  function angleFor(value, gauge) {
    const span = gauge.max - gauge.min;
    const part = Math.min(1, Math.max(0, (value - gauge.min) / span));
    return START + part * SWEEP;
  }

  // Drive limits match the health monitor: advisory at 45 °C, urgent at 50 °C.
  // CPU has no red line: a busy processor is not a fault.
  const GAUGES = [
    { id: "cpu", label: "CPU", unit: "%", min: 0, max: 100, step: 25, caution: 90 },
    { id: "ram", label: "Memory", unit: "%", min: 0, max: 100, step: 25, caution: 90, warning: 97 },
    { id: "temp", label: "Hottest drive", unit: "°C", min: 20, max: 60, step: 10, caution: 45, warning: 50 },
    { id: "net", label: "Network in", unit: "MB/s", min: 0, max: 125, step: 25 },
  ];

  const STYLE = `
html[data-skin="flightdeck"] #cockpitResourcesCard{display:none!important}
html:not([data-skin="flightdeck"]) #fdInstruments{display:none!important}
#fdInstruments{grid-column:1/-1}
.fd-dials{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1.2rem;margin-top:1rem}
.fd-dial{margin:0;text-align:center;min-width:0}
.fd-dial svg{display:block;width:100%;max-width:210px;margin:0 auto}
.fd-dial figcaption{margin-top:.55rem;font-family:var(--fd-placard,sans-serif);font-weight:700;letter-spacing:.14em;text-transform:uppercase;font-size:.95rem}
.fd-dial small{display:block;margin-top:.1rem;min-height:1.3em;color:var(--muted);font-family:var(--font);font-size:.85rem;font-weight:400;letter-spacing:0;text-transform:none}
.fd-bezel{fill:var(--fd-dark-key,#2C2B29)}
.fd-face{fill:#0B0D0E}
.fd-tick{stroke:#E8EAE6;stroke-width:1.4}
.fd-tick.minor{stroke:#7F8583;stroke-width:.8}
.fd-num{fill:#C9CDC9;font:600 7.5px "Chivo Mono",monospace;text-anchor:middle;dominant-baseline:central}
.fd-band{fill:none;stroke-width:3.4}
.fd-needle{transition:transform .5s cubic-bezier(.2,.7,.3,1);transform-origin:60px 60px;fill:#F4F5F2}
.fd-hub{fill:#2C2B29;stroke:#5A5853;stroke-width:1}
.fd-read{fill:#E8EAE6;font:700 14px "Chivo Mono",monospace;text-anchor:middle}
.fd-unit{fill:#9AA0A0;font:600 6.5px "Chivo Mono",monospace;text-anchor:middle}
.fd-dial[data-zone="caution"] .fd-read{fill:#FFB000}
.fd-dial[data-zone="warning"] .fd-read{fill:#FF6A5C}
.fd-flag{display:none}
.fd-dial[data-zone="off"] .fd-needle,.fd-dial[data-zone="off"] .fd-hub{display:none}
.fd-dial[data-zone="off"] .fd-flag{display:block}
.fd-flag rect{fill:#C9CDC9}
.fd-flag text{fill:#0B0D0E;font:700 8px "Barlow Condensed",sans-serif;letter-spacing:.8px;text-anchor:middle}

/* the TVS-671's six trays on a dark chassis */
html[data-skin="flightdeck"] .cockpit-bay-strip{background:var(--fd-chassis)!important;border:0!important;border-radius:10px!important;padding:.9rem 1rem 1rem!important;box-shadow:inset 0 2px 8px rgba(0,0,0,.6),inset 0 -1px 0 rgba(255,255,255,.08)}
html[data-skin="flightdeck"] .cockpit-bay-title{color:#E4E1D9!important;font-family:var(--fd-placard);font-size:.9rem!important;letter-spacing:.16em}
html[data-skin="flightdeck"] .cockpit-bay-source{color:#A9A69E!important;font-size:.8rem!important}
html[data-skin="flightdeck"] .cockpit-bays{gap:.5rem!important}
html[data-skin="flightdeck"] .cockpit-bay{
  position:relative;grid-template-rows:auto 1fr auto auto;justify-items:center;gap:.3rem!important;min-height:172px;padding:.6rem .35rem .7rem;border-radius:5px;
  background:repeating-linear-gradient(180deg,transparent 0 5px,rgba(0,0,0,.42) 5px 7px) 50% 62px/46% 42px no-repeat,linear-gradient(90deg,#1B1A19,#383633 14%,#33312F 84%,#171615);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.12),0 0 0 1px #0A0A09,0 2px 4px rgba(0,0,0,.6);
}
html[data-skin="flightdeck"] .cockpit-bay::after{content:"";position:absolute;left:50%;bottom:4px;width:46%;height:3px;margin-left:-23%;border-radius:2px;background:rgba(255,255,255,.13)}
html[data-skin="flightdeck"] .cockpit-bay-led{order:0;width:.72rem!important;height:.72rem!important;border:0!important}
html[data-skin="flightdeck"] .cockpit-bay-led:not(.fault):not(.missing):not(.attention):not(.identify){background:#4A4844!important;box-shadow:inset 0 1px 2px rgba(0,0,0,.6)!important}
html[data-skin="flightdeck"] .cockpit-bay-led.fault,html[data-skin="flightdeck"] .cockpit-bay-led.missing{background:var(--fd-red)!important;box-shadow:0 0 10px var(--fd-red)!important}
html[data-skin="flightdeck"] .cockpit-bay-led.attention{background:var(--fd-amber)!important;box-shadow:0 0 10px var(--fd-amber)!important}
html[data-skin="flightdeck"] .cockpit-bay-led.identify{background:var(--fd-cyan)!important;box-shadow:0 0 10px var(--fd-cyan)!important}
html[data-skin="flightdeck"] .cockpit-bay-number{order:-1;color:#E4E1D9!important;font-family:var(--mono);font-weight:700;font-size:1rem!important}
html[data-skin="flightdeck"] .cockpit-bay-state{display:none!important}
.fd-tray-chip,.fd-tray-temp{display:none}
html[data-skin="flightdeck"] .fd-tray-temp{display:block;order:3;color:#E4E1D9;font-family:var(--mono);font-size:.92rem;font-weight:600}
html[data-skin="flightdeck"] .fd-tray-chip{display:block;order:4;margin-bottom:.2rem;padding:.12rem .45rem;border-radius:3px;background:#121110;color:#C9C6BF;font-family:var(--fd-placard);font-weight:700;font-size:.82rem;letter-spacing:.06em;text-transform:uppercase;white-space:nowrap}
.fd-tray-chip[data-tone="caution"]{background:var(--fd-amber)!important;color:#1B1D1F!important}
.fd-tray-chip[data-tone="warning"]{background:var(--fd-red)!important;color:#fff!important}
.fd-tray-chip[data-tone="identify"]{background:var(--fd-cyan)!important;color:#06222A!important}
.fd-tray-temp[data-tone="caution"]{color:var(--fd-amber)!important}
.fd-tray-temp[data-tone="warning"]{color:#FF6A5C!important}
@media (max-width:760px){.fd-dials{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:640px){
  html[data-skin="flightdeck"] .cockpit-bay-strip{padding:.7rem .5rem!important}
  html[data-skin="flightdeck"] .cockpit-bays{gap:.25rem!important}
  html[data-skin="flightdeck"] .cockpit-bay{padding:.5rem .1rem .6rem;min-height:150px}
  html[data-skin="flightdeck"] .fd-tray-chip{font-size:.72rem;padding:.1rem .25rem;letter-spacing:0}
  html[data-skin="flightdeck"] .fd-tray-temp{font-size:.8rem}
}
@media print{#fdInstruments{break-inside:avoid}}
`;

  function face(gauge) {
    let body = `<circle class="fd-bezel" cx="60" cy="60" r="59"/><circle class="fd-face" cx="60" cy="60" r="54"/>`;
    const end = START + SWEEP;
    if (gauge.caution != null) {
      const to = gauge.warning != null ? angleFor(gauge.warning, gauge) : end;
      body += `<path class="fd-band" stroke="#FFB000" d="${arc(49.5, angleFor(gauge.caution, gauge), to)}"/>`;
    }
    if (gauge.warning != null) {
      body += `<path class="fd-band" stroke="#FF4438" d="${arc(49.5, angleFor(gauge.warning, gauge), end)}"/>`;
    }
    const small = gauge.step / 5;
    const count = Math.round((gauge.max - gauge.min) / small);
    for (let i = 0; i <= count; i += 1) {
      const angle = START + (i / count) * SWEEP;
      const major = i % 5 === 0;
      const [x1, y1] = polar(51, angle);
      const [x2, y2] = polar(major ? 44 : 47.5, angle);
      body += `<path class="fd-tick${major ? "" : " minor"}" d="M${x1.toFixed(2)} ${y1.toFixed(2)}L${x2.toFixed(2)} ${y2.toFixed(2)}"/>`;
      if (major) {
        const [x, y] = polar(36.5, angle);
        body += `<text class="fd-num" x="${x.toFixed(2)}" y="${y.toFixed(2)}">${Math.round(gauge.min + i * small)}</text>`;
      }
    }
    return (
      body +
      `<path class="fd-needle" d="M58.4 66 59.3 16.5h1.4L61.6 66z" style="transform:rotate(${START}deg)"/>` +
      `<circle class="fd-hub" cx="60" cy="60" r="5.5"/>` +
      `<g class="fd-flag"><rect x="40" y="53" width="40" height="13" rx="1.5"/><text x="60" y="62.6">NO DATA</text></g>` +
      `<text class="fd-read" x="60" y="89">--</text><text class="fd-unit" x="60" y="98">${gauge.unit}</text>`
    );
  }

  function buildDials() {
    const anchor = document.getElementById("observatoryCurrentActivity") || document.getElementById("cardMissionControlStatus");
    if (!anchor || !anchor.parentElement) return null;
    let card = document.getElementById("fdInstruments");
    if (!card) {
      card = document.createElement("article");
      card.id = "fdInstruments";
      card.className = "card wide";
      card.setAttribute("aria-labelledby", "fdInstrumentsTitle");
      card.innerHTML = '<h2 id="fdInstrumentsTitle">Instruments</h2><div class="fd-dials"></div>';
      const dials = card.querySelector(".fd-dials");
      for (const gauge of GAUGES) {
        const figure = document.createElement("figure");
        figure.className = "fd-dial";
        figure.dataset.gauge = gauge.id;
        figure.dataset.zone = "off";
        figure.innerHTML = `<svg viewBox="0 0 120 120" xmlns="${SVG}" role="img"></svg><figcaption>${gauge.label}<small></small></figcaption>`;
        figure.querySelector("svg").innerHTML = face(gauge);
        dials.append(figure);
      }
    }
    // Other scripts reorder the deck as they start; keep our place in it.
    if (card.nextElementSibling !== anchor) anchor.before(card);
    return card;
  }

  function setDial(card, gauge, value, note) {
    const figure = card.querySelector(`[data-gauge="${gauge.id}"]`);
    const svg = figure.querySelector("svg");
    figure.querySelector("small").textContent = note || "";
    if (value === null) {
      figure.dataset.zone = "off";
      figure.querySelector(".fd-read").textContent = "";
      svg.setAttribute("aria-label", `${gauge.label}: no reading`);
      return;
    }
    const zone =
      gauge.warning != null && value >= gauge.warning ? "warning"
      : gauge.caution != null && value >= gauge.caution ? "caution"
      : "normal";
    figure.dataset.zone = zone;
    const text = gauge.id === "net" && value < 10 ? value.toFixed(1) : String(Math.round(value));
    figure.querySelector(".fd-read").textContent = text;
    figure.querySelector(".fd-needle").style.transform = `rotate(${angleFor(value, gauge)}deg)`;
    svg.setAttribute("aria-label", `${gauge.label}: ${text} ${gauge.unit}${zone === "normal" ? "" : `, ${zone}`}`);
  }

  function hottestDrive(payload) {
    return list(payload.storage && payload.storage.temperatures)
      .map((d) => ({ bay: d && d.bay, temp: number(d && (d.temp ?? d.temperature ?? d.temperature_c)) }))
      .filter((d) => d.temp !== null && d.temp > 0)
      .sort((a, b) => b.temp - a.temp)[0] || null;
  }

  // Full scale follows the traffic so a 10 GbE link stays readable.
  function networkScale(rate) {
    return [125, 300, 1250].find((max) => rate <= max) || 1250;
  }

  function updateDials(payload) {
    const card = buildDials();
    if (!card) return;
    const system = payload.system || {};
    const load = list(system.load_average);
    const [cpu, ram, temp, net] = GAUGES;
    setDial(card, cpu, number(system.cpu_percent), load.length ? `Load ${load.join(" / ")}` : "");
    setDial(card, ram, number(system.ram_percent), "");

    const hottest = hottestDrive(payload);
    setDial(card, temp, hottest && hottest.temp, hottest && hottest.bay ? `Bay ${hottest.bay}` : "");

    const links = list(payload.network).filter((n) => n && typeof n === "object");
    const primary = links.find((n) => n.primary === true) || links.find((n) => number(n.download_mb) !== null);
    const rate = primary ? number(primary.download_mb) : null;
    const scale = rate === null ? net.max : networkScale(rate);
    if (scale !== net.max) {
      net.max = scale;
      net.step = scale / 5;
      card.querySelector('[data-gauge="net"] svg').innerHTML = face(net);
    }
    const up = primary ? number(primary.upload_mb) : null;
    setDial(card, net, rate, up === null ? "" : `Out ${up < 10 ? up.toFixed(1) : Math.round(up)} MB/s`);
  }

  const TRAY = {
    online: ["OK", ""],
    present: ["Present", "caution"],
    attention: ["Check", "caution"],
    fault: ["Fault", "warning"],
    missing: ["Missing", "warning"],
    identify: ["Here", "identify"],
    empty: ["Empty", ""],
    unknown: ["No data", ""],
  };

  function updateTrays(payload) {
    const temps = new Map(
      list(payload.storage && payload.storage.temperatures).map((d) => [Number(d && d.bay), number(d && (d.temp ?? d.temperature))])
    );
    document.querySelectorAll("#cockpitBays .cockpit-bay").forEach((tray) => {
      let chip = tray.querySelector(".fd-tray-chip");
      if (!chip) {
        const reading = document.createElement("span");
        reading.className = "fd-tray-temp";
        chip = document.createElement("span");
        chip.className = "fd-tray-chip";
        tray.append(reading, chip);
      }
      // The bay strip has already decided the state; only the wording changes.
      const led = tray.querySelector(".cockpit-bay-led");
      const state = Object.keys(TRAY).find((name) => led && led.classList.contains(name)) || "unknown";
      const [word, tone] = TRAY[state];
      chip.textContent = word;
      chip.dataset.tone = tone;
      const degrees = temps.get(Number(tray.dataset.bay));
      const reading = tray.querySelector(".fd-tray-temp");
      reading.textContent = degrees ? `${Math.round(degrees)}°` : "";
      reading.dataset.tone = degrees >= 50 ? "warning" : degrees >= 45 ? "caution" : "";
    });
  }

  function start() {
    if (document.documentElement.dataset.skin !== "flightdeck") return;
    const style = document.createElement("style");
    style.id = "flightdeckInstruments";
    style.textContent = STYLE;
    document.head.append(style);
    let latest = null;
    const paint = () => {
      if (!latest) return;
      updateDials(latest);
      updateTrays(latest);
    };
    window.addEventListener("truepanel:status", (event) => {
      if (!event || !event.detail) return;
      latest = event.detail;
      // After the bay strip's own listener has set each light.
      window.requestAnimationFrame(paint);
    });
    buildDials();
  }

  // The skin is the last deferred script, so wait until all of them have run.
  if (document.readyState === "complete") {
    start();
  } else {
    document.addEventListener("DOMContentLoaded", start, { once: true });
  }
})();
