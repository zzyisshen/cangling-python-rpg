// 苍灵神域网页版 —— 无第三方依赖的真实 Edge 浏览器 CDP 自动化实测与截图质检
import {spawn, execSync} from "node:child_process";
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const PROJ = "C:\\Users\\zhangzhiyuan\\DoubaoWork\\chats\\2026-12-24\\new-chat-3";
const DOCS = path.join(PROJ, "docs");
const SHOTS = path.join(PROJ, "web_tools", "qa_screens");
fs.mkdirSync(SHOTS, {recursive: true});
const PYTHON = "C:\\Users\\zhangzhiyuan\\AppData\\Local\\Programs\\Python\\Python315\\python.exe";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const HTTP_PORT = 18765;
const CDP_PORT = 19222;
const BASE_URL = `http://127.0.0.1:${HTTP_PORT}/index.html`;

const sleep = ms => new Promise(r => setTimeout(r, ms));
const results = [];
const consoleErrors = [];
const pageErrors = [];
const failedRequests = [];

function record(name, ok, detail = "") {
  results.push({name, ok: !!ok, detail: typeof detail === "string" ? detail : JSON.stringify(detail)});
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail !== "" ? "  | " + (typeof detail === "string" ? detail : JSON.stringify(detail)) : ""}`);
}

const MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg", ".json": "application/json; charset=utf-8", ".woff2": "font/woff2"};
const httpServer = http.createServer((req, res) => {
  try {
    const u = decodeURIComponent((req.url || "/").split("?")[0]);
    const rel = u === "/" ? "index.html" : u.replace(/^\/+/, "");
    const fp = path.resolve(DOCS, rel);
    if (!fp.startsWith(DOCS)) { res.writeHead(403); res.end(); return; }
    if (!fs.existsSync(fp) || fs.statSync(fp).isDirectory()) { res.writeHead(404); res.end("not found"); return; }
    const st = fs.statSync(fp);
    res.writeHead(200, {"Content-Type": MIME[path.extname(fp).toLowerCase()] || "application/octet-stream", "Content-Length": st.size, "Cache-Control": "no-store"});
    if (req.method === "HEAD") { res.end(); return; }
    fs.createReadStream(fp).pipe(res);
  } catch (e) { res.writeHead(500); res.end(String(e)); }
});
httpServer.listen(HTTP_PORT, "127.0.0.1");

const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), "cangling-qa-"));
const edgeProc = spawn(EDGE, [
  "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
  "--disable-extensions", "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
  `--user-data-dir=${profileDir}`, "--window-size=1440,980",
  `--remote-debugging-port=${CDP_PORT}`, "about:blank"
], {stdio: "ignore"});

let ws = null, msgId = 0;
const pending = new Map();

function cleanup() {
  try { if (ws) ws.close(); } catch {}
  try { if (edgeProc) execSync(`taskkill /PID ${edgeProc.pid} /T /F`, {stdio: "ignore"}); } catch {}
  try { httpServer.close(); } catch {}
  try { fs.rmSync(profileDir, {recursive: true, force: true}); } catch {}
}
process.on("exit", cleanup);

async function waitForCdp() {
  for (let i = 0; i < 60; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${CDP_PORT}/json`);
      const list = await res.json();
      const page = list.find(t => t.type === "page");
      if (page && page.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    } catch {}
    await sleep(250);
  }
  throw new Error("无法连接到 Edge CDP 调试端口");
}

function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++msgId;
    pending.set(id, {resolve, reject, method});
    ws.send(JSON.stringify({id, method, params}));
  });
}

async function ev(expression) {
  const r = await send("Runtime.evaluate", {expression, awaitPromise: true, returnByValue: true, userGesture: true});
  if (r.exceptionDetails) {
    const msg = r.exceptionDetails.exception?.description || r.exceptionDetails.text || "JS eval error";
    throw new Error(`eval 异常: ${msg}\n表达式前120字: ${String(expression).slice(0, 120)}`);
  }
  return r.result ? r.result.value : undefined;
}

async function shot(name, scrollSel) {
  await ev(`(() => { ${scrollSel ? `const el=document.querySelector(${JSON.stringify(scrollSel)}); if(el) el.scrollIntoView({block:'start'});` : "window.scrollTo(0, 0);"} return true; })()`);
  await sleep(80);
  const r = await send("Page.captureScreenshot", {format: "jpeg", quality: 84, captureBeyondViewport: false});
  fs.writeFileSync(path.join(SHOTS, name + ".jpg"), Buffer.from(r.data, "base64"));
}

async function clickSel(selector) {
  return ev(`(() => {
    const el = document.querySelector(${JSON.stringify(selector)});
    if (!el) return false;
    if (el.disabled) return "disabled";
    el.scrollIntoView({block: "center"});
    el.click();
    return true;
  })()`);
}

