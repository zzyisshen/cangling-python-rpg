
// =========================================================================
// 八、全局事件分发（data-act / data-change / data-input）、快捷键与主循环
// =========================================================================
function strongAgainstText(targetSchool) {
  const list = SCHOOL_ORDER.filter(k => (STRONG[k] || []).includes(targetSchool)).map(k => schoolShort(k));
  return list.length ? list.join("、") : "光/圣灵";
}

function findItemForTab(tab, id) {
  if (tab === "weapon" || tab === "awaken") return GD.weaponMap[id] || null;
  if (tab === "hat" || tab === "armor" || tab === "pants") return GD.armorMap[id] || null;
  if (tab === "skin") return getSkin(id);
  return null;
}

function autoEquipBestSkills() {
  const learned = [];
  for (const sc of SCHOOL_ORDER) {
    for (let idx = 0; idx < 40; idx++) {
      const lv = st.skills[`${sc}_${idx}`] || 0;
      if (lv > 0) learned.push({id: `${sc}_${idx}`, score: lv * 100 + idx * 3 + (sc === "fire" ? 2 : 0)});
    }
  }
  learned.sort((a, b) => b.score - a.score);
  st.slot_a = learned[0] ? learned[0].id : null;
  st.slot_b = learned[1] ? learned[1].id : null;
  st.slot_c = learned[2] ? learned[2].id : null;
  st.slot_d = learned[3] ? learned[3].id : null;
  saveGameNow();
  toast("已自动将威力最高的 4 门已学战技装配到 W / E / R / T 四个出战槽！");
  renderCurrentScreen();
}

function exportSaveFile() {
  if (!st) { toast("当前没有进行中的存档可导出。"); return; }
  saveGameNow();
  const payload = {game: "cangling_shenyuchronicles", author: "张致远", ver: 1, exportedAt: new Date().toISOString(), state: st, wrongBook};
  const blob = new Blob([JSON.stringify(payload, null, 2)], {type: "application/json;charset=utf-8"});
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  const d = new Date();
  a.href = url;
  a.download = `苍灵神域_存档_${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}.json`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
  toast("存档 JSON 已下载，请妥善保存！换电脑时在设置里选择「导入存档 JSON」即可恢复。");
}

function importSaveFile(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    try {
      const obj = JSON.parse(String(reader.result || ""));
      const rawSt = obj && obj.state ? obj.state : obj;
      if (!rawSt || typeof rawSt.level !== "number" || !rawSt.skills) throw new Error("文件格式不是苍灵神域的有效存档");
      st = normalizeState(rawSt);
      wrongBook = (obj && obj.wrongBook) || {};
      saveGameNow();
      closeModal();
      showScreen("map");
      toast(`存档导入成功！欢迎回来，${st.name}（Lv.${st.level}）。`, 4000);
    } catch (e) {
      toast("导入失败：" + e.message, 4500);
    }
  };
  reader.readAsText(file, "utf-8");
}

function openSettingsModal() {
  openModal(`
    <button class="modal-close" data-act="modal-close">关闭</button>
    <h3 class="serif gold-grad" style="font-size:22px;margin-bottom:10px">设置与存档管理</h3>
    <div class="row" style="gap:8px;margin-bottom:14px">
      <button class="btn btn-sm" data-act="toggle-sound">音效：${SoundFX.enabled ? "开启" : "关闭"}</button>
      <button class="btn btn-sm" data-act="toggle-cutin">技能特写横幅：${prefs.showCutin === false ? "关" : "开"}</button>
    </div>
    <div class="panel" style="padding:12px 14px;margin-bottom:12px">
      <div class="small c-gold serif" style="margin-bottom:6px">键盘快捷键一览</div>
      <div class="small muted" style="line-height:1.75">战斗行动阶段：<b>Q</b> 普攻 · <b>W / E / R / T</b> 四槽战技 · <b>Z</b> 灵宠扑击 · <b>X</b> 喝药水<br>
      答题阶段（战斗与试炼通用）：<b>1~4</b> 或 <b>A~D</b> 选择选项 ｜ 错题解析后按 <b>空格 / Enter</b> 继续。</div>
    </div>
    ${saveManagePanelHtml()}
  `);
}

