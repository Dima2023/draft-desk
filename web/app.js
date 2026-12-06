// Draft Desk front end. Talks only to the local server on 127.0.0.1.
const $ = (s) => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v; else if (k === "style") e.style.cssText = v; else e.setAttribute(k, v);
  }
  for (const k of kids) e.append(k instanceof Node ? k : document.createTextNode(String(k)));
  return e;
};
const api = async (path) => {
  const r = await fetch(path);
  if (!r.ok) throw new Error((await r.json()).error || r.status);
  return r.json();
};

let META = null;
let view = "scout";
const SELF_NAME = "Cloud9 Kia";
const SERIES_KEY = "draftdesk-series-v1";

function filterQuery(teamId) {
  const q = new URLSearchParams({ team: teamId });
  if ($("#side").value) q.set("side", $("#side").value);
  if ($("#since").value) q.set("since", $("#since").value);
  if ($("#patch").value) q.set("patches", META.patches.slice(META.patches.indexOf($("#patch").value)).join(","));
  if (+$("#lastn").value > 0) q.set("last_n", $("#lastn").value);
  return q;
}

function selfTeam() { return META.teams.find((t) => t.name === SELF_NAME); }
function currentTeam() { return view === "self" ? selfTeam()?.team_id : $("#team").value; }

// --- Bars: value with its 95% range and the sample size, always visible. -----------
function bars(rows, { label = (r) => r.champion, value = (r) => r, note = () => "" } = {}) {
  if (!rows.length) return el("p", { class: "empty" }, "No games match these filters.");
  const list = el("ol", { class: "bars" });
  for (const r of rows) {
    const v = value(r);
    const li = el("li", {},
      el("span", { class: "name" }, label(r)),
      el("span", { class: "track", title: `95% range ${v.lo}–${v.hi}%` },
        el("span", { class: "ci", style: `left:${v.lo}%;width:${Math.max(0, v.hi - v.lo)}%` }),
        el("span", { class: "fill", style: `width:${v.pct}%` })),
      el("span", { class: "num" }, `${v.pct}%`),
      el("span", { class: "n" }, `${v.k}/${v.n}${note(r)}`));
    list.append(li);
  }
  return list;
}