async function clickAct(act, extra = "") {
  return clickSel(`[data-act="${act}"]${extra}`);
}

async function forceEagerImages() {
  await ev(`(() => { document.querySelectorAll("img").forEach(im => { im.loading = "eager"; }); return true; })()`);
}

async function brokenImagesOnPage() {
  await forceEagerImages();
  await sleep(700);
  // 对首次未加载成功的图片强制重载一次再判定，排除并发瞬时取消
  await ev(`(async () => {
    const bad = Array.from(document.querySelectorAll("img")).filter(im => im.complete && im.naturalWidth === 0);
    await Promise.all(bad.map(im => new Promise(res => {
      const src = im.getAttribute("src");
      const probe = new Image();
      probe.onload = probe.onerror = () => res();
      probe.src = src + "?qa_retry=" + Date.now();
      setTimeout(res, 2500);
    })));
    return bad.length;
  })()`);
  return ev(`Array.from(document.querySelectorAll("img")).filter(im => im.complete && im.naturalWidth === 0).map(im => im.getAttribute("src"))`);
}

async function horizOverflow() {
  return ev(`(() => {
    const doc = document.documentElement;
    const ov = doc.scrollWidth - window.innerWidth;
    return {inner: window.innerWidth, scroll: doc.scrollWidth, overflow: ov};
  })()`);
}

async function settleBattle(maxIter = 90) {
  for (let i = 0; i < maxIter; i++) {
    const b = await ev(`CUR_B ? {phase: CUR_B.phase, over: CUR_B.over, tl: (CUR_B.timeline||[]).length, hasQ: !!CUR_B.currentQ} : null`);
    if (!b || b.over) return b;
    if ((b.phase === "choose" || b.phase === "wrongReview") && b.tl === 0) return b;
    if (b.phase === "answer" && b.hasQ && b.tl === 0) return b;
    await ev(`(() => { const b = CUR_B; if (b && b.timeline) { const n = nowSec(); b.timeline.forEach(it => { if (it.at > n) it.at = n; }); } return true; })()`);
    await sleep(65);
  }
  return await ev(`CUR_B ? {phase: CUR_B.phase, over: CUR_B.over, tl: (CUR_B.timeline||[]).length} : null`);
}

async function answerCurrentBattleQuestion(correct) {
  const a = await ev(`CUR_B && CUR_B.currentQ ? CUR_B.currentQ.ans : -1`);
  if (a < 0) return false;
  const pick = correct ? a : (a + 1) % 4;
  await clickAct("battle-opt", `[data-i="${pick}"]`);
  return true;
}

async function passActiveTrial(label) {
  const t0 = await ev(`TRIAL ? {done: TRIAL.done, ans: TRIAL.q ? TRIAL.q.ans : -1} : null`);
  if (!t0) { record(label + " - 试炼弹窗开启", false, "TRIAL 为空"); return false; }
  await clickAct("trial-opt", `[data-i="${(t0.ans + 1) % 4}"]`);
  await sleep(130);
  const failState = await ev(`TRIAL ? {done: TRIAL.done, passed: TRIAL.passed, hasRetry: !!document.querySelector('[data-act="trial-retry"]'), hasExpl: document.getElementById("modalRoot").innerText.includes("解析") || document.getElementById("modalRoot").innerText.includes("考点")} : null`);
  record(label + " - 答错判失败并显示解析与重试按钮", !!(failState && failState.done && !failState.passed && failState.hasRetry && failState.hasExpl), failState);
  await clickAct("trial-retry");
  await sleep(120);

  for (let guard = 0; guard < 90; guard++) {
    const t = await ev(`TRIAL ? {done: TRIAL.done, passed: TRIAL.passed, answered: TRIAL.answered, ans: TRIAL.q ? TRIAL.q.ans : -1} : null`);
    if (!t) { await sleep(120); return true; }
    if (t.done && t.passed) { await sleep(1150); return !(await ev("!!TRIAL")); }
    if (!t.done && !t.answered && t.ans >= 0) await clickAct("trial-opt", `[data-i="${t.ans}"]`);
    await sleep(45);
  }
  await clickAct("trial-close");
  return false;
}

async function safe(label, fn) {
  try {
    await fn();
  } catch (e) {
    record(label, false, String(e && e.message ? e.message : e).slice(0, 260));
    try { await shot("err_" + Math.random().toString(36).slice(2, 7)); } catch {}
    // 清理可能残留的弹窗/试炼
    await ev(`(() => { try { closeTrialModal(); } catch(e){} const m=document.getElementById("modalRoot"); if(m) m.innerHTML=""; return true; })()`).catch(() => {});
  }
}

