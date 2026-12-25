"use strict";
// =========================================================================
// 苍灵神域 · 试炼编年史 网页版  —  作者：张致远
// 复用 V4 全部 AI 立绘与 56,423 题题库；战斗/成长公式与桌面版逐行对齐。
// =========================================================================
const GD = window.GAME_DATA;
const BM = window.BANK_META;
const SCHOOLS = GD.schools;
const SCHOOL_ORDER = GD.schoolOrder;
const SCHOOLS_CN = {metal:"金", wood:"木", water:"水", fire:"火", earth:"土", light:"光", dark:"暗", spirit:"灵", poison:"毒", beast:"兽"};
const RANKS = GD.ranks;
const RANK_ORDER = GD.rankOrder;
const STRONG = GD.strong;
const SKILL_UNLOCKS = GD.skillUnlocks;
const CATS = BM.cats;
const CAT_NOTES = BM.catNotes;

// 装配完整题库（8 个同步脚本分片），保留唯一索引用于错题本与状态去重
const BANK = [];
for (let s = 1; s <= (BM.shards || 8); s++) {
  const arr = window["BANK_" + s] || [];
  for (const r of arr) {
    BANK.push({q: r[0], opts: r[1], ans: r[2], cat: r[3], diff: r[4], e: r[5], idx: BANK.length});
  }
}
// 预建立分类索引，刷题/试炼抽题更快
const BANK_BY_CAT = CATS.map(() => []);
for (const q of BANK) BANK_BY_CAT[q.cat].push(q);
// 分类对应的主学派（优先专属学派）
const CAT_TO_SCHOOL = {};
for (const q of CATS) {
  let found = null;
  for (const sk of SCHOOL_ORDER) {
    if ((SCHOOLS[sk].categories || []).includes(q)) { found = sk; break; }
  }
  CAT_TO_SCHOOL[q] = found || "metal";
}
const SCHOOL_BY_CAT = {};
for (const sk of SCHOOL_ORDER) for (const c of (SCHOOLS[sk].categories || [])) if (!SCHOOL_BY_CAT[c]) SCHOOL_BY_CAT[c] = sk;

// ---------------- 通用工具 ----------------
function esc(s) {
  return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
function fmt(n) { return Math.round(n || 0).toLocaleString("zh-CN"); }
function pct(n) { return (n * 100).toFixed(1).replace(/\.0$/, "") + "%"; }
function choice(arr) { return arr.length ? arr[Math.floor(Math.random() * arr.length)] : null; }
function shuffle(arr) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); const t = a[i]; a[i] = a[j]; a[j] = t; }
  return a;
}
function stars(d) { const n = clamp(Number(d) || 1, 1, 3); return "★".repeat(n) + "☆".repeat(3 - n); }

function elemMult(atkSchool, defSchool) {
  if (!atkSchool || !defSchool) return 1.0;
  if ((STRONG[atkSchool] || []).includes(defSchool)) return 1.38;
  if ((STRONG[defSchool] || []).includes(atkSchool)) return 0.78;
  return 1.0;
}
function skillName(sk, sc, lv) {
  lv = lv || 1;
  if (lv >= 4) return sk.evoName || sk.names[2];
  return sk.names[clamp(lv, 1, 3) - 1];
}
function schoolSkillName(sc, idx, lv) {
  return skillName(SCHOOLS[sc].skills[idx], sc, lv);
}
function expNeeded(lv) { return Math.floor(70 * Math.pow(lv, 1.32) + 35 * lv); }
function condHtml(list) {
  return '<div class="cond-list">' + list.map(c =>
    `<div class="cond-item"><span class="${c[1] ? 'cond-ok' : 'cond-no'}">${c[1] ? '✓' : '✗'}</span><span class="${c[1] ? '' : 'muted'}">${esc(c[0])}</span></div>`
  ).join("") + "</div>";
}
function imgHtml(key, cls, extra) {
  if (!key) return "";
  return `<img src="assets/${encodeURIComponent(key)}.webp" class="${cls || ''}" loading="lazy" ${extra || ''} onerror="this.dataset.broken='1';(window.__MISSING_IMAGES=window.__MISSING_IMAGES||[]).push('${key}')">`;
}
function monThumbHtml(mon, cls) { return imgHtml(mon ? (mon.thumb || mon.art) : null, cls); }

