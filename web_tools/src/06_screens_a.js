
// =========================================================================
// 全局 UI 状态、外壳、弹窗与页面路由
// =========================================================================
const ui = {
  screen: "splash",
  selRegion: null, mapFilter: "all", mapSchool: "",
  arenaTab: "boss", arenaRank: "", arenaSchool: "", arenaSearch: "",
  schoolTab: "fire", skillSubTab: "skill", skillTier: 0, skillKindFilter: "all",
  equipTab: "weapon", equipSel: {}, equipFilter: "all",
  petSubTab: "pet", petSel: "fire", mountSel: 1,
  heroTab: "form", shopCat: "all",
  previewPose: "idle", previewPoseUntil: 0, previewBg: null
};

function schoolColor(sk) { return (SCHOOLS[sk] && SCHOOLS[sk].color) || "#e8c77b"; }
function schoolLight(sk) { return (SCHOOLS[sk] && SCHOOLS[sk].light) || "#f8e6b8"; }
function schoolShort(sk) { return SCHOOLS_CN[sk] || (SCHOOLS[sk] ? SCHOOLS[sk].name.slice(0, 1) : sk); }
function schoolChipHtml(sk, extra) {
  const si = SCHOOLS[sk]; if (!si) return "";
  return `<span class="chip" style="border-color:${si.color}55;color:${si.light};background:${si.color}18">${esc(si.name)}${extra ? " · " + esc(extra) : ""}</span>`;
}

function topResInnerHtml() {
  return `
    <span class="res-chip"><b class="c-gold">Lv.${st.level}</b><span class="muted">${esc(st.name)}</span></span>
    <span class="res-chip" title="金币"><span class="dot dot-gold"></span><b>${fmt(st.gold)}</b></span>
    <span class="res-chip" title="神魂晶石（宠物进化、坐骑驯服、觉醒必备）"><span class="dot dot-crys"></span><b>${fmt(st.crystals)}</b></span>
    <span class="res-chip" title="生命药水（点击可去商城购买）" style="cursor:pointer" data-act="nav" data-s="shop"><span class="dot dot-pot"></span><b>${st.potions}</b></span>
    <span class="res-chip" title="累计答对 / 总作答" ><span class="dot dot-violet"></span><span>${fmt(st.total_correct)}</span><span class="muted tiny">对</span></span>`;
}

function topbarHtml(showNav) {
  const navItems = [
    ["map", "❖", "世界地图"], ["arena", "♛", "Boss圣殿"], ["skills", "✧", "技能学派"],
    ["equip", "⚔", "神兵工坊"], ["pets", "❂", "灵宠坐骑"], ["hero", "✵", "主角养成"],
    ["practice", "✎", "刷题修炼"], ["shop", "⚖", "补给商城"], ["dex", "◈", "图鉴战绩"]
  ];
  return `<div class="topbar">
    <div class="topbar-in">
      <div class="brand gold-grad" data-act="nav" data-s="map">✦ 苍灵神域</div>
      ${showNav ? `<div class="row" id="topResBar" style="gap:6px">${topResInnerHtml()}</div>` : ""}
      <div class="grow"></div>
      <div class="row" style="gap:6px">
        <button class="btn btn-xs btn-ghost" data-act="toggle-sound">${SoundFX.enabled ? "音效 开" : "音效 关"}</button>
        ${showNav
          ? `<button class="btn btn-xs btn-ghost" data-act="save-now">存档</button>
             <button class="btn btn-xs btn-ghost" data-act="open-saves">设置</button>`
          : `<button class="btn btn-xs btn-gold" data-act="battle-retreat">${CUR_B && CUR_B.over ? "结算返回" : "撤退返回地图"}</button>`}
      </div>
    </div>
    ${showNav ? `<div class="nav">${navItems.map(([k, g, lbl]) =>
      `<button class="nav-btn ${ui.screen === k ? "active" : ""}" data-act="nav" data-s="${k}"><span class="glyph">${g}</span>${lbl}</button>`).join("")}</div>` : ""}
  </div>`;
}
function refreshTopbar() {
  const el = document.getElementById("topResBar");
  if (el) el.innerHTML = topResInnerHtml();
}

function renderCurrentScreen() {
  document.body.classList.toggle("in-battle", ui.screen === "battle");
  const app = document.getElementById("app");
  ui.previewSkin = null; ui.previewWeapon = null; ui.previewForm = null;
  if (ui.screen === "splash") { renderSplash(); return; }
  if (ui.screen === "battle") { renderBattleScreen(); return; }
  let html = "";
  if (ui.screen === "map") html = renderMap();
  else if (ui.screen === "arena") html = renderArena();
  else if (ui.screen === "skills") html = renderSkills();
  else if (ui.screen === "equip") html = renderEquip();
  else if (ui.screen === "pets") html = renderPets();
  else if (ui.screen === "hero") html = renderHero();
  else if (ui.screen === "practice") html = renderPractice();
  else if (ui.screen === "shop") html = renderShop();
  else if (ui.screen === "dex") html = renderDexStats();
  else html = renderMap();
  if (ui.screen === "practice" && typeof PRAC !== "undefined" && !PRAC.q) drawPracticeQ();
  app.innerHTML = topbarHtml(true) + `<div class="wrap">${html}</div>`;
}
function showScreen(name) {
  ui.screen = name;
  renderCurrentScreen();
  window.scrollTo(0, 0);
}

// ---------------- 弹窗管理 ----------------
let PENDING_CONFIRM = null;
function openModal(innerHtml) {
  document.getElementById("modalRoot").innerHTML = `<div class="modal-mask"><div class="modal-box panel frame">${innerHtml}</div></div>`;
}
function closeModal() {
  document.getElementById("modalRoot").innerHTML = "";
  PENDING_CONFIRM = null;
}
function openConfirmModal(title, text, cb) {
  PENDING_CONFIRM = cb;
  openModal(`<div>
    <h3 class="serif gold-grad" style="font-size:22px">${esc(title)}</h3>
    <p style="margin:16px 0;line-height:1.7;color:#e6ecf7">${esc(text)}</p>
    <div class="row" style="justify-content:flex-end"><button class="btn" data-act="modal-close">取消</button><button class="btn btn-gold" data-act="confirm-yes">确认</button></div>
  </div>`);
}
function showListToastModal(title, lines) {
  openModal(`<div><div class="row between"><h3 class="serif c-gold">${esc(title)}</h3><button class="modal-close" data-act="modal-close">关闭</button></div>
    <div style="margin-top:12px;line-height:1.8;font-size:14px">${lines.map(l => `<div>· ${esc(l)}</div>`).join("")}</div>
    <div class="row" style="justify-content:flex-end;margin-top:16px"><button class="btn btn-gold" data-act="modal-close">知道了</button></div></div>`);
}

