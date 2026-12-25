// 公网真实访客匿名验证：不带任何本地缓存/认证头直接打开 GitHub Pages 在线游戏
import {spawn, execSync} from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const SITE = process.env.SITE_URL || "https://zzyisshen.github.io/cangling-python-rpg/";
const PROJ = "C:\\Users\\zhangzhiyuan\\DoubaoWork\\chats\\2026-12-24\\new-chat-3";
const OUT = path.join(PROJ, "web_tools", "qa_online_screens");
fs.mkdirSync(OUT, {recursive: true});
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const CDP_PORT = 19333;
const sleep = ms => new Promise(r => setTimeout(r, ms));

const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), "cangling-online-"));
const edgeProc = spawn(EDGE, [
  "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
  "--disable-extensions", `--user-data-dir=${profileDir}`, "--window-size=1440,960",
  `--remote-debugging-port=${CDP_PORT}`, "about:blank"
], {stdio: "ignore"});

let ws = null, msgId = 0;
const pending = new Map();
const httpErrors = [];
const pageErrors = [];

function cleanup() {
  try { if (ws) ws.close(); } catch {}
  try { execSync(`taskkill /PID ${edgeProc.pid} /T /F`, {stdio: "ignore"}); } catch {}
  try { fs.rmSync(profileDir, {recursive: true, force: true}); } catch {}
}
process.on("exit", cleanup);

function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++msgId;
    pending.set(id, {resolve, reject, method});
    ws.send(JSON.stringify({id, method, params}));
  });
}
async function ev(expression) {
  const r = await send("Runtime.evaluate", {expression, awaitPromise: true, returnByValue: true, userGesture: true});
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result ? r.result.value : undefined;
}
async function clickAct(act, extra = "") {
  return ev(`(() => { const el = document.querySelector(${JSON.stringify(`[data-act="${act}"]${extra}`)}); if (!el) return false; el.click(); return true; })()`);
}
async function shot(name) {
  const r = await send("Page.captureScreenshot", {format: "jpeg", quality: 85});
  fs.writeFileSync(path.join(OUT, name + ".jpg"), Buffer.from(r.data, "base64"));
}

try {
  let wsUrl = null;
  for (let i = 0; i < 60 && !wsUrl; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json`)).json();
      wsUrl = (list.find(t => t.type === "page") || {}).webSocketDebuggerUrl || null;
    } catch {}
    if (!wsUrl) await sleep(250);
  }
  ws = new WebSocket(wsUrl);
  await new Promise((res, rej) => { ws.addEventListener("open", res, {once: true}); ws.addEventListener("error", rej, {once: true}); });
  ws.addEventListener("message", e => {
    const m = JSON.parse(e.data);
    if (m.id && pending.has(m.id)) {
      const p = pending.get(m.id); pending.delete(m.id);
      m.error ? p.reject(new Error(m.error.message)) : p.resolve(m.result || {});
      return;
    }
    if (m.method === "Network.responseReceived") {
      const r = m.params.response;
      if (r.url.includes("github.io") && r.status >= 400) httpErrors.push(`${r.status} ${r.url}`);
    } else if (m.method === "Runtime.exceptionThrown") {
      pageErrors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
    }
  });

  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable");
  await send("Emulation.setDeviceMetricsOverride", {width: 1440, height: 960, deviceScaleFactor: 1, mobile: false});

  const t0 = Date.now();
  await send("Page.navigate", {url: SITE});
  let ready = false;
  for (let i = 0; i < 120; i++) {
    if (await ev("window.__GAME_READY__ === true").catch(() => false)) { ready = true; break; }
    await sleep(300);
  }
  const loadSec = ((Date.now() - t0) / 1000).toFixed(1);
  console.log(`公网首屏就绪: ${ready}（耗时 ${loadSec}s），BANK=${await ev("window.BANK ? BANK.length : 0")}`);
  await sleep(1800);
  await shot("online_01_splash");

  await ev(`document.getElementById("splashName").value = "公网试玩"`);
  await clickAct("new-game"); await sleep(1200);
  await ev(`document.querySelectorAll("img").forEach(im => im.loading = "eager"); return true`);
  await sleep(1500);
  await shot("online_02_map");
  const mapBroken = await ev(`Array.from(document.querySelectorAll("img")).filter(im => im.complete && im.naturalWidth === 0).map(im => im.src)`);
  console.log("公网地图裂图数:", mapBroken.length, mapBroken.slice(0, 5));

  await clickAct("start-stage", `[data-stage="1"]`); await sleep(1000);
  await clickAct("act-basic"); await sleep(300);
  const ans = await ev("CUR_B && CUR_B.currentQ ? CUR_B.currentQ.ans : -1");
  await clickAct("battle-opt", `[data-i="${ans}"]`); await sleep(900);
  await shot("online_03_battle_fight");
  const battleState = await ev("CUR_B ? {phase: CUR_B.phase, answered: CUR_B.answered, correct: CUR_B.correct, monHp: CUR_B.monHp} : null");
  console.log("公网战斗真实作答状态:", JSON.stringify(battleState));

  // 手机访客模拟（全新独立页面上下文）
  await send("Emulation.setDeviceMetricsOverride", {width: 390, height: 844, deviceScaleFactor: 2, mobile: true});
  await send("Page.navigate", {url: SITE});
  let mReady = false;
  for (let i = 0; i < 120; i++) { if (await ev("window.__GAME_READY__ === true").catch(() => false)) { mReady = true; break; } await sleep(300); }
  await sleep(800);
  await shot("online_04_mobile_splash");

  const ok = ready && mReady && (await ev("window.BANK.length")) === 56423 && mapBroken.length === 0 &&
             battleState && battleState.answered >= 1 && battleState.correct >= 1 &&
             httpErrors.length === 0 && pageErrors.length === 0;
  console.log("github.io HTTP>=400 数量:", httpErrors.length, httpErrors.slice(0, 10));
  console.log("页面未捕获 JS 异常数:", pageErrors.length, pageErrors.slice(0, 3));
  console.log(ok ? "\n🎉 公网在线游戏真实访客端到端验证：100% 通过" : "\n❌ 公网验证存在未通过项");
  fs.writeFileSync(path.join(PROJ, "web_tools", "qa_online_result.json"), JSON.stringify({ok, loadSec, httpErrors, pageErrors, mapBroken, battleState}, null, 2));
  process.exitCode = ok ? 0 : 1;
} catch (e) {
  console.error("公网测试异常:", e);
  process.exitCode = 1;
} finally {
  cleanup();
}