// ---------------- AI 立绘与图片缓存（Canvas 用） ----------------
const IMG_CACHE = {};
function getImg(key) {
  if (!key) return null;
  let im = IMG_CACHE[key];
  if (!im) {
    im = new Image();
    im.decoding = "async";
    im.src = "assets/" + key + ".webp";
    IMG_CACHE[key] = im;
  }
  return (im.complete && im.naturalWidth > 0) ? im : null;
}
function preloadKeys(keys) {
  for (const k of keys) getImg(k);
}
function drawSprite(ctx, im, cx, feetY, targetH, opts) {
  if (!im) return;
  opts = opts || {};
  const scale = targetH / im.naturalHeight;
  const w = im.naturalWidth * scale * (opts.scaleX || 1);
  const h = targetH * (opts.scaleY || 1);
  const dx = cx - w / 2 + (opts.dx || 0);
  const dy = feetY - h + (opts.dy || 0);
  ctx.save();
  if (opts.alpha !== undefined) ctx.globalAlpha = opts.alpha;
  if (opts.flip) { ctx.translate(cx, 0); ctx.scale(-1, 1); ctx.translate(-cx, 0); }
  if (opts.glow) { ctx.shadowColor = opts.glow; ctx.shadowBlur = opts.glowSize || 24; }
  ctx.drawImage(im, dx, dy, w, h);
  ctx.restore();
}

