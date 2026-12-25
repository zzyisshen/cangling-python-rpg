
// =========================================================================
// 战斗核心：状态机 + 时间轴调度 + 回合制结算 + Canvas 原画动效引擎
// =========================================================================
const BW = 1280, BH = 680;
const HX0 = 335, HFLOOR = 552, MX0 = 945, MFLOOR = 554;
let CUR_B = null;
const nowSec = () => performance.now() / 1000;

function bs() { return computeStats(st); } // 实时读取（战斗中升级立即提升属性）

function bSched(delaySec, fn) {
  const b = CUR_B;
  if (!b || b.aborted) return;
  b.timeline.push({at: nowSec() + delaySec, fn, owner: b});
}
function bFloat(text, x, y, color, size) {
  const b = CUR_B; if (!b) return;
  b.floats.push({text: String(text), x, y, start: nowSec(), dur: 1.05, color: color || "#fff2c6", size: size || 24});
}
function bVfx(key, x, y, o) {
  const b = CUR_B; if (!b || !key) return;
  o = o || {};
  b.vfx.push({key, x, y, start: nowSec(), dur: o.dur || 0.8, s0: o.s0 || 0.6, s1: o.s1 || 1.6,
    r0: (o.r0 || 0) * Math.PI / 180, r1: (o.r1 || 0) * Math.PI / 180, alpha: o.alpha !== undefined ? o.alpha : 1.0, size: o.size || 300});
}
function bBurst(x, y, color, count, power) {
  const b = CUR_B; if (!b) return;
  const n = count || 24, pw = power || 220;
  for (let i = 0; i < n; i++) {
    const a = Math.random() * Math.PI * 2, sp = (0.25 + Math.random() * 0.9) * pw;
    b.particles.push({x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 35, life: 0, max: 0.45 + Math.random() * 0.55,
      color: color || "#ffd25e", size: 2 + Math.random() * 4.5});
  }
}
function bShake(mag, dur) {
  const b = CUR_B; if (!b) return;
  b.shakeMag = Math.max(b.shakeMag || 0, mag);
  b.shakeUntil = nowSec() + (dur || 0.25);
}
function bLog(text, color) {
  const b = CUR_B; if (!b) return;
  b.log.push({text, color: color || "#d8e2f2"});
  if (b.log.length > 40) b.log.shift();
  renderBattleLogOnly();
}
function bCutin(name, sub, schoolKey, artKey, dur) {
  const b = CUR_B; if (!b || prefs.showCutin === false) return;
  const si = SCHOOLS[schoolKey] || SCHOOLS.fire;
  b.cutin = {name, sub: sub || "ULTIMATE ARTS", school: schoolKey, color: si.color, light: si.light,
    dark: si.dark, art: artKey || heroArtPackCurrent().cutinCast, start: nowSec(), dur: dur || 1.12};
  SoundFX.play("ult");
}

function rankIdx(rk) { const i = RANK_ORDER.indexOf(rk); return i < 0 ? 0 : i; }

function startBattle(rid, stage, opts) {
  opts = opts || {};
  if (stage !== "hunt" && stage !== "arena") stage = Number(stage);
  const rg = GD.mapMap[String(rid)] || GD.arenaMap[String(rid)];
  if (!rg) { toast("未找到该区域数据"); return; }
  if (!opts.ignoreUnlock && !regionUnlocked(rg)) { toast("该区域尚未解锁，请先满足等级与前序通关条件！"); return; }

  const isArena = !!rg.is_arena;
  const pool = (rg.pool || []).map(k => GD.monsterMap[k]).filter(Boolean);
  const rminIdx = rg.ranks && rg.ranks.length ? Math.min(...rg.ranks.map(rankIdx)) : 0;
  let monBase, modeLabel, hpStage = 1.0, lvScale = Math.max(0.85, 1 + (st.level - rg.rec_lv) * 0.028);

  if (isArena || stage === "arena") {
    modeLabel = "首领领域 · 巅峰对决";
    const bkey = rg.arena_mon || rg.boss || (pool[0] && pool[0].key);
    monBase = GD.monsterMap[bkey] || pool[0] || GD.monsters[0];
    lvScale = Math.max(1, 1 + (st.level - rg.rec_lv) * 0.02);
  } else if (stage === "hunt") {
    modeLabel = "野外猎场 · 无限历练";
    monBase = choice(pool.length ? pool : GD.monsters);
    lvScale *= 0.95;
  } else if (Number(stage) === 1) {
    modeLabel = "第 1 关 · 巡猎探索";
    const cands = pool.filter(m => rankIdx(m.rank) <= rminIdx + 1);
    monBase = choice(cands.length ? cands : (pool.length ? pool : GD.monsters));
    hpStage = 0.85;
  } else if (Number(stage) === 2) {
    modeLabel = "第 2 关 · 强敌讨伐";
    const cands = pool.filter(m => rankIdx(m.rank) >= rminIdx);
    monBase = choice(cands.length ? cands : (pool.length ? pool : GD.monsters));
  } else {
    modeLabel = "第 3 关 · 领主决战";
    const boss = GD.monsterMap[rg.boss] || pool[pool.length - 1] || GD.monsters[0];
    monBase = (Math.random() < 0.8 || !pool.length) ? boss : choice(pool);
    lvScale *= 1.08;
  }

  const rkInfo = RANKS[monBase.rank] || RANKS.C;
  // Boss 领域单体高强度领主血量倍率修正，避免单个领主血量膨胀成百倍木桩
  const arenaHpTune = isArena ? 0.5 : 1.0;
  const mHp = Math.max(40, Math.floor(monBase.hp * rkInfo.hp_m * lvScale * hpStage * arenaHpTune));
  const mAtk = Math.max(5, Math.floor(monBase.atk * rkInfo.atk_m * lvScale * 0.62 * (isArena ? 0.92 : 1)));
  const mDf = Math.floor(monBase.df * (0.9 + rankIdx(monBase.rank) * 0.12));
  const stats = bs();
  const moves = (monBase.moves && monBase.moves.length >= 3) ? monBase.moves.slice(0, 3) : [monBase.name + "·利爪", monBase.name + "·猛击", monBase.name + "·奥义冲击"];
  const monHByRank = {D: 240, C: 262, B: 288, A: 310, G: 332, S: 358, X: 382};

  CUR_B = {
    rid: rg.id, rg, isArena, stage: isArena ? "arena" : stage, modeLabel,
    mon: monBase, monName: monBase.name, monSchool: monBase.school || "fire", monRank: monBase.rank || "C", rkInfo,
    monHp: mHp, monMaxHp: mHp, monAtk: mAtk, monDf: mDf, monDrawH: monHByRank[monBase.rank] || 270,
    moves, bossMoveIdx: 0, bossChargeNext: false, bossEnrage: false, bossAttackMult: 1.0, p2Done: false,
    monStatus: {poison: 0, burn: 0, bleed: 0, stun: 0, freeze: 0, curse: 0},
    heroStatus: {poison: 0, burn: 0, curse: 0},
    hp: stats.max_hp, maxHp: stats.max_hp, mp: stats.max_mp, maxMp: stats.max_mp, shield: stats.shield_start || 0,
    enchant: null, hasteBuff: 0, regenBuff: 0, summons: [], petCd: 0, potionsUsed: 0,
    roundNo: 1, correct: 0, answered: 0, combo: 0, maxCombo: 0, maxHit: 0, totalDmg: 0,
    heroPose: "idle", heroPoseUntil: 0, heroMove: null, heroX: HX0, heroFloorY: HFLOOR,
    monPose: "idle", monPoseUntil: 0, monMove: null, monX: MX0, monFloorY: MFLOOR, monFlashUntil: 0, monRedUntil: 0,
    heroFlashUntil: 0, petTween: null, petLungeX: null, petLungeY: null,
    timeline: [], vfx: [], particles: [], projectiles: [], floats: [], motes: [],
    shakeMag: 0, shakeUntil: 0, cutin: null, dying: false, over: false, result: null,
    phase: "choose", pendingAction: null, currentQ: null, lastPick: -1, lastOk: null, wrongAcked: true,
    swapsLeft: 3, log: [], aborted: false, startedAt: nowSec()
  };
  for (let i = 0; i < 18; i++) {
    CUR_B.motes.push({x: Math.random() * BW, y: Math.random() * BH, sp: 8 + Math.random() * 18, r: 1 + Math.random() * 2.2, ph: Math.random() * 6});
  }
  st.last_region = rg.id;
  st.battles_total = (st.battles_total || 0) + 1;
  bLog(`遭遇【${monBase.name}】（${rkInfo.name} · ${SCHOOLS[CUR_B.monSchool].name}）！请选择你的出招。`, SCHOOLS[CUR_B.monSchool].light);
  if (st.active_mount) {
    const m = GD.mountMap[String(st.active_mount)];
    if (m) bLog(`坐骑【${m.name}】护主加持：开场护盾 ${stats.shield_start}。`, "#9ad8ff");
  }
  preloadKeys([rg.bg, CUR_B.mon.art, CUR_B.mon.wht, CUR_B.mon.atkArt, CUR_B.mon.p2Art, heroArtPackCurrent().idle1,
    heroArtPackCurrent().attack, heroArtPackCurrent().cast, heroArtPackCurrent().hurt]);
  saveGame();
  ui.screen = "battle";
  renderBattleScreen();
}