// =========================================================================
// 一、开场作者署名页
// =========================================================================
function renderSplash() {
  const bgKey = (GD.mapMap["8"] && GD.mapMap["8"].bg) || (GD.maps[10] && GD.maps[10].bg);
  const heroShow = (GD.forms[0].art.idle1) || (GD.forms[0].art.idle) || (GD.forms[0].art.show) || "hero1_idle1";
  const saved = hasSavedGame();
  const app = document.getElementById("app");
  app.innerHTML = `<div class="splash">
    <div class="splash-bg" style="background-image:url('assets/${bgKey}.webp')"></div>
    <div class="splash-veil"></div>
    <div class="splash-in">
      <div>
        <div class="author-badge">✦ 作者：张致远 ✦</div>
        <h1 class="gold-grad" style="font-size:74px;line-height:1.15;margin-top:22px;letter-spacing:.14em;text-shadow:0 10px 40px rgba(0,0,0,.4)">苍灵神域</h1>
        <div class="serif" style="font-size:30px;color:#f3dfb2;letter-spacing:.32em;margin-top:6px;font-weight:700">试炼编年史</div>
        <p class="muted" style="margin-top:18px;line-height:1.85;font-size:14.5px;max-width:560px">
          以题悟道，以战证道。回答 <b class="c-gold">Python 二级真题</b> 驱动角色出招、召唤神祇与灵宠；
          深入 <b class="c-gold">十大学派</b> 完成神格进化，锻造传说神兵与时装，契约进化四阶灵宠与神兽坐骑，踏足 48 片绝美秘境，挑战 140 种位阶怪物与 17 位领主真身。
        </p>
        <div class="row" style="margin-top:16px;gap:7px">
          <span class="chip">56,423 道三段式精讲题库</span>
          <span class="chip">400 战技 · 80 天赋</span>
          <span class="chip">十系进化克制</span>
          <span class="chip">神格 / 藤蔓 / 海洋 / 岩浆 / 阿波罗 / 路西法</span>
        </div>

        <div class="panel frame" style="margin-top:26px;padding:20px 22px;max-width:560px">
          <label class="small c-gold serif">试炼者名号（可修改）</label>
          <div class="row" style="margin-top:8px">
            <input class="inp grow" id="splashName" maxlength="12" value="${esc(saved && st ? st.name : "致远")}" placeholder="输入你的名字" style="font-size:16px">
            ${saved ? `<button class="btn btn-gold btn-lg" data-act="continue-game">继续试炼</button>` : `<button class="btn btn-gold btn-lg" data-act="new-game">踏入神域 · 开始试炼</button>`}
          </div>
          ${saved ? `<div class="row" style="margin-top:10px;justify-content:space-between">
            <span class="small muted">检测到本地试炼存档</span>
            <button class="btn btn-sm btn-ghost" data-act="new-game">开启新档（覆盖本地存档）</button></div>` : ""}
          <div class="tiny muted" style="margin-top:12px;line-height:1.6">免登录 · 存档保存在当前浏览器本地，可在「设置」中导出/导入 JSON 跨设备备份。答错的题会进入错题本并附【解析+知识点+配套代码】。</div>
        </div>
        <div class="tiny muted" style="margin-top:20px">原创设计 &amp; 开发：<b class="c-gold">张致远</b> ｜ <a href="https://github.com/zzyisshen/cangling-python-rpg" target="_blank" rel="noopener">GitHub 开源仓库 ↗</a></div>
      </div>
      <div class="splash-hero-art">
        <div style="position:relative;display:inline-block">
          <div style="position:absolute;left:50%;bottom:6px;transform:translateX(-50%);width:74%;height:52px;background:radial-gradient(ellipse,rgba(0,0,0,.78) 0%,rgba(18,30,52,.6) 40%,rgba(232,199,123,.18) 62%,transparent 76%);border-radius:50%;z-index:0;pointer-events:none"></div>
          ${imgHtml(heroShow, "", 'style="margin:0 auto;display:block"')}
        </div>
      </div>
    </div>
  </div>`;
}

// =========================================================================
// 二、世界地图（48 片秘境 + 17 领主领域在 Boss 圣殿）
// =========================================================================
function findRegionById(rid) { return GD.mapMap[String(rid)] || GD.arenaMap[String(rid)]; }
function regionProgress(rg) {
  if (rg.is_arena) return (st.boss_clears && st.boss_clears[rg.arena_mon]) || (st.cleared.includes(rg.id + "-3") ? 1 : 0);
  return [1, 2, 3].filter(s => st.cleared.includes(`${rg.id}-${s}`)).length;
}

function recommendedStage() {
  for (const rg of GD.maps) {
    if (!regionUnlocked(rg)) continue;
    for (const s of [1, 2, 3]) {
      if (!st.cleared.includes(`${rg.id}-${s}`)) return {rg, stage: s};
    }
  }
  // 全部推完则去最高解锁地图猎场
  const lastUnlocked = GD.maps.filter(r => regionUnlocked(r)).pop() || GD.maps[0];
  return {rg: lastUnlocked, stage: "hunt"};
}