// ---------------- 轻量 WebAudio 合成音效（无外部音频文件） ----------------
const SoundFX = {
  enabled: true, ctx: null,
  ensure() {
    if (!this.enabled) return null;
    try {
      if (!this.ctx) this.ctx = new (window.AudioContext || window.webkitAudioContext)();
      if (this.ctx.state === "suspended") this.ctx.resume();
      return this.ctx;
    } catch (e) { return null; }
  },
  tone(freq, startOff, dur, type, gain) {
    const ac = this.ensure(); if (!ac) return;
    const t0 = ac.currentTime + (startOff || 0);
    const osc = ac.createOscillator(), g = ac.createGain();
    osc.type = type || "sine";
    osc.frequency.setValueAtTime(freq, t0);
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.linearRampToValueAtTime(gain || 0.06, t0 + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    osc.connect(g); g.connect(ac.destination);
    osc.start(t0); osc.stop(t0 + dur + 0.03);
  },
  noise(dur, gain, lowFreq) {
    const ac = this.ensure(); if (!ac) return;
    const len = Math.floor(ac.sampleRate * dur);
    const buf = ac.createBuffer(1, len, ac.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 1.6);
    const src = ac.createBufferSource(); src.buffer = buf;
    const flt = ac.createBiquadFilter(); flt.type = "bandpass"; flt.frequency.value = lowFreq || 1400;
    const g = ac.createGain(); g.gain.value = gain || 0.12;
    src.connect(flt); flt.connect(g); g.connect(ac.destination); src.start();
  },
  play(kind) {
    if (!this.enabled) return;
    try {
      if (kind === "ok") { this.tone(660, 0, 0.18, "sine", 0.06); this.tone(880, 0.07, 0.26, "sine", 0.06); }
      else if (kind === "wrong") { this.tone(240, 0, 0.2, "triangle", 0.07); this.tone(175, 0.1, 0.3, "triangle", 0.07); }
      else if (kind === "slash") { this.noise(0.16, 0.16, 1900); this.tone(320, 0, 0.1, "sawtooth", 0.035); }
      else if (kind === "hit") { this.noise(0.14, 0.13, 420); this.tone(95, 0, 0.16, "triangle", 0.09); }
      else if (kind === "magic") { this.tone(523, 0, 0.32, "sine", 0.05); this.tone(784, 0.06, 0.32, "sine", 0.05); this.tone(1046, 0.12, 0.36, "sine", 0.05); }
      else if (kind === "ult") { this.noise(0.65, 0.22, 300); this.tone(110, 0, 0.5, "sawtooth", 0.08); this.tone(523, 0.2, 0.5, "sine", 0.06); this.tone(659, 0.28, 0.55, "sine", 0.06); this.tone(784, 0.36, 0.6, "sine", 0.07); }
      else if (kind === "win") { [523, 659, 784, 1046].forEach((f, i) => this.tone(f, i * 0.11, 0.4, "sine", 0.07)); }
      else if (kind === "level") { [587, 740, 880, 1174, 1479].forEach((f, i) => this.tone(f, i * 0.08, 0.35, "triangle", 0.06)); }
    } catch (e) {}
  }
};

// ---------------- 存档与默认状态 ----------------
const SAVE_KEY = "cangling_web_save_v1";
const WRONG_KEY = "cangling_web_wrong_v1";
const PREFS_KEY = "cangling_web_prefs_v1";

function defaultState(name) {
  const qi = {}, shards = {}, school_evo = {}, cat_correct = {}, cat_wrong = {}, boss_kills_by_rank = {};
  for (const sk of SCHOOL_ORDER) { qi[sk] = 0; shards[sk] = 0; school_evo[sk] = false; }
  for (const c of CATS) { cat_correct[c] = 0; cat_wrong[c] = 0; }
  for (const r of RANK_ORDER) boss_kills_by_rank[r] = 0;
  const pets = {};
  for (const p of GD.pets) pets[p.id] = {owned: false, stage: 1, lv: 1, exp: 0, bond: 0};
  const elixirs = {};
  for (const it of GD.items) elixirs[it.key] = 0;
  return {
    ver: 1, name: (name || "试炼者").slice(0, 12), level: 1, exp: 0, gold: 600,
    crystals: 2, crystal_total: 2, potions: 4, pills: 2,
    bonus_atk: 0, bonus_hp: 0, bonus_df: 0, bonus_speed: 0, bonus_ench: 0, stat_points: 0, auto_alloc: "balance",
    qi, shards, skills: {fire_0: 1, water_1: 1}, slot_a: "fire_0", slot_b: "water_1", slot_c: null, slot_d: null,
    passives: {}, school_evo, evo_trials_won: 0,
    equip: {hat: "hat_1", armor: "armor_1", pants: null}, owned_armor: ["hat_1", "armor_1"],
    weapons: ["iron_sword"], equipped_weapon: "iron_sword", weapon_awaken: [],
    skins: ["default"], active_skin: "default",
    hero_form: 1, auto_form_toast_seen: [],
    pets, active_pet: null, mounts: {}, active_mount: null,
    elixirs, elixir_perma: {hp: 0, atk: 0, df: 0, crit: 0, speed: 0},
    cleared: [], region_best: {}, boss_kills: 0, hunt_kills: 0, battles_won: 0, battles_total: 0,
    boss_kills_by_rank, total_answered: 0, total_correct: 0, max_combo: 0,
    wrong_cleared: 0, wrong_total_seen: 0, cat_correct, cat_wrong,
    last_region: GD.startRegionId, milestone_50: 0
  };
}

let st = null;
let wrongBook = {}; // bankIdx -> 答错次数
let prefs = {sound: true, autoNextOnRight: true, showCutin: true};
let saveTimer = null;

function normalizeState(s) {
  const d = defaultState(s && s.name ? s.name : "试炼者");
  const merged = Object.assign(d, s || {});
  for (const k of ["qi", "shards", "school_evo", "cat_correct", "cat_wrong", "boss_kills_by_rank", "elixirs", "pets", "elixir_perma", "equip"]) {
    merged[k] = Object.assign({}, d[k], (s && s[k]) || {});
  }
  for (const pk of Object.keys(merged.pets)) merged.pets[pk] = Object.assign({owned: false, stage: 1, lv: 1, exp: 0, bond: 0}, merged.pets[pk]);
  for (const sk of SCHOOL_ORDER) { if (typeof merged.qi[sk] !== "number") merged.qi[sk] = 0; }
  merged.stat_points = merged.stat_points || 0;
  return merged;
}
function saveGame() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    try {
      localStorage.setItem(SAVE_KEY, JSON.stringify(st));
      localStorage.setItem(WRONG_KEY, JSON.stringify(wrongBook));
      localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
    } catch (e) { /* 隐私模式配额满时静默 */ }
  }, 150);
}
function saveGameNow() {
  try {
    localStorage.setItem(SAVE_KEY, JSON.stringify(st));
    localStorage.setItem(WRONG_KEY, JSON.stringify(wrongBook));
    localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  } catch (e) {}
}
function hasSavedGame() {
  try { return !!localStorage.getItem(SAVE_KEY); } catch (e) { return false; }
}
function loadSavedGame() {
  try {
    const raw = localStorage.getItem(SAVE_KEY);
    if (!raw) return false;
    st = normalizeState(JSON.parse(raw));
    wrongBook = JSON.parse(localStorage.getItem(WRONG_KEY) || "{}") || {};
    const p = JSON.parse(localStorage.getItem(PREFS_KEY) || "{}") || {};
    prefs = Object.assign(prefs, p);
    SoundFX.enabled = prefs.sound !== false;
    return true;
  } catch (e) { return false; }
}
try {
  const pr = JSON.parse(localStorage.getItem(PREFS_KEY) || "null");
  if (pr) { prefs = Object.assign(prefs, pr); SoundFX.enabled = prefs.sound !== false; }
} catch (e) {}

function toast(msg, ms) {
  const wrap = document.getElementById("toastWrap");
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  wrap.appendChild(el);
  while (wrap.children.length > 2) wrap.removeChild(wrap.firstChild);
  setTimeout(() => { if (el.parentNode) el.parentNode.removeChild(el); }, ms || 2800);
}