// ---------------- 动作选择（普攻 / 技能槽 / 灵宠助战 / 换题） ----------------
function chooseAction(type, key) {
  const b = CUR_B;
  if (!b || b.over || b.aborted) return;
  if (b.phase !== "choose") return;
  if (type === "basic") {
    b.pendingAction = {type: "basic"};
  } else if (type === "skill") {
    const slotMap = {a: "slot_a", b: "slot_b", c: "slot_c", d: "slot_d"};
    const skey = slotMap[key] || key;
    const sid = st[skey];
    if (!sid) { toast("该技能槽位未装配战技！可在「技能学派」装配已习得技能。"); return; }
    const parts = sid.split("_"), sc = parts[0], idx = parseInt(parts[1], 10);
    const lv = st.skills[sid] || 0;
    if (lv <= 0 || !SCHOOLS[sc] || !SCHOOLS[sc].skills[idx]) { toast("该技能尚未习得"); return; }
    const sk = SCHOOLS[sc].skills[idx];
    if (b.mp < sk.mp) { toast(`蓝量不足！释放【${skillName(sk, sc, lv)}】需 ${sk.mp} MP（当前 ${Math.floor(b.mp)} MP），普攻或下回合可回复蓝量。`); SoundFX.play("wrong"); return; }
    b.pendingAction = {type: "skill", sc, idx, lv, slotKey: skey};
  } else if (type === "pet") {
    const pk = st.active_pet;
    if (!pk || !st.pets[pk] || !st.pets[pk].owned) { toast("尚未携带出战灵宠！前往「灵宠坐骑」契约并设为出战。"); return; }
    if (b.petCd > 0) { toast(`灵宠正在休整，还需冷却 ${b.petCd} 回合。`); return; }
    if (b.mp < 15) { toast("灵宠助战需消耗 15 MP 蓝量，蓝量不足！"); return; }
    b.pendingAction = {type: "pet"};
  }
  drawBattleQuestion();
}

function battlePoolCats() {
  const b = CUR_B;
  const si = SCHOOLS[b.monSchool] || SCHOOLS.fire;
  const pool = (si.categories || []).slice();
  for (const k of ["slot_a", "slot_b", "slot_c", "slot_d"]) {
    const sid = st[k];
    if (sid) {
      const sc = sid.split("_")[0];
      for (const c of (SCHOOLS[sc] ? SCHOOLS[sc].categories : [])) if (!pool.includes(c)) pool.push(c);
    }
  }
  return pool.length ? pool : null;
}

function drawBattleQuestion() {
  const b = CUR_B;
  if (!b || b.over) return;
  // 80% 出当前技能/怪物相关分类题，20% 全分类拓展
  let cats = Math.random() < 0.85 ? battlePoolCats() : null;
  const excl = b.lastQIdx !== undefined ? [b.lastQIdx] : [];
  const q = pickQuestions(cats, 1, {exclude: excl})[0] || BANK[Math.floor(Math.random() * BANK.length)];
  b.currentQ = q; b.lastQIdx = q.idx; b.lastPick = -1; b.lastOk = null; b.wrongAcked = true;
  b.phase = "answer";
  renderBattlePanels();
}

function swapBattleQuestion() {
  const b = CUR_B;
  if (!b || b.phase !== "answer" || b.over) return;
  if (b.swapsLeft <= 0) { toast("本场战斗的「换一道题」次数已用完（每场 3 次免费）。"); return; }
  b.swapsLeft--;
  bLog(`你温习了一遍【${CATS[b.currentQ.cat]}】的易混点，换了一道新题。`, "#9ad8ff");
  drawBattleQuestion();
  toast(`已换题（本场剩余 ${b.swapsLeft} 次免费换题）`, 1800);
}

function useBattlePotion() {
  const b = CUR_B;
  if (!b || b.over || b.aborted || b.dying) return;
  if (st.potions <= 0) { toast("背包里没有生命药水了！可在「补给商城」购买或刷怪掉落。"); return; }
  if (b.potionsUsed >= 4) { toast("本场战斗已饮用 4 瓶药水，达到单场药效上限！"); return; }
  st.potions -= 1; b.potionsUsed += 1;
  const heal = Math.floor(b.maxHp * 0.38);
  b.hp = Math.min(b.maxHp, b.hp + heal);
  b.heroStatus.poison = 0; b.heroStatus.burn = 0;
  bVfx(GD.commonVfx.vfx_heal_fx || SCHOOLS.wood.vfx, b.heroX, b.heroFloorY - 110, {s0: 0.4, s1: 1.1, dur: 0.85, size: 300});
  bFloat(`+${heal}`, b.heroX, b.heroFloorY - 190, "#8ce8b2", 28);
  bBurst(b.heroX, b.heroFloorY - 110, "#8ce8b2", 22, 160);
  SoundFX.play("magic");
  bLog(`饮用生命药水，恢复 ${heal} 点生命并净化毒/灼烧（本场第 ${b.potionsUsed}/4 瓶）。`, "#8ce8b2");
  saveGame();
  renderBattlePanels();
  refreshTopbar();
}

