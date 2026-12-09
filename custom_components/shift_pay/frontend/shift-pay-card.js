/*
 * Shift Pay card (custom:shift-pay-card)
 * Served by the Shift Pay integration. Shows hours worked, pay so far, booked
 * shifts and what's left to the monthly goal, and adds missed shifts by hand
 * through shift_pay.add_shift.
 *
 * Config (all optional):
 *   type: custom:shift-pay-card
 *   entity: sensor.shift_pay_goal_remaining   # found automatically if left out
 *   title: Shift pay                          # big title above the card (for phone layouts)
 */
const CARD_VERSION = "1.3.0";

const C = {
  card: "#1e2022",
  inner: "#141414",
  accent: "#38f2e9",
  accentInk: "#062322",
  muted: "#7d8083",
  soft: "#d1d2d1",
  text: "#ffffff",
  warn: "#f5c26b",
};
const HATCH = `repeating-linear-gradient(135deg, rgba(56,242,233,.55) 0 3px, rgba(56,242,233,.16) 3px 7px)`;
const FONT = `'Poppins', var(--ha-font-family-body, Roboto), sans-serif`;

const STRINGS = {
  en: {
    period: "This pay period",
    goal: "Goal",
    setGoal: "Set a goal",
    left: "kr left",
    afterBooked: "after booked shifts",
    covered: "Goal covered",
    over: "kr over",
    coveredPct: "{p} % covered by booked shifts",
    worked: "Worked so far",
    ofBooked: "of {h} booked",
    earned: "Earned so far",
    withBooked: "With all booked shifts",
    payday: "Next payday",
    paydayOn: "Payday {d}",
    paidOn: "Paid {d}",
    paidOut: "paid out",
    lastPeriod: "last period",
    paysOn: "paid {d}",
    paidPast: "paid {d}",
    payHeading: "Pay",
    tagNow: "This period",
    tagNextPayday: "Next payday",
    backToNow: "Now",
    prevPeriod: "Previous pay period",
    nextPeriod: "Next pay period",
    loading: "Loading…",
    gross: "Gross",
    taxRow: "Tax",
    netPay: "Net pay",
    krNet: "kr net",
    saveNext: "Add & next",
    addedInline: "Added {when}. Next one:",
    reportError: "Couldn't load this period: {e}",
    net: "net",
    legendEarned: "Earned",
    legendBooked: "Booked",
    needOne: "Pick up {list} to reach the goal.",
    needJob: "{n} more {shift} at {job} (≈ +{kr} kr)",
    shift: "shift",
    shifts: "shifts",
    or: " or ",
    allCovered: "Your booked shifts cover this month's goal.",
    unreachable: "more than {n} shifts at {job}",
    jobs: "Jobs",
    shiftsDone: "{d} of {t} shifts done",
    noShifts: "No shifts this period",
    hoursLine: "{w} worked · {b} booked",
    hourly: "{kr} kr/h",
    shiftsTitle: "Shifts",
    add: "Add shift",
    upcoming: "Upcoming",
    done: "Worked",
    now: "In progress",
    statusDone: "Worked",
    statusBooked: "Booked",
    manual: "Added by you",
    beforeTax: "Amounts before tax",
    empty: "No shifts this period yet. Add one the calendar missed.",
    remove: "Remove",
    keep: "Keep",
    removeQ: "Remove this shift?",
    inCalendar: "Now in the work calendar too, so it's only counted once. You can remove your copy.",
    lastPeriodTitle: "Added to last period",
    lastPeriodNote: "Paid on the next payday",
    taxNote: "Two employers: you may owe about {kr} kr in tax for this month.",
    calendarError: "Calendar couldn't be read",
    // dialog
    dlgTitle: "Add a missed shift",
    dlgSub: "Paid like a calendar shift: OB, break, vacation pay and tax.",
    job: "Job",
    date: "Date",
    today: "Today",
    yesterday: "Yesterday",
    start: "Start",
    end: "End",
    brk: "Unpaid break",
    auto: "Auto",
    none: "None",
    note: "Note (optional)",
    notePh: "e.g. covered for a colleague",
    cancel: "Cancel",
    save: "Add shift",
    saving: "Adding…",
    nextDay: "ends the next day",
    autoBreak: "break by the job's rules",
    noBreak: "no break",
    minBreak: "{m} min break",
    added: "Shift added: {job}, {when}",
    addedLast: "Shift added to last period (paid on the next payday)",
    removed: "Shift removed",
    needUpdate: "Update the Shift Pay integration to 1.1 or later to use this card.",
    notFound: "Shift Pay isn't set up, or its goal sensor wasn't found.",
    min: "min",
    missing: "Fill in the date, start and end.",
    shiftLen: "{d} shift",
    paidLen: "{d} paid",
  },
  sv: {
    period: "Den här löneperioden",
    goal: "Mål",
    setGoal: "Sätt ett mål",
    left: "kr kvar",
    afterBooked: "efter inbokade pass",
    covered: "Målet nås",
    over: "kr över",
    coveredPct: "{p} % täcks av inbokade pass",
    worked: "Jobbat hittills",
    ofBooked: "av {h} inbokade",
    earned: "Tjänat hittills",
    withBooked: "Med alla inbokade pass",
    payday: "Nästa lönedag",
    paydayOn: "Lönedag {d}",
    paidOn: "Betalades {d}",
    paidOut: "utbetald",
    lastPeriod: "förra perioden",
    paysOn: "betalas {d}",
    paidPast: "betalades {d}",
    payHeading: "Lön",
    tagNow: "Nuvarande period",
    tagNextPayday: "Nästa lönedag",
    backToNow: "Nu",
    prevPeriod: "Föregående löneperiod",
    nextPeriod: "Nästa löneperiod",
    loading: "Hämtar…",
    gross: "Brutto",
    taxRow: "Skatt",
    netPay: "Netto",
    krNet: "kr netto",
    saveNext: "Lägg till & nästa",
    addedInline: "Tillagt {when}. Nästa:",
    reportError: "Kunde inte hämta perioden: {e}",
    net: "netto",
    legendEarned: "Tjänat",
    legendBooked: "Inbokat",
    needOne: "Ta {list} för att nå målet.",
    needJob: "{n} pass till på {job} (≈ +{kr} kr)",
    shift: "pass",
    shifts: "pass",
    or: " eller ",
    allCovered: "Dina inbokade pass räcker till månadens mål.",
    unreachable: "fler än {n} pass på {job}",
    jobs: "Jobb",
    shiftsDone: "{d} av {t} pass klara",
    noShifts: "Inga pass den här perioden",
    hoursLine: "{w} jobbat · {b} inbokat",
    hourly: "{kr} kr/tim",
    shiftsTitle: "Pass",
    add: "Lägg till pass",
    upcoming: "Kommande",
    done: "Jobbade",
    now: "Pågår",
    statusDone: "Jobbat",
    statusBooked: "Inbokat",
    manual: "Tillagt av dig",
    beforeTax: "Belopp före skatt",
    empty: "Inga pass den här perioden än. Lägg till ett som kalendern missat.",
    remove: "Ta bort",
    keep: "Behåll",
    removeQ: "Ta bort passet?",
    inCalendar: "Finns nu även i jobbkalendern och räknas bara en gång. Du kan ta bort din kopia.",
    lastPeriodTitle: "Tillagt i förra perioden",
    lastPeriodNote: "Betalas på nästa lönedag",
    taxNote: "Två arbetsgivare: du kan behöva betala ungefär {kr} kr i skatt för den här månaden.",
    calendarError: "Kalendern kunde inte läsas",
    dlgTitle: "Lägg till missat pass",
    dlgSub: "Räknas som ett kalenderpass: OB, rast, semesterersättning och skatt.",
    job: "Jobb",
    date: "Datum",
    today: "Idag",
    yesterday: "Igår",
    start: "Start",
    end: "Slut",
    brk: "Obetald rast",
    auto: "Auto",
    none: "Ingen",
    note: "Anteckning (valfri)",
    notePh: "t.ex. hoppade in för en kollega",
    cancel: "Avbryt",
    save: "Lägg till",
    saving: "Lägger till…",
    nextDay: "slutar nästa dag",
    autoBreak: "rast enligt jobbets regler",
    noBreak: "ingen rast",
    minBreak: "{m} min rast",
    added: "Pass tillagt: {job}, {when}",
    addedLast: "Passet lades i förra perioden (betalas på nästa lönedag)",
    removed: "Passet togs bort",
    needUpdate: "Uppdatera Shift Pay till 1.1 eller senare för att använda kortet.",
    notFound: "Shift Pay är inte konfigurerad, eller så hittades inte målsensorn.",
    min: "min",
    missing: "Fyll i datum, start och slut.",
    shiftLen: "{d} långt pass",
    paidLen: "{d} betalt",
  },
};

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const num = (v) => {
  const n = parseFloat(v);
  return Number.isFinite(n) ? n : NaN;
};
const kr = (v) => (Number.isFinite(v) ? Math.round(v).toLocaleString("sv-SE") : "–");
const pad = (n) => String(n).padStart(2, "0");
const isoDay = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const fmtHours = (h) => {
  if (!Number.isFinite(h)) return "–";
  const r = Math.round(h * 4) / 4; // quarter hours
  return `${r.toLocaleString("sv-SE", { maximumFractionDigits: 2 })} h`;
};
const toMin = (hhmm) => {
  const m = /^(\d{1,2}):(\d{2})/.exec(hhmm || "");
  return m ? parseInt(m[1], 10) * 60 + parseInt(m[2], 10) : NaN;
};
const parseDay = (iso) => {
  const [y, m, d] = String(iso).split("-").map((x) => parseInt(x, 10));
  return new Date(y, m - 1, d);
};