// ---------------- 属性汇总（与 player_stats_v3 + stats_v4 对齐） ----------------
const ARMOR_SET_STATS = GD.armorSets || {};
function getWeapon(wid) { return GD.weaponMap[wid] || GD.weaponMap.iron_sword; }
function getSkin(sid) { return (GD.skins || []).find(s => s.id === sid) || GD.skins[0]; }
function getForm(fid) { return GD.forms[clamp((fid || 1) - 1, 0, GD.forms.length - 1)] || GD.forms[0]; }

function normHeroPack(a) {
  a = a || {};
  return {
    idle1: a.idle1 || a.idle || a.show,
    idle2: a.idle2 || a.idle1 || a.idle || a.show,
    idle3: a.idle3 || a.idle2 || a.idle1 || a.idle || a.show,
    attack: a.attack || a.atk || a.cutinAtk || a.idle1 || a.show,
    cast: a.cast || a.cutinCast || a.attack || a.atk || a.idle1 || a.show,
    hurt: a.hurt || a.idle1 || a.idle || a.show,
    show: a.show || a.idle1 || a.idle
  };
}
function heroArtPackCurrent() {
  const skin = getSkin(st.active_skin);
  if (skin && skin.art) return normHeroPack(skin.art);
  return normHeroPack(getForm(st.hero_form).art);
}

function applyAutoAlloc() {
  if (!st) return;
  const mode = st.auto_alloc || "balance";
  if (mode === "off" || !st.stat_points || st.stat_points <= 0) return;
  while (st.stat_points > 0) {
    let r = Math.random();
    if (mode === "atk") {
      if (r < 0.6) st.bonus_atk++; else if (r < 0.85) st.bonus_hp++; else st.bonus_df++;
    } else if (mode === "def") {
      if (r < 0.5) st.bonus_df++; else if (r < 0.8) st.bonus_hp++; else st.bonus_atk++;
    } else if (mode === "speed") {
      if (r < 0.45) st.bonus_speed++; else if (r < 0.8) st.bonus_atk++; else st.bonus_hp++;
    } else { // balance
      if (r < 0.45) st.bonus_atk++; else if (r < 0.75) st.bonus_hp++; else st.bonus_df++;
    }
    st.stat_points--;
  }
}