function battleAnswer(i) {
  const b = CUR_B;
  if (!b || b.over || b.phase !== "answer" || !b.currentQ) return;
  b.phase = "anim";
  b.lastPick = i;
  const q = b.currentQ;
  const ok = (i === q.ans);
  b.lastOk = ok;
  b.answered += 1;
  recordAnswer(q, ok, {school: b.monSchool});

  if (ok) {
    b.correct += 1; b.combo += 1;
    b.maxCombo = Math.max(b.maxCombo, b.combo);
    st.max_combo = Math.max(st.max_combo || 0, b.combo);
    SoundFX.play("ok");
    renderBattlePanels();
    bSched(0.12, () => execPlayerAction(b.pendingAction || {type: "basic"}));
  } else {
    b.combo = 0;
    b.wrongAcked = false;
    SoundFX.play("wrong");
    bFloat("答错露破绽！", b.heroX, b.heroFloorY - 200, "#ff8fa3", 26);
    renderBattlePanels();
    bSched(0.45, () => startEnemyTurn());
  }
  saveGame();
}

function ackWrongReview() {
  const b = CUR_B;
  if (!b || b.over) return;
  b.wrongAcked = true;
  if (b.phase === "wrongReview") {
    b.phase = "choose";
    b.currentQ = null;
    renderBattlePanels();
  }
}

// ---------------- 伤害结算工具 ----------------
function damageMonster(rawDmg, schoolKey, label, isCrit, opts) {
  const b = CUR_B;
  if (!b || b.over || b.dying) return 0;
  opts = opts || {};
  let dmg = Math.max(3, Math.round(rawDmg));
  b.monHp = Math.max(0, b.monHp - dmg);
  b.totalDmg += dmg;
  b.maxHit = Math.max(b.maxHit, dmg);
  b.monFlashUntil = nowSec() + 0.22;
  b.monRedUntil = nowSec() + 0.2;
  b.monPose = "hurt"; b.monPoseUntil = nowSec() + 0.32;

  const col = isCrit ? "#ffd25e" : (SCHOOLS[schoolKey] ? SCHOOLS[schoolKey].light : "#ffe8a3");
  bFloat(`${isCrit ? "暴击 " : ""}-${fmt(dmg)}`, b.monX + (Math.random() * 60 - 30), b.monFloorY - b.monDrawH * 0.72, col, isCrit ? 34 : 26);
  bBurst(b.monX, b.monFloorY - b.monDrawH * 0.45, SCHOOLS[schoolKey] ? SCHOOLS[schoolKey].color : "#ffd25e", isCrit ? 32 : 16, isCrit ? 300 : 200);
  if (label) bLog(`${label} 命中 ${b.monName}，造成 ${dmg} 伤害${isCrit ? "（暴击！）" : ""}。`, col);
  checkMonDeathOrPhase();
  return dmg;
}

function checkMonDeathOrPhase() {
  const b = CUR_B;
  if (!b || b.over || b.dying) return;
  // 二阶真身变身：有专属 p2 立绘的怪物在半血时显现真身
  if (!b.p2Done && b.mon.p2Art && b.mon.p2Art !== b.mon.art && b.monHp <= b.monMaxHp * 0.5 && b.monHp > 0) {
    b.p2Done = true;
    b.monHp = Math.min(b.monMaxHp, b.monHp + Math.floor(b.monMaxHp * 0.06));
    b.bossAttackMult *= 1.24;
    b.monStatus.burn = 0; b.monStatus.poison = 0; b.monStatus.bleed = 0;
    bShake(14, 0.45);
    bVfx(GD.commonVfx.vfx_boss_ult_fx || SCHOOLS.dark.vfx, b.monX, b.monFloorY - 150, {s0: 0.5, s1: 2.4, dur: 1.15, size: 420});
    bVfx(SCHOOLS.dark.vfx, b.monX, b.monFloorY - 150, {s0: 0.4, s1: 2.0, dur: 1.0, r0: 30, r1: -80, size: 380});
    bCutin(b.mon.nameP2 || b.monName + "·真身", "真身显现 · SECOND FORM", "dark", b.mon.p2Art, 1.25);
    b.monDrawH += 18;
    bLog(`【真身显现】${b.monName} 褪去伪装，进化为【${b.mon.nameP2 || b.monName + "·真身"}】！攻击提升 24%，杀气席卷全场！`, "#ff7ea8");
    SoundFX.play("ult");
    return;
  }
  if (b.monHp <= 0) {
    b.dying = true;
    b.phase = "anim";
    b.timeline = [];
    b.monHp = 0;
    bVfx(SCHOOLS[b.monSchool].vfx, b.monX, b.monFloorY - 140, {s0: 0.4, s1: 2.4, dur: 1.2, size: 380});
    bBurst(b.monX, b.monFloorY - 130, SCHOOLS[b.monSchool].color, 60, 380);
    bBurst(b.monX, b.monFloorY - 130, "#ffe59a", 40, 300);
    bShake(10, 0.4);
    bSched(1.25, () => finishBattle(true));
  }
}

function heroHeal(val, label) {
  const b = CUR_B; if (!b || b.over) return;
  const v = Math.max(0, Math.round(val));
  if (!v) return;
  b.hp = Math.min(b.maxHp, b.hp + v);
  bFloat(`+${fmt(v)}`, b.heroX + 20, b.heroFloorY - 185, "#8ce8b2", 24);
  if (label) bLog(`${label}：恢复生命 ${v}。`, "#8ce8b2");
}

function skillSelfBenefits(sc, fx, kind) {
  const b = CUR_B; if (!b || b.over || b.dying) return;
  const si = SCHOOLS[sc];
  const stt = bs();
  if (fx.shield) {
    const val = Math.floor(b.maxHp * fx.shield);
    b.shield += val;
    bFloat(`护盾 +${fmt(val)}`, b.heroX, b.heroFloorY - 220, "#8ad0ff", 22);
  }
  if (fx.regen_buff) b.regenBuff += fx.regen_buff;
  if (fx.dispel) {
    b.heroStatus.poison = 0; b.heroStatus.burn = 0; b.heroStatus.curse = 0;
    bFloat("净化成功", b.heroX, b.heroFloorY - 245, "#9ef5c0", 20);
  }
  if (kind === "enchant") {
    b.enchant = {school: sc, turns: fx.enchant_turns || 4, ratio: fx.enchant_ratio || 0.38};
    b.hasteBuff = Math.max(b.hasteBuff, fx.haste || 25);
    bVfx(GD.commonVfx.vfx_enchant_fx || si.vfx, b.heroX, b.heroFloorY - 120, {s0: 0.5, s1: 1.2, dur: 0.85, r1: 90, size: 300});
    bVfx(GD.commonVfx.vfx_magic_circle_ring || si.vfx, b.heroX, b.heroFloorY - 10, {s0: 0.3, s1: 0.9, dur: 0.85, r1: 180, size: 280});
    bFloat("武器附魔！", b.heroX, b.heroFloorY - 245, si.light, 26);
    bLog(`武器缠绕【${si.name}】附魔 ${fx.enchant_turns || 4} 回合，普攻与近战附加元素伤害并提升攻速！`, si.light);
  }
}

