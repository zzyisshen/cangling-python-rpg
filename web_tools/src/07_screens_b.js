
// =========================================================================
// 左侧角色实时预览舞台（神兵工坊 / 灵宠坐骑 / 主角养成 共用 Canvas）
// =========================================================================
function heroPackWithPreview() {
  if (ui.previewSkin) {
    const sk = getSkin(ui.previewSkin);
    if (sk && sk.art) return normHeroPack(sk.art);
  }
  if (ui.previewForm) return normHeroPack(getForm(ui.previewForm).art);
  return heroArtPackCurrent();
}

function drawHeroStageCanvas() {
  const cvs = document.getElementById("heroStageCanvas");
  if (!cvs || !st) return;
  const ctx = cvs.getContext("2d");
  const w = cvs.width, h = cvs.height;
  const now = performance.now() / 1000;
  ctx.clearRect(0, 0, w, h);

  const bgKey = ui.previewBg || ((findRegionById(ui.selRegion || 8) || GD.maps[0]).bg);
  drawCoverBg(ctx, getImg(bgKey), w, h);
  const grd = ctx.createLinearGradient(0, 0, 0, h);
  grd.addColorStop(0, "rgba(8,14,28,.34)"); grd.addColorStop(1, "rgba(8,14,28,.78)");
  ctx.fillStyle = grd; ctx.fillRect(0, 0, w, h);

  const groundY = h - 66, cx = w / 2;
  const ringKey = (GD.commonVfx && GD.commonVfx.vfx_magic_circle_ring) || "vfx_magic_circle_ring";
  drawGroundCircle(ctx, getImg(ringKey), cx, groundY + 6, w * 0.29, now * 0.35, 0.5);
  drawGroundShadow(ctx, cx, groundY, 92, 0.6);

  const riding = ui.showMount !== false && st.active_mount && st.mounts[String(st.active_mount)];
  const m = riding ? GD.mountMap[String(st.active_mount)] : null;
  const lift = m ? 64 : 0;
  if (m) {
    drawSprite(ctx, getImg(m.runArt || m.art), cx, groundY + 4, 210, {dy: Math.sin(now * 4) * 1.6, glow: "rgba(255,200,110,.3)", glowSize: 14});
  }

  let pose = "idle";
  if (ui.previewPoseUntil > performance.now()) pose = ui.previewPose;
  const pack = heroPackWithPreview();
  drawHeroWithIdle(ctx, pack, cx + (m ? -12 : 0), groundY - lift, m ? 215 : 268, pose, now, {});

  const wpn = getWeapon(st.equipped_weapon);
  if (wpn) {
    drawSprite(ctx, getImg(wpn.iconLg || wpn.icon), cx + (m ? 108 : 112), groundY - lift - 152 + Math.sin(now * 2.4) * 5, 64, {glow: "rgba(255,215,120,.55)", glowSize: 16});
  }

  if (st.active_pet && st.pets[st.active_pet] && st.pets[st.active_pet].owned) {
    const pinfo = GD.petMap[st.active_pet], ps = st.pets[st.active_pet];
    const stgArt = pinfo.stagesArt[clamp(ps.stage - 1, 0, 3)];
    drawGroundShadow(ctx, cx - (m ? 92 : 102), groundY + 4, 40, 0.45);
    drawSprite(ctx, getImg(stgArt.show), cx - (m ? 92 : 102), groundY, 88, {dy: Math.sin(now * 2.6) * 3});
    ctx.save(); ctx.font = "11px 'Noto Serif SC',serif"; ctx.textAlign = "center";
    ctx.fillStyle = "#ffe8a3"; ctx.fillText(ps.stage >= 4 ? "四阶神临" : `Lv.${ps.lv}`, cx - (m ? 92 : 102), groundY + 20); ctx.restore();
  }

  ctx.save(); ctx.textAlign = "center";
  ctx.font = "bold 15px 'Noto Serif SC',serif";
  ctx.fillStyle = "#f8e5b2"; ctx.fillText(st.name + ` · Lv.${st.level}`, cx, 28);
  const formName = ui.previewForm ? getForm(ui.previewForm).name : getForm(st.hero_form).name;
  const skinObj = ui.previewSkin ? getSkin(ui.previewSkin) : getSkin(st.active_skin);
  ctx.font = "12px 'Noto Sans SC',sans-serif"; ctx.fillStyle = "#c8d4ec";
  ctx.fillText(skinObj && skinObj.id !== "default" ? `${skinObj.name}` : `${formName}${m ? " · 骑乘 " + m.name : ""}`, cx, 48);
  ctx.restore();
}

function heroPreviewPanelHtml() {
  const stStats = computeStats(st);
  return `<div class="panel frame" style="padding:14px">
    <div class="row between" style="margin-bottom:8px">
      <span class="serif c-gold" style="font-size:15px">实时换装与形象舞台</span>
      <button class="btn btn-xs btn-ghost" data-act="toggle-mount-preview">${ui.showMount === false ? "骑乘预览:关" : "骑乘预览:开"}</button>
    </div>
    <canvas id="heroStageCanvas" width="360" height="430" style="width:100%;height:auto;display:block;border-radius:10px;border:1px solid rgba(232,199,123,.28);background:#0c1628"></canvas>
    <div class="row" style="justify-content:center;margin-top:8px;gap:6px">
      ${[["idle", "待机"], ["attack", "攻击"], ["cast", "施法"], ["hurt", "受击"]].map(([p, lbl]) => `<button class="btn btn-xs btn-ghost" data-act="preview-pose" data-p="${p}">${lbl}</button>`).join("")}
      <select class="inp" data-change="preview-bg" style="padding:2px 6px;font-size:11px;width:118px">
        <option value="" ${!ui.previewBg ? "selected" : ""}>默认场景</option>
        ${GD.maps.filter(r => [0, 3, 6, 10, 15, 24, 31, 40].includes(r.orderIdx)).map(r => `<option value="${r.bg}" ${ui.previewBg === r.bg ? "selected" : ""}>${esc(r.name.slice(0, 4))}</option>`).join("")}
      </select>
    </div>
    <div style="margin-top:12px;border-top:1px solid rgba(232,199,123,.16);padding-top:10px" class="grid-2">
      <div class="small">生命 <b class="c-green">${fmt(stStats.max_hp)}</b></div>
      <div class="small">攻击 <b class="c-gold">${fmt(stStats.atk)}</b></div>
      <div class="small">防御 <b class="c-blue">${fmt(stStats.df)}</b></div>
      <div class="small">暴击 <b class="c-gold">${stStats.crit}%</b></div>
      <div class="small">攻速 <b class="c-blue">${Math.round(stStats.speed)}</b></div>
      <div class="small">回春 <b class="c-green">${Math.round(stStats.regen)}</b></div>
    </div>
  </div>`;
}

// =========================================================================
// 五、神兵工坊（武器 90 / 帽衣裤 60 / 时装 17 / 神兵觉醒）
// =========================================================================
function itemOwnedInTab(tab, it) {
  if (tab === "weapon" || tab === "awaken") return st.weapons.includes(it.id);
  if (tab === "hat" || tab === "armor" || tab === "pants") return st.owned_armor.includes(it.id);
  if (tab === "skin") return st.skins.includes(it.id);
  return false;
}
function itemEquippedInTab(tab, it) {
  if (tab === "weapon") return st.equipped_weapon === it.id;
  if (tab === "hat" || tab === "armor" || tab === "pants") return st.equip[tab] === it.id;
  if (tab === "skin") return st.active_skin === it.id;
  return false;
}
function itemIconKey(tab, it) {
  if (tab === "skin") return it.iconShow || (it.art && it.art.idle1) || it.artBase;
  if (tab === "awaken") return st.weapon_awaken.includes(it.id) ? (it.awIconLg || it.iconLg || it.icon) : (it.iconLg || it.icon);
  return it.iconLg || it.iconKey || it.icon;
}