function renderMap() {
  if (ui.selRegion == null) {
    const rec = recommendedStage();
    ui.selRegion = rec.rg.id;
  }
  let rg = findRegionById(ui.selRegion);
  if (!rg || rg.is_arena) { rg = GD.maps[0]; ui.selRegion = rg.id; }
  const unlocked = regionUnlocked(rg);
  const rec = recommendedStage();

  // 选中的区域大图横幅
  const schoolBadges = (rg.schools || []).map(s => schoolChipHtml(s)).join(" ");
  const rankBadges = (rg.ranks || []).map(rk => {
    const info = RANKS[rk];
    return info ? `<span class="chip" style="border-color:${info.color}66;color:${info.color}">${esc(info.name)}</span>` : "";
  }).join(" ");

  const stageDefs = [
    {s: 1, t: "第 1 关 · 巡猎探索", d: "低阶魔物出没，适合积累修为、金币与学派熟练度"},
    {s: 2, t: "第 2 关 · 强敌讨伐", d: "中坚精英聚集，经验与残卷掉落显著提升"},
    {s: 3, t: "第 3 关 · 领主决战", d: "迎战镇关领主 Boss！通关可解锁下一片秘境地图"}
  ];
  const poolMons = (rg.pool || []).map(k => GD.monsterMap[k]).filter(Boolean);
  const stageCards = stageDefs.map(sd => {
    const clr = st.cleared.includes(`${rg.id}-${sd.s}`);
    return `<div class="card ${clr ? "" : ""}" style="padding:14px;border-color:${clr ? "rgba(140,232,178,.4)" : "rgba(232,199,123,.28)"}">
      <div class="row between">
        <span class="serif c-gold" style="font-size:16.5px">${sd.t}</span>
        <span class="chip" style="${clr ? "color:#8ce8b2;border-color:rgba(140,232,178,.4)" : ""}">${clr ? "✓ 已通关" : "未通关"}</span>
      </div>
      <p class="small muted" style="margin:8px 0;line-height:1.5">${sd.d}</p>
      <div class="row" style="gap:5px;margin-bottom:10px">
        ${poolMons.slice(0, 5).map(m => `<div class="thumb-wrap contain" title="${esc(m.name)}（${(RANKS[m.rank]||{}).name || m.rank}）" style="width:52px;height:52px;margin:0;border-radius:8px;background:rgba(10,18,32,.9);border:1px solid ${(RANKS[m.rank]||{}).color || "#666"}55">${monThumbHtml(m, "", "")}</div>`).join("")}
      </div>
      <button class="btn ${sd.s === 3 ? "btn-gold" : ""}" style="width:100%" data-act="start-stage" data-rid="${rg.id}" data-stage="${sd.s}" ${!unlocked ? "disabled" : ""}>进入第 ${sd.s} 关</button>
    </div>`;
  }).join("") + `
    <div class="card" style="padding:14px;border-color:rgba(138,208,255,.3)">
      <div class="row between"><span class="serif c-blue" style="font-size:16.5px">野外猎场 · 无限历练</span><span class="chip">自由刷</span></div>
      <p class="small muted" style="margin:8px 0;line-height:1.5">本地图魔物随机遭遇，经验与金币掉落稳定，适合刷修为、攒金币锻造神装、给灵宠升级涨亲密。</p>
      <div class="row" style="gap:5px;margin-bottom:10px">${poolMons.slice(0, 5).map(m => `<div class="thumb-wrap contain" title="${esc(m.name)}" style="width:52px;height:52px;margin:0;border-radius:8px;background:rgba(10,18,32,.9)">${monThumbHtml(m)}</div>`).join("")}</div>
      <button class="btn btn-green" style="width:100%" data-act="start-stage" data-rid="${rg.id}" data-stage="hunt" ${!unlocked ? "disabled" : ""}>进入野外猎场</button>
    </div>`;

  // 地图卡片网格过滤
  let list = GD.maps.slice();
  if (ui.mapFilter === "open") list = list.filter(r => regionUnlocked(r));
  else if (ui.mapFilter === "todo") list = list.filter(r => regionUnlocked(r) && regionProgress(r) < 3);
  else if (ui.mapFilter === "clear") list = list.filter(r => regionProgress(r) === 3);
  else if (ui.mapFilter === "lock") list = list.filter(r => !regionUnlocked(r));
  if (ui.mapSchool) list = list.filter(r => (r.schools || []).includes(ui.mapSchool) || r.shard_school === ui.mapSchool);

  const mapCards = list.map(r => {
    const u = regionUnlocked(r), prog = regionProgress(r);
    return `<div class="card clickable ${u ? "" : "locked"} ${ui.selRegion === r.id ? "selected" : ""}" data-act="select-region" data-rid="${r.id}">
      <div class="thumb-wrap" style="height:126px;margin:-4px -4px 10px">
        ${imgHtml(r.card || r.bg)}
        <div class="thumb-overlay"></div>
        <div style="position:absolute;left:10px;bottom:8px;right:10px;display:flex;justify-content:space-between;align-items:center">
          <span class="serif" style="font-size:16px;color:#fff4d2;text-shadow:0 2px 8px rgba(0,0,0,.9)">${esc(r.name)}</span>
          <span class="chip" style="background:rgba(10,16,28,.82)">Lv.${r.rec_lv}</span>
        </div>
        ${!u ? `<div style="position:absolute;top:8px;right:8px;background:rgba(10,16,28,.85);border:1px solid rgba(232,199,123,.4);border-radius:6px;padding:2px 8px;font-size:11px;color:#ffd25e">未解锁</div>` : ""}
      </div>
      <div class="row between small">
        <span>${(r.schools || []).map(s => `<span style="color:${schoolLight(s)};margin-right:4px">${esc(schoolShort(s))}</span>`).join("")}</span>
        <span class="c-gold">${"✦".repeat(prog)}<span style="opacity:.25">${"✦".repeat(Math.max(0, 3 - prog))}</span></span>
      </div>
      <div class="tiny muted" style="margin-top:4px">${u ? `已通关 ${prog}/3 关` : `需 Lv.${r.rec_lv} + 前序领主通关`} · ${esc((r.en_name || "").slice(0, 20))}</div>
    </div>`;
  }).join("");

  return `
    <div class="row between">
      <div>
        <h2 class="gold-grad" style="font-size:26px">世界地图 · 苍灵大陆巡礼</h2>
        <div class="small muted" style="margin-top:4px">48 片绝美秘境依次开放，每一区域拥有专属地貌原画、属性魔物与领主；已解锁 <b class="c-gold">${GD.maps.filter(r => regionUnlocked(r)).length}</b> / 48。</div>
      </div>
      <button class="btn btn-gold btn-lg" data-act="go-recommended">⚔ 挑战当前主线推荐：${esc(rec.rg.name.slice(0, 8))}·第${rec.stage === "hunt" ? "猎" : rec.stage}关</button>
    </div>

    <div class="panel frame" style="margin-top:14px;overflow:hidden">
      <div style="position:relative;min-height:210px;background-image:linear-gradient(90deg,rgba(9,15,28,.92) 0%,rgba(9,15,28,.68) 48%,rgba(9,15,28,.28) 100%),url('assets/${rg.bg}.webp');background-size:cover;background-position:center;padding:22px 24px">
        <div class="row" style="gap:8px"><span class="chip">秘境 #${String(rg.orderIdx + 1).padStart(2, "0")}</span><span class="chip">推荐等级 Lv.${rg.rec_lv}</span><span class="chip">${esc(rg.en_name || "")}</span></div>
        <h3 class="gold-grad" style="font-size:34px;margin-top:10px">${esc(rg.name)}</h3>
        <p style="max-width:600px;color:#e8ecf5;font-size:14px;line-height:1.7;margin:10px 0 12px">${esc(rg.desc || rg.poem || rg.theme || "")}</p>
        <div class="row" style="gap:6px">${schoolBadges}${rankBadges}<span class="chip">掉落学派：${esc(SCHOOLS[rg.shard_school] ? SCHOOLS[rg.shard_school].name : "")}残卷</span></div>
      </div>
      <div style="padding:16px 18px 18px">
        ${!unlocked ? `<div class="card" style="margin-bottom:14px;border-color:rgba(255,143,163,.4)">
          <div class="serif c-red" style="margin-bottom:4px">该区域尚未解锁，达成以下条件后自动开启：</div>
          ${condHtml(regionUnlockChecks(rg))}
          ${rg.prevId ? `<button class="btn btn-sm btn-gold" data-act="select-region" data-rid="${rg.prevId}">前往前序区域【${esc((findRegionById(rg.prevId) || {}).name || "")}】</button>` : ""}
        </div>` : ""}
        <div class="grid-auto">${stageCards}</div>
      </div>
    </div>

    <div class="row between" style="margin-top:20px;flex-wrap:wrap;gap:10px">
      <h3 class="serif c-gold" style="font-size:19px">秘境星图（点击卡片查看详情与关卡）</h3>
      <div class="row" style="gap:8px">
        <select class="inp" data-change="map-school" style="padding:6px 10px;font-size:12.5px">
          <option value="" ${ui.mapSchool === "" ? "selected" : ""}>全部元素属性</option>
          ${SCHOOL_ORDER.map(sk => `<option value="${sk}" ${ui.mapSchool === sk ? "selected" : ""}>${esc(SCHOOLS[sk].name)}</option>`).join("")}
        </select>
      </div>
    </div>
    <div class="tabs">
      ${[["all", "全部 (48)"], ["open", "可挑战"], ["todo", "未通关完"], ["clear", "已全通关"], ["lock", "未解锁"]].map(([k, lbl]) =>
        `<button class="tab-btn ${ui.mapFilter === k ? "active" : ""}" data-act="map-filter" data-f="${k}">${lbl}</button>`).join("")}
    </div>
    <div class="grid-auto">${mapCards || '<div class="muted">当前筛选无地图。</div>'}</div>`;
}

// =========================================================================
// 三、Boss 圣殿（17 专属领域）与 140 怪物图鉴页
// =========================================================================
function bossBannerArtHtml(rg, height) {
  const mon = GD.monsterMap[rg.arena_mon || rg.boss];
  const h = height || 205;
  return `<div style="position:relative;height:${h}px;border-radius:9px;overflow:hidden;margin-bottom:11px;background:#0b1424;border:1px solid rgba(232,199,123,.25)">
    <div style="position:absolute;inset:0;background-image:url('assets/${rg.card || rg.bg}.webp');background-size:cover;background-position:center;opacity:.72"></div>
    <div style="position:absolute;inset:0;background:radial-gradient(circle at 50% 62%,rgba(255,210,110,.14),rgba(8,14,25,.78) 78%)"></div>
    <img src="assets/${mon ? (mon.art) : rg.bg}.webp" style="position:absolute;left:50%;bottom:0;transform:translateX(-50%);height:${h - 8}px;max-width:94%;object-fit:contain;filter:drop-shadow(0 8px 20px rgba(0,0,0,.75))" loading="lazy">
    ${mon && mon.rank ? `<span class="chip" style="position:absolute;top:8px;left:8px;border-color:${(RANKS[mon.rank]||{}).color};color:${(RANKS[mon.rank]||{}).color};background:rgba(10,16,28,.88)">${esc((RANKS[mon.rank]||{}).name || mon.rank)}</span>` : ""}
  </div>`;
}

function renderArena() {
  if (ui.arenaTab === "dex") {
    return renderMonsterDexHtml(true);
  }
  const arenas = GD.arenas;
  const clearedN = arenas.filter(r => regionUnlocked(r) && ((st.boss_clears && st.boss_clears[r.arena_mon]) || st.cleared.includes(r.id + "-3"))).length;
  const cards = arenas.map(r => {
    const u = regionUnlocked(r), mon = GD.monsterMap[r.arena_mon || r.boss];
    const kills = (st.boss_clears && st.boss_clears[r.arena_mon]) || 0;
    return `<div class="card ${u ? "" : "locked"}" style="padding:13px">
      ${bossBannerArtHtml(r, 205)}
      <div class="row between">
        <span class="serif c-gold" style="font-size:16px">${esc(mon ? mon.name : r.name)}</span>
        <span class="small muted">Lv.${r.rec_lv}</span>
      </div>
      <div class="tiny muted" style="margin-top:2px">${esc(r.name)}</div>
      <div class="row" style="gap:5px;margin:8px 0">
        ${schoolChipHtml(mon ? mon.school : r.shard_school)}
        ${mon && mon.p2Art ? '<span class="chip" style="color:#f2a6ff;border-color:rgba(210,120,255,.4)">二阶真身</span>' : '<span class="chip">半血狂暴</span>'}
        ${kills ? `<span class="chip c-green">已讨伐 ×${kills}</span>` : ""}
      </div>
      ${u ? `<button class="btn btn-gold" style="width:100%" data-act="start-arena" data-rid="${r.id}">⚔ 挑战领主领域</button>`
          : `${condHtml([condListLevel(r.rec_lv)])}
             <button class="btn btn-sm" style="width:100%" data-act="start-arena" data-rid="${r.id}" disabled>等级达到 Lv.${r.rec_lv} 解锁</button>`}
    </div>`;
  }).join("");

  return `
    <div class="row between">
      <div>
        <h2 class="gold-grad" style="font-size:26px">Boss 圣殿 · 十七领主试炼领域</h2>
        <div class="small muted" style="margin-top:4px">独立于主线推图的 17 位专属 Boss：十系学派神尊与七大位阶灭世魔神。通关必掉神魂晶石与高阶秘宝（灭世/半神领域掉 2 件）！</div>
      </div>
      <div class="chip" style="font-size:13px;padding:6px 14px">已击败领域领主：${clearedN} / 17</div>
    </div>
    <div class="tabs">
      <button class="tab-btn ${ui.arenaTab === "boss" ? "active" : ""}" data-act="arena-tab" data-t="boss">领主试炼领域（17）</button>
      <button class="tab-btn" data-act="nav" data-s="dex">前往完整怪物图鉴（140）</button>
    </div>
    <div class="row" style="gap:7px;margin-bottom:12px">
      ${RANK_ORDER.map(rk => `<span class="chip" style="color:${RANKS[rk].color};border-color:${RANKS[rk].color}55">${esc(RANKS[rk].name)}（血量×${RANKS[rk].hp_m}）</span>`).join("")}
    </div>
    <div class="grid-auto">${cards}</div>`;
}
function condListLevel(lv) { return [`人物等级 ≥ ${lv}（当前 ${st.level}）`, st.level >= lv]; }

function renderMonsterDexHtml(inArenaTab) {
  let mons = GD.monsters.slice();
  if (ui.arenaRank) mons = mons.filter(m => m.rank === ui.arenaRank);
  if (ui.arenaSchool) mons = mons.filter(m => m.school === ui.arenaSchool);
  if (ui.arenaSearch.trim()) {
    const kw = ui.arenaSearch.trim().toLowerCase();
    mons = mons.filter(m => (m.name || "").toLowerCase().includes(kw) || (m.key || "").toLowerCase().includes(kw));
  }
  const cards = mons.map(m => {
    const rk = RANKS[m.rank] || RANKS.C;
    return `<div class="card clickable" data-act="mon-detail" data-key="${m.key}" style="padding:12px">
      <div style="height:145px;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle at 50% 55%,${schoolColor(m.school)}26,rgba(10,16,28,.9) 72%);border-radius:8px;margin-bottom:9px;border:1px solid ${schoolColor(m.school)}30">
        ${imgHtml(m.art, "", 'style="max-height:136px;max-width:92%;object-fit:contain"')}
      </div>
      <div class="row between"><span class="serif" style="font-size:14.5px;color:#ffe8b3">${esc(m.name)}</span><span class="chip" style="border-color:${rk.color}66;color:${rk.color};padding:1px 7px;font-size:10.5px">${esc(rk.name)}</span></div>
      <div class="row" style="gap:5px;margin-top:6px">${schoolChipHtml(m.school)}${m.p2Art ? '<span class="tiny c-violet">◆ 二阶真身</span>' : ""}</div>
      <div class="tiny muted" style="margin-top:6px">HP ${m.hp} · 攻 ${m.atk} · 防 ${m.df}</div>
    </div>`;
  }).join("");

  return `
    <div class="row between">
      <div>
        <h2 class="gold-grad" style="font-size:25px">${inArenaTab ? "怪物图鉴 · 苍灵万妖录" : "图鉴战绩 · 万妖录与试炼生涯"}</h2>
        <div class="small muted" style="margin-top:4px">收录 <b class="c-gold">140</b> 种怪物与领主原画档案，从普通 D/C/B/A、鬼级、半神级到灭世级一应俱全。点击卡片查看立绘细节、二阶形态与招式。</div>
      </div>
    </div>
    ${inArenaTab ? `<div class="tabs"><button class="tab-btn" data-act="arena-tab" data-t="boss">← 返回领主试炼领域</button><button class="tab-btn active">怪物图鉴（140）</button></div>` : ""}
    <div class="tabs">
      <button class="tab-btn ${ui.arenaRank === "" ? "active" : ""}" data-act="dex-rank" data-rk="">全部位阶</button>
      ${RANK_ORDER.map(rk => `<button class="tab-btn ${ui.arenaRank === rk ? "active" : ""}" data-act="dex-rank" data-rk="${rk}" style="${ui.arenaRank === rk ? "background:" + RANKS[rk].color : ""}">${esc(RANKS[rk].name)} (${GD.monsters.filter(m => m.rank === rk).length})</button>`).join("")}
    </div>
    <div class="row between" style="margin-bottom:12px;gap:10px">
      <select class="inp" data-change="dex-school" style="padding:6px 10px;font-size:12.5px">
        <option value="" ${ui.arenaSchool === "" ? "selected" : ""}>全部属性学派</option>
        ${SCHOOL_ORDER.map(sk => `<option value="${sk}" ${ui.arenaSchool === sk ? "selected" : ""}>${esc(SCHOOLS[sk].name)}</option>`).join("")}
      </select>
      <input class="inp" id="dexSearchInp" data-input="dex-search" value="${esc(ui.arenaSearch)}" placeholder="搜索怪物名字或代号…" style="width:240px;padding:6px 12px;font-size:12.5px">
      <span class="small muted">当前显示 ${mons.length} 种</span>
    </div>
    <div class="grid-auto-sm">${cards}</div>`;
}

function openMonsterDetail(key) {
  const m = GD.monsterMap[key];
  if (!m) return;
  const rk = RANKS[m.rank] || RANKS.C, si = SCHOOLS[m.school] || SCHOOLS.fire;
  const regions = GD.maps.filter(r => (r.pool || []).includes(m.key) || r.boss === m.key);
  const p2 = m.p2Art ? `<div class="card" style="text-align:center;padding:12px"><div class="small c-violet serif" style="margin-bottom:6px">二阶真身形态</div>${imgHtml(m.p2Art, "", 'style="max-height:230px;max-width:100%;object-fit:contain"')}<div class="small muted" style="margin-top:4px">${esc(m.nameP2 || m.name + "·真身")}（半血触发）</div></div>` : "";
  openModal(`
    <button class="modal-close" data-act="modal-close">关闭</button>
    <div class="grid-2" style="${m.p2Art ? "grid-template-columns:1fr 1fr 1fr" : "grid-template-columns:1.1fr 1fr"};margin-top:10px">
      <div class="card" style="text-align:center;padding:12px;background:radial-gradient(circle at 50% 50%,${si.color}28,rgba(10,16,28,.92))">
        ${imgHtml(m.art, "", 'style="max-height:245px;max-width:100%;object-fit:contain"')}
      </div>
      ${p2}
      <div style="${m.p2Art ? "grid-column:1/-1" : ""}">
        <h3 class="serif gold-grad" style="font-size:26px">${esc(m.name)}</h3>
        <div class="row" style="margin:10px 0;gap:6px"><span class="chip" style="color:${rk.color};border-color:${rk.color}">${esc(rk.name)}</span>${schoolChipHtml(m.school)}</div>
        <table class="tbl">
          <tr><td class="muted">基础生命</td><td>${m.hp}</td><td class="muted">攻击力</td><td>${m.atk}</td></tr>
          <tr><td class="muted">防御力</td><td>${m.df}</td><td class="muted">经验 / 金币基础</td><td>${m.exp} / ${m.gold}</td></tr>
        </table>
        <div style="margin-top:12px" class="small c-gold serif">专属招式</div>
        <div class="row" style="margin-top:6px;gap:6px">${(m.moves || []).map(mv => `<span class="chip">${esc(typeof mv === "string" ? mv : String(mv[0]))}</span>`).join("")}</div>
        <div class="small muted" style="margin-top:12px;line-height:1.65">克制提示：${strongAgainstText(m.school)}系攻击可对其造成 <b class="c-green">1.38 倍</b>克制伤害。位阶越高的魔物狂暴后攻击越强，注意保留护盾与控制技能。</div>
        ${regions.length ? `<div class="small muted" style="margin-top:10px">出没地图：${regions.map(r => esc(r.name)).join("、")}</div>
          <button class="btn btn-gold" style="margin-top:12px" data-act="dex-go-region" data-rid="${regions[0].id}">前往【${esc(regions[0].name)}】地图讨伐</button>` : ""}
      </div>
    </div>`);
}

// =========================================================================
// 四、技能学派（10 系 × 40 战技 + 神格进化 + 8 天赋铭刻）
// =========================================================================
const TIER_NAMES = ["初境 · 筑基启蒙", "中境 · 登堂入室", "高境 · 炉火纯青", "神境 · 超凡入圣"];

function schoolEvoChecks(sc) {
  const sinfo = SCHOOLS[sc], n = sinfo.evoNeed || {};
  return {
    n,
    checks: [
      [`人物等级 ≥ ${n.level}（当前 ${st.level}）`, st.level >= (n.level || 1)],
      [`${sinfo.name}修为 ≥ ${n.qi}（当前 ${st.qi[sc] || 0}）`, (st.qi[sc] || 0) >= (n.qi || 0)],
      [`累计答对 ≥ ${n.correct} 题（当前 ${st.total_correct}）`, st.total_correct >= (n.correct || 0)]
    ]
  };
}

function trySchoolEvo(sc) {
  const sinfo = SCHOOLS[sc];
  if (st.school_evo[sc]) { toast("该学派已完成神格进化！"); return; }
  const {checks, n} = schoolEvoChecks(sc);
  const unmet = checks.filter(c => !c[1]).map(c => c[0]);
  if (unmet.length) { showListToastModal("神格进化条件尚未满足", unmet.concat(["提示：多去该学派对应的分类刷题可快速增长学派修为与累计答对数！"])); return; }
  startTrial(`${sinfo.name}神格觉醒 · ${sinfo.evoName}试炼`, {cats: sinfo.categories, count: n.trial, time: n.time}, () => {
    st.school_evo[sc] = true;
    st.crystals += 3; st.crystal_total += 3;
    st.evo_trials_won = (st.evo_trials_won || 0) + 1;
    saveGameNow();
    SoundFX.play("win");
    toast(`✦ 神格觉醒成功！${sinfo.name}进化为【${sinfo.evoName}】！\n所有主动技能解锁「神阶 Lv.4」神名与终极威力，学派加成生效，另赠神魂晶石 +3！`, 6500);
    renderCurrentScreen();
  });
}

function tryUpgradeSkill(sc, idx) {
  const sinfo = SCHOOLS[sc], skId = `${sc}_${idx}`, curLv = st.skills[skId] || 0;
  const maxLv = st.school_evo[sc] ? 4 : 3;
  if (curLv >= maxLv) { toast("该技能已达当前神格下的最高境界！完成学派神格进化可冲击神阶 Lv.4。"); return; }
  const target = curLv + 1;
  const {checks, u} = skillUnlockChecks(sc, idx, target);
  const unmet = checks.filter(c => !c[1]).map(c => c[0]);
  if (unmet.length) { showListToastModal("战技突破条件尚未满足", unmet.concat([`提示：多做【${sinfo.categories.join(" / ")}】题目可提升对应学派修为与分类答题数！`])); return; }

  const onPass = () => {
    if (st.gold < u.gold) { toast("试炼虽过，但金币不足支付领悟费，请先积攒金币。"); return; }
    st.gold -= u.gold;
    st.skills[skId] = target;
    const slots = ["slot_a", "slot_b", "slot_c", "slot_d"];
    if (!slots.some(k => st[k] === skId)) {
      const empty = slots.find(k => !st[k]);
      if (empty) st[empty] = skId;
    }
    saveGameNow();
    SoundFX.play("win");
    toast(`✦ 领悟成功！习得【${schoolSkillName(sc, idx, target)}】（${target >= 4 ? "神阶 Lv.4" : "Lv." + target}）！${slots.some(k => st[k] === skId) ? "已自动装配出战槽位。" : ""}`, 4800);
    renderCurrentScreen();
    refreshTopbar();
  };
  if (u.trial > 0) {
    startTrial(`${sinfo.name}战技试炼 · ${schoolSkillName(sc, idx, 1)}`, {cats: sinfo.categories, count: u.trial, time: u.trial_time}, onPass);
  } else {
    openConfirmModal("领悟战技", `条件已满足！支付 ${u.gold} 金币直接领悟【${schoolSkillName(sc, idx, target)}】？`, onPass);
  }
}

function renderSkills() {
  const sc = SCHOOL_ORDER.includes(ui.schoolTab) ? ui.schoolTab : "fire";
  ui.schoolTab = sc;
  const si = SCHOOLS[sc];
  const evoDone = !!st.school_evo[sc];

  const schTabs = SCHOOL_ORDER.map(k => {
    const s2 = SCHOOLS[k], active = k === sc, evo = !!st.school_evo[k];
    return `<button class="tab-btn" data-act="school-tab" data-sk="${k}" style="${active ? `background:linear-gradient(180deg,${s2.color},${s2.dark || s2.color});color:#fff8e6;border-color:${s2.light};box-shadow:0 0 16px ${s2.color}55` : `border-color:${s2.color}55;color:${s2.light}`}">
      ${esc(s2.short || s2.name)} ${evo ? "✦" : ""}</button>`;
  }).join("");

  const {checks: evoCk} = schoolEvoChecks(sc);
  const evoPanel = evoDone
    ? `<div class="card" style="border-color:${si.color};background:linear-gradient(180deg,${si.color}26,rgba(20,30,50,.9))">
        <div class="row between"><span class="serif" style="font-size:21px;color:${si.light}">✦ 神格已觉醒 · ${esc(si.evoName)}</span><span class="chip c-gold">全属性加成中</span></div>
        <p class="small muted" style="margin-top:8px;line-height:1.65">本学派 40 大战技已全部开放【神阶 Lv.4】神名与终极倍率；学派全属性加成、召唤神祇真身与专属特效全面觉醒！</p>
      </div>`
    : `<div class="card" style="border-color:${si.color}66">
        <div class="row between"><span class="serif" style="font-size:20px;color:${si.light}">神格进化：${esc(si.name)} → ${esc(si.evoName)}</span><span class="chip">觉醒试炼</span></div>
        <p class="small muted" style="margin-top:6px;line-height:1.6">${esc(si.evoDesc || "完成学派神格试炼，觉醒神格之力并解锁神阶技能名字与特效。")}</p>
        ${condHtml(evoCk)}
        <div class="small c-gold" style="margin:4px 0 8px">试炼规则：限时 ${evoNeedTime(si)} 秒/题，连续答对 ${si.evoNeed.trial} 题通关（对应考点：${esc(si.categories.join(" / "))}）</div>
        <button class="btn btn-gold" data-act="school-evo" data-sk="${sc}">开启【${esc(si.evoName)}】神格试炼</button>
      </div>`;
  function evoNeedTime(s) { return s.evoNeed.time || 35; }

  // 槽位总览条
  const slotsBar = `<div class="panel" style="margin-top:12px;padding:11px 16px">
    <div class="row between" style="gap:8px">
      <div class="row" style="gap:8px">
        <span class="small c-gold serif">出战战技槽：</span>
        ${[["slot_a", "槽1·W"], ["slot_b", "槽2·E"], ["slot_c", "槽3·R"], ["slot_d", "槽4·T"]].map(([sk, lbl]) => {
          const sid = st[sk];
          let nm = "空（点击装配）", col = "#7f8ca6";
          if (sid) {
            const [k, ii] = sid.split("_");
            nm = schoolSkillName(k, parseInt(ii, 10), st.skills[sid] || 1); col = schoolLight(k);
          }
          return `<span class="chip" style="color:${col};font-size:12px">${lbl}：${esc(nm)}</span>`;
        }).join("")}
      </div>
      <button class="btn btn-xs btn-ghost" data-act="auto-equip-skills">一键装配高阶战技</button>
    </div>
  </div>`;

  let body = "";
  if (ui.skillSubTab === "skill") {
    const kindBtns = [["all", "全部类型"], ["melee", "近战"], ["ranged", "远攻"], ["summon", "召唤"], ["enchant", "附魔"], ["ult", "奥义"]]
      .map(([k, lbl]) => `<button class="tab-btn ${ui.skillKindFilter === k ? "active" : ""}" data-act="skill-kind" data-k="${k}">${lbl}</button>`).join("");
    const tierBtns = TIER_NAMES.map((nm, i) => {
      const cnt = si.skills.slice(i * 10, i * 10 + 10).filter(s => (st.skills[`${sc}_${s.idx}`] || 0) > 0).length;
      return `<button class="tab-btn ${ui.skillTier === i ? "active" : ""}" data-act="skill-tier" data-t="${i}">${nm}（${cnt}/10）</button>`;
    }).join("");

    const skls = si.skills.filter(s => s.tier === ui.skillTier && (ui.skillKindFilter === "all" || s.kind === ui.skillKindFilter));
    const kindColor = {melee: "#ff9c6b", ranged: "#78cfff", summon: "#d28bff", enchant: "#8af0b0", ult: "#ffd25e"};

    body = `<div class="tabs">${tierBtns}</div><div class="tabs" style="margin-top:-4px">${kindBtns}</div>
      <div class="grid-auto">
        ${skls.map(sk => {
          const idx = sk.idx, skId = `${sc}_${idx}`, curLv = st.skills[skId] || 0;
          const maxLv = evoDone ? 4 : 3;
          const dispName = schoolSkillName(sc, idx, Math.max(1, curLv));
          const multVal = curLv >= 4 ? sk.evoMult : sk.mult[clamp(curLv - 1, 0, 2)];
          const ref = skillRefDamage(sc, idx, Math.max(1, curLv));
          const {checks, u} = skillUnlockChecks(sc, idx, Math.min(4, curLv + 1));
          const okStatic = checks.every(c => c[1]);
          let actionHtml = "";
          if (curLv < maxLv) {
            const btnLbl = curLv === 0 ? "领悟习得" : (curLv + 1 === 4 ? "神阶突破" : `突破 Lv.${curLv + 1}`);
            actionHtml = `<button class="btn ${okStatic ? "btn-gold" : ""}" style="width:100%" data-act="skill-learn" data-sk="${sc}" data-idx="${idx}" ${!okStatic ? "disabled" : ""}>
              ${btnLbl}</button>
              <div class="tiny ${okStatic ? "c-green" : "muted"}" style="margin-top:5px;text-align:center">${u.trial > 0 ? `悟道试炼：连对 ${u.trial} 题 / 每题 ${u.trial_time}s` : `满足条件后支付 ${u.gold} 金币领悟`}${!okStatic ? " · 条件未齐" : ""}</div>`;
          } else {
            actionHtml = `<div class="small c-gold serif" style="text-align:center;padding:8px 0">★ ${curLv >= 4 ? "神阶大圆满" : "已达当前神格上限"}</div>`;
          }
          const slotBtns = `<div class="row" style="gap:4px;margin-top:8px;justify-content:center">
            ${["slot_a", "slot_b", "slot_c", "slot_d"].map((skKey, j) => {
              const eq = st[skKey] === skId;
              return `<button class="btn btn-xs ${eq ? "btn-green" : "btn-ghost"}" data-act="skill-slot" data-sk="${sc}" data-idx="${idx}" data-slot="${skKey}" ${curLv === 0 ? "disabled" : ""} title="装配到第 ${j + 1} 战斗技能槽">${eq ? "✓槽" + (j + 1) : "槽" + (j + 1)}</button>`;
            }).join("")}
            ${Object.keys(st).filter(k => k.startsWith("slot_") && st[k] === skId).length ? `<button class="btn btn-xs btn-ghost" data-act="skill-unequip" data-skid="${skId}">卸下</button>` : ""}
          </div>`;
          return `<div class="card" style="padding:0;overflow:hidden;border-color:${curLv >= 4 ? "#ffd25e" : (curLv > 0 ? si.color + "88" : "rgba(232,199,123,.22)")}">
            <div style="height:92px;position:relative;background:radial-gradient(circle at 50% 50%,${si.color}30,#0a1220 78%);overflow:hidden;border-bottom:1px solid ${si.color}44">
              ${imgHtml(sk.fx._vfx_img || sk.fx.vfx1 || si.vfx, "", 'style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);height:135px;mix-blend-mode:screen;opacity:.88"')}
              <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(8,14,25,.2),rgba(8,14,25,.75))"></div>
              <div class="row between" style="position:absolute;top:7px;left:8px;right:8px">
                <span class="chip" style="font-size:10.5px;padding:1px 8px;color:${kindColor[sk.kind] || si.light};border-color:${kindColor[sk.kind] || si.color}88;background:rgba(10,16,28,.82)">${esc(sk.kindLabel || GD.kindLabel[sk.kind] || sk.kind)}</span>
                <span class="chip" style="font-size:10.5px;padding:1px 8px;background:rgba(10,16,28,.85);color:${curLv >= 4 ? "#ffd25e" : "#ffe3a3"}">${curLv >= 4 ? "神阶 Lv.4" : (curLv > 0 ? `Lv.${curLv}/3` : `未习得`)}</span>
              </div>
              <div class="serif" style="position:absolute;left:10px;right:10px;bottom:7px;font-size:15.5px;color:${curLv >= 4 ? "#ffe082" : "#fff0d0"};text-shadow:0 2px 10px rgba(0,0,0,.9);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(dispName)}</div>
            </div>
            <div style="padding:10px 12px 12px">
              <div class="row between small" style="font-size:12px">
                <span class="muted">灵耗 <b class="c-blue">${sk.mp}</b></span>
                <span class="muted">倍率 <b class="c-gold">${(multVal * 100).toFixed(0)}%</b></span>
                <span class="muted">参考伤 <b class="c-green">${fmt(ref.dmg)}</b></span>
              </div>
              <div class="small muted" style="margin-top:6px;font-size:11.5px;line-height:1.55;height:53px;overflow:hidden">${esc(sk.fxDesc)}</div>
              ${curLv < maxLv ? `<div style="border-top:1px solid rgba(232,199,123,.12);margin-top:8px;padding-top:2px">${condHtml(checks)}</div>` : ""}
              ${actionHtml}
              ${slotBtns}
            </div>
          </div>`;
        }).join("")}
      </div>`;
  } else {
    body = `<div class="grid-auto">
      ${si.passives.map((p, i) => {
        const lv = st.passives[`${sc}_${i}`] || 0, mx = p.max || 4;
        const cg = 150 + lv * 180, cq = 25 + lv * 30;
        const can = lv < mx && st.gold >= cg && (st.qi[sc] || 0) >= cq;
        return `<div class="card">
          <div class="row" style="align-items:flex-start;gap:12px">
            <div class="icon-box icon-lg">${imgHtml(p.icon)}</div>
            <div class="grow">
              <div class="row between"><span class="serif c-gold" style="font-size:16px">${esc(p.name)}</span><span class="chip">${lv}/${mx}</span></div>
              <div class="small muted" style="margin-top:6px;line-height:1.55">${esc(p.desc)}</div>
            </div>
          </div>
          ${lv < mx ? `<button class="btn ${can ? "btn-gold" : ""}" style="width:100%;margin-top:10px" data-act="upgrade-talent" data-sk="${sc}" data-idx="${i}" ${!can ? "disabled" : ""}>铭刻升级（金币 ${cg} + 修为 ${cq}）</button>` : `<div class="small c-green" style="margin-top:10px;text-align:center">✓ 天赋已臻圆满</div>`}
        </div>`;
      }).join("")}
    </div>`;
  }

  return `
    <div class="row between">
      <div>
        <h2 class="gold-grad" style="font-size:26px">技能学派 · 十系神格殿</h2>
        <div class="small muted" style="margin-top:4px">十大学派各自拥有 40 门专属战技与 8 大铭刻天赋。掌握元素克制（克制伤害 ×1.38），完成神格进化解锁神阶招式。</div>
      </div>
    </div>
    <div class="tabs" style="margin-top:14px">${schTabs}</div>

    <div class="grid-2" style="margin-bottom:4px">
      <div class="panel frame" style="padding:18px 20px;position:relative;overflow:hidden">
        <div style="position:absolute;right:-20px;top:-20px;width:230px;height:230px;opacity:.38;pointer-events:none">${imgHtml(si.vfx, "", 'style="width:100%;height:100%;object-fit:contain;mix-blend-mode:screen"')}</div>
        <div class="row" style="gap:8px"><span class="chip" style="border-color:${si.color};color:${si.light}">${esc(si.name)}</span><span class="chip">修为 ${fmt(st.qi[sc] || 0)}</span><span class="chip">残卷 ${fmt(st.shards[sc] || 0)} 张</span></div>
        <h3 class="serif" style="font-size:26px;color:${si.light};margin-top:10px">${esc(evoDone ? si.evoName : si.name)} · ${esc(si.title || "")}</h3>
        <p class="small muted" style="margin-top:8px;line-height:1.7">${esc(si.lore || "")}</p>
        <div class="small muted" style="margin-top:8px">对应题库考点：${si.categories.map(c => `<span class="chip" style="margin-right:4px">${esc(c)}</span>`).join("")}</div>
      </div>
      ${evoPanel}
    </div>
    ${slotsBar}
    <div class="tabs" style="margin-top:14px">
      <button class="tab-btn ${ui.skillSubTab === "skill" ? "active" : ""}" data-act="skill-subtab" data-t="skill">战技秘典（40 门）</button>
      <button class="tab-btn ${ui.skillSubTab === "talent" ? "active" : ""}" data-act="skill-subtab" data-t="talent">天赋铭刻（8 大天赋）</button>
    </div>
    ${body}`;
}