function dealSkillDamage(sc, mult, fx, nm, vfxScale, skipSpawn) {
  const b = CUR_B; if (!b || b.over || b.dying) return;
  const stt = bs(), si = SCHOOLS[sc], fx0 = fx || {};
  if (!skipSpawn) {
    const k1 = fx0._vfx_img || si.vfx;
    bVfx(k1, b.monX - 15, b.monFloorY - b.monDrawH * 0.5, {s0: 0.9 * (vfxScale || 1), s1: 1.95 * (vfxScale || 1), dur: 0.85, r1: fx0.kind === "melee" ? 30 : 0, size: 320});
  }
  const pierce = fx0.pierce || 0;
  let rel = elemMult(sc, b.monSchool);
  const sb = stt.school_bonus[sc] || 0;
  const qi_pct = Math.min(0.6, (st.qi[sc] || 0) * 0.0005);
  let raw = (stt.atk * mult * stt.level_skill_mult * (1 + sb + stt.bonus_skill + qi_pct) - b.monDf * (1 - pierce) * 0.6) * rel;
  if (b.monStatus.curse > 0) raw *= 1.15;
  raw *= (0.95 + Math.random() * 0.13);
  const critCh = clamp(stt.crit + (fx0.crit_up || 0), 0, 100);
  const isCrit = Math.random() * 100 < critCh;
  if (isCrit) raw *= stt.crit_dmg / 100;
  const dealt = damageMonster(Math.max(5, raw), sc, `【${nm}】${rel > 1.1 ? "（属性克制！）" : (rel < 0.9 ? "（属性抵抗）" : "")}`, isCrit);
  SoundFX.play("hit");

  // 附加异常与回血/吸血
  if (dealt > 0) {
    const ms = b.monStatus;
    if (fx0.burn) { ms.burn = Math.min(12, ms.burn + fx0.burn); bFloat("灼烧", b.monX - 40, b.monFloorY - 200, "#ff9d6b", 18); }
    if (fx0.poison) { ms.poison = Math.min(15, ms.poison + fx0.poison); bFloat("中毒", b.monX - 40, b.monFloorY - 230, "#b5ff3d", 18); }
    if (fx0.bleed) { ms.bleed = Math.min(12, ms.bleed + fx0.bleed); }
    if (fx0.curse) { ms.curse = Math.min(8, ms.curse + fx0.curse); bFloat("诅咒", b.monX + 40, b.monFloorY - 210, "#d6a2ff", 18); }
    if (fx0.freeze) {
      if (Math.random() < 0.88) { ms.freeze = Math.min(3, Math.max(ms.freeze, fx0.freeze)); bFloat("冰封！", b.monX, b.monFloorY - 265, "#9fe8ff", 24); }
    } else if (fx0.stun) {
      if (Math.random() < 0.9) { ms.stun = Math.min(2, Math.max(ms.stun, fx0.stun)); bFloat("眩晕！", b.monX, b.monFloorY - 265, "#ffd25e", 24); }
    }
    const ls = (fx0.lifesteal || 0) + stt.lifesteal;
    const hr = fx0.heal_ratio || 0;
    if (ls > 0 || hr > 0) heroHeal(dealt * (ls + hr), null);
    if (stt.enchant > 0) damageMonster(stt.enchant * 0.35, "light", "附魔余波", false);
  }
  bShake((fx0.kind === "ult" || mult > 3 ? 9 : 5), 0.25);
}