function applySetAutoSkin() {
  const eq = st.equip, sets = [];
  for (const s of ["hat", "armor", "pants"]) if (eq[s] && GD.armorMap[eq[s]]) sets.push(GD.armorMap[eq[s]].set);
  const cnt = k => sets.filter(x => x === k).length;
  const msgs = [];
  if (cnt("wood") === 3 || cnt("fire") === 3) {
    const k = cnt("wood") === 3 ? "wood" : "fire";
    if (!st.skins.includes(k)) { st.skins.push(k); msgs.push(`集齐三件套自动解锁时装【${getSkin(k).name}】！`); }
    st.active_skin = k;
  }
  if (cnt("divine") === 3) {
    if (!st.skins.includes("light")) st.skins.push("light");
    if (!st.skins.includes("dark")) st.skins.push("dark");
    st.active_skin = "light";
    msgs.push("集齐神魔圣冕套！已解锁【圣辉太阳神】与【深渊魔神】双时装！");
  }
  return msgs.join("\n");
}

function doEquipOwned(tab, it) {
  if (tab === "weapon") {
    if (!st.weapons.includes(it.id)) return;
    st.equipped_weapon = it.id;
  } else if (tab === "hat" || tab === "armor" || tab === "pants") {
    if (!st.owned_armor.includes(it.id)) return;
    st.equip[tab] = it.id;
  } else if (tab === "skin") {
    if (!st.skins.includes(it.id)) return;
    st.active_skin = it.id;
  }
  applySetAutoSkin();
  saveGameNow();
  SoundFX.play("ok");
  toast(`已穿戴【${it.name}】`);
  renderCurrentScreen();
}

function startForgeItem(tab, it) {
  const u = it.unlock || {};
  const checks = itemStaticChecks(it, u);
  const unmet = checks.filter(c => !c[1]).map(c => c[0]);
  if (unmet.length) { showListToastModal("锻造条件尚未达成", unmet); return; }

  const onPass = () => {
    const ck2 = itemStaticChecks(it, u);
    if (!ck2.every(c => c[1])) { toast("资源或条件在试炼后不足，锻造取消。"); return; }
    st.gold -= (u.gold || 0);
    if (tab === "weapon") {
      if (!st.weapons.includes(it.id)) st.weapons.push(it.id);
      st.equipped_weapon = it.id;
    } else if (tab === "hat" || tab === "armor" || tab === "pants") {
      if (!st.owned_armor.includes(it.id)) st.owned_armor.push(it.id);
      st.equip[tab] = it.id;
    } else if (tab === "skin") {
      if (!st.skins.includes(it.id)) st.skins.push(it.id);
      st.active_skin = it.id;
    }
    const extra = applySetAutoSkin();
    saveGameNow();
    SoundFX.play("win");
    toast(`恭喜锻造/缔结成功！已自动穿戴【${it.name}】！${extra ? "\n" + extra : ""}\n外观与全属性已同步到战斗舞台。`, 5000);
    renderCurrentScreen();
  };

  const cats = (u.cats && u.cats.length) ? u.cats : ["基础语法与运算"];
  if ((u.trial || 0) > 0) {
    startTrial(`${tab === "skin" ? "缔结" : "锻造"}试炼 · ${it.name}`, {cats, count: u.trial, time: u.time || 32}, onPass);
  } else {
    openConfirmModal("确认锻造", `支付炉火费 ${u.gold || 0} 金币锻造并自动穿戴【${it.name}】？`, onPass);
  }
}

function startWeaponAwaken(it) {
  const cost = it.awaken_cost || {gold: 2000, crystal: 15, trial: 7};
  const owned = st.weapons.includes(it.id), awakened = st.weapon_awaken.includes(it.id);
  if (awakened) { toast("该武器已完成神铸觉醒！"); return; }
  if (!owned || st.gold < cost.gold || st.crystals < (cost.crystal || 0)) {
    showListToastModal("神铸觉醒条件未达成", [
      `已拥有该武器：${owned ? "已达成" : "未达成（先去武器页锻造）"}`,
      `金币需 ${cost.gold}（现 ${st.gold}）`,
      `晶石需 ${cost.crystal || 0}（现 ${st.crystals}）`
    ]);
    return;
  }
  const u = it.unlock || {};
  const cats = (u.cats && u.cats.length) ? u.cats : ["基础语法与运算"];
  startTrial(`神铸觉醒试炼 · ${it.name}`, {cats, count: Math.min(10, cost.trial || 7), time: 26}, () => {
    if (st.gold < cost.gold || st.crystals < (cost.crystal || 0)) { toast("资源不足，神铸失败。"); return; }
    st.gold -= cost.gold; st.crystals -= (cost.crystal || 0);
    if (!st.weapon_awaken.includes(it.id)) st.weapon_awaken.push(it.id);
    saveGameNow();
    SoundFX.play("win");
    toast(`◆ 神铸成功！【${it.name}】进化为觉醒神光形态，攻击/防御/暴击/暴伤/附魔巨幅提升！`, 5000);
    renderCurrentScreen();
  });
}