function computeStats(state, opts) {
  opts = opts || {};
  const s = state || st;
  const lv = s.level;
  const wpn = getWeapon(s.equipped_weapon);
  const bonus = s.elixir_perma || {hp: 0, atk: 0, df: 0, crit: 0, speed: 0};
  let max_hp = 150 + (lv - 1) * 28 + s.bonus_hp * 18;
  let atk = 26 + (lv - 1) * 6.2 + s.bonus_atk * 4.5 + (wpn.atk || 0);
  let df = 10 + (lv - 1) * 3.0 + s.bonus_df * 4.5 + (wpn.df || 0);
  let crit = 6 + (wpn.crit || 0) + (bonus.crit || 0);
  let crit_dmg = 150, lifesteal = wpn.lifesteal || 0, regen = wpn.regen || 0, shield_start = 0, gold_pct = 0, mana_bonus = 0;
  let speed = (wpn.speed || 110) + s.bonus_speed + (lv - 1) * 1.5 + (bonus.speed || 0);
  let ench = (wpn.ench || 0) + (s.bonus_ench || 0);
  const school_bonus = {};

  // 防具三槽与套装（与 active_set_bonuses 一致：满 3 件触发套装）
  const eq = s.equip || {};
  const sets = [];
  for (const slot of ["hat", "armor", "pants"]) {
    const id = eq[slot];
    if (!id || !GD.armorMap[id]) continue;
    const a = GD.armorMap[id];
    df += a.df || 0; max_hp += a.hp || 0; atk += a.atk || 0; speed += a.speed || 0; crit += a.crit || 0;
    if (a.set) sets.push(a.set);
  }
  const setCounts = {};
  for (const stKey of sets) setCounts[stKey] = (setCounts[stKey] || 0) + 1;
  const activeSets = {};
  const addStatMap = (obj, factor) => {
    if (!obj) return;
    for (const k of Object.keys(obj)) {
      const v = obj[k] * factor;
      if (k === "hp" || k === "max_hp") max_hp += v; else if (k === "atk") atk += v; else if (k === "df") df += v;
      else if (k === "crit") crit += v; else if (k === "speed") speed += v; else if (k === "regen") regen += v;
      else if (k === "enchant" || k === "ench") ench += v; else if (k === "crit_dmg") crit_dmg += v;
      else if (k === "lifesteal") lifesteal += v;
    }
  };
  for (const stKey of Object.keys(setCounts)) {
    const cnt = setCounts[stKey];
    if (cnt >= 3) {
      activeSets[stKey] = cnt;
      if (stKey === "traveler") { max_hp += 80; gold_pct += 15; }
      if (stKey === "wood") { max_hp += 100; regen += 18; }
      if (stKey === "fire") { atk += 35; crit += 8; }
      if (stKey === "ice") { df += 25; speed += 20; }
      if (stKey === "divine") { atk += 40; df += 30; max_hp += 180; speed += 15; }
      const aset = ARMOR_SET_STATS[stKey];
      if (aset && aset.stats) addStatMap(aset.stats, 1);
    }
  }

  // 时装加成
  const skin = getSkin(s.active_skin);
  if (skin && skin.bonus) {
    const sb = skin.bonus;
    if (sb.atk) atk += sb.atk;
    if (sb.df) df += sb.df;
    if (sb.hp) max_hp += sb.hp;
    if (sb.regen) regen += sb.regen;
    if (sb.crit) crit += sb.crit;
    if (sb.lifesteal) lifesteal += sb.lifesteal;
    if (sb.school_bonus) {
      const arr = sb.school_bonus;
      school_bonus[arr[0]] = (school_bonus[arr[0]] || 0) + arr[1];
    }
  }

  // 被动天赋：0..1 号位对应硬编码组合属性，2..7 号位按通用字段叠加
  const lvOf = (sc, i) => s.passives[sc + "_" + i] || 0;
  max_hp += lvOf("wood", 0) * 35;
  df += lvOf("water", 0) * 5;
  crit_dmg += lvOf("fire", 0) * 12;
  atk += lvOf("metal", 0) * 6;
  max_hp += lvOf("earth", 0) * 40;
  gold_pct += lvOf("light", 0) * 5; max_hp += lvOf("light", 0) * 12;
  lifesteal += lvOf("dark", 0) * 0.03;
  speed += lvOf("spirit", 0) * 10;
  df += lvOf("poison", 0) * 4; max_hp += lvOf("poison", 0) * 25;
  max_hp += lvOf("beast", 0) * 35; atk += lvOf("beast", 0) * 4;
  atk += lvOf("wood", 1) * 3; regen += lvOf("wood", 1) * 6;
  atk += lvOf("light", 1) * 3; crit += lvOf("light", 1) * 3;
  for (const sc of SCHOOL_ORDER) {
    const pas = (SCHOOLS[sc] && SCHOOLS[sc].passives) || [];
    for (let i = 2; i < Math.min(pas.length, 8); i++) {
      const p = pas[i], plv = lvOf(sc, i);
      if (!plv) continue;
      const v = (p.val || 0) * plv;
      if (p.stat === "hp") max_hp += v;
      else if (p.stat === "atk") atk += v;
      else if (p.stat === "df") df += v;
      else if (p.stat === "speed") speed += v;
      else if (p.stat === "crit") crit += v;
      else if (p.stat === "crit_dmg") crit_dmg += v;
      else if (p.stat === "regen") regen += v;
      else if (p.stat === "ench" || p.stat === "enchant") ench += v;
      else if (p.stat === "lifesteal") lifesteal += v;
    }
  }

  // 学派神格进化全属性百分比加成
  const evo_count = SCHOOL_ORDER.filter(k => s.school_evo && s.school_evo[k]).length;
  atk *= (1 + evo_count * 0.04); df *= (1 + evo_count * 0.03); max_hp *= (1 + evo_count * 0.04);

  // 出战灵宠被动
  const ap = s.active_pet;
  if (ap && s.pets && s.pets[ap] && s.pets[ap].owned) {
    const pinfo = GD.petMap[ap];
    const idx = clamp((s.pets[ap].stage || 1) - 1, 0, 3);
    const arrVal = (arr) => (Array.isArray(arr) ? (arr[Math.min(idx, arr.length - 1)] || 0) : 0);
    if (pinfo) {
      atk += arrVal(pinfo.passive_atk); crit += arrVal(pinfo.passive_crit);
      df += arrVal(pinfo.passive_def); regen += arrVal(pinfo.passive_regen);
      crit_dmg += arrVal(pinfo.passive_critdmg);
    }
  }

  // 坐骑加成
  const mid = s.active_mount;
  if (mid && s.mounts && s.mounts[String(mid)]) {
    const m = GD.mountMap[String(mid)];
    if (m) {
      max_hp += m.hp || 0; atk += m.atk || 0; df += m.df || 0; crit += m.crit || 0;
      gold_pct += m.gold_pct || 0; shield_start += m.shield || 0;
    }
  }

  // 主角形态加成
  const hf = getForm(s.hero_form || 1);
  atk += hf.bonus_atk || 0; df += hf.bonus_df || 0; max_hp += hf.bonus_hp || 0;

  // 永久秘药与武器觉醒（stats_v4）
  max_hp += bonus.hp || 0; atk += bonus.atk || 0; df += bonus.df || 0;
  if ((s.weapon_awaken || []).includes(wpn.id)) {
    atk += (wpn.atk || 0) * 0.45; df += (wpn.df || 0) * 0.35; crit += 7; crit_dmg += 28;
    lifesteal += 0.03; ench += (wpn.ench || 0) * 0.4; regen += 25;
  }

  max_hp = Math.max(50, Math.round(max_hp));
  atk = Math.max(1, Math.round(atk));
  df = Math.max(0, Math.round(df));
  crit = Math.min(80, crit);
  crit_dmg = Math.min(350, Math.round(crit_dmg));
  lifesteal = Math.min(0.45, lifesteal);
  const max_mp = 100 + (lv - 1) * 8 + mana_bonus * 2;
  const level_skill_mult = 1 + (lv - 1) * 0.035;
  return {
    max_hp, max_mp, atk, df, crit, crit_dmg, lifesteal, regen: Math.round(regen),
    shield_start: Math.round(shield_start), gold_pct, mana_bonus, wpn,
    speed: Math.round(Math.max(40, speed)), enchant: Math.round(ench), ench_dmg: Math.round(ench),
    bonus_skill: wpn.bonus_skill || 0, school_bonus, level_skill_mult, evo_count, active_sets: activeSets
  };
}