function execPlayerAction(act) {
  const b = CUR_B;
  if (!b || b.over || b.aborted || b.dying) return;
  const stt = bs(), pack = heroArtPackCurrent();
  const wpn = stt.wpn;

  if (act.type === "basic") {
    const elSk = wpn.elem || (pack ? "fire" : "metal");
    const elColor = SCHOOLS[wpn.elem || "metal"] ? (wpn.elem || "metal") : "fire";
    const isRangedWpn = ["弓", "手枪", "魔法书", "魔杖"].includes(wpn.wtype) || wpn.style === "ranged";
    b.heroPose = isRangedWpn ? "cast" : "attack";
    b.heroPoseUntil = nowSec() + 0.85;
    const enchSchool = b.enchant ? b.enchant.school : (wpn.elem || "metal");

    if (isRangedWpn) {
      bSched(0.14, () => {
        bSpawnProjectile(b.heroX + 45, b.heroFloorY - 145, b.monX - 20, b.monFloorY - b.monDrawH * 0.5, enchSchool, wpn.wtype === "弓" ? "arrow" : "orb");
        SoundFX.play("slash");
      });
      bSched(0.42, () => basicImpact(wpn, stt, enchSchool, false));
    } else {
      b.heroMove = {x0: b.heroX, y0: b.heroFloorY, x1: b.monX - 165, y1: b.monFloorY - 4, t0: nowSec(), dur: 0.24, arc: 30};
      bSched(0.3, () => basicImpact(wpn, stt, enchSchool, true));
      bSched(0.44, () => { b.heroMove = {x0: b.monX - 165, y0: b.monFloorY - 4, x1: HX0, y1: HFLOOR, t0: nowSec(), dur: 0.3, arc: 22}; });
      bSched(0.76, () => { b.heroX = HX0; b.heroFloorY = HFLOOR; b.heroMove = null; });
    }
    bSched(1.15, () => { if (!b.over) afterPlayerPhase(); });
    return;
  }

  if (act.type === "pet") {
    const pk = st.active_pet;
    if (!pk || !st.pets[pk]) { afterPlayerPhase(); return; }
    const pinfo = GD.petMap[pk], pst = st.pets[pk];
    b.mp = Math.max(0, b.mp - 15); b.petCd = 2;
    const sc = pinfo.school_v3 || "fire", si = SCHOOLS[sc];
    b.petTween = {t0: nowSec(), dur: 1.15};
    const artObj = pinfo.stagesArt[clamp(pst.stage - 1, 0, 3)] || pinfo.stagesArt[0];
    b.petUseAtkArt = true;
    bSched(0.3, () => {
      bVfx(si.vfx, b.monX - 20, b.monFloorY - b.monDrawH * 0.45, {s0: 0.4, s1: 1.3, dur: 0.65, size: 300});
      SoundFX.play("slash");
      const mult = 1.5 + pst.stage * 0.45 + pst.lv * 0.06;
      damageMonster(stt.atk * mult * stt.level_skill_mult * elemMult(sc, b.monSchool), sc, `${pinfo.stage_names[pst.stage - 1] || pinfo.name}·${pinfo.assist_name || "灵技扑击"}`, false);
      // 灵系/光系灵宠额外守护主人
      if (sc === "light" || sc === "spirit") heroHeal(b.maxHp * 0.08, "灵宠治愈");
      if (sc === "poison") b.monStatus.poison = Math.min(15, b.monStatus.poison + 3);
      if (sc === "water") b.monStatus.freeze = Math.max(b.monStatus.freeze, Math.random() < 0.5 ? 1 : 0);
    });
    bSched(1.2, () => { b.petTween = null; b.petUseAtkArt = false; afterPlayerPhase(); });
    return;
  }

  if (act.type === "skill") {
    const {sc, idx, lv} = act;
    const si = SCHOOLS[sc], sk = si.skills[idx], fx = sk.fx || {}, kind = sk.kind;
    const mult = lv >= 4 ? sk.evoMult : sk.mult[clamp(lv - 1, 0, 2)];
    const nm = skillName(sk, sc, lv);
    b.mp = Math.max(0, b.mp - sk.mp);

    if (kind === "ult" || lv >= 4) {
      bCutin(nm, kind === "ult" ? `奥义 · ${si.name}最高神术` : "神阶奥义 · DIVINE ART", sc, (kind === "ult" ? pack.cutinAtk : pack.cutinCast) || pack.cutinCast, 1.12);
    }
    const k1 = fx._vfx_img || si.vfx, k2 = fx._vfx_img2 || k1;

    if (kind === "enchant") {
      b.heroPose = "cast"; b.heroPoseUntil = nowSec() + 1.0;
      bSched(0.12, () => skillSelfBenefits(sc, fx, kind));
      bSched(0.26, () => dealSkillDamage(sc, mult * 0.7, fx, nm, 1.1, false));
      bSched(1.05, () => afterPlayerPhase());
    } else if (kind === "melee") {
      b.heroPose = "attack"; b.heroPoseUntil = nowSec() + 1.2;
      bSched(0.18, () => skillSelfBenefits(sc, fx, kind));
      b.heroMove = {x0: HX0, y0: HFLOOR, x1: b.monX - 150, y1: b.monFloorY - 6, t0: nowSec(), dur: 0.3, arc: 70};
      bSched(0.44, () => {
        SoundFX.play("slash");
        bVfx(k1, b.monX - 15, b.monFloorY - b.monDrawH * 0.5, {s0: 1.0, s1: 2.05, dur: 0.85, r1: 35, size: 330});
        dealSkillDamage(sc, mult, fx, nm, 1.1, true);
      });
      if ((fx.hits || 1) > 1) {
        bSched(0.62, () => { bVfx(k2, b.monX + 20, b.monFloorY - b.monDrawH * 0.45, {s0: 0.8, s1: 1.6, dur: 0.6, r1: -40, size: 280}); SoundFX.play("hit"); });
      }
      bSched(0.72, () => { b.heroMove = {x0: b.monX - 150, y0: b.monFloorY - 6, x1: HX0, y1: HFLOOR, t0: nowSec(), dur: 0.34, arc: 45}; });
      bSched(1.1, () => { b.heroX = HX0; b.heroFloorY = HFLOOR; b.heroMove = null; afterPlayerPhase(); });
    } else if (kind === "ranged") {
      b.heroPose = "cast"; b.heroPoseUntil = nowSec() + 1.1;
      bSched(0.14, () => skillSelfBenefits(sc, fx, kind));
      const hits = fx.hits || 1;
      for (let k = 0; k < Math.min(4, hits); k++) {
        bSched(0.16 + k * 0.12, () => {
          bSpawnProjectile(b.heroX + 40, b.heroFloorY - 155, b.monX - 20 + (Math.random() * 50 - 25), b.monFloorY - b.monDrawH * 0.48, sc, "orb");
          SoundFX.play("magic");
        });
      }
      bSched(0.52, () => dealSkillDamage(sc, mult, fx, nm, hits > 1 ? 1.2 : 1.05, false));
      if (k2 && k2 !== k1) bSched(0.66, () => bVfx(k2, b.monX + 35, b.monFloorY - b.monDrawH * 0.55, {s0: 0.9, s1: 1.85, dur: 1.0, r0: 15, r1: 75, size: 320}));
      bSched(1.25, () => afterPlayerPhase());
    } else if (kind === "summon") {
      b.heroPose = "cast"; b.heroPoseUntil = nowSec() + 1.4;
      bSched(0.12, () => skillSelfBenefits(sc, fx, kind));
      const sx = HX0 + 155, sy = HFLOOR - 6;
      bVfx(GD.commonVfx.vfx_magic_circle_ring || si.vfx, sx, sy - 8, {s0: 0.3, s1: 0.78, dur: 0.9, r1: 240, size: 270});
      bSched(0.36, () => {
        b.summons.push({school: sc, turns: fx.summon_turns || 3, ratio: fx.summon_ratio || 0.3, born: nowSec()});
        if (b.summons.length > 2) b.summons.shift();
        bFloat(`${si.summonName}·降临!`, sx, 230, si.light, 22);
        bLog(`召唤【${si.summonName}】登场，将在接下来 ${fx.summon_turns || 3} 回合自动协战！`, si.light);
        SoundFX.play("magic");
      });
      bSched(0.64, () => dealSkillDamage(sc, mult, fx, nm, 1.2, false));
      bSched(1.35, () => afterPlayerPhase());
    } else {
      // 奥义 ult：Cut-in 后全屏叠爆
      b.heroPose = "attack"; b.heroPoseUntil = nowSec() + 1.7;
      bSched(0.86, () => skillSelfBenefits(sc, fx, kind));
      bSched(0.9, () => {
        bVfx(k1, b.monX - 20, b.monFloorY - 150, {s0: 0.6, s1: 2.55, dur: 1.15, r0: -20, r1: 45, size: 380});
        bVfx(k2 || GD.commonVfx.vfx_boss_ult_fx || si.vfx, b.monX - 80, b.monFloorY - 170, {s0: 0.4, s1: 2.0, dur: 1.0, r0: 40, r1: -50, alpha: 0.85, size: 360});
        bVfx(GD.commonVfx.vfx_magic_circle_ring || si.vfx, b.monX, b.monFloorY - 10, {s0: 0.5, s1: 1.5, dur: 1.0, r1: 120, size: 340});
        bBurst(b.monX, b.monFloorY - 150, si.color, 60, 420);
        bShake(11, 0.38);
        dealSkillDamage(sc, mult, fx, nm, 1.5, true);
      });
      bSched(0.98 + 0.16, () => bVfx(k1, b.monX + 35, b.monFloorY - 130, {s0: 0.5, s1: 2.1, dur: 0.9, r0: 25, r1: -30, alpha: 0.9, size: 350}));
      bSched(2.15, () => afterPlayerPhase());
    }
  }
}