function renderEquip() {
  const tabs = [["weapon", "武器"], ["hat", "帽子"], ["armor", "衣服"], ["pants", "裤子"], ["skin", "时装衣橱"], ["awaken", "神兵觉醒"]];
  const tab = ui.equipTab;
  let items = [];
  if (tab === "weapon" || tab === "awaken") items = GD.weapons.slice();
  else if (tab === "hat" || tab === "armor" || tab === "pants") items = GD.armors.filter(a => a.slot === tab);
  else if (tab === "skin") items = GD.skins.slice();

  // 过滤器
  let filtered = items;
  if (ui.equipFilter === "owned") filtered = items.filter(it => tab === "awaken" ? st.weapon_awaken.includes(it.id) : itemOwnedInTab(tab, it));
  else if (ui.equipFilter === "unowned") filtered = items.filter(it => tab === "awaken" ? !st.weapon_awaken.includes(it.id) : !itemOwnedInTab(tab, it));
  else if (ui.equipFilter === "ready") filtered = items.filter(it => {
    if (tab === "awaken") { const c = it.awaken_cost || {gold: 2000, crystal: 15}; return st.weapons.includes(it.id) && !st.weapon_awaken.includes(it.id) && st.gold >= c.gold && st.crystals >= (c.crystal || 0); }
    return !itemOwnedInTab(tab, it) && itemStaticChecks(it, it.unlock || {}).every(c => c[1]);
  });
  if (ui.equipSchool) filtered = filtered.filter(it => (it.school || it.elem || it.id) === ui.equipSchool);

  const ownedCount = items.filter(it => tab === "awaken" ? st.weapon_awaken.includes(it.id) : itemOwnedInTab(tab, it)).length;
  const curSt = computeStats(st);

  const cards = filtered.map(it => {
    const owned = tab === "awaken" ? st.weapon_awaken.includes(it.id) : itemOwnedInTab(tab, it);
    const eq = itemEquippedInTab(tab, it);
    const ik = itemIconKey(tab, it);
    let statLine = "", special = it.special || it.desc || "", statsDeltaHtml = "";

    if (tab === "weapon" || tab === "awaken") {
      statLine = `攻 +${it.atk}  防 +${it.df}  暴 +${it.crit}%  附魔 +${it.ench}`;
      const parts = [];
      if (it.wtype) parts.push(`类型：${it.wtype}${it.style ? " · " + ({melee:"近战", ranged:"远攻", magic:"魔法"}[it.style] || it.style) : ""}`);
      if (it.lifesteal) parts.push(`吸血 +${Math.round(it.lifesteal * 100)}%`);
      if (it.regen) parts.push(`回春 +${it.regen}`);
      special = parts.join(" ｜ ") + (it.special ? `\n${it.special}` : "");
      // 与当前装备对比差值
      const cur = getWeapon(st.equipped_weapon);
      const dAtk = (it.atk || 0) - (cur.atk || 0), dDf = (it.df || 0) - (cur.df || 0), dCr = (it.crit || 0) - (cur.crit || 0);
      statsDeltaHtml = `<div class="tiny" style="margin-top:4px">对比当前：<span style="color:${dAtk >= 0 ? "#8ce8b2" : "#ff8fa3"}">攻 ${dAtk >= 0 ? "+" : ""}${dAtk}</span> / <span style="color:${dDf >= 0 ? "#8ce8b2" : "#ff8fa3"}">防 ${dDf >= 0 ? "+" : ""}${dDf}</span> / <span style="color:${dCr >= 0 ? "#8ce8b2" : "#ff8fa3"}">暴 ${dCr >= 0 ? "+" : ""}${dCr}%</span></div>`;
    } else if (tab === "hat" || tab === "armor" || tab === "pants") {
      statLine = `防 +${it.df}  生命 +${it.hp}${it.atk ? `  攻 +${it.atk}` : ""}${it.crit ? `  暴 +${it.crit}%` : ""}`;
      special = `套装：${(GD.armorSets[it.set] || {}).name || it.set}`;
    } else if (tab === "skin") {
      special = it.desc || "";
    }

    let condsHtml = "", btnHtml = "";
    if (tab === "awaken") {
      const cost = it.awaken_cost || {gold: 2000, crystal: 15, trial: 7};
      if (owned) {
        condsHtml = condHtml([["神铸觉醒已完成", true], [`神光形态加成生效中（攻/防/暴击/暴伤/附魔）`, true]]);
        btnHtml = `<button class="btn btn-sm btn-green" style="width:100%" disabled>◆ 已觉醒神光形态</button>`;
      } else {
        const ck = [["已锻造并拥有该武器", st.weapons.includes(it.id)], [`金币 ≥ ${cost.gold}（现 ${fmt(st.gold)}）`, st.gold >= cost.gold], [`神魂晶石 ≥ ${cost.crystal || 0}（现 ${st.crystals}）`, st.crystals >= (cost.crystal || 0)]];
        condsHtml = condHtml(ck);
        const ok = ck.every(c => c[1]);
        btnHtml = `<button class="btn btn-sm ${ok ? "btn-gold" : ""}" style="width:100%" data-act="weapon-awaken" data-id="${it.id}" ${!ok ? "disabled" : ""}>开启神铸试炼（${Math.min(10, cost.trial || 7)} 题 / 26s）</button>`;
      }
    } else if (owned) {
      condsHtml = eq ? `<div class="small c-green" style="margin:4px 0">✓ 当前穿戴中</div>` : `<div class="small muted" style="margin:4px 0">已收入囊中 · 随时可换装</div>`;
      if (eq) btnHtml = `<button class="btn btn-sm btn-green" style="width:100%" disabled>✓ 已装备</button>`;
      else btnHtml = `<button class="btn btn-sm btn-gold" style="width:100%" data-act="equip-owned" data-tab="${tab}" data-id="${it.id}">${tab === "skin" ? "穿戴此皮肤" : "装备穿戴"}</button>`;
    } else {
      const u = it.unlock || {};
      condsHtml = condHtml(itemStaticChecks(it, u));
      const ok = itemStaticChecks(it, u).every(c => c[1]);
      btnHtml = `<button class="btn btn-sm ${ok ? "btn-gold" : ""}" style="width:100%" data-act="forge-item" data-tab="${tab}" data-id="${it.id}" ${!ok ? "disabled" : ""}>${(u.trial || 0) > 0 ? `锻造试炼（${u.trial} 题连对 / ${u.time || 32}s）` : `锻造（金币 ${u.gold || 0}）`}</button>`;
    }

    return `<div class="card" style="padding:12px;border-color:${eq ? "rgba(140,232,178,.55)" : (owned ? "rgba(232,199,123,.4)" : "rgba(232,199,123,.18)")}">
      <div class="row" style="align-items:flex-start;gap:10px;flex-wrap:nowrap">
        <div class="icon-box icon-lg" style="flex-shrink:0;width:76px;height:76px">
          ${imgHtml(ik, "", 'style="max-width:72px;max-height:72px;object-fit:contain"')}
        </div>
        <div class="grow">
          <div class="serif c-gold" style="font-size:14.5px;line-height:1.3">${esc(it.name)}</div>
          ${tab === "weapon" || tab === "awaken" ? `<div class="row" style="gap:4px;margin-top:4px">${schoolChipHtml(it.elem || it.school || "metal")}${it.v4 ? '<span class="tiny muted">传说锻造</span>' : ""}</div>` : `<div class="tiny muted" style="margin-top:3px">${esc((GD.armorSets[it.set] || {}).name || (tab === "skin" ? "专属时装外观" : ""))}</div>`}
          ${statLine ? `<div class="tiny c-blue" style="margin-top:5px">${esc(statLine)}</div>` : ""}
          ${statsDeltaHtml}
        </div>
      </div>
      <div class="small muted" style="margin-top:8px;font-size:11.5px;line-height:1.5;white-space:pre-line">${esc(special.slice(0, 95))}</div>
      <div style="margin-top:6px">${condsHtml}</div>
      ${btnHtml}
    </div>`;
  }).join("");

  // 套装栏
  const setsObj = {};
  for (const s of ["hat", "armor", "pants"]) { const id = st.equip[s]; if (id && GD.armorMap[id]) { const k = GD.armorMap[id].set; setsObj[k] = (setsObj[k] || 0) + 1; } }
  const setBadges = Object.keys(setsObj).map(k => `<span class="chip ${setsObj[k] >= 3 ? "c-green" : "muted"}" title="${esc((GD.armorSets[k] || {}).bonus_text || "")}">${esc((GD.armorSets[k] || {}).name || k)} ${setsObj[k]}/3${setsObj[k] >= 3 ? " ✓激活" : ""}</span>`).join("");
  const activeSetIds = (ui.previewSkin && getSkin(ui.previewSkin)) ? "" : "";

  return `
    <div class="row between">
      <div>
        <h2 class="gold-grad" style="font-size:26px">神兵工坊 · 锻造与衣橱</h2>
        <div class="small muted" style="margin-top:4px">90 把武器、60 件帽子/衣服/裤子、17 套史诗时装皮肤与神兵觉醒。锻造需通过学派限时试炼，越珍贵的装备条件越苛刻。</div>
      </div>
      <div class="chip" style="font-size:13px">当前武器：${esc(getWeapon(st.equipped_weapon).name)}</div>
    </div>

    <div class="tabs" style="margin-top:14px">
      ${tabs.map(([k, lbl]) => `<button class="tab-btn ${tab === k ? "active" : ""}" data-act="equip-tab" data-t="${k}">${lbl}</button>`).join("")}
    </div>
    <div class="grid-side">
      <div>
        ${heroPreviewPanelHtml()}
        <div class="panel" style="margin-top:12px;padding:12px 14px">
          <div class="small c-gold serif">当前穿戴与套装羁绊</div>
          <table class="tbl" style="margin-top:6px">
            <tr><td class="muted">武器</td><td>${esc(getWeapon(st.equipped_weapon).name)}${st.weapon_awaken.includes(st.equipped_weapon) ? ' <span class="tiny c-gold">[已觉醒]</span>' : ""}</td></tr>
            <tr><td class="muted">帽子</td><td>${esc(st.equip.hat && GD.armorMap[st.equip.hat] ? GD.armorMap[st.equip.hat].name : "未穿戴")}</td></tr>
            <tr><td class="muted">衣服</td><td>${esc(st.equip.armor && GD.armorMap[st.equip.armor] ? GD.armorMap[st.equip.armor].name : "未穿戴")}</td></tr>
            <tr><td class="muted">裤子</td><td>${esc(st.equip.pants && GD.armorMap[st.equip.pants] ? GD.armorMap[st.equip.pants].name : "未穿戴")}</td></tr>
          </table>
          <div class="row" style="gap:5px;margin-top:8px">${setBadges || '<span class="tiny muted">尚未穿戴同套装部件（满 3 件激活羁绊）</span>'}</div>
          <div class="small c-gold serif" style="margin-top:10px">已拥有皮肤快速切换</div>
          <div class="row" style="gap:5px;margin-top:5px">
            ${st.skins.map(sid => { const s = getSkin(sid); return `<button class="btn btn-xs ${st.active_skin === sid ? "btn-gold" : "btn-ghost"}" data-act="equip-owned" data-tab="skin" data-id="${s.id}">${esc(s.name.slice(0, 6))}</button>`; }).join("")}
          </div>
          <div class="tiny muted" style="margin-top:8px">提示：时装皮肤会改变角色外观；穿「本体战甲」时显示主角 9 大境界形态。</div>
        </div>
      </div>

      <div>
        <div class="row between" style="margin-bottom:10px;flex-wrap:wrap;gap:8px">
          <div class="tabs" style="margin:0">
            ${[["all", `全部 (${items.length})`], ["ready", "可锻造"], ["owned", tab === "awaken" ? "已觉醒" : "已拥有"], ["unowned", "未解锁"]].map(([k, lbl]) =>
              `<button class="tab-btn ${ui.equipFilter === k ? "active" : ""}" data-act="equip-filter" data-f="${k}">${lbl}</button>`).join("")}
          </div>
          <div class="row" style="gap:6px">
            ${tab === "weapon" || tab === "awaken" ? `<select class="inp" data-change="equip-school" style="padding:5px 8px;font-size:12px">
              <option value="" ${!ui.equipSchool ? "selected" : ""}>全部属性</option>
              ${SCHOOL_ORDER.map(sk => `<option value="${sk}" ${ui.equipSchool === sk ? "selected" : ""}>${esc(SCHOOLS[sk].name)}</option>`).join("")}
            </select>` : ""}
            <span class="small muted">${tab === "awaken" ? "已觉醒" : "已收集"} <b class="c-gold">${ownedCount}</b> / ${items.length}</span>
          </div>
        </div>
        ${tab === "awaken" ? `<div class="panel" style="padding:10px 14px;margin-bottom:12px;font-size:12.5px" ><span class="c-gold">神兵觉醒规则：</span>需先锻造拥有该武器，再支付对应金币与晶石并通过限时 26 秒/题的神铸试炼。觉醒后立绘图标变为神光形态，且永久提升攻击、防御、暴击、暴伤、吸血与附魔！</div>` : ""}
        <div class="grid-auto">${cards || '<div class="muted">该筛选下暂无装备。</div>'}</div>
      </div>
    </div>`;
}