function startFreshGame(name) {
  st = defaultState(name || "致远");
  wrongBook = {};
  ui.selRegion = GD.startRegionId || (GD.maps[0] && GD.maps[0].id) || 8;
  saveGameNow();
  SoundFX.enabled = prefs.sound !== false;
  SoundFX.play("level");
  preloadKeys(heroPackKeysPreload());
  showScreen("map");
  toast(`欢迎踏入苍灵神域，${st.name}！\n先去「世界地图」挑战第 1 关，答对题目即可挥剑斩妖；答错会展示详细解析帮你复习计算机二级考点！`, 6500);
}

function heroPackKeysPreload() {
  const keys = [];
  for (const f of GD.forms.slice(0, 3)) for (const k of ["idle1", "idle2", "idle3", "attack", "cast"]) if (f.art && f.art[k]) keys.push(f.art[k]);
  for (const rk of Object.keys(GD.commonVfx || {})) keys.push(GD.commonVfx[rk]);
  return keys.filter(Boolean);
}

function handleAction(act, d, el) {
  switch (act) {
    // 弹窗与通用
    case "modal-close": closeModal(); break;
    case "confirm-yes": { const cb = PENDING_CONFIRM; closeModal(); if (typeof cb === "function") cb(); break; }
    case "toggle-sound":
      SoundFX.enabled = !SoundFX.enabled; prefs.sound = SoundFX.enabled; saveGame();
      document.querySelectorAll('[data-act="toggle-sound"]').forEach(b => {
        b.textContent = (act && b.closest("#modalRoot")) ? `音效：${SoundFX.enabled ? "开启" : "关闭"}` : (SoundFX.enabled ? "音效 开" : "音效 关");
      });
      if (SoundFX.enabled) SoundFX.play("ok");
      break;
    case "toggle-cutin":
      prefs.showCutin = prefs.showCutin === false ? true : false; saveGame(); openSettingsModal();
      break;
    case "open-saves": openSettingsModal(); break;
    case "save-now": if (st) { saveGameNow(); toast("试炼进度已保存到当前浏览器本地。"); } break;
    case "export-save": exportSaveFile(); break;
    case "reset-save":
      openConfirmModal("确认重置本地存档？", "此操作将清空本浏览器内的全部角色进度、装备、灵宠与错题本（不可恢复）。建议先「导出存档 JSON」备份。确定重置吗？", () => {
        try { localStorage.removeItem(SAVE_KEY); localStorage.removeItem(WRONG_KEY); } catch (e) {}
        st = null; wrongBook = {}; CUR_B = null; closeModal();
        showScreen("splash");
        toast("本地存档已重置。");
      });
      break;

    // 开始与导航
    case "new-game": {
      const nmEl = document.getElementById("splashName");
      const nm = (nmEl && nmEl.value.trim()) ? nmEl.value.trim().slice(0, 12) : "致远";
      if (hasSavedGame()) openConfirmModal("开启全新试炼？", "检测到已有本地存档，开启新档将覆盖旧存档。若想保留旧档，请先取消并在「设置 → 导出存档 JSON」备份。确定开启新档吗？", () => startFreshGame(nm));
      else startFreshGame(nm);
      break;
    }
    case "continue-game":
      if (loadSavedGame()) { ui.selRegion = st.last_region || GD.startRegionId; showScreen("map"); toast(`欢迎回来，${st.name}！继续你的试炼之旅。`); }
      else toast("未找到本地存档或存档损坏，请开启全新试炼。");
      break;
    case "nav":
      if (ui.screen === "battle") break;
      showScreen(d.s || "map");
      break;

    // 世界地图与战斗入口
    case "select-region":
      ui.selRegion = Number(d.rid); renderCurrentScreen();
      window.scrollTo({top: 0, behavior: "smooth"});
      break;
    case "map-filter": ui.mapFilter = d.f || "all"; renderCurrentScreen(); break;
    case "go-recommended": { const r = recommendedStage(); ui.selRegion = r.rg.id; startBattle(r.rg.id, r.stage); break; }
    case "start-stage": {
      const rid = Number(d.rid), stg = d.stage === "hunt" ? "hunt" : Number(d.stage);
      ui.selRegion = rid; st.last_region = rid;
      startBattle(rid, stg);
      break;
    }
    case "start-arena": startBattle(Number(d.rid), "arena"); break;

    // Boss 圣殿与图鉴
    case "arena-tab": ui.arenaTab = d.t || "boss"; renderCurrentScreen(); break;
    case "dex-tab": ui.dexTab = d.t || "dex"; renderCurrentScreen(); break;
    case "dex-rank": ui.arenaRank = d.rk || ""; renderCurrentScreen(); break;
    case "mon-detail": openMonsterDetail(d.key); break;
    case "dex-go-region":
      ui.selRegion = Number(d.rid); closeModal(); showScreen("map"); break;

    // 技能学派
    case "school-tab": ui.schoolTab = d.sk; ui.skillTier = 0; renderCurrentScreen(); break;
    case "school-evo": trySchoolEvo(d.sk); break;
    case "skill-subtab": ui.skillSubTab = d.t || "skill"; renderCurrentScreen(); break;
    case "skill-tier": ui.skillTier = Number(d.t || 0); renderCurrentScreen(); break;
    case "skill-kind": ui.skillKindFilter = d.k || "all"; renderCurrentScreen(); break;
    case "skill-learn": tryUpgradeSkill(d.sk, Number(d.idx)); break;
    case "skill-slot": {
      const skId = `${d.sk}_${d.idx}`;
      for (const k of ["slot_a", "slot_b", "slot_c", "slot_d"]) if (st[k] === skId) st[k] = null;
      st[d.slot] = skId;
      saveGameNow(); SoundFX.play("ok"); renderCurrentScreen();
      break;
    }
    case "skill-unequip":
      for (const k of ["slot_a", "slot_b", "slot_c", "slot_d"]) if (st[k] === d.skid) st[k] = null;
      saveGameNow(); renderCurrentScreen();
      break;
    case "auto-equip-skills": autoEquipBestSkills(); break;
    case "upgrade-talent": {
      const sc = d.sk, idx = Number(d.idx), p = SCHOOLS[sc].passives[idx];
      const lv = st.passives[`${sc}_${idx}`] || 0, mx = p.max || 4;
      if (lv >= mx) { toast("该天赋已满级。"); break; }
      const cg = 150 + lv * 180, cq = 25 + lv * 30;
      if (st.gold < cg || (st.qi[sc] || 0) < cq) { toast(`资源不足：需金币 ${cg}、${SCHOOLS[sc].name}修为 ${cq}`); break; }
      st.gold -= cg; st.qi[sc] -= cq;
      st.passives[`${sc}_${idx}`] = lv + 1;
      saveGameNow(); SoundFX.play("magic");
      toast(`天赋铭刻成功！【${p.name}】提升至 Lv.${lv + 1}！`);
      renderCurrentScreen();
      break;
    }

    // 神兵工坊与预览
    case "equip-tab": ui.equipTab = d.t || "weapon"; ui.equipFilter = "all"; renderCurrentScreen(); break;
    case "equip-filter": ui.equipFilter = d.f || "all"; renderCurrentScreen(); break;
    case "forge-item": { const it = findItemForTab(d.tab, d.id); if (it) startForgeItem(d.tab, it); break; }
    case "equip-owned": { const it = findItemForTab(d.tab, d.id); if (it) doEquipOwned(d.tab, it); break; }
    case "weapon-awaken": { const it = findItemForTab("weapon", d.id); if (it) startWeaponAwaken(it); break; }
    case "preview-pose":
      ui.previewPose = d.p || "idle";
      ui.previewPoseUntil = d.p === "idle" ? 0 : performance.now() + 2400;
      break;
    case "toggle-mount-preview": ui.showMount = ui.showMount === false ? true : false; renderCurrentScreen(); break;

    // 灵宠与坐骑
    case "pet-subtab": ui.petSubTab = d.t || "pet"; renderCurrentScreen(); break;
    case "pet-select": ui.petSel = d.key; ui._petSelCache = null; renderCurrentScreen(); break;
    case "pet-stage-preview": ui.petPreviewStage = Number(d.s || 0); renderCurrentScreen(); break;
    case "pet-unlock": startPetUnlock(d.key); break;
    case "pet-evo": startPetEvolve(d.key); break;
    case "pet-feed": feedPet(d.key); break;
    case "pet-active":
      if (st.pets[d.key] && st.pets[d.key].owned) {
        st.active_pet = d.key; saveGameNow(); SoundFX.play("ok"); renderCurrentScreen();
        toast(`已指定【${GD.petMap[d.key].name}】为出战灵宠！`);
      }
      break;
    case "mount-unlock": startMountUnlock(Number(d.id)); break;
    case "mount-toggle": {
      const mid = Number(d.id);
      if (!st.mounts[String(mid)]) break;
      if (st.active_mount === mid) { st.active_mount = null; toast("已下鞍，改为步行姿态。"); }
      else { st.active_mount = mid; toast(`已骑乘【${GD.mountMap[String(mid)].name}】，全属性加成生效！`); }
      saveGameNow(); renderCurrentScreen();
      break;
    }

    // 主角养成与商城
    case "hero-tab": ui.heroTab = d.t || "form"; renderCurrentScreen(); break;
    case "hero-form-set": {
      const fid = Number(d.id), f = getForm(fid);
      if (heroFormUnlocked(f)) { st.hero_form = fid; saveGameNow(); SoundFX.play("ok"); renderCurrentScreen(); toast(`已切换至第 ${fid} 阶形态【${f.name}】！`); }
      break;
    }
    case "hero-use-form-art":
      st.active_skin = "default"; ui.previewSkin = null; ui.previewForm = null;
      saveGameNow(); renderCurrentScreen(); toast("已切回「本体战甲」，现在显示你的主角境界形态立绘！");
      break;
    case "alloc-pt": allocPoint(d.stat); renderCurrentScreen(); refreshTopbar(); break;
    case "alloc-mode": st.auto_alloc = d.m || "balance"; applyAutoAlloc(); saveGameNow(); renderCurrentScreen(); break;
    case "use-elixir": useElixir(d.id); break;
    case "buy-item": buyShopItem(d.kind, d.id, Number(d.q || 1)); break;

    // 试炼弹窗与代码复制
    case "trial-opt": trialAnswer(Number(d.i)); break;
    case "trial-close": closeTrialModal(); break;
    case "trial-retry": {
      const t = TRIAL;
      if (!t) break;
      const title = t.title, cfg = {cats: t.cats.slice(), count: t.need, time: t.time}, cb = t.onPass;
      closeTrialModal();
      startTrial(title, cfg, cb);
      break;
    }
    case "copy-code": copyQuestionCode(Number(d.qidx)); break;

    // 刷题修炼与模拟小测
    case "prac-exam": startExamMode(); break;
    case "prac-quit-exam": PRAC.mode = "normal"; PRAC.examDone = false; drawPracticeQ(); renderCurrentScreen(); break;
    case "prac-mode": PRAC.mode = d.m || "normal"; PRAC.examDone = false; drawPracticeQ(); renderCurrentScreen(); break;
    case "prac-cat": PRAC.catIdx = Number(d.ci); drawPracticeQ(); renderCurrentScreen(); break;
    case "prac-diff": PRAC.diff = Number(d.d); drawPracticeQ(); renderCurrentScreen(); break;
    case "prac-opt": answerPractice(Number(d.i)); break;
    case "prac-next": nextPracticeQ(); break;
    case "prac-refresh": drawPracticeQ(); renderCurrentScreen(); break;
    case "prac-reset-filter": PRAC.catIdx = -1; PRAC.diff = 0; PRAC.mode = "normal"; drawPracticeQ(); renderCurrentScreen(); break;
    case "exam-jump": {
      const i = Number(d.i);
      if (i >= 0 && i < PRAC.examList.length) { PRAC.examIdx = i; PRAC.q = PRAC.examList[i]; renderCurrentScreen(); }
      break;
    }
    case "exam-prev":
      if (PRAC.examIdx > 0) { PRAC.examIdx--; PRAC.q = PRAC.examList[PRAC.examIdx]; renderCurrentScreen(); }
      break;
    case "exam-next":
      if (PRAC.examIdx < PRAC.examList.length - 1) { PRAC.examIdx++; PRAC.q = PRAC.examList[PRAC.examIdx]; renderCurrentScreen(); }
      else finishExam();
      break;
    case "exam-finish":
      openConfirmModal("确认交卷？", "交卷后将立即批改全部 20 道题并展示每道题的详细解析。确定交卷吗？", finishExam);
      break;

    // 战斗动作与答题
    case "act-basic": chooseAction("basic"); break;
    case "act-skill": chooseAction("skill", d.slot || "a"); break;
    case "act-pet": chooseAction("pet"); break;
    case "act-potion": useBattlePotion(); break;
    case "act-swap-q": swapBattleQuestion(); break;
    case "battle-opt": battleAnswer(Number(d.i)); break;
    case "ack-wrong": ackWrongReview(); break;
    case "battle-retreat": retreatBattle(); break;
    case "battle-leave": leaveBattleScreen(); break;
    case "battle-retry": case "battle-next": {
      const rid = Number(d.rid), raw = d.stage;
      const stg = (raw === "hunt" || raw === "arena") ? raw : Number(raw);
      ui.selRegion = rid;
      startBattle(rid, stg);
      break;
    }
    default:
      console.warn("Unhandled data-act:", act);
  }
}