function basicImpact(wpn, stt, enchSchool, meleeClose) {
  const b = CUR_B; if (!b || b.over || b.dying) return;
  const rel = elemMult(enchSchool, b.monSchool);
  const curseMul = b.monStatus.curse > 0 ? 1.15 : 1;
  let raw = (stt.atk * 0.95 - b.monDf * 0.75 * 0.65) * rel * curseMul;
  if (b.enchant) raw += (stt.enchant * (b.enchant.ratio || 0.38)) + stt.enchant * 0.55;
  else raw += stt.enchant * 0.45;
  raw *= (0.92 + Math.random() * 0.16);
  const isCrit = Math.random() * 100 < stt.crit;
  if (isCrit) raw *= stt.crit_dmg / 100;

  bVfx(GD.commonVfx.vfx_slash_fx || SCHOOLS[enchSchool].vfx, b.monX - 10, b.monFloorY - b.monDrawH * 0.46, {s0: 0.6, s1: meleeClose ? 1.3 : 0.95, dur: 0.5, r1: meleeClose ? 25 : 0, size: 260});
  bVfx(SCHOOLS[enchSchool] ? SCHOOLS[enchSchool].vfx : SCHOOLS.fire.vfx, b.monX, b.monFloorY - b.monDrawH * 0.48, {s0: 0.25, s1: 0.8, dur: 0.5, size: 230});
  SoundFX.play("slash");
  const dealt = damageMonster(Math.max(4, raw), enchSchool, meleeClose ? `普攻·${wpn.name}` : `射击·${wpn.name}`, isCrit);
  if (stt.lifesteal > 0 && dealt > 0) heroHeal(dealt * stt.lifesteal, null);

  // 攻速额外追击（haste / speed 收益）
  const spdChance = clamp((stt.speed - 110) * 0.35 + b.hasteBuff, 0, 60);
  if (Math.random() * 100 < spdChance && b.monHp > 0) {
    bFloat("迅捷追击!", b.heroX, b.heroFloorY - 230, "#8ad0ff", 19);
    bSched(0.2, () => {
      bVfx(SCHOOLS[enchSchool] ? SCHOOLS[enchSchool].vfx : SCHOOLS.metal.vfx, b.monX + 15, b.monFloorY - 120, {s0: 0.2, s1: 0.75, dur: 0.4, size: 220});
      damageMonster(Math.max(3, raw * 0.5), enchSchool, "攻速追击", false);
    });
  }
  // 普攻回蓝，保证战斗节奏顺畅
  b.mp = Math.min(b.maxMp, b.mp + 12 + (stt.mana_bonus || 0));
}

function bSpawnProjectile(x0, y0, x1, y1, school, type) {
  const b = CUR_B; if (!b) return;
  b.projectiles.push({x0, y0, x1, y1, school, type: type || "orb", start: nowSec(), dur: 0.28, arc: type === "arrow" ? 36 : 22});
}

function afterPlayerPhase() {
  const b = CUR_B;
  if (!b || b.over || b.aborted || b.dying || b.monHp <= 0) return;
  b.phase = "anim";
  b.pendingAction = null;
  const stt = bs();
  b.summons.forEach((sm, i) => {
    bSched(i * 0.28, () => {
      if (!CUR_B || CUR_B !== b || b.over || b.dying || b.monHp <= 0) return;
      const si = SCHOOLS[sm.school];
      sm.lungeUntil = nowSec() + 0.35;
      bSpawnProjectile(HX0 + 175 + i * 65, HFLOOR - 120, b.monX - 30, b.monFloorY - 130, sm.school, "orb");
      bVfx(si.vfx, b.monX - 10, b.monFloorY - b.monDrawH * 0.45, {s0: 0.25, s1: 0.85, dur: 0.48, r1: 30, size: 260});
      const rel = elemMult(sm.school, b.monSchool);
      const dmg = Math.max(4, Math.floor(stt.atk * sm.ratio * stt.level_skill_mult * rel));
      damageMonster(dmg, sm.school, `${si.summonName}助战`, false);
    });
  });
  const lastDelay = 0.45 + b.summons.length * 0.28;
  bSched(lastDelay, () => { if (b.monHp > 0 && !b.dying) startEnemyTurn(); });
}

function startEnemyTurn() {
  const b = CUR_B;
  if (!b || b.over || b.dying || b.aborted || b.monHp <= 0) return;
  const ms = b.monStatus, hs = b.heroStatus;
  const stt = bs();

  // 1. 怪物持续伤害结算
  let dotTotal = 0;
  const desc = [];
  if (ms.burn > 0) { const d = Math.floor(stt.atk * 0.16 * ms.burn); dotTotal += d; desc.push(`灼烧 ${d}`); ms.burn = Math.max(0, ms.burn - 1); }
  if (ms.poison > 0) { const d = Math.floor(stt.atk * 0.15 * ms.poison); dotTotal += d; desc.push(`剧毒 ${d}`); ms.poison = Math.max(0, ms.poison - 1); }
  if (ms.bleed > 0) { const d = Math.floor(stt.atk * 0.14 * ms.bleed); dotTotal += d; desc.push(`流血 ${d}`); ms.bleed = Math.max(0, ms.bleed - 1); }
  if (dotTotal > 0) {
    bVfx(SCHOOLS.poison.vfx, b.monX, b.monFloorY - 130, {s0: 0.25, s1: 0.8, dur: 0.5, size: 260});
    damageMonster(dotTotal, "poison", null, false);
    bLog(`${b.monName} 受到持续伤害：${desc.join("、")}。`, "#b5ff3d");
    if (b.dying || b.monHp <= 0 || b.over) return;
  }

  // 2. 眩晕/冰冻跳过行动
  if (ms.stun > 0 || ms.freeze > 0) {
    const k = ms.stun > 0 ? "stun" : "freeze";
    ms[k] -= 1;
    bFloat("无法行动！", b.monX, b.monFloorY - b.monDrawH * 0.78, "#9fe8ff", 24);
    bLog(`${b.monName} 被控制，本回合无法反击！`, "#9fe8ff");
    bSched(0.65, () => endRound());
    return;
  }

  // 3. 招式轮换与蓄力大招
  const mvIdx = b.bossMoveIdx % 3;
  let mvName = b.moves[mvIdx] || b.moves[0];
  b.bossMoveIdx += 1;
  let mult, isUlt;

  if (b.bossChargeNext) {
    mvName = "奥义·" + (b.moves[2] || mvName);
    mult = (b.monRank === "D" || b.monRank === "C") ? 1.85 : 2.15;
    b.bossChargeNext = false; isUlt = true;
  } else if (b.roundNo % 3 === 2 && ["B", "A", "G", "S", "X"].includes(b.monRank)) {
    b.bossChargeNext = true;
    bFloat("首领蓄力中…", b.monX, b.monFloorY - b.monDrawH * 0.9, "#ffd25e", 24);
    bLog(`${b.monName} 正在蓄力【${b.moves[2] || mvName}】，下回合将释放恐怖大招！可用护盾技能、药水或冰冻打断！`, "#ffd25e");
    bVfx(GD.commonVfx.vfx_magic_circle_ring || SCHOOLS[b.monSchool].vfx, b.monX, b.monFloorY - 8, {s0: 0.3, s1: 1.2, dur: 0.9, r1: -240, size: 300});
    bSched(0.75, () => endRound());
    return;
  } else {
    isUlt = (mvIdx === 2);
    mult = [0.88, 1.05, 1.28][mvIdx];
  }

  const isRangedMon = ["water", "poison", "light", "spirit", "dark"].includes(b.monSchool) && mvIdx !== 0;
  const impactDelay = isRangedMon ? 0.38 : 0.3;
  if (isRangedMon) {
    b.monPose = "cast"; b.monPoseUntil = nowSec() + 0.7;
    bSched(0.08, () => {
      bSpawnProjectile(b.monX - 60, b.monFloorY - 155, b.heroX, b.heroFloorY - 135, b.monSchool, "orb");
      SoundFX.play("magic");
    });
  } else {
    b.monPose = "attack"; b.monPoseUntil = nowSec() + 0.8;
    b.monMove = {x0: b.monX, x1: b.heroX + 175, t0: nowSec(), dur: 0.26, back: false};
    bSched(impactDelay + 0.14, () => { b.monMove = {x0: b.heroX + 175, x1: MX0, t0: nowSec(), dur: 0.28, back: true}; });
    bSched(impactDelay + 0.45, () => { b.monX = MX0; b.monMove = null; });
  }
  if (isUlt) {
    bCutin("奥义 · " + (b.moves[2] || mvName), `首领杀招 · ${b.monName}`, b.monSchool, b.mon.art, 0.95);
  }
  bSched(impactDelay, () => heroTakeDamage(mult, mvName, isUlt));
  bSched(impactDelay + 0.75, () => endRound());
}