// =========================================================================
// 六、灵宠与坐骑（15 灵宠 4 阶进化 + 16 神兽坐骑）
// =========================================================================
function startPetUnlock(pkey) {
  const pinfo = GD.petMap[pkey];
  if (!pinfo || st.pets[pkey].owned) return;
  const need = pinfo.need || {};
  const checks = petNeedChecks(pinfo);
  const unmet = checks.filter(c => !c[1]).map(c => c[0]);
  if (unmet.length) { showListToastModal("契约条件尚未达成", unmet); return; }
  const t = pinfo.trial || {cats: ["基础语法与运算"], count: 5, time: 30};
  startTrial(`灵宠契约试炼 · ${pinfo.name}`, t, () => {
    if ((need.gold && st.gold < need.gold) || (need.crystal && st.crystals < need.crystal)) { toast("试炼通过，但金币/晶石不足支付契约材料。"); return; }
    st.gold -= (need.gold || 0); st.crystals -= (need.crystal || 0);
    st.pets[pkey].owned = true;
    if (!st.active_pet) st.active_pet = pkey;
    saveGameNow();
    SoundFX.play("win");
    toast(`✦ 契约缔结成功！【${pinfo.name}】正式加入你的队伍！${st.active_pet === pkey ? "已自动设为出战灵宠，战斗中可按 Z 键召唤扑击。" : ""}`, 5000);
    renderCurrentScreen();
  });
}

function startPetEvolve(pkey) {
  const pinfo = GD.petMap[pkey], p = st.pets[pkey];
  if (!p.owned) return;
  const r = petEvoChecks(pkey);
  if (Array.isArray(r)) { toast("灵宠已达四阶神临终极形态！"); return; }
  const unmet = r.checks.filter(c => !c[1]).map(c => c[0]);
  if (unmet.length) { showListToastModal("进化条件尚未满足", unmet); return; }
  const nextName = pinfo.stage_names[p.stage] || pinfo.name;
  const n = Math.min(8, 3 + p.stage);
  startTrial(`${pinfo.name}进化试炼 · 进阶${nextName}`, {cats: [SCHOOLS[pinfo.school] ? SCHOOLS[pinfo.school].categories[0] : "基础语法与运算"], count: n, time: 28}, () => {
    if (st.gold < (r.cost.gold || 0) || st.crystals < (r.cost.crystal || 0)) { toast("材料不足，进化取消。"); return; }
    st.gold -= (r.cost.gold || 0); st.crystals -= (r.cost.crystal || 0);
    p.stage = Math.min(4, p.stage + 1);
    p.exp = 0;
    ui.petPreviewStage = p.stage - 1;
    saveGameNow();
    SoundFX.play("win");
    toast(`✦ 进化神迹！${pinfo.name}进阶为四阶序列第 ${p.stage} 阶【${nextName}】！专属立绘、灵技与被动全面升华！`, 6000);
    renderCurrentScreen();
  });
}

function feedPet(pkey) {
  const p = st.pets[pkey];
  if (!p || !p.owned) return;
  if (st.gold < 150) { toast("金币不足 150，无法购买灵兽口粮。"); return; }
  st.gold -= 150;
  p.bond += 5; p.exp += 30;
  let ups = 0;
  while (p.lv < 40 && p.exp >= p.lv * 20) { p.exp -= p.lv * 20; p.lv++; ups++; }
  if (p.lv >= 40) p.exp = 0;
  saveGameNow();
  toast(`喂养成功！亲密度 +5${ups ? `，成长等级提升 +${ups}（现 Lv.${p.lv}）` : ""}`, 2600);
  renderCurrentScreen();
  refreshTopbar();
}

function startMountUnlock(mid) {
  const m = GD.mountMap[String(mid)];
  if (!m || st.mounts[String(m.id)]) return;
  const checks = mountUnlockChecks(m);
  const unmet = checks.filter(c => !c[1]).map(c => c[0]);
  if (unmet.length) { showListToastModal("坐骑驯服条件未满足", unmet); return; }
  const u = m.unlock || {}, t = m.trial || {cats: ["基础语法与运算"], count: 4, time: 30};
  startTrial(`神兽驯服试炼 · ${m.name}`, t, () => {
    if (st.gold < (u.gold || 0) || st.crystals < (u.crystal || 0)) { toast("材料不足，驯服契约未能完成。"); return; }
    st.gold -= (u.gold || 0); st.crystals -= (u.crystal || 0);
    st.mounts[String(m.id)] = true;
    st.active_mount = m.id;
    saveGameNow();
    SoundFX.play("win");
    toast(`✦ 驯服成功！【${m.name}】已认你为主并自动骑乘！战斗开场将获得护盾加成，全属性大幅提升！`, 5200);
    renderCurrentScreen();
  });
}