// ---------------- 事件委托注册 ----------------
document.addEventListener("click", (e) => {
  const target = e.target;
  if (!(target instanceof Element)) return;
  const el = target.closest("[data-act]");
  if (el) {
    if (el.disabled || el.classList.contains("disabled")) return;
    e.preventDefault();
    try {
      handleAction(el.dataset.act, el.dataset, el);
    } catch (err) {
      console.error("Action handler error:", el.dataset.act, err);
      toast("操作出现异常，已在控制台记录详情，可继续其他操作。");
    }
    return;
  }
  // 点击非试炼弹窗的遮罩空白处关闭弹窗
  if (target.classList && target.classList.contains("modal-mask") && !TRIAL) {
    closeModal();
  }
});

document.addEventListener("change", (e) => {
  const el = e.target;
  if (!(el instanceof Element)) return;
  if (el.dataset && el.dataset.file === "import-save") {
    if (el.files && el.files[0]) importSaveFile(el.files[0]);
    el.value = "";
    return;
  }
  const kind = el.dataset ? el.dataset.change : null;
  if (!kind) return;
  if (kind === "map-school") { ui.mapSchool = el.value; renderCurrentScreen(); }
  else if (kind === "equip-school") { ui.equipSchool = el.value; renderCurrentScreen(); }
  else if (kind === "preview-bg") { ui.previewBg = el.value || null; }
  else if (kind === "dex-school") { ui.arenaSchool = el.value; renderCurrentScreen(); }
});