function skillRefDamage(sc, idx, lv) {
  const stats = computeStats(st);
  const sk = SCHOOLS[sc].skills[idx];
  const mult = lv >= 4 ? sk.evoMult : sk.mult[clamp(lv - 1, 0, 2)];
  const bonus = 1 + (stats.bonus_skill || 0) + (stats.school_bonus[sc] || 0);
  const qi_pct = Math.min(0.6, (st.qi[sc] || 0) * 0.0005);
  return {dmg: Math.floor(stats.atk * mult * stats.level_skill_mult * bonus * (1 + qi_pct)), mp: sk.mp};
}

// 加点模式切换或手动加点
function allocPoint(statKey) {
  if (st.stat_points <= 0) return;
  st.stat_points--;
  st["bonus_" + statKey] = (st["bonus_" + statKey] || 0) + 1;
  saveGame();
}

// 经验与升级
function gainExp(amount) {
  st.exp += amount;
  const lvBefore = st.level;
  while (st.exp >= expNeeded(st.level)) {
    st.exp -= expNeeded(st.level);
    st.level += 1;
    st.stat_points += 3;
  }
  applyAutoAlloc();
  checkHeroForms(true);
  if (st.level > lvBefore) SoundFX.play("level");
  return st.level > lvBefore;
}

function feedPetCorrect() {
  const pk = st.active_pet;
  if (!pk || !st.pets[pk] || !st.pets[pk].owned) return;
  const p = st.pets[pk];
  p.exp += 4; p.bond += 1;
  let th = p.lv * 20;
  while (p.exp >= th && p.lv < 40) {
    p.exp -= th; p.lv += 1; th = p.lv * 20;
  }
}

// 记录答题结果（战场、试炼与刷题修炼共用）
function recordAnswer(q, isCorrect, opts) {
  opts = opts || {};
  st.total_answered += 1;
  const catName = CATS[q.cat];
  if (isCorrect) {
    st.total_correct += 1;
    st.cat_correct[catName] = (st.cat_correct[catName] || 0) + 1;
    const qiSk = SCHOOL_BY_CAT[catName] || opts.school || "metal";
    if (opts.noQi !== true) st.qi[qiSk] = (st.qi[qiSk] || 0) + 6 + q.diff * 2;
    if (wrongBook[q.idx]) {
      delete wrongBook[q.idx];
      st.wrong_cleared = (st.wrong_cleared || 0) + 1;
    }
    feedPetCorrect();
    if (st.total_correct >= (st.milestone_50 || 0) + 50) {
      const steps = Math.floor((st.total_correct - (st.milestone_50 || 0)) / 50);
      st.milestone_50 = (st.milestone_50 || 0) + steps * 50;
      st.crystals += steps; st.crystal_total += steps;
      toast(`累计答对突破 ${st.milestone_50} 题！奖励神魂晶石 ×${steps}`);
      SoundFX.play("level");
    }
  } else {
    st.cat_wrong[catName] = (st.cat_wrong[catName] || 0) + 1;
    wrongBook[q.idx] = (wrongBook[q.idx] || 0) + 1;
  }
  checkHeroForms(true);
  saveGame();
}