function renderPets() {
  if (ui.petSubTab === "mount") {
    const ownedM = GD.mounts.filter(m => st.mounts[String(m.id)]).length;
    return `
      <div class="row between">
        <div><h2 class="gold-grad" style="font-size:26px">神兽坐骑苑 · 驰骋神域</h2>
        <div class="small muted" style="margin-top:4px">驯服神兽坐骑需达成关卡、人物等级、单场最高连对与金币晶石门槛。骑乘后在战斗舞台与养成舞台直观展示，并获得生命/攻击/护盾/金币加成。已驯服 <b class="c-gold">${ownedM}/16</b>。</div></div>
      </div>
      <div class="tabs">
        <button class="tab-btn" data-act="pet-subtab" data-t="pet">灵宠契约与进化（15）</button>
        <button class="tab-btn active" data-act="pet-subtab" data-t="mount">神兽坐骑（16）</button>
      </div>
      <div class="grid-auto">
        ${GD.mounts.map(m => {
          const owned = !!st.mounts[String(m.id)], riding = st.active_mount === m.id && owned;
          return `<div class="card" style="padding:14px;border-color:${riding ? "rgba(255,210,100,.65)" : "rgba(232,199,123,.22)"}">
            <div style="height:185px;position:relative;border-radius:9px;overflow:hidden;background:radial-gradient(circle at 50% 60%,rgba(255,200,100,.18),rgba(10,16,28,.95) 78%);border:1px solid rgba(232,199,123,.18);display:flex;align-items:center;justify-content:center">
              ${imgHtml(m.cardArt || m.art, "", 'style="height:178px;max-width:100%;object-fit:contain"')}
              ${owned ? `<span class="chip" style="position:absolute;top:8px;left:8px;background:rgba(10,20,30,.85)" class="c-green">✓ 已驯服</span>` : `<span class="chip" style="position:absolute;top:8px;left:8px;background:rgba(10,16,28,.85)">未驯服</span>`}
            </div>
            <div class="row between" style="margin-top:10px"><span class="serif c-gold" style="font-size:17px">${esc(m.name)}</span><span class="small muted">${esc(m.sub || "")}</span></div>
            <div class="small c-blue" style="margin-top:5px;line-height:1.5">${esc(m.bonus_text || `生命 +${m.hp || 0}、攻击 +${m.atk || 0}、防御 +${m.df || 0}`)}</div>
            ${owned ? `<button class="btn ${riding ? "btn-green" : "btn-gold"}" style="width:100%;margin-top:10px" data-act="mount-toggle" data-id="${m.id}" ${riding ? "" : ""}>${riding ? "✓ 当前骑乘中（点击下鞍）" : "骑乘此坐骑"}</button>`
              : `<div style="margin-top:8px">${condHtml(mountUnlockChecks(m))}</div>
                 <button class="btn btn-sm ${mountUnlockChecks(m).every(c => c[1]) ? "btn-gold" : ""}" style="width:100%;margin-top:8px" data-act="mount-unlock" data-id="${m.id}" ${mountUnlockChecks(m).every(c => c[1]) ? "" : "disabled"}>驯服试炼（${(m.trial || {}).count || 4} 题连对）</button>`}
          </div>`;
        }).join("")}
      </div>`;
  }

  const key = GD.petMap[ui.petSel] ? ui.petSel : "fire";
  ui.petSel = key;
  const pinfo = GD.petMap[key], p = st.pets[key];
  if (ui.petPreviewStage == null || ui._petSelCache !== key) { ui.petPreviewStage = p.owned ? (p.stage - 1) : 0; ui._petSelCache = key; }
  const viewStageIdx = clamp(ui.petPreviewStage, 0, 3);
  const curStageIdx = p.owned ? clamp(p.stage - 1, 0, 3) : 0;
  const stArt = pinfo.stagesArt[viewStageIdx];
  const curStageName = pinfo.stage_names[curStageIdx];
  const evoR = p.owned ? petEvoChecks(key) : null;

  const petDetailLeft = `<div class="panel frame" style="padding:16px">
    <div class="row between"><span class="chip">${esc(SCHOOLS[pinfo.school] ? SCHOOLS[pinfo.school].name : pinfo.school)}系</span>${p.owned ? `<span class="chip c-green">Lv.${p.lv} 阶${p.stage}</span>` : `<span class="chip">未契约</span>`}</div>
    <div style="height:280px;margin:10px 0 6px;border-radius:10px;background:radial-gradient(circle at 50% 62%,${schoolColor(pinfo.school)}33,rgba(10,16,28,.95) 78%);border:1px solid ${schoolColor(pinfo.school)}44;display:flex;align-items:center;justify-content:center;position:relative">
      ${imgHtml(stArt.show, "", 'style="max-height:268px;max-width:96%;object-fit:contain"')}
      ${ui.petPreviewStage !== curStageIdx ? `<span class="chip" style="position:absolute;top:8px;right:8px;background:rgba(10,16,28,.85)">预览第 ${viewStageIdx + 1} 阶</span>` : ""}
    </div>
    <div class="row" style="justify-content:center;gap:6px;margin-bottom:8px">
      ${[0, 1, 2, 3].map(si => `<button class="btn btn-xs ${ui.petPreviewStage === si ? "btn-gold" : "btn-ghost"}" data-act="pet-stage-preview" data-s="${si}">${["一阶", "二阶", "三阶", "四阶"][si]}${p.owned && p.stage === si + 1 ? "★" : ""}</button>`).join("")}
    </div>
    <h3 class="serif gold-grad" style="font-size:22px;text-align:center">${esc(pinfo.stage_names[viewStageIdx])}</h3>
    <div class="small muted" style="text-align:center;font-size:12px;margin-top:2px">本体：${esc(pinfo.name)}</div>
    <div class="card" style="margin-top:10px;padding:10px 12px;background:rgba(10,16,28,.55)">
      <div class="small c-gold serif">灵技：${esc(pinfo.assist_names ? pinfo.assist_names[curStageIdx] : pinfo.assist_name)}（冷却 ${pinfo.assist_cd || 3} 回合）</div>
      <div class="small muted" style="margin-top:4px;line-height:1.55">${esc(pinfo.assist_desc)}</div>
      <div class="small c-green" style="margin-top:6px">出战被动：${esc(pinfo.passive_desc[curStageIdx] || "")}</div>
    </div>
  </div>`;

  let petBtns = "";
  if (!p.owned) {
    const checks = petNeedChecks(pinfo);
    petBtns = `<div style="margin-top:12px">${condHtml(checks)}</div>
      <button class="btn btn-gold" style="width:100%;margin-top:10px" data-act="pet-unlock" data-key="${key}" ${checks.every(c => c[1]) ? "" : "disabled"}>开启契约试炼（连对 ${(pinfo.trial || {}).count || 5} 题）</button>`;
  } else {
    const isActive = st.active_pet === key;
    petBtns = `
      <div class="small muted" style="margin-top:10px">亲密度 <b class="c-gold">${p.bond}</b> · 成长经验 ${p.exp}/${p.lv * 20}</div>
      <div class="row" style="margin-top:8px;gap:6px">
        <button class="btn btn-sm ${isActive ? "btn-green" : "btn-gold"}" style="flex:1" data-act="pet-active" data-key="${key}" ${isActive ? "disabled" : ""}>${isActive ? "✓ 出战中" : "设为出战"}</button>
        <button class="btn btn-sm" style="flex:1" data-act="pet-feed" data-key="${key}">灵食喂养（150 金）</button>
      </div>`;
    if (p.stage < 4 && evoR && !Array.isArray(evoR)) {
      const ok = evoR.checks.every(c => c[1]);
      petBtns += `<div style="margin-top:10px;border-top:1px solid rgba(232,199,123,.16);padding-top:4px">
        <div class="small c-gold serif">进阶至第 ${p.stage + 1} 阶【${esc(pinfo.stage_names[p.stage])}】条件：</div>
        ${condHtml(evoR.checks)}
        <button class="btn btn-gold" style="width:100%;margin-top:8px" data-act="pet-evo" data-key="${key}" ${ok ? "" : "disabled"}>开启进化试炼（连对 ${Math.min(8, 3 + p.stage)} 题）</button>
      </div>`;
    } else {
      petBtns += `<div class="small c-gold serif" style="margin-top:10px;text-align:center">✦ 四阶神临终极形态已达成 ✦</div>`;
    }
  }

  const petCards = GD.pets.map(pt => {
    const ps = st.pets[pt.id], own = ps.owned;
    return `<div class="card clickable ${ui.petSel === pt.id ? "selected" : ""}" data-act="pet-select" data-key="${pt.id}" style="padding:11px">
      <div class="row between"><span class="serif c-gold" style="font-size:15px">${esc(pt.name)}</span>${own ? `<span class="chip" style="color:#8ce8b2;border-color:rgba(140,232,178,.4)">阶${ps.stage} Lv.${ps.lv}</span>` : `<span class="chip muted">未契约</span>`}</div>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:4px;margin-top:8px">
        ${pt.stagesArt.map((a, i) => `<div title="${esc(pt.stage_names[i])}" style="height:68px;border-radius:6px;background:rgba(10,16,28,.85);border:1px solid ${(own ? ps.stage > i : false) ? schoolColor(pt.school) : "rgba(232,199,123,.12)"};display:flex;align-items:center;justify-content:center;${(own && ps.stage < i + 1) ? "opacity:.32;filter:grayscale(.7)" : ""}">${imgHtml(a.show, "", 'style="max-height:64px;max-width:100%;object-fit:contain"')}</div>`).join("")}
      </div>
      <div class="tiny muted" style="margin-top:7px;display:flex;justify-content:space-between">
        <span style="color:${schoolLight(pt.school)}">${esc(SCHOOLS[pt.school] ? SCHOOLS[pt.school].name : pt.school)}系</span>
        <span>${st.active_pet === pt.id && own ? "★ 当前出战" : (own ? `亲密 ${ps.bond}` : "点击契约")}</span>
      </div>
    </div>`;
  }).join("");

  return `
    <div class="row between">
      <div><h2 class="gold-grad" style="font-size:26px">灵宠神苑 · 契约、养成与四阶进化</h2>
      <div class="small muted" style="margin-top:4px">15 只原创 AI 灵宠，每只拥有 <b class="c-gold">4 阶独立原画形态</b>。契约后可设为出战（战斗中按 Z 键扑击助战，每回合自动协战），喂养升级、达成关卡与修为门槛后进化！</div></div>
    </div>
    <div class="tabs">
      <button class="tab-btn active" data-act="pet-subtab" data-t="pet">灵宠契约与进化（15）</button>
      <button class="tab-btn" data-act="pet-subtab" data-t="mount">神兽坐骑（16）</button>
    </div>
    <div class="grid-pet-detail">
      <div>${petDetailLeft}${petBtns}</div>
      <div class="grid-auto">${petCards}</div>
    </div>`;
}