let DEX_SEARCH_TIMER = null;
document.addEventListener("input", (e) => {
  const el = e.target;
  if (!(el instanceof Element) || !el.dataset || el.dataset.input !== "dex-search") return;
  ui.arenaSearch = el.value;
  const pos = el.selectionStart || el.value.length;
  clearTimeout(DEX_SEARCH_TIMER);
  DEX_SEARCH_TIMER = setTimeout(() => {
    if (ui.screen !== "arena" && ui.screen !== "dex") return;
    renderCurrentScreen();
    const inp = document.getElementById("dexSearchInp");
    if (inp) { inp.focus(); try { inp.setSelectionRange(pos, pos); } catch (err) {} }
  }, 180);
});

document.addEventListener("keydown", (e) => {
  const tag = (e.target && e.target.tagName) ? e.target.tagName.toUpperCase() : "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
    if (e.key === "Escape" && e.target) e.target.blur();
    return;
  }
  const k = (e.key || "").toLowerCase();

  // Esc：优先关闭普通弹窗
  if (e.key === "Escape") {
    const root = document.getElementById("modalRoot");
    if (root && root.innerHTML && !TRIAL) { closeModal(); return; }
    if (TRIAL && TRIAL.done) { closeTrialModal(); return; }
  }

  // 试炼弹窗开启时：拦截数字/ABCD 作答，并阻止战斗与刷题快捷键穿透
  if (TRIAL) {
    if (!TRIAL.answered && !TRIAL.done) {
      let idx = -1;
      if (["1", "2", "3", "4"].includes(k)) idx = Number(k) - 1;
      else if (["a", "b", "c", "d"].includes(k)) idx = ["a", "b", "c", "d"].indexOf(k);
      if (idx >= 0) { e.preventDefault(); trialAnswer(idx); }
    } else if (e.key === "Enter" || e.key === " ") {
      const nextBtn = document.querySelector('[data-act="trial-retry"]') || document.querySelector('#modalRoot [data-act="trial-close"]');
      if (nextBtn) { e.preventDefault(); nextBtn.click(); }
    }
    return;
  }

  // 战斗界面快捷键
  if (ui.screen === "battle" && CUR_B && !CUR_B.over) {
    const b = CUR_B;
    if (b.phase === "choose") {
      if (k === "q") { e.preventDefault(); chooseAction("basic"); }
      else if (k === "w") { e.preventDefault(); chooseAction("skill", "a"); }
      else if (k === "e") { e.preventDefault(); chooseAction("skill", "b"); }
      else if (k === "r") { e.preventDefault(); chooseAction("skill", "c"); }
      else if (k === "t") { e.preventDefault(); chooseAction("skill", "d"); }
      else if (k === "z") { e.preventDefault(); chooseAction("pet"); }
      else if (k === "x") { e.preventDefault(); useBattlePotion(); }
    } else if (b.phase === "answer") {
      let idx = -1;
      if (["1", "2", "3", "4"].includes(k)) idx = Number(k) - 1;
      else if (["a", "b", "c", "d"].includes(k)) idx = ["a", "b", "c", "d"].indexOf(k);
      if (idx >= 0) { e.preventDefault(); battleAnswer(idx); }
    } else if (b.phase === "wrongReview") {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); ackWrongReview(); }
    }
    return;
  }

  // 刷题修炼快捷键
  if (ui.screen === "practice" && PRAC && PRAC.q) {
    if (PRAC.mode === "exam" && !PRAC.examDone) {
      let idx = -1;
      if (["1", "2", "3", "4"].includes(k)) idx = Number(k) - 1;
      else if (["a", "b", "c", "d"].includes(k)) idx = ["a", "b", "c", "d"].indexOf(k);
      if (idx >= 0) { e.preventDefault(); answerPractice(idx); }
      else if (k === "arrowright" || e.key === "ArrowRight") { if (PRAC.examIdx < PRAC.examList.length - 1) { PRAC.examIdx++; PRAC.q = PRAC.examList[PRAC.examIdx]; renderCurrentScreen(); } }
      else if (k === "arrowleft" || e.key === "ArrowLeft") { if (PRAC.examIdx > 0) { PRAC.examIdx--; PRAC.q = PRAC.examList[PRAC.examIdx]; renderCurrentScreen(); } }
    } else if (PRAC.mode !== "exam" && !PRAC.answered) {
      let idx = -1;
      if (["1", "2", "3", "4"].includes(k)) idx = Number(k) - 1;
      else if (["a", "b", "c", "d"].includes(k)) idx = ["a", "b", "c", "d"].indexOf(k);
      if (idx >= 0) { e.preventDefault(); answerPractice(idx); }
    } else if (PRAC.mode !== "exam" && PRAC.answered && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault(); nextPracticeQ();
    }
  }
});