function heroTakeDamage(mult, mvName, isUlt) {
  const b = CUR_B;
  if (!b || b.over || b.dying) return;
  const stt = bs(), school = b.monSchool;
  const atkMult = (b.bossEnrage ? 1.22 : 1.0) * (b.bossAttackMult || 1.0);
  const cursePen = b.heroStatus.curse > 0 ? 0.88 : 1.0; // 诅咒降低攻击伤害（桌面 curse_pen 也作用于这里保持一致）
  const raw = b.monAtk * mult * atkMult;
  let dmg = Math.max(3, raw * (110 / (110 + stt.df * 1.6))) * cursePen;

  let absorbed = 0;
  if (b.shield > 0) {
    absorbed = Math.min(b.shield, Math.floor(dmg));
    b.shield -= absorbed; dmg -= absorbed;
  }
  const dealt = Math.floor(Math.max(0, dmg));
  b.heroPose = "hurt"; b.heroPoseUntil = nowSec() + 0.55; b.heroFlashUntil = nowSec() + 0.42;
  bShake(isUlt ? 13 : 7, 0.25);
  const si = SCHOOLS[school] || SCHOOLS.fire;
  bVfx(isUlt ? (GD.commonVfx.vfx_boss_ult_fx || si.vfx) : si.vfx, b.heroX, b.heroFloorY - 120, {s0: 0.4, s1: isUlt ? 1.4 : 1.05, dur: 0.65, size: 300});
  bBurst(b.heroX, b.heroFloorY - 120, si.color, isUlt ? 26 : 14, 230);

  b.hp = Math.max(0, b.hp - dealt);
  bFloat(`-${dealt}` + (absorbed ? ` (盾吸${absorbed})` : ""), b.heroX, b.heroFloorY - 220, "#ff6b7e", isUlt ? 30 : 24);
  bLog(`${b.monName} 使出【${mvName}】，对你造成 ${dealt} 伤害` + (absorbed ? `（护盾抵消 ${absorbed}）` : "") + "！", "#ff9aa8");
  SoundFX.play("hit");

  const STATUS_MAP = {fire: ["burn", "灼烧"], poison: ["poison", "中毒"], water: ["curse", "寒蚀"], metal: ["curse", "破甲诅咒"], wood: ["poison", "缠毒"], earth: ["curse", "沉重诅咒"], light: ["burn", "圣灼"], dark: ["curse", "暗蚀"], spirit: ["curse", "迷魂"], beast: ["bleed", "撕裂"]};
  const [stKey, stCn] = STATUS_MAP[school] || ["burn", "灼烧"];
  const kTarget = (stKey in b.heroStatus) ? stKey : "curse";
  if (["burn", "poison", "curse"].includes(kTarget) && Math.random() * 100 < (isUlt ? 45 : 22)) {
    b.heroStatus[kTarget] = Math.min(5, (b.heroStatus[kTarget] || 0) + (isUlt ? 2 : 1));
    bLog(`你不慎陷入【${stCn}】状态！`, "#b5ff3d");
  }
  if (school === "wood" && dealt > 0) {
    const mheal = Math.floor(dealt * 0.25);
    b.monHp = Math.min(b.monMaxHp, b.monHp + mheal);
    if (mheal > 0) bFloat(`+${mheal}`, b.monX, b.monFloorY - 200, "#7ce8a8", 20);
  }
  if (b.hp <= 0) {
    b.dying = true; b.phase = "anim";
    b.timeline = [];
    bSched(0.95, () => finishBattle(false));
  }
}

function endRound() {
  const b = CUR_B;
  if (!b || b.over || b.dying || b.aborted) return;
  const stt = bs();
  const regen = (stt.regen || 0) + (b.regenBuff || 0);
  if (regen > 0) b.hp = Math.min(b.maxHp, b.hp + regen);
  if (b.heroStatus.poison > 0) {
    const d = Math.floor(b.maxHp * 0.03 * b.heroStatus.poison);
    b.hp = Math.max(1, b.hp - d); b.heroStatus.poison -= 1;
    bFloat(`毒 -${d}`, b.heroX, b.heroFloorY - 245, "#b5ff3d", 18);
  }
  if (b.heroStatus.burn > 0) {
    const d = Math.floor(b.maxHp * 0.025 * b.heroStatus.burn);
    b.hp = Math.max(1, b.hp - d); b.heroStatus.burn -= 1;
    bFloat(`灼 -${d}`, b.heroX, b.heroFloorY - 268, "#ff9d6b", 18);
  }
  b.mp = Math.min(b.maxMp, b.mp + 14 + (stt.mana_bonus || 0));
  if (b.enchant) {
    b.enchant.turns -= 1;
    if (b.enchant.turns <= 0) { b.enchant = null; b.hasteBuff = 0; bLog("武器附魔持续时间结束。", "#c9d8f5"); }
  }
  if (b.hasteBuff) b.hasteBuff = Math.max(0, b.hasteBuff - 15);
  b.summons = b.summons.filter(sm => { sm.turns -= 1; return sm.turns > 0; });
  if (b.petCd > 0) b.petCd -= 1;

  if (!b.bossEnrage && !b.p2Done && b.monHp <= b.monMaxHp * 0.5 && b.monHp > 0) {
    b.bossEnrage = true;
    bFloat("BOSS 狂暴化！", b.monX, b.monFloorY - b.monDrawH - 20, "#ff3b5e", 28);
    bLog(`${b.monName} 进入半血【狂暴】状态，攻击力提升 22%、周身杀气沸腾！`, "#ff6b7e");
    bShake(12, 0.35);
    bVfx(GD.commonVfx.vfx_dark_fx || SCHOOLS.dark.vfx, b.monX, b.monFloorY - 135, {s0: 0.4, s1: 1.5, dur: 0.8, size: 320});
  }
  // 狂暴后仍可能拥有未触发的真身（双重保险）
  if (b.p2Done && b.monHp <= 0) { checkMonDeathOrPhase(); return; }

  b.roundNo += 1;
  b.heroPose = "idle";
  if (b.hp <= 0) { finishBattle(false); return; }
  if (!b.wrongAcked) {
    b.phase = "wrongReview";
    renderBattlePanels();
  } else {
    b.phase = "choose";
    b.currentQ = null;
    renderBattlePanels();
  }
}