function sameOrNull(list) {
  const vals = list.filter(Boolean);
  return vals.length && vals.every((v) => v === vals[0]) ? vals[0] : null;
}

function fill(template, values) {
  return template.replace(/\{(\w+)\}/g, (_, k) => (k in values ? values[k] : `{${k}}`));
}

/* ------------------------------------------------------------------------ */

class ShiftPayCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    this._sig = null;
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._dialog) this._dialog.hass = hass;
    const sig = this._signature();
    if (sig !== this._sig) {
      const dataChanged = this._dataSig !== undefined && this._dataSig !== this._dataSignature();
      this._dataSig = this._dataSignature();
      this._sig = sig;
      if (dataChanged && this._offset) {
        // Something changed (a shift added, a calendar refresh): reload the period on screen.
        const keep = (this._reports || {})[this._offset];
        this._reports = keep && !keep.error ? { [this._offset]: keep } : {};
        this._fetchReport(this._offset);
      }
      this._render();
    }
  }

  getCardSize() {
    return 10;
  }

  getGridOptions() {
    return { columns: "full", rows: "auto" };
  }

  connectedCallback() {
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._onClick(ev));
    }
    if (this._hass) this._render();
  }

  disconnectedCallback() {
    this._closeDialog();
  }

  /* ---- data ------------------------------------------------------------ */

  get _t() {
    const lang = (this._hass?.locale?.language || this._hass?.language || "en").slice(0, 2);
    return STRINGS[lang] || STRINGS.en;
  }

  get _lang() {
    return this._hass?.locale?.language || this._hass?.language || "en";
  }

  _goalEntityId() {
    const hass = this._hass;
    if (!hass) return null;
    if (this._config?.entity && hass.states[this._config.entity]) return this._config.entity;
    if (this._foundGoal && hass.states[this._foundGoal]) return this._foundGoal;
    const found = Object.keys(hass.states).find((id) => {
      if (!id.startsWith("sensor.")) return false;
      const a = hass.states[id].attributes;
      const platform = hass.entities?.[id]?.platform;
      return a && a.extra_shifts_needed !== undefined && "goal" in a && (!platform || platform === "shift_pay");
    });
    this._foundGoal = found || null;
    return this._foundGoal;
  }

  _watched() {
    const goalId = this._goalEntityId();
    if (!goalId) return [];
    const a = this._hass.states[goalId].attributes;
    const ids = [goalId];
    for (const job of a.jobs || []) {
      for (const k of ["net", "hours", "net_projected", "net_last_month", "shifts_needed"]) if (job[k]) ids.push(job[k]);
    }
    const e = a.entities || {};
    for (const k of ["net", "net_projected", "net_last_month", "goal"]) if (e[k]) ids.push(e[k]);
    return ids;
  }

  _dataSignature() {
    return this._watched().map((id) => this._hass.states[id]?.last_updated || "-").join("|");
  }

  _signature() {
    if (!this._hass) return "";
    const ids = this._watched();
    const minute = Math.floor(Date.now() / 60000); // keeps "in progress" fresh
    return ids.map((id) => this._hass.states[id]?.last_updated || "-").join("|") + `|${minute}|${this._lang}|${this._confirm || ""}|${this._offset || 0}`;
  }

  _model() {
    const hass = this._hass;
    const goalId = this._goalEntityId();
    if (!goalId) return { error: "notFound" };
    const g = hass.states[goalId].attributes;
    if (!Array.isArray(g.jobs)) return { error: "needUpdate" };
    const st = (id) => (id ? hass.states[id] : undefined);
    const ent = g.entities || {};
    const goalState = st(ent.goal);
    const goal = goalState ? num(goalState.state) : num(g.goal);

    const jobs = g.jobs.map((j) => {
      const net = st(j.net);
      const proj = st(j.net_projected);
      const last = st(j.net_last_month);
      const need = st(j.shifts_needed);
      const pa = proj?.attributes || {};
      const na = net?.attributes || {};
      const manualMeta = {};
      for (const m of na.manual_shifts || []) manualMeta[m.id] = m;
      return {
        name: j.name,
        key: j.key,
        netSoFar: num(net?.state),
        hoursSoFar: num(na.hours),
        netBooked: num(proj?.state),
        hoursBooked: num(pa.hours),
        grossBooked: num(pa.gross),
        taxBooked: num(pa.tax),
        lastNet: num(last?.state),
        hourly: num(pa.hourly_rate ?? na.hourly_rate),
        shiftList: pa.shift_list || [],
        lastShiftList: last?.attributes?.shift_list || [],
        manual: na.manual_shifts || [],
        manualMeta,
        lastManual: last?.attributes?.manual_shifts || [],
        periodStart: pa.period_start || na.period_start,
        periodEnd: pa.period_end || na.period_end,
        payday: pa.payday || na.payday || null,
        lastPayday: last?.attributes?.payday || null,
        needed: need ? (need.state === "unknown" || need.state === "unavailable" ? null : parseInt(need.state, 10)) : null,
        perShift: num(need?.attributes?.net_per_extra_shift),
        warnings: [...(pa.warnings || []), ...(na.warnings || [])].filter((w, i, a) => a.indexOf(w) === i),
        available: !!net && net.state !== "unavailable",
      };
    });

    const sum = (f) => jobs.reduce((s, j) => s + (Number.isFinite(f(j)) ? f(j) : 0), 0);
    const totalNet = st(ent.net);
    return {
      offset: 0,
      goalId,
      goalEntity: ent.goal,
      goal,
      remaining: num(hass.states[goalId].state),
      grossBooked: sum((j) => j.grossBooked),
      taxBooked: sum((j) => j.taxBooked),
      soFar: totalNet ? num(totalNet.state) : sum((j) => j.netSoFar),
      booked: st(ent.net_projected) ? num(st(ent.net_projected).state) : sum((j) => j.netBooked),
      paydayNet: st(ent.net_last_month) ? num(st(ent.net_last_month).state) : sum((j) => j.lastNet),
      hoursSoFar: sum((j) => j.hoursSoFar),
      hoursBooked: sum((j) => j.hoursBooked),
      underwithholding: num(totalNet?.attributes?.possible_underwithholding),
      jobs,
      periodStart: jobs.find((j) => j.periodStart)?.periodStart,
      periodEnd: jobs.find((j) => j.periodEnd)?.periodEnd,
      payday: sameOrNull(jobs.map((j) => j.payday)),
      lastPayday: sameOrNull(jobs.map((j) => j.lastPayday)),
    };
  }

  _reportModel(base, rep) {
    const jobs = (rep.jobs || []).map((r) => {
      const manualMeta = {};
      for (const m of r.manual_shifts || []) manualMeta[m.id] = m;
      return {
        name: r.name,
        key: r.key,
        netSoFar: num(r.so_far?.net),
        hoursSoFar: num(r.so_far?.hours),
        netBooked: num(r.projected?.net),
        hoursBooked: num(r.projected?.hours),
        grossBooked: num(r.projected?.gross),
        taxBooked: num(r.projected?.tax),
        lastNet: NaN,
        hourly: num(r.hourly_rate),
        shiftList: r.shift_list || [],
        lastShiftList: [],
        manual: r.manual_shifts || [],
        manualMeta,
        lastManual: [],
        periodStart: r.period_start,
        periodEnd: r.period_end,
        payday: r.payday || null,
        lastPayday: null,
        needed: null,
        perShift: NaN,
        warnings: r.warnings || [],
        available: true,
      };
    });
    const sum = (f) => jobs.reduce((s, j) => s + (Number.isFinite(f(j)) ? f(j) : 0), 0);
    const booked = sum((j) => j.netBooked);
    return {
      ...base,
      offset: this._offset,
      remaining: Math.max(0, base.goal - booked),
      soFar: sum((j) => j.netSoFar),
      booked,
      grossBooked: sum((j) => j.grossBooked),
      taxBooked: sum((j) => j.taxBooked),
      hoursSoFar: sum((j) => j.hoursSoFar),
      hoursBooked: sum((j) => j.hoursBooked),
      underwithholding: NaN,
      jobs,
      periodStart: jobs.find((j) => j.periodStart)?.periodStart,
      periodEnd: jobs.find((j) => j.periodEnd)?.periodEnd,
      payday: sameOrNull(jobs.map((j) => j.payday)),
      lastPayday: null,
    };
  }

  async _fetchReport(offset) {
    this._fetching = this._fetching || new Set();
    if (this._fetching.has(offset)) return;
    this._fetching.add(offset);
    try {
      const res = await this._hass.callWS({
        type: "call_service",
        domain: "shift_pay",
        service: "get_period",
        service_data: { offset },
        return_response: true,
      });
      this._reports = this._reports || {};
      this._reports[offset] = res.response;
    } catch (err) {
      this._reports = this._reports || {};
      this._reports[offset] = { error: err?.message || String(err) };
    } finally {
      this._fetching.delete(offset);
    }
    if ((this._offset || 0) === offset) {
      this._sig = null;
      this._render();
    }
  }

  _go(offset) {
    this._offset = Math.max(-36, Math.min(12, offset));
    this._confirm = null;
    this._reports = this._reports || {};
    if (this._offset && !this._reports[this._offset]) this._fetchReport(this._offset);
    this._sig = null;
    this._render();
  }

  _periodBar(m) {
    const t = this._t;
    const offset = m.offset || 0;
    let start = m.periodStart ? new Date(m.periodStart) : null;
    let end = m.periodEnd ? new Date(new Date(m.periodEnd).getTime() - 86400000) : null;
    if ((m.loading || !start) && this._lastModelBase?.periodStart) {
      // Not loaded yet: name the month from the current period.
      start = new Date(this._lastModelBase.periodStart);
      start.setMonth(start.getMonth() + offset);
      end = null;
    }
    const monthName = start
      ? new Intl.DateTimeFormat(this._lang, start.getDate() === 1 ? { month: "long", year: "numeric" } : { day: "numeric", month: "short", year: "numeric" }).format(start)
      : "";
    const f = new Intl.DateTimeFormat(this._lang, { day: "numeric", month: "short" });
    const range = start && end ? `${f.format(start)} – ${f.format(end)}` : "";
    const today = isoDay(new Date());
    const paid = m.payday ? fill(m.payday < today ? t.paidPast : t.paysOn, { d: this._day(m.payday) }) : "";
    const tag = offset === 0 ? t.tagNow : m.payday && m.payday >= today && offset < 0 ? t.tagNextPayday : "";
    return `
      <div class="pbar">
        <button class="nav" data-action="prev" aria-label="${esc(t.prevPeriod)}"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
        <div class="pmid">
          <div class="pname">${esc(monthName.charAt(0).toUpperCase() + monthName.slice(1))}${tag ? `<span class="ptag">${esc(tag)}</span>` : ""}</div>
          <div class="pmeta">${esc([range, paid].filter(Boolean).join(" · ") || (m.loading ? t.loading : ""))}</div>
        </div>
        <button class="nav" data-action="next" aria-label="${esc(t.nextPeriod)}"><ha-icon icon="mdi:chevron-right"></ha-icon></button>
        ${offset !== 0 ? `<button class="now" data-action="now">${esc(t.backToNow)}</button>` : ""}
      </div>`;
  }

  /* ---- render ---------------------------------------------------------- */

  _render() {
    if (!this.shadowRoot || !this._hass) return;
    const t = this._t;
    let body;
    let model;
    try {
      model = this._model();
    } catch (err) {
      console.error("shift-pay-card", err);
      model = { error: "notFound" };
    }
    if (!model.error) this._lastModelBase = model;
    const offset = this._offset || 0;
    let reportError = null;
    if (!model.error && offset !== 0) {
      const rep = (this._reports || {})[offset];
      if (!rep) {
        model = { ...model, offset, loading: true };
        this._fetchReport(offset);
      } else if (rep.error) {
        model = { ...model, offset, loading: true };
        reportError = rep.error;
      } else {
        model = this._reportModel(model, rep);
      }
    }
    this._lastModel = model;
    const title = this._config?.title ? `<div class="page-title">${esc(this._config.title)}</div>` : "";
    if (model.error) {
      body = `<div class="box msg"><ha-icon icon="mdi:cash-remove"></ha-icon><span>${esc(t[model.error])}</span></div>`;
    } else if (model.loading) {
      body = `${title}${this._periodBar(model)}
        <div class="box msg">${reportError ? `<ha-icon icon="mdi:alert-outline"></ha-icon><span>${esc(fill(t.reportError, { e: reportError }))}</span>` : `<ha-icon icon="mdi:timer-sand"></ha-icon><span>${esc(t.loading)}</span>`}</div>`;
    } else {
      body = `
        ${title}
        ${this._periodBar(model)}
        <div class="grid">
          <div class="area-overview">${this._overview(model)}</div>
          <div class="area-shifts">${this._shifts(model)}</div>
          <div class="area-jobs">${this._jobs(model)}</div>
        </div>`;
    }
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><div class="root">${body}</div>`;
  }

  _heading(icon, text, extra = "") {
    return `<div class="heading"><ha-icon icon="${icon}"></ha-icon><span>${esc(text)}</span>${extra}</div>`;
  }

  _day(iso) {
    return iso ? new Intl.DateTimeFormat(this._lang, { day: "numeric", month: "short" }).format(parseDay(iso)) : "";
  }

  _periodText(m) {
    if (!m.periodStart || !m.periodEnd) return "";
    const s = new Date(m.periodStart);
    const e = new Date(new Date(m.periodEnd).getTime() - 86400000);
    const f = new Intl.DateTimeFormat(this._lang, { day: "numeric", month: "short" });
    const range = `${f.format(s)} – ${f.format(e)}`;
    return m.payday ? `${range} · ${fill(this._t.paysOn, { d: this._day(m.payday) })}` : range;
  }

  _ring(m) {
    const t = this._t;
    const goal = m.goal;
    const R = 52;
    const CIRC = 2 * Math.PI * R;
    const pEarn = goal > 0 ? Math.min(1, Math.max(0, m.soFar / goal)) : 0;
    const pBook = goal > 0 ? Math.min(1, Math.max(0, m.booked / goal)) : 0;
    let center;
    const today = isoDay(new Date());
    if (m.offset) {
      const when = m.payday ? fill(m.payday < today ? t.paidPast : t.paysOn, { d: this._day(m.payday) }) : "";
      center = `<span class="big">${kr(m.booked)}</span><span class="cap">${esc(t.krNet)}</span>${when ? `<span class="cap dim">${esc(when)}</span>` : ""}`;
    } else if (!(goal > 0)) {
      center = `<span class="big small">${esc(t.setGoal)}</span>`;
    } else if (m.booked >= goal) {
      const over = m.booked - goal;
      center = `<ha-icon class="ok" icon="mdi:flag-checkered"></ha-icon><span class="cap">${esc(t.covered)}</span>${
        over >= 1 ? `<span class="cap">+${kr(over)} ${esc(t.over)}</span>` : ""
      }`;
    } else {
      const left = Number.isFinite(m.remaining) ? m.remaining : goal - m.booked;
      center = `<span class="big">${kr(left)}</span><span class="cap">${esc(t.left)}</span><span class="cap dim">${esc(t.afterBooked)}</span>`;
    }
    const arc = (p, stroke, extra = "") =>
      p > 0
        ? `<circle cx="64" cy="64" r="${R}" fill="none" stroke="${stroke}" stroke-width="12" stroke-linecap="round" stroke-dasharray="${(p * CIRC).toFixed(1)} ${CIRC.toFixed(1)}" transform="rotate(-90 64 64)" ${extra}/>`
        : "";
    return `
      <button class="ring" data-action="goal" aria-label="${esc(t.goal)}">
        <svg viewBox="0 0 128 128">
          <defs>
            <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width="6" height="6" fill="rgba(56,242,233,.18)"/>
              <rect width="2.5" height="6" fill="rgba(56,242,233,.75)"/>
            </pattern>
          </defs>
          <circle cx="64" cy="64" r="${R}" fill="none" stroke="${C.inner}" stroke-width="12"/>
          ${arc(pBook, "url(#hatch)")}
          ${arc(pEarn, C.accent)}
        </svg>
        <div class="ring-center">${center}</div>
      </button>`;
  }

  _overview(m) {
    const t = this._t;
    const pct = m.goal > 0 ? Math.min(999, Math.round((m.booked / m.goal) * 100)) : 0;
    const lastPaid = m.lastPayday && m.lastPayday < isoDay(new Date());
    const paydayLabel = !m.lastPayday ? t.payday : fill(lastPaid ? t.paidOn : t.paydayOn, { d: this._day(m.lastPayday) });
    const paydayNote = lastPaid ? t.paidOut : t.lastPeriod;
    const worked = [t.worked, `${fmtHours(m.hoursSoFar)} <span class="dim">${esc(fill(t.ofBooked, { h: fmtHours(m.hoursBooked) }))}</span>`];
    const rows = (m.offset
      ? [
          worked,
          [t.gross, `${kr(m.grossBooked)} kr`],
          [t.taxRow, `−${kr(m.taxBooked)} kr`],
          [t.netPay, `<b>${kr(m.booked)} kr</b>`],
        ]
      : [
          worked,
          [t.earned, `${kr(m.soFar)} kr <span class="dim">${esc(t.net)}</span>`],
          [t.withBooked, `${kr(m.booked)} kr <span class="dim">${esc(t.net)}</span>`],
          [paydayLabel, `${kr(m.paydayNet)} kr <span class="dim">${esc(paydayNote)}</span>`],
        ])
      .map(([k, v]) => `<div class="kv"><span class="k">${esc(k)}</span><span class="v">${v}</span></div>`)
      .join("");

    let need = "";
    if (m.goal > 0 && !m.offset) {
      if (m.booked >= m.goal) {
        need = `<div class="note"><ha-icon icon="mdi:check-circle-outline"></ha-icon><span>${esc(t.allCovered)}</span></div>`;
      } else {
        const parts = m.jobs
          .filter((j) => j.available)
          .map((j) =>
            j.needed === null || Number.isNaN(j.needed)
              ? fill(t.unreachable, { n: 60, job: j.name })
              : fill(t.needJob, { n: j.needed, shift: j.needed === 1 ? t.shift : t.shifts, job: j.name, kr: kr(j.perShift * j.needed) })
          );
        if (parts.length)
          need = `<div class="note"><ha-icon icon="mdi:calendar-plus"></ha-icon><span>${esc(fill(t.needOne, { list: parts.join(t.or) }))}</span></div>`;
      }
    }
    const tax =
      m.underwithholding >= 50
        ? `<div class="note warn"><ha-icon icon="mdi:information-outline"></ha-icon><span>${esc(fill(t.taxNote, { kr: kr(m.underwithholding) }))}</span></div>`
        : "";

    return `
      ${this._heading("mdi:cash-multiple", m.offset ? t.payHeading : t.period)}
      <div class="box overview">
        ${this._ring(m)}
        <div class="ov-side">
          <button class="goal-btn" data-action="goal">
            <span>${esc(t.goal)} ${m.goal > 0 ? `${kr(m.goal)} kr` : "–"}</span>
            <ha-icon icon="mdi:pencil-outline"></ha-icon>
          </button>
          <div class="sub">${m.goal > 0 ? esc(fill(t.coveredPct, { p: pct })) : ""}</div>
          <div class="legend">
            <span><i class="sw solid"></i>${esc(t.legendEarned)}</span>
            <span><i class="sw hatch"></i>${esc(t.legendBooked)}</span>
          </div>
          <div class="kvs">${rows}</div>
        </div>
        ${need || tax ? `<div class="ov-foot">${need}${tax}</div>` : ""}
      </div>`;
  }

  _jobs(m) {
    const t = this._t;
    const items = m.jobs
      .map((j) => {
        const total = j.shiftList.length;
        const done = j.shiftList.filter((s) => s.done).length;
        const wPct = j.hoursBooked > 0 ? Math.min(100, (j.hoursSoFar / j.hoursBooked) * 100) : 0;
        const warn = j.warnings.length
          ? `<div class="job-warn"><ha-icon icon="mdi:alert-outline"></ha-icon><span>${esc(
              j.warnings.some((w) => /calendar read failed/.test(w)) ? t.calendarError : j.warnings[0]
            )}</span></div>`
          : "";
        return `
          <div class="job">
            <div class="job-top">
              <span class="job-name">${esc(j.name)}</span>
              <span class="dim">${total ? esc(fill(t.shiftsDone, { d: done, t: total })) : esc(t.noShifts)}</span>
            </div>
            <div class="bar" role="img" aria-label="${esc(fill(t.hoursLine, { w: fmtHours(j.hoursSoFar), b: fmtHours(j.hoursBooked) }))}">
              ${j.hoursBooked > 0 ? `<div class="bar-book"></div><div class="bar-done" style="width:${wPct.toFixed(1)}%"></div>` : ""}
            </div>
            <div class="job-bottom">
              <span>${esc(fill(t.hoursLine, { w: fmtHours(j.hoursSoFar), b: fmtHours(j.hoursBooked) }))}</span>
              <span>${kr(j.netSoFar)} → ${kr(j.netBooked)} kr</span>
            </div>
            <div class="job-meta dim">${esc(
              [
                Number.isFinite(j.hourly) ? fill(t.hourly, { kr: j.hourly.toLocaleString("sv-SE", { minimumFractionDigits: 2 }) }) : "",
                j.payday ? fill(t.paysOn, { d: this._day(j.payday) }) : "",
              ].filter(Boolean).join(" · ")
            )}</div>
            ${warn}
          </div>`;
      })
      .join("");
    return `${this._heading("mdi:briefcase-outline", t.jobs)}<div class="box jobs">${items}</div>`;
  }

  _shiftRow(s, now) {
    const t = this._t;
    const day = parseDay(s.date);
    const wd = new Intl.DateTimeFormat(this._lang, { weekday: "short" }).format(day).replace(".", "");
    const startMin = toMin(s.start);
    const endMin = toMin(s.end);
    const startAt = new Date(day.getTime() + startMin * 60000);
    let endAt = new Date(day.getTime() + endMin * 60000);
    if (endAt <= startAt) endAt = new Date(endAt.getTime() + 86400000);
    const running = !s.done && now >= startAt && now < endAt;
    const status = s.done
      ? `<span class="status"><ha-icon icon="mdi:check-circle"></ha-icon>${esc(t.statusDone)}</span>`
      : running
        ? `<span class="status now"><ha-icon icon="mdi:progress-clock"></ha-icon>${esc(t.now)}</span>`
        : `<span class="status dim"><ha-icon icon="mdi:clock-outline"></ha-icon>${esc(t.statusBooked)}</span>`;
    const id = s.manual || "";
    const confirming = id && this._confirm === id;
    const note = s.note ? ` · ${esc(s.note)}` : "";
    const tag = id ? `<span class="tag"><ha-icon icon="mdi:pencil-plus-outline"></ha-icon>${esc(t.manual)}</span>` : "";
    const money = Number.isFinite(s.base) ? ` · ${kr((s.base || 0) + (s.ob || 0))} kr` : "";
    if (confirming) {
      return `
        <div class="row confirm">
          <span>${esc(t.removeQ)}</span>
          <span class="btns">
            <button class="ghost" data-action="keep">${esc(t.keep)}</button>
            <button class="danger" data-action="remove" data-id="${esc(id)}">${esc(t.remove)}</button>
          </span>
        </div>`;
    }
    return `
      <div class="row${s.done ? " is-done" : ""}">
        <div class="date"><span class="wd">${esc(wd)}</span><span class="dn">${day.getDate()}</span></div>
        <div class="mid">
          <div class="line1">${esc(s.start)}–${esc(s.end)} <span class="dim">· ${esc(s.job)}</span></div>
          <div class="line2">${fmtHours(num(s.paid_hours))}${money}${note} ${tag}</div>
        </div>
        <div class="right">
          ${status}
          ${id ? `<button class="icon-btn" data-action="ask-remove" data-id="${esc(id)}" aria-label="${esc(t.remove)}"><ha-icon icon="mdi:trash-can-outline"></ha-icon></button>` : ""}
        </div>
      </div>`;
  }

  _shifts(m) {
    const t = this._t;
    const now = new Date();
    const all = [];
    const stale = []; // manual shifts that now also sit in the work calendar
    for (const j of m.jobs) {
      for (const s of j.shiftList) {
        const meta = s.manual ? j.manualMeta[s.manual] : null;
        all.push({ ...s, job: j.name, note: meta?.description || "" });
      }
      for (const ms of j.manual) if (ms.in_calendar) stale.push({ ...ms, job: j.name });
    }
    const key = (s) => `${s.date} ${s.start}`;
    const upcoming = all.filter((s) => !s.done).sort((a, b) => key(a).localeCompare(key(b)));
    const done = all.filter((s) => s.done).sort((a, b) => key(b).localeCompare(key(a)));

    const group = (title, list) =>
      list.length ? `<div class="group">${esc(title)}</div>${list.map((s) => this._shiftRow(s, now)).join("")}` : "";

    const staleRows = stale
      .map((s) =>
        this._confirm === s.id
          ? this._shiftRow({ ...s, manual: s.id, done: true }, now)
          : `<div class="row stale">
              <div class="mid"><div class="line1">${esc(s.date)} · ${esc(s.start)}–${esc(s.end)} <span class="dim">· ${esc(s.job)}</span></div>
              <div class="line2">${esc(t.inCalendar)}</div></div>
              <div class="right"><button class="icon-btn" data-action="ask-remove" data-id="${esc(s.id)}" aria-label="${esc(t.remove)}"><ha-icon icon="mdi:trash-can-outline"></ha-icon></button></div>
            </div>`
      )
      .join("");

    const list = all.length
      ? `${group(t.upcoming, upcoming)}${group(t.done, done)}`
      : `<div class="empty"><ha-icon icon="mdi:calendar-blank-outline"></ha-icon><span>${esc(t.empty)}</span></div>`;

    return `
      ${this._heading(
        "mdi:calendar-clock",
        t.shiftsTitle,
        `<button class="add" data-action="add"><ha-icon icon="mdi:plus"></ha-icon><span>${esc(t.add)}</span></button>`
      )}
      <div class="box shifts">
        ${list}
        ${staleRows ? `<div class="group">${esc(t.manual)}</div>${staleRows}` : ""}
        ${all.length ? `<div class="foot dim">${esc(t.beforeTax)}</div>` : ""}
      </div>`;
  }

  /* ---- actions --------------------------------------------------------- */

  _onClick(ev) {
    const el = ev.composedPath().find((n) => n instanceof HTMLElement && n.dataset && n.dataset.action);
    if (!el) return;
    const action = el.dataset.action;
    if (action === "add") this._openDialog();
    else if (action === "prev") this._go((this._offset || 0) - 1);
    else if (action === "next") this._go((this._offset || 0) + 1);
    else if (action === "now") this._go(0);
    else if (action === "goal") this._moreInfo(this._lastModel?.goalEntity || this._lastModel?.goalId);
    else if (action === "ask-remove") this._setConfirm(el.dataset.id);
    else if (action === "keep") this._setConfirm(null);
    else if (action === "remove") this._remove(el.dataset.id);
  }

  _setConfirm(id) {
    this._confirm = id;
    this._sig = null;
    this._render();
  }

  async _remove(id) {
    try {
      await this._hass.callService("shift_pay", "remove_shift", { id });
      this._toast(this._t.removed);
      if (this._offset) this._fetchReport(this._offset);
    } catch (err) {
      this._toast(err?.message || String(err));
    }
    this._setConfirm(null);
  }

  _moreInfo(entityId) {
    if (!entityId) return;
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  }

  _toast(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  _openDialog() {
    const m = this._lastModel;
    if (!m || m.error || !m.jobs.length) return;
    this._closeDialog();
    const dlg = document.createElement("shift-pay-dialog");
    const base = this._lastModelBase || m;
    const start = m.periodStart ? new Date(m.periodStart) : null;
    dlg.setup({
      hass: this._hass,
      strings: this._t,
      lang: this._lang,
      jobs: base.jobs, // the current period's jobs carry the usual shift times
      date: m.offset && start ? isoDay(start) : isoDay(new Date()),
      onAdded: () => {
        if (this._offset) this._fetchReport(this._offset);
      },
      onDone: (msg) => {
        if (msg) this._toast(msg);
        this._closeDialog();
      },
    });
    document.body.appendChild(dlg);
    this._dialog = dlg;
  }

  _closeDialog() {
    if (this._dialog) {
      this._dialog.remove();
      this._dialog = null;
    }
  }
}

function j_find(jobs, name) {
  return jobs.find((j) => j.name === name) || { lastShiftList: [] };
}

/* ------------------------------------------------------------------------ */

class ShiftPayDialog extends HTMLElement {
  setup({ hass, strings, lang, jobs, date, onAdded, onDone }) {
    this.hass = hass;
    this._t = strings;
    this._lang = lang;
    this._jobs = jobs;
    this._onAdded = onAdded;
    this._onDone = onDone;
    let lastJob = null;
    try {
      lastJob = localStorage.getItem("shift-pay-card:last-job");
    } catch (e) {
      /* storage can be blocked */
    }
    const job = jobs.find((j) => j.name === lastJob) || jobs.find((j) => !j.shiftList.length) || jobs[0];
    this._state = { job: job.name, date: date || isoDay(new Date()), brk: "auto", note: "", busy: false, error: "", added: "" };
    this._applyUsualTimes(job);
  }

  _applyUsualTimes(job) {
    // Pre-fill with the times of the job's most recent shift.
    const shifts = [...(job.shiftList || []), ...(job.lastShiftList || [])].sort((a, b) =>
      `${b.date} ${b.start}`.localeCompare(`${a.date} ${a.start}`)
    );
    const today = isoDay(new Date());
    const ref = shifts.find((s) => s.date <= today) || shifts[0];
    this._state.start = ref ? ref.start : "08:00";
    this._state.end = ref ? ref.end : "16:00";
  }

  connectedCallback() {
    if (this.shadowRoot) return;
    this.attachShadow({ mode: "open" });
    this._render();
    this._keyHandler = (ev) => {
      if (ev.key === "Escape") this._close();
    };
    window.addEventListener("keydown", this._keyHandler);
    requestAnimationFrame(() => {
      this._shown = true;
      this.shadowRoot.querySelector(".panel")?.classList.add("in");
      this.shadowRoot.getElementById("sp-start")?.focus({ preventScroll: true });
    });
  }

  disconnectedCallback() {
    window.removeEventListener("keydown", this._keyHandler);
  }

  _close(msg) {
    this._onDone?.(msg);
  }

  _summary() {
    const t = this._t;
    const s = toMin(this._state.start);
    const e = toMin(this._state.end);
    if (!Number.isFinite(s) || !Number.isFinite(e)) return "";
    let mins = e - s;
    const next = mins <= 0;
    if (next) mins += 1440;
    const brk = this._state.brk;
    const dur = (x) => (x > 0 ? `${Math.floor(x / 60)} h${x % 60 ? ` ${x % 60} ${t.min}` : ""}` : "–");
    let text;
    if (brk === "auto") text = `${fill(t.shiftLen, { d: dur(mins) })} · ${t.autoBreak}`;
    else if (brk === "0") text = `${fill(t.paidLen, { d: dur(mins) })} · ${t.noBreak}`;
    else text = `${fill(t.paidLen, { d: dur(mins - parseInt(brk, 10)) })} · ${fill(t.minBreak, { m: brk })}`;
    return `${text}${next ? ` · ${t.nextDay}` : ""}`;
  }

  _render() {
    const t = this._t;
    const st = this._state;
    const today = new Date();
    const yest = new Date(today.getTime() - 86400000);
    const seg = (name, value, label, current) =>
      `<button type="button" class="seg${current === value ? " on" : ""}" data-set="${name}" data-value="${esc(value)}" aria-pressed="${current === value}">${esc(label)}</button>`;
    const brks = [
      ["auto", t.auto],
      ["0", t.none],
      ["15", "15"],
      ["30", "30"],
      ["45", "45"],
      ["60", "60"],
    ];
    this.shadowRoot.innerHTML = `
      <style>${DIALOG_STYLE}</style>
      <div class="scrim" data-act="close"></div>
      <form class="panel${this._shown ? " in" : ""}" role="dialog" aria-modal="true" aria-labelledby="sp-title" novalidate>
        <div class="grab"></div>
        <div class="head">
          <div>
            <div class="title" id="sp-title">${esc(t.dlgTitle)}</div>
            <div class="sub">${esc(t.dlgSub)}</div>
          </div>
          <button type="button" class="x" data-act="close" aria-label="${esc(t.cancel)}"><ha-icon icon="mdi:close"></ha-icon></button>
        </div>

        <label class="lbl">${esc(t.job)}</label>
        <div class="segs">${this._jobs.map((j) => seg("job", j.name, j.name, st.job)).join("")}</div>

        <label class="lbl" for="sp-date">${esc(t.date)}</label>
        <div class="row">
          <input id="sp-date" type="date" value="${esc(st.date)}" data-field="date" required>
          ${seg("date", isoDay(today), t.today, st.date)}
          ${seg("date", isoDay(yest), t.yesterday, st.date)}
        </div>

        <div class="two">
          <div>
            <label class="lbl" for="sp-start">${esc(t.start)}</label>
            <input id="sp-start" type="time" value="${esc(st.start)}" data-field="start" required>
          </div>
          <div>
            <label class="lbl" for="sp-end">${esc(t.end)}</label>
            <input id="sp-end" type="time" value="${esc(st.end)}" data-field="end" required>
          </div>
        </div>

        <label class="lbl">${esc(t.brk)}</label>
        <div class="segs brk">${brks.map(([v, l]) => seg("brk", v, l, st.brk)).join("")}</div>

        <div class="summary"><ha-icon icon="mdi:timer-outline"></ha-icon><span id="sp-sum">${esc(this._summary())}</span></div>

        <label class="lbl" for="sp-note">${esc(t.note)}</label>
        <input id="sp-note" type="text" maxlength="120" value="${esc(st.note)}" placeholder="${esc(t.notePh)}" data-field="note">

        <div class="err" role="alert">${esc(st.error)}</div>
        ${st.added ? `<div class="added" role="status"><ha-icon icon="mdi:check-circle"></ha-icon><span>${esc(st.added)}</span></div>` : ""}

        <div class="actions">
          <button type="button" class="ghost" data-act="close">${esc(t.cancel)}</button>
          <button type="submit" class="ghost" data-mode="next" ${st.busy ? "disabled" : ""}>${esc(t.saveNext)}</button>
          <button type="submit" class="primary" ${st.busy ? "disabled" : ""}>${esc(st.busy ? t.saving : t.save)}</button>
        </div>
      </form>`;
    if (!this._wired) {
      this._wired = true;
      const root = this.shadowRoot;
      root.addEventListener("click", (ev) => {
        const el = ev.composedPath().find((n) => n instanceof HTMLElement && (n.dataset?.act || n.dataset?.set));
        if (!el) return;
        if (el.dataset.act === "close") return this._close();
        if (el.dataset.set) this._set(el.dataset.set, el.dataset.value);
      });
      root.addEventListener("input", (ev) => {
        const f = ev.target?.dataset?.field;
        if (!f) return;
        this._state[f] = ev.target.value;
        if (f === "date") this._syncSegs("date");
        const sum = root.getElementById("sp-sum");
        if (sum) sum.textContent = this._summary();
      });
      root.addEventListener("submit", (ev) => {
        ev.preventDefault();
        this._submit(ev.submitter?.dataset?.mode === "next");
      });
    }
  }

  _syncSegs(name) {
    for (const b of this.shadowRoot.querySelectorAll(`.seg[data-set="${name}"]`)) {
      const on = b.dataset.value === this._state[name];
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", String(on));
    }
  }

  _set(name, value) {
    this._state[name] = value;
    if (name === "job") {
      const job = this._jobs.find((j) => j.name === value);
      if (job) {
        this._applyUsualTimes(job);
        this.shadowRoot.getElementById("sp-start").value = this._state.start;
        this.shadowRoot.getElementById("sp-end").value = this._state.end;
      }
    }
    if (name === "date") this.shadowRoot.getElementById("sp-date").value = value;
    this._syncSegs(name);
    const sum = this.shadowRoot.getElementById("sp-sum");
    if (sum) sum.textContent = this._summary();
  }

  async _submit(keepOpen = false) {
    const t = this._t;
    const st = this._state;
    if (st.busy) return;
    if (!st.date || !st.start || !st.end) {
      st.error = t.missing;
      return this._render();
    }
    const data = { job: st.job, date: st.date, start: st.start, end: st.end };
    if (st.brk !== "auto") data.break = parseInt(st.brk, 10);
    if (st.note.trim()) data.description = st.note.trim();
    st.busy = true;
    st.error = "";
    st.added = "";
    this._render();
    try {
      await this.hass.callService("shift_pay", "add_shift", data);
      try {
        localStorage.setItem("shift-pay-card:last-job", st.job);
      } catch (e) {
        /* ignore */
      }
      const day = parseDay(st.date);
      const when = `${new Intl.DateTimeFormat(this._lang, { weekday: "short", day: "numeric", month: "short" }).format(day)} ${st.start}–${st.end}`;
      this._onAdded?.();
      if (!keepOpen) return this._close(fill(t.added, { job: st.job, when }));
      // Ready for the next one: same job, times and break, the day after.
      st.busy = false;
      st.added = fill(t.addedInline, { when: `${st.job}, ${when}` });
      st.date = isoDay(new Date(day.getTime() + 36 * 3600000));
      st.note = "";
      this._render();
      this.shadowRoot.getElementById("sp-date")?.focus({ preventScroll: true });
    } catch (err) {
      st.busy = false;
      st.error = String(err?.message || err).replace(/^shift_pay\.add_shift:\s*/, "");
      this._render();
    }
  }
}

/* ------------------------------------------------------------------------ */

const STYLE = `
:host { display: block; container-type: inline-size; font-family: ${FONT}; color: ${C.text}; }
* { box-sizing: border-box; }
button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
ha-icon { display: inline-flex; --mdc-icon-size: 18px; }
.dim { color: ${C.muted}; }
.page-title { font-size: 30px; font-weight: 600; margin: 4px 4px 4px; letter-spacing: -.5px; }

.pbar { display: flex; align-items: center; gap: 8px; background: ${C.card}; border-radius: 20px; padding: 8px; margin: 4px 0 8px; }
.pbar .nav { width: 44px; height: 44px; border-radius: 14px; display: grid; place-items: center; color: ${C.soft}; flex: none; }
.pbar .nav:hover { background: rgba(255,255,255,.06); color: ${C.text}; }
.pbar .nav ha-icon { --mdc-icon-size: 26px; }
.pmid { flex: 1; min-width: 0; text-align: center; }
.pname { font-size: 17px; font-weight: 500; display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; justify-content: center; }
.ptag { font-size: 11px; font-weight: 500; color: ${C.accent}; background: rgba(56,242,233,.12); border-radius: 8px; padding: 2px 8px; }
.pmeta { font-size: 12px; color: ${C.muted}; margin-top: 2px; }
.pbar .now { height: 34px; padding: 0 14px; border-radius: 17px; background: rgba(255,255,255,.07); font-size: 13px; font-weight: 500; flex: none; }
.grid { display: grid; gap: 8px 24px; grid-template-columns: minmax(0,1fr);
  grid-template-areas: "overview" "shifts" "jobs"; }
@container (min-width: 760px) {
  .grid { grid-template-columns: minmax(0,1fr) minmax(0,1fr); grid-template-areas: "overview shifts" "jobs shifts"; align-items: start; }
}
.area-overview { grid-area: overview; } .area-shifts { grid-area: shifts; } .area-jobs { grid-area: jobs; }

.heading { display: flex; align-items: center; gap: 10px; min-height: 48px; padding: 6px 4px; font-size: 16px; font-weight: 500; }
.heading ha-icon { --mdc-icon-size: 20px; color: ${C.soft}; }
.heading-meta { margin-left: auto; font-size: 13px; color: ${C.muted}; font-weight: 400; }
.box { background: ${C.card}; border-radius: 20px; padding: 18px 20px; margin-bottom: 8px; }
.msg { display: flex; gap: 12px; align-items: center; color: ${C.soft}; }

/* overview */
.overview { display: grid; grid-template-columns: 170px minmax(0,1fr); column-gap: 24px; row-gap: 14px; align-items: center; }
@container (max-width: 420px) { .overview { grid-template-columns: minmax(0,1fr); justify-items: center; } .ov-side { width: 100%; } }
.ring { position: relative; width: 170px; height: 170px; border-radius: 50%; }
.ring svg { width: 100%; height: 100%; display: block; }
.ring-center { position: absolute; inset: 0; display: grid; place-content: center; text-align: center; line-height: 1.15; pointer-events: none; }
.ring .big { font-size: 30px; font-weight: 300; letter-spacing: -1px; }
.ring .big.small { font-size: 15px; font-weight: 400; letter-spacing: 0; color: ${C.soft}; }
.ring .cap { font-size: 11px; color: ${C.soft}; }
.ring .cap.dim { color: ${C.muted}; }
.ring .ok { --mdc-icon-size: 30px; color: ${C.accent}; justify-content: center; margin-bottom: 4px; }
.goal-btn { display: inline-flex; align-items: center; gap: 8px; font-size: 17px; font-weight: 500; border-radius: 10px; padding: 2px 6px; margin-left: -6px; }
.goal-btn ha-icon { --mdc-icon-size: 16px; color: ${C.muted}; }
.goal-btn:hover { background: rgba(255,255,255,.05); }
.sub { font-size: 12px; color: ${C.muted}; margin-top: 2px; }
.legend { display: flex; gap: 14px; font-size: 12px; color: ${C.soft}; margin: 10px 0 8px; }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.sw { display: inline-block; width: 14px; height: 8px; border-radius: 3px; }
.sw.solid { background: ${C.accent}; }
.sw.hatch { background: ${HATCH}; }
.kvs { display: grid; gap: 7px; }
.kv { display: flex; justify-content: space-between; gap: 12px; font-size: 13px; }
.kv .k { color: ${C.muted}; }
.kv .v { text-align: right; white-space: nowrap; }
.kv .v .dim { font-size: 12px; }
.kv .v b { font-weight: 600; }
.ov-foot { grid-column: 1 / -1; display: grid; gap: 8px; width: 100%; }
.note { display: flex; gap: 10px; align-items: flex-start; font-size: 13px; color: ${C.soft}; background: ${C.inner}; border-radius: 14px; padding: 10px 12px; line-height: 1.4; }
.note ha-icon { color: ${C.accent}; flex: none; margin-top: 1px; }
.note.warn ha-icon { color: ${C.warn}; }

/* jobs */
.jobs { display: grid; gap: 18px; }
.job-top, .job-bottom { display: flex; justify-content: space-between; gap: 12px; font-size: 13px; }
.job-name { font-size: 15px; font-weight: 500; }
.bar { position: relative; height: 8px; border-radius: 4px; background: ${C.inner}; margin: 9px 0 8px; overflow: hidden; }
.bar-book { position: absolute; inset: 0; background: ${HATCH}; }
.bar-done { position: absolute; left: 0; top: 0; bottom: 0; background: ${C.accent}; border-radius: 4px; }
.job-bottom span:last-child { white-space: nowrap; }
.job-meta { font-size: 12px; margin-top: 4px; }
.job-warn { display: flex; gap: 8px; align-items: center; font-size: 12px; color: ${C.warn}; margin-top: 6px; }

/* shifts */
.add { margin-left: auto; display: inline-flex; align-items: center; gap: 6px; background: ${C.accent}; color: ${C.accentInk}; font-size: 14px; font-weight: 600; height: 38px; padding: 0 16px 0 12px; border-radius: 19px; }
.add ha-icon { --mdc-icon-size: 20px; }
.add:active { transform: scale(.97); }
.shifts { padding: 8px 18px 12px; }
.group { font-size: 12px; color: ${C.muted}; padding: 14px 0 4px; text-transform: none; letter-spacing: .2px; }
.row { display: grid; grid-template-columns: 44px minmax(0,1fr) auto; gap: 12px; align-items: center; padding: 9px 0; }
.row + .row { border-top: 1px solid rgba(255,255,255,.04); }
.date { width: 44px; height: 44px; border-radius: 12px; background: ${C.inner}; display: grid; place-content: center; text-align: center; line-height: 1.05; }
.date .wd { font-size: 10px; color: ${C.muted}; text-transform: capitalize; }
.date .dn { font-size: 16px; font-weight: 500; }
.row.is-done .date .dn { color: ${C.soft}; }
.mid { min-width: 0; }
.line1 { font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.line2 { font-size: 12px; color: ${C.muted}; margin-top: 2px; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 6px; }
.tag { display: inline-flex; align-items: center; gap: 4px; color: ${C.accent}; background: rgba(56,242,233,.1); border-radius: 8px; padding: 1px 7px 1px 5px; font-size: 11px; }
.tag ha-icon { --mdc-icon-size: 13px; }
.right { display: flex; align-items: center; gap: 4px; }
.status { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; color: ${C.soft}; white-space: nowrap; }
.status ha-icon { --mdc-icon-size: 16px; color: ${C.accent}; }
.status.dim ha-icon { color: ${C.muted}; }
.status.now { color: ${C.accent}; }
.icon-btn { width: 36px; height: 36px; border-radius: 12px; display: grid; place-items: center; color: ${C.muted}; }
.icon-btn:hover { background: rgba(255,255,255,.06); color: ${C.text}; }
.row.confirm { grid-template-columns: minmax(0,1fr) auto; font-size: 14px; background: ${C.inner}; border-radius: 14px; padding: 10px 12px; margin: 4px 0; }
.row.stale { grid-template-columns: minmax(0,1fr) auto; }
.btns { display: flex; gap: 8px; }
.ghost, .danger { height: 34px; padding: 0 14px; border-radius: 17px; font-size: 13px; font-weight: 500; }
.ghost { background: rgba(255,255,255,.07); }
.danger { background: ${C.text}; color: #111; }
.empty { display: flex; gap: 12px; align-items: center; color: ${C.muted}; font-size: 14px; padding: 18px 0; }
.empty ha-icon { --mdc-icon-size: 22px; }
.foot { font-size: 11px; padding-top: 10px; }
`;

const DIALOG_STYLE = `
:host { position: fixed; inset: 0; z-index: 9999; display: grid; place-items: center; font-family: ${FONT}; color: ${C.text}; color-scheme: dark; }
* { box-sizing: border-box; }
button, input { font: inherit; color: inherit; }
button { background: none; border: 0; padding: 0; cursor: pointer; }
ha-icon { display: inline-flex; --mdc-icon-size: 18px; }
.scrim { position: absolute; inset: 0; background: rgba(0,0,0,.62); backdrop-filter: blur(3px); -webkit-backdrop-filter: blur(3px); }
.panel { position: relative; width: min(460px, calc(100vw - 32px)); max-height: calc(100vh - 48px); overflow: auto; background: ${C.card}; border-radius: 24px; padding: 20px 22px 18px;
  box-shadow: 0 24px 60px rgba(0,0,0,.5); transform: translateY(12px); opacity: 0; transition: transform .18s ease, opacity .18s ease; }
.panel.in { transform: none; opacity: 1; }
.grab { display: none; width: 40px; height: 4px; border-radius: 2px; background: rgba(255,255,255,.18); margin: -6px auto 12px; }
@media (max-width: 600px) {
  :host { place-items: end stretch; }
  .panel { width: 100%; max-height: 92vh; border-radius: 24px 24px 0 0; padding-bottom: calc(18px + env(safe-area-inset-bottom)); transform: translateY(40px); }
  .grab { display: block; }
}
.head { display: flex; gap: 12px; align-items: flex-start; justify-content: space-between; margin-bottom: 6px; }
.title { font-size: 20px; font-weight: 600; }
.sub { font-size: 12px; color: ${C.muted}; margin-top: 3px; line-height: 1.4; }
.x { width: 36px; height: 36px; border-radius: 12px; display: grid; place-items: center; color: ${C.muted}; flex: none; }
.x:hover { background: rgba(255,255,255,.06); color: ${C.text}; }
.lbl { display: block; font-size: 12px; color: ${C.muted}; margin: 14px 0 6px; }
.segs { display: flex; flex-wrap: wrap; gap: 6px; }
.seg { height: 38px; padding: 0 14px; border-radius: 12px; background: ${C.inner}; color: ${C.soft}; font-size: 14px; border: 1.5px solid transparent; }
.seg.on { background: rgba(56,242,233,.14); color: ${C.accent}; border-color: ${C.accent}; font-weight: 500; }
.brk .seg { min-width: 48px; padding: 0 10px; }
.row { display: flex; gap: 6px; align-items: center; }
.row input { flex: 1; min-width: 0; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
input { width: 100%; height: 44px; border-radius: 12px; background: ${C.inner}; border: 1.5px solid transparent; padding: 0 12px; font-size: 15px; outline: none; }
input:focus { border-color: ${C.accent}; }
input::placeholder { color: #55585b; }
input::-webkit-calendar-picker-indicator { filter: invert(.8); }
.summary { display: flex; align-items: center; gap: 8px; font-size: 13px; color: ${C.soft}; margin-top: 14px; }
.summary ha-icon { color: ${C.accent}; }
.err { min-height: 18px; font-size: 13px; color: ${C.warn}; margin-top: 10px; }
.err:empty { min-height: 0; margin: 0; }
.added { display: flex; align-items: center; gap: 8px; font-size: 13px; color: ${C.soft}; background: ${C.inner}; border-radius: 12px; padding: 8px 12px; margin-top: 10px; }
.added ha-icon { color: ${C.accent}; }
.actions { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
@media (max-width: 420px) { .actions .ghost, .actions .primary { padding: 0 14px; font-size: 14px; } }
.ghost, .primary { height: 44px; padding: 0 20px; border-radius: 22px; font-size: 15px; font-weight: 600; }
.ghost { background: rgba(255,255,255,.07); }
.primary { background: ${C.accent}; color: ${C.accentInk}; }
.primary[disabled] { opacity: .6; cursor: default; }
`;

if (!customElements.get("shift-pay-dialog")) customElements.define("shift-pay-dialog", ShiftPayDialog);
if (!customElements.get("shift-pay-card")) {
  customElements.define("shift-pay-card", ShiftPayCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "shift-pay-card",
    name: "Shift Pay",
    description: "Hours worked, pay so far and what's left to your goal, with a button to add missed shifts.",
    preview: false,
  });
  console.info(`%c SHIFT-PAY-CARD %c ${CARD_VERSION} `, "background:#38f2e9;color:#062322;font-weight:600", "background:#1e2022;color:#fff");
}