// ---------------- 形态 / 地图 / 技能 / 装备 / 宠物 / 坐骑 解锁条件 ----------------
function heroFormUnlocked(f) {
  return f.id === 1 || (st.level >= (f.need_lv || 1) && st.total_correct >= (f.need_correct || 0));
}
function checkHeroForms(quiet) {
  for (const f of GD.forms) {
    if (heroFormUnlocked(f) && !(st.auto_form_toast_seen || []).includes(f.id)) {
      st.auto_form_toast_seen.push(f.id);
      if (!quiet) toast(`✦ 主角新形态觉醒：【${f.name}】！可前往「主角养成」切换。`);
      else toast(`✦ 主角新形态觉醒：【${f.name}】`);
    }
  }
}

function regionUnlocked(rg) {
  if (!rg) return false;
  if (rg.is_arena) return st.level >= (rg.rec_lv || 1);
  if (rg.prevId == null) return true; // 新手村起点（MAP_ORDER[0]，与桌面一致）
  return st.level >= (rg.rec_lv || 1) && st.cleared.includes(rg.prevId + "-3");
}

function regionUnlockChecks(rg) {
  if (rg.is_arena) return [[`首领等级 ≥ ${rg.rec_lv}（当前 ${st.level}）`, st.level >= (rg.rec_lv || 1)]];
  if (rg.prevId == null) return [["初始已解锁：踏入神域的第一片试炼之地", true]];
  const prevRg = GD.mapMap[String(rg.prevId)];
  const prevName = prevRg ? prevRg.name : `区域 ${rg.prevId}`;
  return [
    [`人物等级 ≥ ${rg.rec_lv}（当前 ${st.level}）`, st.level >= (rg.rec_lv || 1)],
    [`通关前序区域【${prevName}】第 3 关`, st.cleared.includes(rg.prevId + "-3")]
  ];
}

function clearName(code) {
  if (!code) return "";
  const parts = String(code).split("-");
  const rid = parseInt(parts[0], 10), stg = parseInt(parts[1], 10);
  const rg = GD.mapMap[String(rid)] || GD.arenaMap[String(rid)];
  return (rg ? `【${rg.name}】` : `区域${rid}`) + (stg ? `第${stg}关` : "");
}

function skillUnlockChecks(sc, idx, targetLv) {
  const sinfo = SCHOOLS[sc];
  const cat0 = (sinfo.categories || ["基础语法与运算"])[0];
  const checks = [];
  let u = SKILL_UNLOCKS[clamp(targetLv - 1, 0, 3)];
  if (idx < 5) {
    if (targetLv === 4) checks.push(["需先完成本学派【神格进化】", !!st.school_evo[sc]]);
    checks.push([`人物等级 ≥ ${u.lv}（当前 ${st.level}）`, st.level >= u.lv]);
    checks.push([`${sinfo.name}修为 ≥ ${u.qi}（当前 ${st.qi[sc] || 0}）`, (st.qi[sc] || 0) >= u.qi]);
    const cc = st.cat_correct[cat0] || 0;
    checks.push([`【${cat0.slice(0, 6)}】累计答对 ≥ ${u.cat_n}（当前 ${cc}）`, cc >= u.cat_n]);
    checks.push([`金币 ≥ ${u.gold}（当前 ${st.gold}）`, st.gold >= u.gold]);
  } else {
    // 与 _skill_unlock_checks_v4 (v4_ext.py:590-623) 完全一致
    const u0 = SKILL_UNLOCKS[clamp(targetLv - 1, 0, 3)];
    const tier = Math.floor(idx / 10);
    const lv = u0.lv + 6 + tier * 10;
    const qi = Math.floor(u0.qi * (1.5 + tier * 0.45));
    const cat_n = Math.floor(u0.cat_n || 20) + 20 + tier * 25 + (idx % 10) * 3;
    const gold = Math.floor(u0.gold * (1.6 + tier * 0.55));
    const trial = Math.min(13, (u0.trial || 0) + 2 + tier);
    const trial_time = Math.max(18, (u0.trial_time || 30) - tier * 2);
    const clear_rid = Math.min(48, 10 + (idx - 5) % 39);
    if (targetLv === 4) {
      if (!st.school_evo[sc]) checks.push(["需先完成本学派【神格进化】", false]);
      else checks.push(["学派神格已觉醒", true]);
    }
    checks.push([`人物等级 ≥ ${lv}（当前 ${st.level}）`, st.level >= lv]);
    checks.push([`${sinfo.name}修为 ≥ ${qi}（当前 ${st.qi[sc] || 0}）`, (st.qi[sc] || 0) >= qi]);
    const cc = st.cat_correct[cat0] || 0;
    checks.push([`【${cat0.slice(0, 8)}】累计答对 ≥ ${cat_n}（当前 ${cc}）`, cc >= cat_n]);
    const rg = GD.mapMap[String(clear_rid)];
    const clrKey = clear_rid + "-3";
    checks.push([`通关秘境【${rg ? rg.name : clear_rid}】第 3 关`, st.cleared.includes(clrKey)]);
    checks.push([`金币 ≥ ${gold}（当前 ${st.gold}）`, st.gold >= gold]);
    u = {qi, lv, cat_n, gold, trial, trial_time};
  }
  return {checks, u};
}