async function renderScout() {
  const tid = currentTeam();
  if (!tid) return;
  const { report: r, pools } = await api("/api/report?" + filterQuery(tid));
  const team = META.teams.find((t) => t.team_id === tid);
  $("#sample").textContent = `${r.games} games analysed (${r.blue_games} on blue) · ${r.wins} wins · ${r.late_game_count} were Game 3+`;
  const head = $("#headline");
  head.replaceChildren();
  const top = r.phase1_bans[0];
  const fp = r.first_picks_on_blue[0];
  const saved = r.saved_for_late_games[0];
  const insights = [];
  if (top) insights.push(`${team.name} ban ${top.champion} in phase 1 in ${top.pct}% of games (${top.k}/${top.n}).`);
  if (fp) insights.push(`On blue, their most common first pick is ${fp.champion}: ${fp.pct}% (${fp.k}/${fp.n}).`);
  if (saved) insights.push(`In Fearless series they hold ${saved.champion} for later: ${saved.late_share}% of its picks come in Game 3+ (${saved.late_games.k} of ${saved.late_games.k + saved.early_games.k}).`);
  head.append(el("h1", {}, view === "self" ? `Self-scout: ${team.name}` : `Scouting ${team.name}`),
    el("ul", { class: "insights" }, ...insights.map((t) => el("li", {}, t))));
  for (const key of ["phase1_bans", "first_picks_on_blue", "banned_against"]) $("#" + key).replaceChildren(bars(r[key]));
  $("#phase1_picks").replaceChildren(bars(r.phase1_picks, { note: (x) => ` · won ${x.won}/${x.picked}` }));
  const gameNumberGrid = el("div", { class: "game-number-grid" });
  for (const [label, bucket] of Object.entries(r.by_game_number)) {
    gameNumberGrid.append(el("section", { class: "game-number" },
      el("h3", {}, `${label} · ${bucket.games} ${bucket.games === 1 ? "game" : "games"}`),
      el("h4", {}, "Phase-1 bans"), bars(bucket.phase1_bans),
      el("h4", {}, "Phase-1 picks"), bars(bucket.phase1_picks)));
  }
  $("#by_game_number").replaceChildren(gameNumberGrid);
  $("#saved_for_late_games").replaceChildren(bars(r.saved_for_late_games, {
    value: (x) => ({ pct: x.late_share, lo: x.late_share, hi: x.late_share, k: x.late_games.k, n: x.late_games.k + x.early_games.k }),
    note: (x) => ` picks late · Game 3+ rate ${x.late_games.pct}% of late games`,
  }));
  const wrap = el("div", { class: "pools" });
  for (const p of pools) {
    const t = el("table", {}, el("caption", {}, `${p.player} · ${p.games} games`),
      el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Champion"), el("th", { scope: "col" }, "Games"), el("th", { scope: "col" }, "Win %"), el("th", { scope: "col" }, "95% range"))));
    const tb = el("tbody");
    for (const c of p.champions.slice(0, 8)) tb.append(el("tr", {}, el("td", {}, c.champion), el("td", {}, c.games), el("td", {}, c.win.pct), el("td", { class: "muted" }, `${c.win.lo}–${c.win.hi}`)));
    t.append(tb);
    wrap.append(t);
  }
  $("#pools").replaceChildren(wrap);
}

// --- Fearless series --------------------------------------------------------------
function loadSeries() {
  try { return JSON.parse(localStorage.getItem(SERIES_KEY)) || null; } catch { return null; }
}
function saveSeries(s) { try { localStorage.setItem(SERIES_KEY, JSON.stringify(s)); } catch { /* private mode */ } }
function newSeries() {
  return { opponent: $("#team").value, format: +$("#format").value, games: [{ us: [], opp: [] }], startedAt: new Date().toISOString() };
}
let SERIES = null;

function usedChamps(s) { return s.games.flatMap((g) => [...g.us, ...g.opp]); }

async function renderSeries() {
  if (!SERIES || SERIES.opponent !== $("#team").value) { SERIES = newSeries(); saveSeries(SERIES); }
  const g = $("#games");
  g.replaceChildren();
  SERIES.games.forEach((game, i) => {
    const box = el("div", { class: "game" }, el("h3", {}, `Game ${i + 1}`));
    for (const side of ["us", "opp"]) {
      const row = el("div", { class: "chips" }, el("span", { class: "who" }, side === "us" ? "Us" : "Opponent"));
      for (const c of game[side]) {
        const chip = el("button", { class: "chip", title: "Remove" }, c, " ×");
        chip.addEventListener("click", () => { game[side] = game[side].filter((x) => x !== c); saveSeries(SERIES); renderSeries(); });
        row.append(chip);
      }
      box.append(row);
    }
    g.append(box);
  });
  $("#cur-game").textContent = `Game ${SERIES.games.length}`;
  $("#next-game").disabled = SERIES.games.length >= SERIES.format;
  const used = usedChamps(SERIES);
  const q = filterQuery(SERIES.opponent);
  q.set("used", used.join("|"));
  const b = await api("/api/fearless?" + q);
  $("#bans").replaceChildren(b.ban_suggestions.length
    ? el("ol", { class: "bans" }, ...b.ban_suggestions.map((s) => el("li", {},
        el("strong", {}, s.champion), ` — ${s.player}: ${s.games} of their ${s.player_games} games in the team's last ${b.window_games} (${s.player_games_share}%), won ${s.win.k}/${s.win.n} (95% range ${s.win.lo}–${s.win.hi}%)`)))
    : el("p", { class: "empty" }, "No data for this opponent."));
  $("#left").replaceChildren(...b.players.map((p) => el("div", { class: "left" },
    el("div", { class: "lp" }, el("strong", {}, p.player), el("span", { class: "muted" }, ` ${p.games} recent games · comfort locked ${p.comfort_lost_pct}%`),
      el("span", { class: "meter", title: `${p.comfort_lost_pct}% of their recent games were on champions now locked` }, el("span", { style: `width:${p.comfort_lost_pct}%` }))),
    el("div", { class: "chips" }, ...p.pool_left.map((c) => el("span", { class: "chip static" }, `${c.champion} ${c.games}`)),
      ...p.locked.map((c) => el("span", { class: "chip locked", title: "Locked by Fearless" }, c))))));
}

function exportCsv() {
  const opp = META.teams.find((t) => t.team_id === SERIES.opponent)?.name || "";
  const lines = [["game", "team", "champion"].join(",")];
  SERIES.games.forEach((g, i) => { for (const c of g.us) lines.push([i + 1, "us", c].join(",")); for (const c of g.opp) lines.push([i + 1, opp, c].join(",")); });
  const a = el("a", { href: URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" })), download: `fearless-series-vs-${opp.replace(/\W+/g, "-")}.csv` });
  a.click();
}

// --- Wiring -----------------------------------------------------------------------
async function render() {
  $("#view-scout").hidden = view === "series";
  $("#view-series").hidden = view !== "series";
  $("#team").disabled = view === "self";
  try {
    if (view === "series") await renderSeries(); else await renderScout();
  } catch (e) {
    $("#sample").textContent = "Error: " + e.message;
  }
}

async function boot() {
  META = await api("/api/meta");
  $("#meta").textContent = `${META.games} games · index built ${META.built_at.slice(0, 10)}`;
  const self = selfTeam();
  for (const t of META.teams) if (t.team_id !== self?.team_id) $("#team").append(el("option", { value: t.team_id }, `${t.name} (${t.games})`));
  $("#patch").append(el("option", { value: "" }, "All"), ...META.patches.map((p) => el("option", { value: p }, p)));
  $("#champions").append(...META.champions.map((c) => el("option", { value: c })));
  for (const id of ["team", "side", "since", "patch", "lastn"]) $("#" + id).addEventListener("change", render);
  document.querySelectorAll("[role=tab]").forEach((b) => b.addEventListener("click", () => {
    view = b.dataset.view;
    document.querySelectorAll("[role=tab]").forEach((x) => x.setAttribute("aria-selected", String(x === b)));
    render();
  }));
  SERIES = loadSeries();
  if (SERIES) $("#team").value = SERIES.opponent;
  $("#add-game").addEventListener("submit", (e) => {
    e.preventDefault();
    const name = META.champions.find((c) => c.toLowerCase() === $("#pick-input").value.trim().toLowerCase());
    if (!name) { $("#pick-input").setCustomValidity("Pick a champion from the list."); $("#pick-input").reportValidity(); return; }
    if (usedChamps(SERIES).includes(name)) { $("#pick-input").setCustomValidity(`${name} is already locked in this series.`); $("#pick-input").reportValidity(); return; }
    $("#pick-input").setCustomValidity("");
    SERIES.games[SERIES.games.length - 1][$("#pick-team").value].push(name);
    $("#pick-input").value = "";
    saveSeries(SERIES); renderSeries();
  });
  $("#pick-input").addEventListener("input", () => $("#pick-input").setCustomValidity(""));
  $("#next-game").addEventListener("click", () => { if (SERIES.games.length < SERIES.format) { SERIES.games.push({ us: [], opp: [] }); saveSeries(SERIES); renderSeries(); } });
  $("#new-series").addEventListener("click", () => { SERIES = newSeries(); saveSeries(SERIES); renderSeries(); });
  $("#format").addEventListener("change", () => { SERIES.format = +$("#format").value; saveSeries(SERIES); renderSeries(); });
  $("#export").addEventListener("click", exportCsv);
  render();
}
boot();