// ---------------- 主循环（rAF） ----------------
function stepBattleTimeline(nowS) {
  const b = CUR_B;
  if (!b || b.aborted || !b.timeline || !b.timeline.length) return;
  const due = [];
  const keep = [];
  for (const item of b.timeline) {
    if (item.at <= nowS) due.push(item);
    else keep.push(item);
  }
  if (!due.length) return;
  b.timeline = keep;
  for (const item of due) {
    try {
      if (!item.owner || (item.owner === b && !b.aborted)) item.fn();
    } catch (err) { console.error("Battle timeline callback error:", err); }
    if (!CUR_B || CUR_B !== b || b.aborted) break;
  }
}

let LAST_EXAM_SEC_TXT = "";
function masterLoop(nowMs) {
  try {
    if (TRIAL) tickTrial();

    if (ui.screen === "battle" && CUR_B) {
      stepBattleTimeline(nowMs / 1000);
      if (CUR_B && ui.screen === "battle") drawBattleCanvas(nowMs);
    }

    if (typeof PRAC !== "undefined" && PRAC && PRAC.mode === "exam" && !PRAC.examDone && ui.screen === "practice") {
      const remMs = PRAC.examDeadline - performance.now();
      const el = document.getElementById("examTimer");
      if (el) {
        const s = Math.max(0, Math.ceil(remMs / 1000));
        const txt = `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
        if (txt !== LAST_EXAM_SEC_TXT) { el.textContent = "剩余 " + txt; LAST_EXAM_SEC_TXT = txt; }
        if (remMs <= 5000) el.style.color = "#ff8fa3";
      }
      if (remMs <= 0) finishExam();
    }

    if (document.getElementById("heroStageCanvas")) drawHeroStageCanvas();
  } catch (err) {
    console.error("Master loop tick error:", err);
  }
  requestAnimationFrame(masterLoop);
}

// ---------------- 启动入口 ----------------
function boot() {
  try {
    const p = JSON.parse(localStorage.getItem(PREFS_KEY) || "{}") || {};
    prefs = Object.assign(prefs, p);
    SoundFX.enabled = prefs.sound !== false;
  } catch (e) {}

  ui.screen = "splash";
  renderSplash();
  setTimeout(() => {
    preloadKeys(heroPackKeysPreload());
    const bgs = GD.maps.slice(0, 8).map(r => r.bg);
    preloadKeys(bgs);
  }, 600);

  window.__CANG = {
    GD, BANK, CATS,
    get st() { return st; },
    set st(v) { st = v; },
    get CUR_B() { return CUR_B; },
    get TRIAL() { return TRIAL; },
    get PRAC() { return PRAC; },
    get ui() { return ui; },
    startBattle, chooseAction, battleAnswer, ackWrongReview, showScreen, renderCurrentScreen,
    startTrial, closeTrialModal, computeStats, saveGameNow, loadSavedGame, defaultState,
    trySchoolEvo, tryUpgradeSkill, startForgeItem, startPetUnlock, startPetEvolve
  };
  window.__GAME_READY__ = true;
  requestAnimationFrame(masterLoop);
}

try {
  boot();
} catch (err) {
  console.error("Boot fatal error:", err);
  const app = document.getElementById("app");
  if (app) app.innerHTML = `<div style="max-width:760px;margin:80px auto;padding:28px" class="panel frame"><h2 class="c-red serif">游戏初始化遇到问题</h2><pre class="code-block" style="margin-top:14px;white-space:pre-wrap">${esc(String(err && err.stack || err))}</pre><p class="small muted">请截图此页面反馈，或刷新页面重试。</p></div>`;
}
</script>
</body>
</html>