// =========================================================================
// 七、主角养成（9 形态、属性加点、41 秘药背包、生涯数据与存档）
// =========================================================================
const EFFECT_LABELS = {hp: "生命上限永久提升", atk: "攻击力永久提升", df: "防御力永久提升", exp: "立即获得经验值", gold: "立即获得金币", crystal: "立即获得神魂晶石", crit_speed: "暴击率永久提升（附攻速）"};

function useElixir(key) {
  const it = GD.items.find(x => x.key === key);
  if (!it || !(st.elixirs[key] > 0)) { toast("背包中没有该秘药，可在商城购买。"); return; }
  st.elixirs[key]--;
  const v = it.val || 0;
  let msg = "";
  if (it.effect === "hp") { st.elixir_perma.hp += v; msg = `最大生命永久 +${v}`; }
  else if (it.effect === "atk") { st.elixir_perma.atk += v; msg = `攻击力永久 +${v}`; }
  else if (it.effect === "df") { st.elixir_perma.df += v; msg = `防御力永久 +${v}`; }
  else if (it.effect === "exp") { gainExp(v); msg = `经验值 +${v}`; }
  else if (it.effect === "gold") { st.gold += v; msg = `金币 +${v}`; }
  else if (it.effect === "crystal") { st.crystals += v; st.crystal_total += v; msg = `神魂晶石 +${v}`; }
  else if (it.effect === "crit_speed") { st.elixir_perma.crit = (st.elixir_perma.crit || 0) + v; st.elixir_perma.speed = (st.elixir_perma.speed || 0) + 5; msg = `暴击率永久 +${v}%，攻速 +5`; }
  saveGameNow();
  SoundFX.play("heal");
  toast(`服用【${it.name}】：${msg}！`);
  renderCurrentScreen();
}

function buyShopItem(kind, id, qty) {
  qty = qty || 1;
  if (kind === "potion") {
    const cost = 120 * qty;
    if (st.gold < cost) { toast("金币不足！可通过战斗、出售多余晶石或完成关卡赚取金币。"); return; }
    st.gold -= cost; st.potions += qty;
    toast(`购入生命药水 ×${qty}（战斗中可回 38% 生命并净化负面状态）`);
  } else if (kind === "elixir") {
    const it = GD.items.find(x => x.key === id);
    if (!it) return;
    const cost = it.price * qty;
    if (st.gold < cost) { toast(`金币不足（需 ${cost}）`); return; }
    st.gold -= cost; st.elixirs[id] = (st.elixirs[id] || 0) + qty;
    toast(`购入【${it.name}】×${qty}，已放入主角养成的秘药背包`);
  } else if (kind === "gold2crystal") {
    const cost = 300 * qty, got = 2 * qty;
    if (st.gold < cost) { toast("金币不足，兑换失败。"); return; }
    st.gold -= cost; st.crystals += got; st.crystal_total += got;
    toast(`成功兑换神魂晶石 +${got}！`);
  } else if (kind === "crystal2gold") {
    if (st.crystals < 2 * qty) { toast("神魂晶石不足 2 枚，兑换失败。"); return; }
    st.crystals -= 2 * qty; st.gold += 180 * qty;
    toast(`成功出售晶石，获得金币 +${180 * qty}！`);
  }
  saveGameNow();
  SoundFX.play("ok");
  renderCurrentScreen();
}

function renderShop() {
  const cards = GD.items.map(it => {
    const effTxt = it.effect === "crit_speed" ? `暴击率永久 +${it.val}%、攻速 +5` : `${EFFECT_LABELS[it.effect] || it.effect} +${it.val}`;
    return `<div class="card" style="padding:12px">
      <div class="row" style="gap:12px;align-items:center;flex-wrap:nowrap">
        <div class="icon-box" style="width:62px;height:62px;flex-shrink:0">${imgHtml(it.iconKey, "", 'style="max-width:58px;max-height:58px;object-fit:contain"')}</div>
        <div class="grow">
          <div class="row between"><span class="serif c-gold" style="font-size:15.5px">${esc(it.name)}</span><span class="chip">持有 ${st.elixirs[it.key] || 0}</span></div>
          <div class="small c-green" style="margin-top:3px">${esc(effTxt)}</div>
          <div class="tiny muted" style="margin-top:3px;line-height:1.45">${esc(it.desc || "")}</div>
        </div>
      </div>
      <div class="row between" style="margin-top:10px">
        <span class="small c-gold">售价 ${it.price} 金币</span>
        <div class="row" style="gap:5px">
          <button class="btn btn-xs ${st.gold >= it.price ? "btn-gold" : ""}" data-act="buy-item" data-kind="elixir" data-id="${it.key}" data-q="1" ${st.gold >= it.price ? "" : "disabled"}>买 1</button>
          <button class="btn btn-xs" data-act="buy-item" data-kind="elixir" data-id="${it.key}" data-q="5" ${st.gold >= it.price * 5 ? "" : "disabled"}>买 5</button>
          ${(st.elixirs[it.key] || 0) > 0 ? `<button class="btn btn-xs btn-green" data-act="use-elixir" data-id="${it.key}">服用</button>` : ""}
        </div>
      </div>
    </div>`;
  }).join("");

  return `
    <div class="row between">
      <div><h2 class="gold-grad" style="font-size:26px">补给商城 · 秘境商盟</h2>
      <div class="small muted" style="margin-top:4px">用打怪赚来的金币购买战斗药水、41 种永久/资源秘药，或在晶石与金币间兑换。持有金币 <b class="c-gold">${fmt(st.gold)}</b>，晶石 <b class="c-blue">${st.crystals}</b>。</div></div>
      <button class="btn btn-gold" data-act="buy-item" data-kind="potion" data-q="1" ${st.gold >= 120 ? "" : "disabled"}>快速买 1 瓶生命药水（120 金）</button>
    </div>
    <div class="grid-3" style="margin-top:14px">
      <div class="card" style="border-color:rgba(255,140,160,.35)">
        <div class="row between"><span class="serif c-red" style="font-size:18px">战斗生命药水</span><span class="chip">持有 ${st.potions}</span></div>
        <p class="small muted" style="margin-top:6px;line-height:1.6">战斗中按 X 或点击药水按钮立即饮用，恢复最大生命值 38% 并净化中毒/灼烧，不消耗回合（单场限 4 次）。</p>
        <div class="row" style="margin-top:10px;gap:6px">
          <button class="btn btn-sm btn-gold" data-act="buy-item" data-kind="potion" data-q="1" ${st.gold >= 120 ? "" : "disabled"}>120 金 / 瓶</button>
          <button class="btn btn-sm" data-act="buy-item" data-kind="potion" data-q="5" ${st.gold >= 600 ? "" : "disabled"}>600 金 / 5 瓶</button>
          <button class="btn btn-sm" data-act="buy-item" data-kind="potion" data-q="10" ${st.gold >= 1200 ? "" : "disabled"}>1200 金 / 10 瓶</button>
        </div>
      </div>
      <div class="card" style="border-color:rgba(138,208,255,.35)">
        <div class="row between"><span class="serif c-blue" style="font-size:18px">金币铸晶（晶石锻造必备）</span><span class="chip">2 晶石 / 次</span></div>
        <p class="small muted" style="margin-top:6px;line-height:1.6">神魂晶石用于灵宠进化、坐骑驯服与神兵觉醒。除战斗掉落、推图里程碑与答题里程碑外，可在此用金币铸造。</p>
        <div class="row" style="margin-top:10px;gap:6px">
          <button class="btn btn-sm btn-gold" data-act="buy-item" data-kind="gold2crystal" data-q="1" ${st.gold >= 300 ? "" : "disabled"}>300 金币 → 2 晶石</button>
          <button class="btn btn-sm" data-act="buy-item" data-kind="gold2crystal" data-q="5" ${st.gold >= 1500 ? "" : "disabled"}>1500 金币 → 10 晶石</button>
        </div>
      </div>
      <div class="card">
        <div class="row between"><span class="serif c-gold" style="font-size:18px">晶石变现（救急金币）</span><span class="chip">应急周转</span></div>
        <p class="small muted" style="margin-top:6px;line-height:1.6">手头金币不足锻造时，可将富余的晶石按 2 枚 = 180 金币的比例兑换成金币。</p>
        <div class="row" style="margin-top:10px;gap:6px">
          <button class="btn btn-sm" data-act="buy-item" data-kind="crystal2gold" data-q="1" ${st.crystals >= 2 ? "" : "disabled"}>2 晶石 → 180 金币</button>
          <button class="btn btn-sm" data-act="buy-item" data-kind="crystal2gold" data-q="5" ${st.crystals >= 10 ? "" : "disabled"}>10 晶石 → 900 金币</button>
        </div>
      </div>
    </div>
    <h3 class="serif c-gold" style="margin-top:22px;font-size:20px">四十一秘药铺 · 永久淬体与资源秘药（共 41 种）</h3>
    <div class="grid-auto" style="margin-top:12px">${cards}</div>`;
}