function itemStaticChecks(it, u) {
  u = u || {};
  const checks = [];
  if ((u.lv || 1) > 1) checks.push([`人物等级 ≥ ${u.lv}（当前 ${st.level}）`, st.level >= u.lv]);
  if ((u.correct || 0) > 0) checks.push([`累计答对 ≥ ${u.correct} 题（当前 ${st.total_correct}）`, st.total_correct >= u.correct]);
  if (u.qi) {
    const skq = GD.schools[it.id] ? it.id : (it.elem || "metal");
    const qn = st.qi[skq] || 0;
    checks.push([`${SCHOOLS[skq].name}修为 ≥ ${u.qi}（当前 ${qn}）`, qn >= u.qi]);
  }
  checks.push([`金币 ≥ ${u.gold || 0}（当前 ${st.gold}）`, st.gold >= (u.gold || 0)]);
  if (u.clear) checks.push([`通关${clearName(u.clear)}`, st.cleared.includes(u.clear)]);
  return checks;
}

function petNeedChecks(pinfo) {
  const u = pinfo.need || {};
  const checks = [];
  const code = u.clear || ((u.clear_r && u.clear_s) ? (u.clear_r + "-" + u.clear_s) : null);
  if (code) checks.push([`通关${clearName(code)}`, st.cleared.includes(code)]);
  const qpair = u.qi || ["fire", 50];
  if (qpair && qpair[0]) {
    const qk = SCHOOLS[qpair[0]] ? qpair[0] : "fire";
    checks.push([`${SCHOOLS[qk].name}修为 ≥ ${qpair[1]}（当前 ${st.qi[qk] || 0}）`, (st.qi[qk] || 0) >= qpair[1]]);
  }
  if (u.cat) checks.push([`${u.cat[0]}答对 ≥ ${u.cat[1]} 题（现 ${st.cat_correct[u.cat[0]] || 0}）`, (st.cat_correct[u.cat[0]] || 0) >= u.cat[1]]);
  if (u.wrong) checks.push([`错题本重练答对 ≥ ${u.wrong} 题（现 ${st.wrong_cleared || 0}）`, (st.wrong_cleared || 0) >= u.wrong]);
  if (u.gold) checks.push([`金币 ≥ ${u.gold}（通过后扣除）`, st.gold >= u.gold]);
  if (u.crystal) checks.push([`神魂晶石 ≥ ${u.crystal}（通过后扣除）`, st.crystals >= u.crystal]);
  return checks;
}

function petEvoChecks(key) {
  const p = st.pets[key], pinfo = GD.petMap[key];
  const nextStage = p.stage + 1;
  if (nextStage > 4 || !pinfo.evo_cost) return [];
  const cost = pinfo.evo_cost[nextStage - 1] || pinfo.evo_cost[p.stage];
  if (!cost) return [];
  const checks = [
    [`宠物成长等级 ≥ ${cost.lv}（现 Lv.${p.lv}，答题喂养升级）`, p.lv >= (cost.lv || 1)],
    [`亲密度 ≥ ${cost.bond}（现 ${p.bond}，可用金币喂养提升）`, p.bond >= (cost.bond || 0)],
    [`神魂晶石 ≥ ${cost.crystal}（现 ${st.crystals}）`, st.crystals >= (cost.crystal || 0)],
    [`金币 ≥ ${cost.gold}（现 ${st.gold}）`, st.gold >= (cost.gold || 0)]
  ];
  if (cost.clear) checks.push([`通关${clearName(cost.clear)}`, st.cleared.includes(cost.clear)]);
  return {checks, cost};
}

function mountUnlockChecks(m) {
  const u = m.unlock || {};
  const checks = [];
  if (u.clear) checks.push([u.clear_text || `通关${clearName(u.clear)}`, st.cleared.includes(u.clear)]);
  if (u.lv) checks.push([`人物等级 ≥ ${u.lv}（当前 ${st.level}）`, st.level >= u.lv]);
  if (u.max_combo) checks.push([`单场战斗最高连对 ≥ ${u.max_combo}（历史最高 ${st.max_combo || 0}）`, (st.max_combo || 0) >= u.max_combo]);
  if (u.gold) checks.push([`金币 ≥ ${u.gold}（驯服后扣除）`, st.gold >= u.gold]);
  if (u.crystal) checks.push([`神魂晶石 ≥ ${u.crystal}（驯服后扣除）`, st.crystals >= u.crystal]);
  return checks;
}