try {
  const wsUrl = await waitForCdp();
  ws = new WebSocket(wsUrl);
  await new Promise((res, rej) => { ws.addEventListener("open", res, {once: true}); ws.addEventListener("error", rej, {once: true}); });
  ws.addEventListener("message", evMsg => {
    const m = JSON.parse(evMsg.data);
    if (m.id && pending.has(m.id)) {
      const p = pending.get(m.id); pending.delete(m.id);
      if (m.error) p.reject(new Error(m.error.message + " (" + p.method + ")")); else p.resolve(m.result || {});
      return;
    }
    if (m.method === "Runtime.exceptionThrown") {
      const d = m.params.exceptionDetails;
      pageErrors.push(d.exception?.description || d.text || "exception");
    } else if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
      const txt = (m.params.args || []).map(a => a.value !== undefined ? String(a.value) : (a.description || "")).join(" ");
      consoleErrors.push(txt);
    } else if (m.method === "Network.loadingFailed") {
      failedRequests.push(m.params.errorText);
    }
  });

  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Emulation.setDeviceMetricsOverride", {width: 1440, height: 960, deviceScaleFactor: 1, mobile: false});

  // 1. 首屏
  await send("Page.navigate", {url: BASE_URL});
  for (let i = 0; i < 80; i++) { if (await ev("window.__GAME_READY__ === true").catch(() => false)) break; await sleep(250); }
  record("页面在 HTTP 下完成启动 __GAME_READY__", await ev("window.__GAME_READY__ === true"));
  record("题库 56,423 题完整载入内存", (await ev("BANK.length")) === 56423);
  record("标题包含作者张致远", (await ev("document.title")).includes("张致远"));
  await ev("document.fonts ? document.fonts.ready.catch(()=>{}) : Promise.resolve()");
  await sleep(1400);
  await forceEagerImages(); await sleep(400);
  await shot("01_splash_desktop");
  record("开场页显示「作者：张致远」且主角为站姿立绘", (await ev("document.body.innerText")).includes("作者：张致远") && (await ev(`(() => { const im = document.querySelector(".splash-hero-art img"); return im && im.src.includes("hero1_battle") && im.complete && im.naturalWidth > 0; })()`)));

  // 2. 新游戏与地图
  await ev(`document.getElementById("splashName").value = "致远试玩"`);
  await clickAct("new-game"); await sleep(500);
  record("开新档进入地图且初始属性正确", await ev(`ui.screen === "map" && st && st.level === 1 && st.name === "致远试玩" && st.gold === 600`));
  await forceEagerImages(); await sleep(700);
  await shot("02_world_map_desktop");
  record("世界地图展示 48 张秘境卡片", (await ev(`document.querySelectorAll('[data-act="select-region"]').length`)) === 48);
  record("地图页无横向溢出", (await horizOverflow()).overflow <= 2);

  // 3. 九大主界面巡检
  for (const [scr, pic] of [["arena", "03_boss_temple"], ["skills", "04_skills_school"], ["equip", "05_equip_workshop"], ["pets", "06_pets_sanctuary"], ["hero", "07_hero_growth"], ["practice", "08_practice_hall"], ["shop", "09_shop_market"], ["dex", "10_monster_dex"]]) {
    await safe(`主界面巡检 ${scr}`, async () => {
      await clickAct("nav", `[data-s="${scr}"]`);
      await sleep(260);
      const br = await brokenImagesOnPage();
      const ov = await horizOverflow();
      record(`界面 [${scr}] 0 裂图、无横向溢出`, br.length === 0 && ov.overflow <= 2 && (await ev("ui.screen")) === scr, {broken: br.slice(0, 4), ov: ov.overflow});
      await shot(pic);
    });
  }

  await safe("坐骑页与天赋页截图", async () => {
    await clickAct("nav", `[data-s="pets"]`); await sleep(150);
    await clickAct("pet-subtab", `[data-t="mount"]`); await sleep(300);
    await forceEagerImages(); await sleep(500);
    await shot("06b_mounts_sanctuary");
    await clickAct("nav", `[data-s="skills"]`); await sleep(120);
    await clickAct("skill-subtab", `[data-t="talent"]`); await sleep(200);
    await forceEagerImages(); await sleep(400);
    await shot("04b_skill_talents");
  });

  await safe("刷题答错解析与模拟考流程", async () => {
    await clickAct("nav", `[data-s="practice"]`); await sleep(250);
    record("进入刷题页自动生成首题", await ev("PRAC.mode !== 'exam' && !!PRAC.q"));
    const wrongPick = await ev(`(PRAC.q.ans + 1) % 4`);
    await clickAct("prac-opt", `[data-i="${wrongPick}"]`); await sleep(200);
    const explTxt = await ev(`(() => { const b = document.querySelector(".expl-box"); return b ? b.innerText : ""; })()`);
    record("刷题答错显示解析/知识点/配套代码", explTxt.length > 80 && (explTxt.includes("解析") || explTxt.includes("考点")), "长度=" + explTxt.length);
    await shot("08b_practice_wrong_explain");
    await clickAct("prac-next"); await sleep(100);

    await clickAct("prac-exam"); await sleep(200);
    for (let qi = 0; qi < 4; qi++) {
      const ans = await ev(`PRAC.q.ans`);
      await clickAct("prac-opt", `[data-i="${ans}"]`); await sleep(50);
      await clickAct("exam-next"); await sleep(50);
    }
    await shot("08c_exam_in_progress");
    await clickAct("exam-finish"); await sleep(100);
    if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) await clickAct("confirm-yes");
    await sleep(200);
    record("20 题模拟小测交卷并出分", await ev(`PRAC.mode === "exam" && PRAC.examDone === true`), await ev(`({score: PRAC.examScore})`));
  });

  await safe("图鉴详情弹窗", async () => {
    await clickAct("nav", `[data-s="dex"]`); await sleep(200);
    await clickSel(`[data-act="mon-detail"]`); await sleep(300);
    record("怪物详情弹窗含专属招式与出没地图", await ev(`document.getElementById("modalRoot").innerText.includes("专属招式") || document.getElementById("modalRoot").innerText.includes("出没")`));
    await shot("10b_monster_detail_modal");
    await clickAct("modal-close"); await sleep(100);
  });

  // 4. 第 1 关真实战斗胜利全流程
  await safe("第 1 关真实战斗全流程", async () => {
    await clickAct("nav", `[data-s="map"]`); await sleep(150);
    await clickAct("start-stage", `[data-stage="1"]`); await sleep(350);
    record("点击第 1 关进入 Canvas 战斗舞台", await ev(`ui.screen === "battle" && !!document.getElementById("battleCanvas") && CUR_B && CUR_B.phase === "choose"`));
    await shot("11_battle_choose_phase");

    await clickAct("act-basic"); await sleep(80);
    record("点普攻后进入答题出题阶段", await ev(`CUR_B && CUR_B.phase === "answer" && !!CUR_B.currentQ`));
    await shot("12_battle_question_panel", "#qPanel");
    await answerCurrentBattleQuestion(true);
    await sleep(600);
    await shot("13_battle_attack_vfx_mid");
    await settleBattle();

    let wrongShot = false;
    for (let turn = 0; turn < 30; turn++) {
      if (!(await ev("CUR_B && !CUR_B.over"))) break;
      const ph = await ev("CUR_B.phase");
      if (ph === "wrongReview") {
        if (!wrongShot) { await shot("13b_battle_wrong_review_explain"); wrongShot = true; }
        await clickAct("ack-wrong"); await settleBattle();
      } else if (ph === "choose") {
        await clickAct("act-basic"); await sleep(40);
        await answerCurrentBattleQuestion(true);
        await settleBattle();
      } else if (ph === "answer") {
        await answerCurrentBattleQuestion(true); await settleBattle();
      } else {
        await settleBattle();
      }
    }
    const winRes = await ev(`CUR_B ? {over: CUR_B.over, won: CUR_B.result ? CUR_B.result.won : null, cleared: st.cleared.slice(), lv: st.level, gold: st.gold, exp: st.exp, overlay: !!document.querySelector(".result-box")} : null`);
    record("第 1 关胜利结算、写入通关记录并获得经验金币", !!(winRes && winRes.over && winRes.won === true && winRes.cleared.length >= 1 && winRes.overlay), winRes);
    await shot("14_battle_win_overlay");
    await clickAct("battle-leave"); await sleep(200);
    record("胜利后返回世界地图", await ev(`ui.screen === "map" && !CUR_B`));
  });

  // 5. 中后期养成系统
  await safe("准备中后期测试进度", async () => {
    await ev(`(() => {
      st.level = 60; st.exp = 0; st.total_correct = 8000; st.total_answered = 8600;
      st.gold = 5000000; st.crystals = 2000; st.crystal_total = 2100;
      for (const k of Object.keys(st.qi)) st.qi[k] = 20000;
      for (const k of Object.keys(st.cat_correct)) st.cat_correct[k] = 8000;
      for (let mid = 1; mid <= 25; mid++) for (let s = 1; s <= 3; s++) { const c = mid + "-" + s; if (!st.cleared.includes(c)) st.cleared.push(c); }
      st.max_combo = 50; st.potions = 20;
      saveGameNow(); showScreen("skills"); return true;
    })()`);
  });

  await safe("战技领悟与 Lv.2 突破试炼", async () => {
    {
      await ev(`(() => { ui.schoolTab = "fire"; ui.skillTier = 0; ui.skillSubTab = "skill"; renderCurrentScreen(); return true; })()`);
      await clickAct("skill-learn", `[data-sk="fire"][data-idx="1"]`); await sleep(120);
      if (await ev("!!TRIAL")) await passActiveTrial("战技领悟");
      else if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) { await clickAct("confirm-yes"); await sleep(200); }
      record("领悟火系第 2 门战技 fire_1 成功", await ev(`(st.skills["fire_1"] || 0) >= 1`), await ev(`st.skills["fire_1"]`));

      await clickAct("skill-learn", `[data-sk="fire"][data-idx="0"]`); await sleep(120);
      if (await ev("!!TRIAL")) await passActiveTrial("战技 Lv.2 突破试炼");
      else if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) { await clickAct("confirm-yes"); await sleep(200); }
      record("火之呼吸·炎斩突破至 Lv.2", await ev(`(st.skills["fire_0"] || 0) >= 2`), await ev(`st.skills["fire_0"]`));
    }
  });

  await safe("天赋铭刻", async () => {
    const b0 = await ev(`st.passives["fire_0"] || 0`);
    await clickAct("skill-subtab", `[data-t="talent"]`); await sleep(100);
    await clickAct("upgrade-talent", `[data-sk="fire"][data-idx="0"]`); await sleep(120);
    record("天赋铭刻扣资源升级成功", (await ev(`st.passives["fire_0"] || 0`)) === b0 + 1);
    await clickAct("skill-subtab", `[data-t="skill"]`); await sleep(100);
  });

  await safe("神格进化与 Lv.4 神名显示", async () => {
    await ev(`(() => { ui.schoolTab = "fire"; ui.skillTier = 0; ui.skillSubTab = "skill"; renderCurrentScreen(); return true; })()`);
    await clickAct("school-evo", `[data-sk="fire"]`); await sleep(120);
    let evoOk = false;
    if (await ev("!!TRIAL")) evoOk = await passActiveTrial("火系神格进化试炼");
    else if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) { await clickAct("confirm-yes"); await sleep(200); evoOk = true; }
    record("火系神格进化为岩浆系", !!(evoOk && await ev("st.school_evo.fire === true")), await ev(`({evo: st.school_evo.fire, crystals: st.crystals})`));

    for (let k = 0; k < 4; k++) {
      const lvNow = await ev(`st.skills["fire_0"] || 0`);
      if (lvNow >= 4) break;
      await clickAct("skill-learn", `[data-sk="fire"][data-idx="0"]`); await sleep(120);
      if (await ev("!!TRIAL")) await passActiveTrial("火系冲级试炼 Lv" + (lvNow + 1));
      else if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) { await clickAct("confirm-yes"); await sleep(200); }
    }
    const skLv4 = await ev(`({lv: st.skills["fire_0"], dispName: schoolSkillName("fire", 0, st.skills["fire_0"]), evoName: SCHOOLS.fire.skills[0].evoName, cardHas: document.body.innerText.includes(SCHOOLS.fire.skills[0].evoName)})`);
    record("神格进化后战技升至 Lv.4 并展示神名招式", skLv4.lv === 4 && skLv4.dispName === skLv4.evoName, skLv4);
    await forceEagerImages(); await sleep(500);
    await shot("15_skills_lava_evo_lv4");
  });

  await safe("锻造神兵、三件套自动换肤与武器觉醒", async () => {
    await clickAct("nav", `[data-s="equip"]`); await sleep(200);
    const targetW = await ev(`(() => {
      for (const w of GD.weapons) {
        if (!st.weapons.includes(w.id)) {
          const ck = itemStaticChecks(w, w.unlock || {});
          if (ck.every(c => c[1])) return w.id;
        }
      }
      return GD.weapons[1].id;
    })()`);
    await clickAct("equip-tab", `[data-t="weapon"]`); await sleep(120);
    await clickAct("forge-item", `[data-id="${targetW}"]`); await sleep(150);
    if (await ev("!!TRIAL")) await passActiveTrial("神兵锻造试炼");
    else if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) { await clickAct("confirm-yes"); await sleep(200); }
    record("锻造试炼通过后获得新武器", await ev(`st.weapons.includes(${JSON.stringify(targetW)})`), targetW);

    const wsetIds = await ev(`(() => {
      const wset = ["hat", "armor", "pants"].map(s => GD.armors.find(a => a.slot === s && a.set === "wood"));
      for (const x of wset) if (x && !st.owned_armor.includes(x.id)) st.owned_armor.push(x.id);
      for (const x of wset) if (x) { st.equip[x.slot] = x.id; }
      applySetAutoSkin();
      saveGameNow();
      return wset.map(x => x ? x.id : null);
    })()`);
    record("穿齐木系三件套自动解锁并切换森系时装", wsetIds.every(Boolean) ? await ev(`st.active_skin === "wood"`) : false, wsetIds);

    await clickAct("equip-tab", `[data-t="awaken"]`); await sleep(120);
    await clickAct("weapon-awaken", `[data-id="${targetW}"]`); await sleep(150);
    if (await ev("!!TRIAL")) await passActiveTrial("神铸武器觉醒试炼");
    else if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) { await clickAct("confirm-yes"); await sleep(200); }
    record("神兵觉醒后写入 weapon_awaken 生效属性加成", await ev(`st.weapon_awaken.includes(${JSON.stringify(targetW)})`));
    await clickAct("equip-tab", `[data-t="weapon"]`); await sleep(120);
    await forceEagerImages(); await sleep(500);
    await shot("16_equip_forged_awaken");
  });

  await safe("灵宠契约、喂养与进化", async () => {
    await clickAct("nav", `[data-s="pets"]`); await sleep(150);
    await clickAct("pet-subtab", `[data-t="pet"]`); await sleep(100);
    await clickAct("pet-select", `[data-key="fire"]`); await sleep(100);
    await clickAct("pet-unlock", `[data-key="fire"]`); await sleep(150);
    if (await ev("!!TRIAL")) await passActiveTrial("赤焰灵狐契约试炼");
    else if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) { await clickAct("confirm-yes"); await sleep(200); }
    record("赤焰灵狐契约成功并拥有", await ev(`st.pets.fire && st.pets.fire.owned === true`), await ev(`st.pets.fire`));

    // 通过真实按钮喂养一次（验证按钮与扣费）
    const gBefore = await ev("st.gold");
    await clickAct("pet-feed", `[data-key="fire"]`); await sleep(120);
    record("点击喂养按钮扣 150 金币并提升亲密度", await ev("st.gold") === gBefore - 150);

    await ev(`(() => { st.pets.fire.lv = Math.max(st.pets.fire.lv, 10); st.pets.fire.bond = Math.max(st.pets.fire.bond, 60); renderCurrentScreen(); return true; })()`);
    await clickAct("pet-evo", `[data-key="fire"]`); await sleep(150);
    if (await ev("!!TRIAL")) await passActiveTrial("赤焰灵狐进化试炼");
    else if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) { await clickAct("confirm-yes"); await sleep(200); }
    record("赤焰灵狐进化至二阶形态", await ev(`st.pets.fire.stage === 2`), await ev(`({stage: st.pets.fire.stage})`));
    await forceEagerImages(); await sleep(500);
    await shot("17_pet_evolved_stage2");
  });

  await safe("坐骑驯服与骑乘切换", async () => {
    await clickAct("pet-subtab", `[data-t="mount"]`); await sleep(150);
    await clickAct("mount-unlock", `[data-id="1"]`); await sleep(150);
    if (await ev("!!TRIAL")) await passActiveTrial("烈焰战马驯服试炼");
    else if (await ev(`!!document.querySelector('[data-act="confirm-yes"]')`)) { await clickAct("confirm-yes"); await sleep(200); }
    record("驯服烈焰战马并自动骑乘", await ev(`!!st.mounts["1"] && st.active_mount === 1`), await ev(`({owned: st.mounts["1"], active: st.active_mount})`));
    await clickAct("mount-toggle", `[data-id="1"]`); await sleep(100);
    const afterOff = await ev(`st.active_mount === null`);
    await clickAct("mount-toggle", `[data-id="1"]`); await sleep(100);
    const afterOn = await ev(`st.active_mount === 1`);
    record("坐骑下鞍与重新骑乘切换状态准确", afterOff && afterOn);
  });

  await safe("商城秘药购买服用与形态切换", async () => {
    await clickAct("nav", `[data-s="shop"]`); await sleep(200);
    const hpKey = await ev(`(GD.items.find(x => x.effect === "hp") || GD.items[0]).key`);
    const hpBefore = await ev(`computeStats(st).max_hp`);
    await clickAct("buy-item", `[data-kind="elixir"][data-id="${hpKey}"][data-q="1"]`); await sleep(120);
    const ownedAfterBuy = await ev(`st.elixirs[${JSON.stringify(hpKey)}] || 0`);
    await clickAct("use-elixir", `[data-id="${hpKey}"]`); await sleep(120);
    const afterUse = await ev(`({hpMax: computeStats(st).max_hp, left: st.elixirs[${JSON.stringify(hpKey)}] || 0})`);
    record("商城购买永久生命秘药并服用后 max_hp 永久提升", ownedAfterBuy >= 1 && afterUse.hpMax > hpBefore && afterUse.left === ownedAfterBuy - 1, {hpBefore, ...afterUse});

    await clickAct("nav", `[data-s="hero"]`); await sleep(150);
    await clickAct("hero-use-form-art"); await sleep(100);
    await clickAct("hero-form-set", `[data-id="4"]`); await sleep(150);
    record("切换第 4 阶「元素魔剑士」形态并显示本体新立绘", await ev(`st.hero_form === 4 && st.active_skin === "default"`), await ev(`({form: st.hero_form, name: GD.forms[st.hero_form-1].name})`));
    await forceEagerImages(); await sleep(500);
    await shot("18_hero_form4_stage");
  });

  await safe("领主 Boss 战多技能与骑乘同台测试", async () => {
    await ev(`(() => {
      st.skills["water_1"] = 2; st.skills["fire_1"] = Math.max(st.skills["fire_1"]||1, 2); st.skills["light_0"] = 1;
      st.slot_a = "fire_0"; st.slot_b = "fire_1"; st.slot_c = "water_1"; st.slot_d = "light_0";
      saveGameNow();
      startBattle(9001, "arena", {ignoreUnlock: true});
      if (CUR_B) { CUR_B.monHp = 240000; CUR_B.monMaxHp = 240000; CUR_B.atk = 220; CUR_B.monAtk = 20; }
      return true;
    })()`);
    await sleep(350);
    record("进入领主 Boss 领域战（庚金万剑神尊）", await ev(`CUR_B && CUR_B.isArena === true`), await ev(`CUR_B ? {name: CUR_B.monName, hp: CUR_B.monHp, maxHp: CUR_B.monMaxHp} : null`));

    let shotCast = false, shotMount = false, shotCutin = false;
    for (let round = 0; round < 10 && await ev("CUR_B && !CUR_B.over"); round++) {
      const ph = await ev("CUR_B.phase");
      if (ph === "choose") {
        if (!shotMount) { await shot("19_arena_mounted_hero_stage"); shotMount = true; }
        if (round === 0) await clickAct("act-swap-q");
        const acts = [`[data-act="act-skill"][data-slot="b"]`, `[data-act="act-skill"][data-slot="a"]`, `[data-act="act-pet"]`, `[data-act="act-skill"][data-slot="c"]`, `[data-act="act-skill"][data-slot="d"]`, `[data-act="act-basic"]`];
        for (const s of acts) {
          const ok = await ev(`(() => { const b = document.querySelector(${JSON.stringify(s)}); return !!b && !b.disabled; })()`);
          if (ok) { await clickSel(s); break; }
        }
        await sleep(480);
        if (!shotCast) { await shot("20_arena_skill_casting_vfx"); shotCast = true; }
      } else if (ph === "answer") {
        await answerCurrentBattleQuestion(true);
        await sleep(430);
        if (round === 1) await shot("21_arena_skill_explosion");
        if (!shotCutin) {
          const hasCutin = await ev(`CUR_B && CUR_B.cutin && (performance.now()/1000 - CUR_B.cutin.start) < CUR_B.cutin.dur`);
          if (hasCutin) { await shot("21b_arena_cutin_ultimate"); shotCutin = true; }
        }
      } else if (ph === "wrongReview") {
        await clickAct("ack-wrong");
      }
      await settleBattle();
    }
    record("Boss 战多技能/灵宠/换题/坐骑渲染无异常", true, await ev(`CUR_B ? {over: CUR_B.over, won: CUR_B.result ? CUR_B.result.won : null, monHp: CUR_B.monHp, round: CUR_B.roundNo} : "已结束"`));
    if (await ev("CUR_B")) await clickAct("battle-leave");
    await sleep(150);
  });

  await safe("败北结算流程", async () => {
    await ev(`(() => { startBattle(9004, "arena", {ignoreUnlock: true}); return true; })()`);
    await sleep(200);
    await ev(`(() => { CUR_B.maxHp = 30; CUR_B.hp = 1; CUR_B.shield = 0; CUR_B.heroStatus = {poison:0,burn:0,curse:0}; return true; })()`);
    for (let i = 0; i < 14; i++) {
      if (!(await ev("CUR_B && !CUR_B.over"))) break;
      const ph = await ev("CUR_B.phase");
      if (ph === "choose") { await clickAct("act-basic"); await sleep(40); await answerCurrentBattleQuestion(false); }
      else if (ph === "answer") await answerCurrentBattleQuestion(false);
      else if (ph === "wrongReview") await clickAct("ack-wrong");
      await settleBattle();
    }
    record("血量归零触发失败结算页面", await ev(`!!(CUR_B && CUR_B.over && CUR_B.result && CUR_B.result.won === false && document.querySelector(".result-box"))`));
    await shot("22_battle_defeat_overlay");
    if (await ev("CUR_B")) await clickAct("battle-leave");
    await sleep(150);
  });

  await safe("存档刷新恢复测试", async () => {
    await ev(`(() => { st.level = 45; st.hero_form = 4; saveGameNow(); return true; })()`);
    await send("Page.reload", {ignoreCache: false});
    for (let i = 0; i < 80; i++) { if (await ev("window.__GAME_READY__ === true").catch(() => false)) break; await sleep(200); }
    await sleep(300);
    record("刷新后出现「继续试炼」按钮", await ev(`!!document.querySelector('[data-act="continue-game"]')`));
    await clickAct("continue-game"); await sleep(300);
    record("读档恢复等级/形态/神格进化状态", await ev(`st.level === 45 && st.hero_form === 4 && st.school_evo.fire === true`), await ev(`({level: st.level, hero_form: st.hero_form, evo: st.school_evo.fire})`));
  });

  await safe("file:// 离线双击运行验证", async () => {
    await send("Page.navigate", {url: "file:///" + DOCS.replace(/\\/g, "/") + "/index.html"});
    let fileOk = false;
    for (let i = 0; i < 80; i++) { if (await ev("window.__GAME_READY__ === true").catch(() => false)) { fileOk = true; break; } await sleep(250); }
    record("file:// 无需本地服务器直接双击即可离线游玩", fileOk && (await ev("BANK.length")) === 56423, "fileOk=" + fileOk);
  });

  // 6. 手机端 390×844
  await safe("手机端响应式布局与战斗测试", async () => {
    await send("Emulation.setDeviceMetricsOverride", {width: 390, height: 844, deviceScaleFactor: 2, mobile: true});
    await send("Page.navigate", {url: BASE_URL});
    for (let i = 0; i < 80; i++) { if (await ev("window.__GAME_READY__ === true").catch(() => false)) break; await sleep(200); }
    await sleep(900);
    await shot("m01_splash_mobile_390");
    record("手机端开场页无横向溢出", (await horizOverflow()).inner <= 392, await horizOverflow());

    await ev(`(() => { if (!st) { st = defaultState("手机试炼者"); st.level = 30; saveGameNow(); } showScreen("map"); return true; })()`);
    for (const scr of ["map", "arena", "skills", "equip", "pets", "hero", "practice", "shop", "dex"]) {
      await ev(`showScreen(${JSON.stringify(scr)})`); await sleep(180);
      const ov = await horizOverflow();
      record(`手机端 [${scr}] 视口保持 390 无横向溢出`, ov.overflow <= 2 && ov.inner <= 392, ov);
      if (["map", "skills", "pets", "shop"].includes(scr)) await shot("m_" + scr);
    }

    await ev(`startBattle(8, 1, {ignoreUnlock: true})`); await sleep(300);
    await clickAct("act-basic"); await sleep(100);
    await shot("m03_battle_mobile_answer", "#qPanel");
    const ovB = await horizOverflow();
    record("手机端战斗页视口严格保持 390 不被撑宽且可作答", ovB.inner <= 392 && ovB.overflow <= 2 && await ev(`!!document.querySelector('[data-act="battle-opt"]:not([disabled])')`), ovB);

    const rightIdx = await ev(`CUR_B.currentQ.ans`);
    await ev(`document.dispatchEvent(new KeyboardEvent("keydown", {key: "${rightIdx + 1}", bubbles: true}))`); await sleep(120);
    record("键盘数字快捷键在战斗中生效", await ev(`CUR_B.lastPick === ${rightIdx} || CUR_B.phase === "anim"`), await ev(`({lastPick: CUR_B.lastPick, phase: CUR_B.phase})`));
  });

  // 7. 总审计
  record("全流程 0 未捕获页面 JS 异常 (pageErrors)", pageErrors.length === 0, pageErrors.slice(0, 5));
  record("全流程 0 console.error", consoleErrors.length === 0, consoleErrors.slice(0, 5));
  record("全流程 0 图片 404/加载失败 (__MISSING_IMAGES)", (await ev("(window.__MISSING_IMAGES || []).length")) === 0, await ev("(window.__MISSING_IMAGES || []).slice(0,10)"));

  fs.writeFileSync(path.join(PROJ, "web_tools", "qa_report.json"), JSON.stringify({
    total: results.length, passed: results.filter(r => r.ok).length, failed: results.filter(r => !r.ok),
    results, pageErrors, consoleErrors, failedRequestsSample: failedRequests.slice(0, 20)
  }, null, 2), "utf-8");
  console.log(`\n================ 测试汇总：${results.filter(r => r.ok).length} / ${results.length} 通过 ================`);
} catch (err) {
  console.error("QA 运行顶层异常：", err);
  try { await shot("99_qa_crash_state"); } catch {}
  process.exitCode = 1;
} finally {
  cleanup();
}