function renderHero() {
  const stt = computeStats(st);
  const fcur = getForm(st.hero_form), skcur = getSkin(st.active_skin);
  const t = ui.heroTab || "form";

  let body = "";
  if (t === "form") {
    body = `
      <div class="grid-2" style="margin-bottom:14px">
        <div class="panel" style="padding:16px">
          <div class="row between"><h3 class="serif c-gold" style="font-size:20px">境界形态进阶（9 阶）</h3><span class="chip">属性永久加成</span></div>
          <p class="small muted" style="margin:8px 0;line-height:1.65">主角随等级与累计答对题数觉醒 9 种形态。<b>形态加成始终生效</b>；若穿戴了非「本体战甲」的时装皮肤，战斗立绘优先显示时装外观（可去神兵工坊→时装衣橱切回「本体战甲」）。</p>
          <div class="row" style="gap:8px;margin-top:8px">
            <button class="btn btn-sm ${skcur.id !== "default" ? "btn-gold" : ""}" data-act="hero-use-form-art">${skcur.id !== "default" ? "当前穿时装中 · 点击切回本体形态立绘" : `当前显示形态：${esc(fcur.name)}`}</button>
          </div>
          <div class="cond-list" style="margin-top:10px">
            ${[["id", 1], ["id", 2], ["id", 3]].map(() => "").join("")}
            <div class="cond-item ${skcur.id === "default" ? "cond-ok" : "cond-no"}"><span class="ico">${skcur.id === "default" ? "✓" : "◈"}</span><span>当前形态立绘：${esc(skcur.id === "default" ? fcur.name : `被时装【${skcur.name}】覆盖中`)}</span></div>
          </div>
        </div>
        <div class="panel" style="padding:16px">
          <div class="row between"><h3 class="serif c-gold" style="font-size:20px">属性点分配</h3><span class="chip c-gold">可用属性点：${st.stat_points}</span></div>
          <p class="small muted" style="margin:8px 0;line-height:1.6">每次升级获得 3 点自由属性点。可手动分配，或开启自动加点流派（升级瞬间自动分配）。</p>
          <div class="row" style="gap:6px">
            <button class="btn btn-sm ${st.stat_points > 0 ? "btn-gold" : ""}" data-act="alloc-pt" data-stat="atk" ${st.stat_points > 0 ? "" : "disabled"}>攻击 +1（已加 ${st.bonus_atk}）</button>
            <button class="btn btn-sm ${st.stat_points > 0 ? "btn-gold" : ""}" data-act="alloc-pt" data-stat="hp" ${st.stat_points > 0 ? "" : "disabled"}>生命 +1（已加 ${st.bonus_hp}）</button>
            <button class="btn btn-sm ${st.stat_points > 0 ? "btn-gold" : ""}" data-act="alloc-pt" data-stat="df" ${st.stat_points > 0 ? "" : "disabled"}>防御 +1（已加 ${st.bonus_df}）</button>
          </div>
          <div class="row" style="gap:6px;margin-top:10px;flex-wrap:wrap">
            <span class="small muted">加点模式：</span>
            ${Object.keys(GD.autoAllocModes || {off: "手动", balance: "均衡", atk: "输出", def: "防御"}).map(k =>
              `<button class="btn btn-xs ${st.auto_alloc === k ? "btn-gold" : "btn-ghost"}" data-act="alloc-mode" data-m="${k}">${esc((GD.autoAllocModes || {})[k] || k)}</button>`).join("")}
          </div>
        </div>
      </div>
      <div class="grid-auto">
        ${GD.forms.map(f => {
          const un = heroFormUnlocked(f), act = st.hero_form === f.id;
          return `<div class="card" style="padding:12px;border-color:${act ? "#ffd25e" : (un ? "rgba(232,199,123,.4)" : "rgba(232,199,123,.16)")}">
            <div style="height:170px;border-radius:8px;background:radial-gradient(circle at 50% 60%,rgba(255,215,120,.16),rgba(10,16,28,.95));display:flex;align-items:center;justify-content:center;margin-bottom:8px;border:1px solid rgba(232,199,123,.15)">
              ${imgHtml(f.art.idle1 || f.art.idle, "", `style="max-height:164px;max-width:100%;object-fit:contain;${un ? "" : "filter:brightness(.55)"}"`)}
            </div>
            <div class="row between"><span class="serif ${act ? "c-gold" : ""}" style="font-size:15px">${esc(f.name)}</span><span class="chip">${act ? "当前形态" : `第 ${f.id} 阶`}</span></div>
            <div class="tiny c-green" style="margin-top:4px">攻击 +${f.bonus_atk} · 防御 +${f.bonus_df} · 生命 +${f.bonus_hp}</div>
            <div class="small muted" style="margin-top:4px;font-size:11.5px;line-height:1.5">${esc(f.desc || "")}</div>
            ${un ? `<button class="btn btn-sm ${act ? "btn-green" : "btn-gold"}" style="width:100%;margin-top:8px" data-act="hero-form-set" data-id="${f.id}" ${act ? "disabled" : ""}>${act ? "✓ 已激活形态" : "切换为此形态"}</button>`
                 : `<div class="cond-list" style="margin-top:6px">${condHtml([[`人物等级 ≥ ${f.need_lv}（现 ${st.level}）`, st.level >= f.need_lv], [`累计答对 ≥ ${f.need_correct} 题（现 ${st.total_correct}）`, st.total_correct >= f.need_correct]])}</div>
                    <button class="btn btn-xs" style="width:100%;margin-top:6px" disabled>未觉醒</button>`}
          </div>`;
        }).join("")}
      </div>`;
  } else if (t === "bag") {
    body = `<div class="panel" style="padding:14px 16px;margin-bottom:14px">
      <div class="small muted">秘药背包中已储备以下药剂。服用后属性永久提升（或立即获得经验/金币/晶石），所有加成会实时计入战斗属性。</div>
      <div class="row" style="margin-top:8px;gap:12px">
        <span class="chip">永久生命加成 +${st.elixir_perma.hp || 0}</span>
        <span class="chip">永久攻击加成 +${st.elixir_perma.atk || 0}</span>
        <span class="chip">永久防御加成 +${st.elixir_perma.df || 0}</span>
        <span class="chip">永久暴击加成 +${st.elixir_perma.crit || 0}%</span>
      </div>
    </div>
    <div class="grid-auto">
      ${GD.items.filter(it => (st.elixirs[it.key] || 0) > 0).map(it => {
        const effTxt = it.effect === "crit_speed" ? `暴击 +${it.val}%、攻速 +5` : `${EFFECT_LABELS[it.effect] || it.effect} +${it.val}`;
        return `<div class="card" style="padding:12px">
          <div class="row" style="gap:10px;align-items:center">
            <div class="icon-box" style="width:56px;height:56px">${imgHtml(it.iconKey, "", 'style="max-width:52px;max-height:52px;object-fit:contain"')}</div>
            <div class="grow">
              <div class="row between"><span class="serif c-gold">${esc(it.name)}</span><span class="chip c-green">×${st.elixirs[it.key]}</span></div>
              <div class="tiny c-green" style="margin-top:3px">${esc(effTxt)}</div>
            </div>
          </div>
          <button class="btn btn-sm btn-gold" style="width:100%;margin-top:10px" data-act="use-elixir" data-id="${it.key}">立即服用</button>
        </div>`;
      }).join("") || `<div class="card" style="grid-column:1/-1;padding:26px;text-align:center"><div class="muted">秘药背包目前空空如也。去「补给商城」购买 41 种淬体秘药吧！</div><button class="btn btn-gold" style="margin-top:12px" data-act="nav" data-s="shop">前往补给商城</button></div>`}
    </div>`;
  } else {
    body = renderCareerStatsHtml();
  }

  return `
    <div class="grid-side">
      <div>
        ${heroPreviewPanelHtml()}
        <div class="panel" style="margin-top:12px;padding:12px 14px">
          <div class="small c-gold serif">全属性面板</div>
          <table class="tbl" style="margin-top:6px">
            <tr><td class="muted">最大生命</td><td>${fmt(stt.max_hp)}</td><td class="muted">攻击力</td><td>${fmt(stt.atk)}</td></tr>
            <tr><td class="muted">防御力</td><td>${fmt(stt.df)}</td><td class="muted">暴击 / 暴伤</td><td>${stt.crit}% / ${stt.crit_dmg}%</td></tr>
            <tr><td class="muted">攻击速度</td><td>${Math.round(stt.speed)}</td><td class="muted">吸血 / 回春</td><td>${(stt.lifesteal * 100).toFixed(1)}% / ${Math.round(stt.regen)}</td></tr>
            <tr><td class="muted">攻击附魔</td><td>${Math.round(stt.ench)}</td><td class="muted">经验进度</td><td>${st.exp}/${expNeeded(st.level)}</td></tr>
          </table>
        </div>
      </div>
      <div>
        <h2 class="gold-grad" style="font-size:26px">主角养成 · 境界、加点与背包</h2>
        <div class="tabs" style="margin-top:12px">
          <button class="tab-btn ${t === "form" ? "active" : ""}" data-act="hero-tab" data-t="form">境界形态与属性加点</button>
          <button class="tab-btn ${t === "bag" ? "active" : ""}" data-act="hero-tab" data-t="bag">秘药背包</button>
          <button class="tab-btn ${t === "career" ? "active" : ""}" data-act="hero-tab" data-t="career">生涯战绩与存档</button>
        </div>
        ${body}
      </div>
    </div>`;
}