// ---------------- 战斗胜负与结算 ----------------
function finishBattle(won) {
  const b = CUR_B;
  if (!b || b.over) return;
  b.over = true; b.phase = "over";
  b.timeline = [];
  const stt = bs();
  const monBase = b.mon, rk = b.rkInfo;
  let expGain = Math.floor(monBase.exp * (b.stage === "hunt" ? 0.95 : (b.isArena ? 1.45 : 1.15)));
  let goldGain = Math.floor(monBase.gold * rk.rew_m * 0.42 * (1 + (stt.gold_pct || 0) / 100));
  const qiGain = 18 + Math.floor(rk.rew_m * 8);
  const shardGain = ["B", "A"].includes(monBase.rank) ? 1 : (["G", "S"].includes(monBase.rank) ? 2 : (monBase.rank === "X" ? 3 : 0));
  const rewards = [], unlocks = [];
  const oldLv = st.level;

  if (won) {
    st.gold += goldGain;
    const leveled = gainExp(expGain);
    const shardSk = b.rg.shard_school && st.shards[b.rg.shard_school] !== undefined ? b.rg.shard_school : b.monSchool;
    st.shards[shardSk] = (st.shards[shardSk] || 0) + shardGain;
    st.qi[b.monSchool] = (st.qi[b.monSchool] || 0) + qiGain;
    st.boss_kills_by_rank[monBase.rank] = (st.boss_kills_by_rank[monBase.rank] || 0) + 1;
    st.battles_won = (st.battles_won || 0) + 1;

    if (b.stage === "hunt") st.hunt_kills = (st.hunt_kills || 0) + 1;
    else {
      const keyC = `${b.rid}-${b.stage === "arena" ? 3 : b.stage}`;
      if (!st.cleared.includes(keyC)) st.cleared.push(keyC);
    }
    if (b.isArena || b.stage === 3 || b.stage === "arena") st.boss_kills = (st.boss_kills || 0) + 1;

    st.boss_clears = st.boss_clears || {};
    if (b.isArena) st.boss_clears[monBase.key] = (st.boss_clears[monBase.key] || 0) + 1;

    rewards.push(`经验值 +${fmt(expGain)}`, `金币 +${fmt(goldGain)}`, `${SCHOOLS[b.monSchool].name}修为 +${qiGain}`);
    if (shardGain > 0) rewards.push(`${SCHOOLS[shardSk].short || SCHOOLS[shardSk].name}系残卷 +${shardGain} 张`);

    let crysGain = 0;
    if (Math.random() < 0.35) { st.potions += 1; rewards.push("生命药水 +1 瓶"); }
    if (["A", "G", "S", "X"].includes(monBase.rank) && Math.random() < 0.6) crysGain += 1;
    if (b.isArena || b.stage === 3 || b.stage === "arena") crysGain += 1 + (monBase.rank === "X" || monBase.rank === "S" ? 2 : 0);
    if (crysGain > 0) { st.crystals += crysGain; st.crystal_total += crysGain; rewards.push(`神魂晶石 +${crysGain}`); }

    // 秘宝掉落（V4 41 种秘药与宝匣）
    st.elixirs = st.elixirs || {};
    if (b.isArena) {
      const nDrop = (b.rid >= 9011 && b.rid <= 9017) ? 2 : 1;
      for (let k = 0; k < nDrop; k++) {
        const it = choice(GD.items);
        st.elixirs[it.key] = (st.elixirs[it.key] || 0) + 1;
        rewards.push(`领主秘宝【${it.name}】×1（已放入秘药背包）`);
      }
    } else if (Math.random() < 0.4) {
      const it = choice(GD.items);
      st.elixirs[it.key] = (st.elixirs[it.key] || 0) + 1;
      rewards.push(`稀有秘宝【${it.name}】×1`);
    }

    // 灵宠出战经验与亲密
    const pk = st.active_pet;
    if (pk && st.pets[pk] && st.pets[pk].owned) {
      const p = st.pets[pk];
      p.exp += 25 + (Number(b.stage) || 3) * 10; p.bond += 3;
      while (p.exp >= p.lv * 20 && p.lv < 40) { p.exp -= p.lv * 20; p.lv += 1; }
    }

    b.hp = Math.max(1, Math.min(b.maxHp, b.hp + Math.floor(b.maxHp * 0.35)));
    if (leveled) unlocks.push(`等级提升：Lv.${oldLv} → Lv.${st.level}！属性大幅提升并恢复生命`);
    const newlyForms = GD.forms.filter(f => f.id !== 1 && heroFormUnlocked(f) && f.id > st.hero_form).map(f => f.name);
    if (newlyForms.length) unlocks.push(`主角新形态达成解锁条件：${newlyForms.join("、")}（可在主角养成切换）`);
    // 检查下一片新解锁区域
    for (const r2 of GD.maps) {
      if (regionUnlocked(r2) && r2.prevId === b.rg.id && b.stage === 3) { unlocks.push(`新地图已开启：【${r2.name}】`); break; }
    }
    SoundFX.play("win");
  } else {
    // 失败保留一半经验并给安慰金币（与桌面学习友好机制一致）
    const halfExp = Math.floor(expGain * 0.5);
    gainExp(halfExp);
    st.gold += 20;
    b.hp = 0;
    expGain = halfExp; goldGain = 20;
    rewards.push(`历练经验 +${fmt(halfExp)}`, `安慰金币 +20`);
    unlocks.push(`错题已自动收入错题本（答错 ${b.answered - b.correct} 题），可去「刷题修炼 → 错题本」逐个攻克`);
    unlocks.push("提升建议：学习/升级学派技能 · 锻造武器防具 · 契约灵宠与坐骑 · 合理运用护盾与控制技能");
    SoundFX.play("wrong");
  }

  b.result = {won, expGain, goldGain, qiGain: won ? qiGain : 0, shardGain: won ? shardGain : 0, rewards, unlocks, oldLv,
    level: st.level, kills: st.boss_kills || 0, correct: b.correct, answered: b.answered, hpLeft: b.hp, maxHp: b.maxHp,
    goldLeft: st.gold, maxCombo: b.maxCombo};
  b.hpDisp = b.hp; b.mpDisp = b.mp;
  saveGameNow();
  renderBattleOverlay();
  refreshTopbar();
}

function retreatBattle() {
  const b = CUR_B;
  if (!b) { showScreen("map"); return; }
  if (b.over || b.aborted) { leaveBattleScreen(); return; }
  openConfirmModal("确认撤退？", "撤退视为本次试炼未通关（不会扣除金币与道具，已获得的答题修为与修为统计会保留）。确定离开战场吗？", () => {
    if (CUR_B) CUR_B.aborted = true;
    CUR_B = null;
    closeModal();
    showScreen(b.isArena ? "arena" : "map");
  });
}
function leaveBattleScreen() {
  const b = CUR_B;
  const wasArena = b ? b.isArena : false;
  if (b) b.aborted = true;
  CUR_B = null;
  showScreen(wasArena ? "arena" : "map");
}