function renderCareerStatsHtml() {
  const acc = st.total_answered ? (st.total_correct / st.total_answered * 100).toFixed(1) : "0.0";
  const wcount = Object.keys(wrongBook).length;
  const ownedPets = Object.values(st.pets).filter(p => p.owned).length;
  const totalKills = Object.values(st.boss_kills_by_rank || {}).reduce((a, b) => a + (Number(b) || 0), 0);
  return `<div class="grid-3">
    <div class="card"><div class="small muted">人物等级 / 职业境界</div><div class="serif c-gold" style="font-size:26px;margin-top:6px">Lv.${st.level} · 第${getForm(st.hero_form).id}阶</div></div>
    <div class="card"><div class="small muted">累计作答 / 答对</div><div class="serif c-blue" style="font-size:26px;margin-top:6px">${fmt(st.total_answered || 0)} / ${fmt(st.total_correct)}</div></div>
    <div class="card"><div class="small muted">总正确率</div><div class="serif c-green" style="font-size:26px;margin-top:6px">${acc}%</div></div>
    <div class="card"><div class="small muted">单场最高连对</div><div class="serif c-gold" style="font-size:26px;margin-top:6px">${st.max_combo || 0}</div></div>
    <div class="card"><div class="small muted">击败魔物总数</div><div class="serif c-gold" style="font-size:26px;margin-top:6px">${fmt(totalKills)}</div></div>
    <div class="card"><div class="small muted">已攻克错题 / 错题本余量</div><div class="serif c-green" style="font-size:26px;margin-top:6px">${st.wrong_cleared || 0} / ${wcount}</div></div>
    <div class="card"><div class="small muted">已觉醒学派 / 契约灵宠</div><div class="serif c-violet" style="font-size:26px;margin-top:6px">${Object.values(st.school_evo).filter(Boolean).length} / 10 ｜ ${ownedPets} / 15</div></div>
    <div class="card"><div class="small muted">通关关卡 / 解锁坐骑</div><div class="serif c-blue" style="font-size:26px;margin-top:6px">${st.cleared.length} 关 ｜ ${Object.keys(st.mounts).filter(k => st.mounts[k]).length} 骑</div></div>
    <div class="card"><div class="small muted">学派神格进化次数</div><div class="serif c-gold" style="font-size:26px;margin-top:6px">${st.evo_trials_won || Object.values(st.school_evo).filter(Boolean).length} 次</div></div>
  </div>
  <div class="card" style="margin-top:14px">
    <h4 class="serif c-gold">7 大题库分类掌握度</h4>
    <table class="tbl" style="margin-top:8px">
      <tr><th>知识分类</th><th>累计答对</th><th>累计作答</th><th>正确率</th></tr>
      ${CATS.map(c => {
        const cor = (st.cat_correct || {})[c] || 0, tot = cor + ((st.cat_wrong || {})[c] || 0);
        return `<tr><td>${esc(c)}</td><td>${cor}</td><td>${tot}</td><td>${tot ? (cor / tot * 100).toFixed(1) : "0.0"}%</td></tr>`;
      }).join("")}
    </table>
  </div>`;
}

function renderDexStats() {
  const t = ui.dexTab || "dex";
  return `
    <div class="tabs">
      <button class="tab-btn ${t === "dex" ? "active" : ""}" data-act="dex-tab" data-t="dex">万妖图鉴（140 种）</button>
      <button class="tab-btn ${t === "stats" ? "active" : ""}" data-act="dex-tab" data-t="stats">生涯战绩与存档管理</button>
    </div>
    ${t === "dex" ? renderMonsterDexHtml(false) : renderCareerStatsHtml() + saveManagePanelHtml()}`;
}

function saveManagePanelHtml() {
  return `<div class="panel frame" style="margin-top:18px;padding:20px">
    <div class="row between"><h3 class="serif gold-grad">存档管理与开源信息</h3><span class="author-badge" style="padding:4px 14px;font-size:12px">作者：张致远</span></div>
    <p class="small muted" style="margin:10px 0;line-height:1.7">网页版存档保存在当前浏览器的 localStorage（与桌面 Tkinter 版存档相互独立）。如果你换电脑或清理浏览器缓存，请先点击「导出存档 JSON」备份！</p>
    <div class="row" style="gap:8px">
      <button class="btn btn-gold" data-act="export-save">导出存档 JSON</button>
      <label class="btn btn-ghost" style="cursor:pointer">导入存档 JSON<input type="file" accept=".json,application/json" style="display:none" data-file="import-save"></label>
      <button class="btn btn-ghost" data-act="save-now">立即手动存档</button>
      <button class="btn btn-danger" data-act="reset-save">重置本地存档</button>
    </div>
    <div class="tiny muted" style="margin-top:14px">开源仓库：<a href="https://github.com/zzyisshen/cangling-python-rpg" target="_blank" rel="noopener">github.com/zzyisshen/cangling-python-rpg</a>（内含 Python 桌面版源码 + 网页版源码 + 56,423 道题库分片与完整 AI 原画工程）</div>
  </div>`;
}
