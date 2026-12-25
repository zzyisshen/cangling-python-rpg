
// =========================================================================
// 三段式解析与代码高亮
// =========================================================================
const PY_KW = /^(def|class|return|if|elif|else|for|while|in|is|not|and|or|import|from|as|pass|break|continue|True|False|None|lambda|try|except|finally|raise|with|global|nonlocal|yield|assert|del|async|await|print|len|range|str|int|float|list|dict|set|tuple|input|open|sum|max|min|sorted)$/;
function codeHighlight(code) {
  const raw = String(code || "");
  const re = /(#[^\n]*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"[^"\n]*"|'[^'\n]*')|\b([A-Za-z_][A-Za-z0-9_]*)\b|(\d+(?:\.\d+)?)/g;
  let out = "", last = 0, m;
  while ((m = re.exec(raw)) !== null) {
    out += esc(raw.slice(last, m.index));
    if (m[1]) out += `<span class="tok-cm">${esc(m[1])}</span>`;
    else if (m[2]) out += `<span class="tok-str">${esc(m[2])}</span>`;
    else if (m[3]) {
      if (PY_KW.test(m[3])) out += `<span class="tok-kw">${esc(m[3])}</span>`;
      else out += esc(m[3]);
    } else if (m[4]) out += `<span class="tok-num">${esc(m[4])}</span>`;
    last = re.lastIndex;
  }
  out += esc(raw.slice(last));
  return out;
}
function qParts(q) {
  const catName = CATS[q.cat] || CATS[0];
  const note = CAT_NOTES[catName] || ["Python 核心语法规则", "注意边界条件与默认值"];
  let main = String(q.e || "").replace(/^【本题解析】\s*/, "").trim();
  return {main, note: note[0], confuse: note[1], demo: note[2], catName};
}
function explainHtml(q, compact) {
  const p = qParts(q);
  return `<div class="expl-box">
    <div class="expl-sec">
      <div class="expl-h"><span>✦ 本题解析 · 【${esc(p.catName)}】 ${stars(q.diff)}</span></div>
      <div class="expl-body">${esc(p.main)}</div>
    </div>
    <div class="expl-sec">
      <div class="expl-h"><span>✦ 相关知识点与易混概念</span></div>
      <div class="expl-body"><b class="c-gold">核心考点：</b>${esc(p.note)}<br><b class="c-red">易混提醒：</b>${esc(p.confuse)}</div>
    </div>
    <div class="expl-sec">
      <div class="expl-h"><span>✦ 配套小例子（代码片段）</span><button class="btn btn-xs btn-ghost" data-act="copy-code" data-qidx="${q.idx}">复制代码</button></div>
      <pre class="code-block">${codeHighlight(p.demo)}</pre>
    </div>
  </div>`;
}
function copyQuestionCode(qidx) {
  const q = BANK[Number(qidx)];
  if (!q) return;
  const txt = qParts(q).demo;
  const done = () => toast("配套代码已复制到剪贴板，可粘贴到 Python 里亲手运行验证！");
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(txt).then(done).catch(() => fallbackCopy(txt, done));
  } else fallbackCopy(txt, done);
}
function fallbackCopy(txt, done) {
  const ta = document.createElement("textarea");
  ta.value = txt; ta.style.position = "fixed"; ta.style.opacity = "0";
  document.body.appendChild(ta); ta.select();
  try { document.execCommand("copy"); done(); } catch (e) {}
  document.body.removeChild(ta);
}

function catIndicesFromNames(cats) {
  if (!cats || !cats.length) return CATS.map((_, i) => i);
  const out = [];
  for (const c of cats) {
    const idx = CATS.indexOf(c);
    if (idx >= 0 && !out.includes(idx)) out.push(idx);
  }
  return out.length ? out : CATS.map((_, i) => i);
}

// 从指定分类/难度抽取 n 道不重复题（快速抽样，不整库扫描）
function pickQuestions(cats, n, opts) {
  opts = opts || {};
  const cidxs = catIndicesFromNames(cats);
  const diff = opts.diff || 0;
  const excl = opts.exclude || null;
  const out = [], used = new Set(excl ? Array.from(excl) : []);
  let tries = 0;
  const maxTries = Math.max(300, n * 160);
  while (out.length < n && tries < maxTries) {
    tries++;
    const ci = choice(cidxs);
    const arr = BANK_BY_CAT[ci];
    if (!arr || !arr.length) continue;
    const q = arr[Math.floor(Math.random() * arr.length)];
    if (used.has(q.idx)) continue;
    if (diff && q.diff !== diff) continue;
    used.add(q.idx);
    out.push(q);
  }
  // 若某难度题库稀缺导致不足，放宽难度补齐
  while (out.length < n && tries < maxTries * 4) {
    tries++;
    const ci = choice(cidxs), arr = BANK_BY_CAT[ci];
    const q = arr[Math.floor(Math.random() * arr.length)];
    if (used.has(q.idx)) continue;
    used.add(q.idx); out.push(q);
  }
  return out;
}

// =========================================================================
// 限时连对试炼系统（锻造 / 悟道 / 神格进化 / 宠物契约 / 坐骑驯服 共用）
// 规则与桌面 start_trial 一致：每题限时内连续答对 N 题，答错或超时即失败
// =========================================================================
let TRIAL = null;
function startTrial(title, cfg, onPass) {
  cfg = cfg || {};
  const need = cfg.count || 0;
  if (need <= 0) { onPass && onPass(); return; }
  TRIAL = {
    title: title || "试炼挑战", cats: cfg.cats || [CATS[0]], need,
    time: cfg.time || 30, streak: 0, q: null, deadline: 0,
    answered: false, picked: -1, done: false, passed: false,
    onPass, reason: "", token: Math.random()
  };
  nextTrialQ();
  renderTrialModal();
}
function nextTrialQ() {
  if (!TRIAL) return;
  TRIAL.q = pickQuestions(TRIAL.cats, 1, {})[0] || BANK[Math.floor(Math.random() * BANK.length)];
  TRIAL.answered = false; TRIAL.picked = -1;
  TRIAL.deadline = performance.now() + TRIAL.time * 1000;
  renderTrialModal();
}
function closeTrialModal(silent) {
  TRIAL = null;
  document.getElementById("modalRoot").innerHTML = "";
  if (!silent) saveGameNow();
}
function renderTrialModal() {
  if (!TRIAL) return;
  const t = TRIAL;
  const root = document.getElementById("modalRoot");
  let body = "";
  const q = t.q;
  const optsHtml = q ? [0, 1, 2, 3].map(i => {
    let cls = "opt-btn";
    if (t.answered) {
      if (i === q.ans) cls += " opt-correct";
      else if (i === t.picked) cls += " opt-wrong";
      else cls += " opt-dim";
    }
    return `<button class="${cls}" data-act="trial-opt" data-i="${i}" ${t.answered || t.done ? "disabled" : ""}>
      <span class="opt-letter">${"ABCD"[i]}</span><span class="opt-txt">${esc(q.opts[i])}</span></button>`;
  }).join("") : "";

  if (!t.done) {
    body = `
      <div class="row between" style="margin:10px 0 8px">
        <span class="chip">当前连对 <b id="trialStreakNum">${t.streak}</b> / ${t.need} 题</span>
        <span class="chip" id="trialTimeText">剩余 ${t.time}.0s</span>
      </div>
      <div class="bar" style="height:7px;margin-bottom:10px"><div class="bar-fill bar-exp" id="trialTimerBar" style="width:100%"></div></div>
      <div class="q-stem" style="max-height:230px;font-size:16px">${esc(q.q)}</div>
      <div class="opts-grid">${optsHtml}</div>
      <p class="small muted" style="margin:10px 0 0">规则：每题限时 ${t.time} 秒内作答，<b class="c-gold">连续答对 ${t.need} 题</b>即通过试炼；答错任意一题或超时立即失败。试炼作答同样计入修为与知识点掌握！</p>`;
  } else if (t.passed) {
    body = `<div style="text-align:center;padding:28px 10px">
      <div class="serif gold-grad" style="font-size:34px">试炼突破 · 道心圆满</div>
      <p class="c-green" style="font-size:16px;margin-top:12px">限时内连续答对 ${t.need} 题，试炼通过！</p>
      <p class="muted small">正在结算成果…</p></div>`;
  } else {
    body = `<div style="margin-top:12px;padding:14px;border-radius:10px;background:rgba(130,30,48,.2);border:1px solid rgba(255,143,163,.4)">
        <div class="serif c-red" style="font-size:22px">试炼未通过 · ${esc(t.reason)}</div>
        <div class="small muted" style="margin-top:4px">止步于第 ${t.streak} 连对（目标 ${t.need} 连对）。别灰心，看完解析再战一次！</div>
      </div>
      <div class="q-stem" style="margin-top:12px;font-size:15px">${esc(q.q)}</div>
      <div class="opts-grid">${optsHtml}</div>
      <p class="small" style="margin-top:10px">正确答案：<b class="c-green">${"ABCD"[q.ans]} — ${esc(q.opts[q.ans])}</b></p>
      ${explainHtml(q)}
      <div class="row" style="margin-top:16px;justify-content:flex-end">
        <button class="btn" data-act="trial-close">暂退修炼</button>
        <button class="btn btn-gold" data-act="trial-retry">立即重新挑战</button>
      </div>`;
  }
  root.innerHTML = `<div class="modal-mask"><div class="modal-box panel frame">
    <div class="row between">
      <div><div class="serif gold-grad" style="font-size:22px">${esc(t.title)}</div>
      <div class="small muted" style="margin-top:4px">考点范围：${esc(t.cats.join(" / "))}</div></div>
      <button class="modal-close" data-act="trial-close">退出试炼</button>
    </div>
    ${body}
  </div></div>`;
}
function trialAnswer(i) {
  const t = TRIAL;
  if (!t || t.done || t.answered || !t.q) return;
  t.answered = true; t.picked = i;
  const ok = (i === t.q.ans);
  recordAnswer(t.q, ok);
  SoundFX.play(ok ? "ok" : "wrong");
  if (ok) {
    t.streak += 1;
    if (t.streak >= t.need) {
      t.done = true; t.passed = true;
      renderTrialModal();
      const cb = t.onPass, tok = t.token;
      setTimeout(() => {
        if (!TRIAL || TRIAL.token !== tok) return;
        TRIAL = null;
        document.getElementById("modalRoot").innerHTML = "";
        cb && cb();
        refreshTopbar();
        saveGameNow();
      }, 900);
      return;
    }
    nextTrialQ();
  } else {
    t.done = true; t.passed = false;
    t.reason = `第 ${t.streak + 1} 题答错（正确答案 ${"ABCD"[t.q.ans]}）`;
    renderTrialModal();
  }
}
function trialTimeout() {
  const t = TRIAL;
  if (!t || t.done || t.answered) return;
  t.answered = true; t.picked = -1; t.done = true; t.passed = false;
  t.reason = "作答超时";
  wrongBook[t.q.idx] = (wrongBook[t.q.idx] || 0) + 1;
  st.cat_wrong[CATS[t.q.cat]] = (st.cat_wrong[CATS[t.q.cat]] || 0) + 1;
  st.total_answered++;
  SoundFX.play("wrong");
  saveGame();
  renderTrialModal();
}
function tickTrial() {
  const t = TRIAL;
  if (!t || t.done || t.answered) return;
  const rem = Math.max(0, (t.deadline - performance.now()) / 1000);
  const bar = document.getElementById("trialTimerBar");
  const txt = document.getElementById("trialTimeText");
  if (bar) { bar.style.width = (rem / t.time * 100).toFixed(1) + "%"; bar.style.background = rem < 6 ? "#ff6e83" : ""; }
  if (txt) txt.textContent = "剩余 " + rem.toFixed(1) + "s";
  if (rem <= 0) trialTimeout();
}

// =========================================================================
// 刷题修炼中心（7 大考点 / 难度 / 薄弱优先 / 错题本 / 20 题模拟小测）
// =========================================================================
const PRAC = {
  catIdx: -1, diff: 0, mode: "normal", // normal | weak | wrong | exam
  q: null, answered: false, picked: -1,
  recent: [], recentSet: new Set(),
  sAns: 0, sOk: 0, sStreak: 0, sBest: 0,
  examList: [], examIdx: 0, examPicks: [], examDeadline: 0, examDone: false, examScore: 0
};
function wrongBookList() {
  return Object.keys(wrongBook).map(k => BANK[Number(k)]).filter(Boolean).sort((a, b) => (wrongBook[b.idx] || 0) - (wrongBook[a.idx] || 0));
}
function drawPracticeQ() {
  PRAC.answered = false; PRAC.picked = -1;
  if (PRAC.mode === "wrong") {
    let pool = wrongBookList().filter(q =>
      (PRAC.catIdx < 0 || q.cat === PRAC.catIdx) && (!PRAC.diff || q.diff === PRAC.diff));
    pool = pool.filter(q => !PRAC.recentSet.has(q.idx)).concat(pool.filter(q => PRAC.recentSet.has(q.idx)));
    PRAC.q = pool[0] || null;
  } else {
    const cats = PRAC.catIdx < 0 ? null : [CATS[PRAC.catIdx]];
    let cand = pickQuestions(cats, PRAC.mode === "weak" ? 4 : 3, {diff: PRAC.diff, exclude: PRAC.recentSet});
    if (!cand.length) cand = pickQuestions(cats, 1, {diff: PRAC.diff});
    let q = choice(cand);
    if (PRAC.mode === "weak" && cand.length > 1) {
      cand.sort((a, b) => ((st.cat_wrong[CATS[b.cat]] || 0) - (st.cat_correct[CATS[b.cat]] || 0)) - ((st.cat_wrong[CATS[a.cat]] || 0) - (st.cat_correct[CATS[a.cat]] || 0)));
      q = cand[0];
    }
    PRAC.q = q || null;
  }
  if (PRAC.q) {
    PRAC.recent.push(PRAC.q.idx); PRAC.recentSet.add(PRAC.q.idx);
    if (PRAC.recent.length > 120) {
      const old = PRAC.recent.shift();
      if (!PRAC.recent.includes(old)) PRAC.recentSet.delete(old);
    }
  }
}
function startExamMode() {
  const list = [];
  for (let ci = 0; ci < CATS.length; ci++) {
    const take = (ci < 6) ? 3 : 2; // 共 20 题
    list.push(...pickQuestions([CATS[ci]], take, {}));
  }
  PRAC.mode = "exam"; PRAC.examList = shuffle(list); PRAC.examIdx = 0;
  PRAC.examPicks = new Array(PRAC.examList.length).fill(-1);
  PRAC.examDeadline = performance.now() + 25 * 60 * 1000;
  PRAC.examDone = false; PRAC.q = PRAC.examList[0]; PRAC.answered = false;
  renderCurrentScreen();
}
function finishExam() {
  if (PRAC.examDone) return;
  PRAC.examDone = true;
  let okCnt = 0;
  PRAC.examList.forEach((q, i) => {
    const p = PRAC.examPicks[i] !== undefined ? PRAC.examPicks[i] : -1;
    const ok = p === q.ans;
    if (ok) okCnt++;
    recordAnswer(q, ok);
  });
  const score = Math.round(okCnt / PRAC.examList.length * 100);
  PRAC.examScore = score;
  const bonusG = 60 + okCnt * 12;
  st.gold += bonusG;
  toast(`模拟小测交卷：得分 ${score} 分，答对 ${okCnt}/20！获得修炼金币 +${bonusG}`);
  SoundFX.play(score >= 60 ? "win" : "wrong");
  saveGame();
  renderCurrentScreen();
}
function answerPractice(i) {
  if (!PRAC.q) return;
  if (PRAC.mode === "exam") {
    if (PRAC.examDone) return;
    PRAC.examPicks[PRAC.examIdx] = i;
    renderCurrentScreen();
    return;
  }
  if (PRAC.answered) return;
  PRAC.answered = true; PRAC.picked = i;
  const ok = (i === PRAC.q.ans);
  PRAC.sAns++; if (ok) { PRAC.sOk++; PRAC.sStreak++; PRAC.sBest = Math.max(PRAC.sBest, PRAC.sStreak); } else PRAC.sStreak = 0;
  recordAnswer(PRAC.q, ok);
  if (ok) { st.gold += 8 + PRAC.q.diff * 3; }
  SoundFX.play(ok ? "ok" : "wrong");
  saveGame();
  renderCurrentScreen();
  refreshTopbar();
}
function nextPracticeQ() {
  if (PRAC.mode === "exam") {
    if (!PRAC.examDone) {
      if (PRAC.examIdx < PRAC.examList.length - 1) {
        PRAC.examIdx++; PRAC.q = PRAC.examList[PRAC.examIdx];
        renderCurrentScreen();
      } else {
        finishExam();
      }
    }
    return;
  }
  drawPracticeQ();
  renderCurrentScreen();
}

function renderPractice() {
  const wrongCount = Object.keys(wrongBook).length;
  const sAcc = PRAC.sAns ? Math.round(PRAC.sOk / PRAC.sAns * 100) : 0;
  let headHtml = `
    <div class="row between">
      <div>
        <h2 class="gold-grad" style="font-size:25px">刷题修炼 · 二级 Python 真题道场</h2>
        <div class="small muted" style="margin-top:4px">题库共 <b class="c-gold">${fmt(BM.count)}</b> 道经过去重与三段式精编的二级 Python 题目。答对获得金币与学派修为；答错自动进入错题本，错题重练答对可攻克错题并解锁深渊系灵宠条件。</div>
      </div>
      <div class="row">
        <button class="btn btn-gold" data-act="prac-exam">20 题模拟小测（25分钟）</button>
      </div>
    </div>`;

  // 模拟考模式界面
  if (PRAC.mode === "exam") {
    if (!PRAC.examDone) {
      const q = PRAC.q, pick = PRAC.examPicks[PRAC.examIdx];
      const navChips = PRAC.examList.map((_, i) => `<button class="btn btn-xs ${i === PRAC.examIdx ? "btn-gold" : (PRAC.examPicks[i] >= 0 ? "btn-green" : "btn-ghost")}" data-act="exam-jump" data-i="${i}">${i + 1}</button>`).join("");
      return `<div class="panel frame" style="padding:20px 22px">
        <div class="row between">
          <div><span class="chip">二级模拟小测 · 第 ${PRAC.examIdx + 1} / 20 题</span> <span class="chip" id="examTimer">剩余 25:00</span></div>
          <button class="btn btn-sm btn-danger" data-act="exam-finish">交卷并查看解析</button>
        </div>
        <div class="row" style="margin-top:10px;gap:4px">${navChips}</div>
        <div class="row between" style="margin-top:14px"><span class="chip">${esc(CATS[q.cat])} · ${stars(q.diff)}</span></div>
        <div class="q-stem" style="margin-top:8px">${esc(q.q)}</div>
        <div class="opts-grid">
          ${[0, 1, 2, 3].map(i => `<button class="opt-btn ${pick === i ? "opt-correct" : ""}" data-act="prac-opt" data-i="${i}"><span class="opt-letter">${"ABCD"[i]}</span><span class="opt-txt">${esc(q.opts[i])}</span></button>`).join("")}
        </div>
        <div class="row between" style="margin-top:14px">
          <button class="btn btn-ghost" data-act="prac-quit-exam">退出模拟考</button>
          <div class="row">
            <button class="btn" data-act="exam-prev" ${PRAC.examIdx === 0 ? "disabled" : ""}>上一题</button>
            <button class="btn btn-gold" data-act="exam-next">${PRAC.examIdx === PRAC.examList.length - 1 ? "完成作答（去交卷）" : "下一题"}</button>
          </div>
        </div>
      </div>`;
    }
    // 考后成绩单 + 逐题精讲
    const okCnt = PRAC.examList.filter((q, i) => PRAC.examPicks[i] === q.ans).length;
    const catStat = {};
    PRAC.examList.forEach((q, i) => {
      const cn = CATS[q.cat];
      if (!catStat[cn]) catStat[cn] = [0, 0];
      catStat[cn][1]++;
      if (PRAC.examPicks[i] === q.ans) catStat[cn][0]++;
    });
    const review = PRAC.examList.map((q, i) => {
      const p = PRAC.examPicks[i] !== undefined ? PRAC.examPicks[i] : -1;
      const ok = p === q.ans;
      return `<div class="card" style="margin-top:10px;border-left:3px solid ${ok ? "#58e297" : "#ff6e83"}">
        <div class="row between"><span class="chip">第 ${i + 1} 题 · ${esc(CATS[q.cat])}</span><b class="${ok ? "c-green" : "c-red"}">${ok ? "回答正确" : "未答对（你的答案：" + (p >= 0 ? "ABCD"[p] : "未选") + "，正确：" + "ABCD"[q.ans] + "）"}</b></div>
        <div class="q-stem" style="margin-top:8px;font-size:14.5px">${esc(q.q)}</div>
        <div class="small" style="margin-top:6px">A. ${esc(q.opts[0])}　B. ${esc(q.opts[1])}　C. ${esc(q.opts[2])}　D. ${esc(q.opts[3])}</div>
        ${!ok ? explainHtml(q) : `<details style="margin-top:8px"><summary class="small c-gold" style="cursor:pointer">查看本题解析与配套代码</summary>${explainHtml(q)}</details>`}
      </div>`;
    }).join("");
    return `<div class="panel frame" style="padding:22px">
      <div class="row between">
        <div><h2 class="gold-grad" style="font-size:26px">模拟小测成绩单 · ${PRAC.examScore} 分</h2>
        <div class="muted small" style="margin-top:4px">答对 ${okCnt} / ${PRAC.examList.length} 题 · 参考过线水平 60 分 ${PRAC.examScore >= 60 ? '<b class="c-green">已达过线水平，继续保持！</b>' : '<b class="c-red">重点看下面错题解析，针对性补强</b>'}</div></div>
        <div class="row"><button class="btn btn-gold" data-act="prac-exam">再测一套新卷</button><button class="btn" data-act="prac-quit-exam">返回自由修炼</button></div>
      </div>
      <div class="grid-auto-sm" style="margin-top:14px">${Object.keys(catStat).map(cn =>
        `<div class="card"><div class="row between"><span>${esc(cn)}</span><b class="c-gold">${catStat[cn][0]}/${catStat[cn][1]}</b></div><div class="bar" style="margin-top:6px"><div class="bar-fill bar-exp" style="width:${catStat[cn][0]/catStat[cn][1]*100}%"></div></div></div>`
      ).join("")}</div>
      <h3 class="serif c-gold" style="margin-top:18px">逐题复盘（优先查看错题精讲）</h3>
      ${review}
    </div>`;
  }

  const tabs = `
    <div class="tabs">
      <button class="tab-btn ${PRAC.mode === "normal" ? "active" : ""}" data-act="prac-mode" data-m="normal">随机综合刷题</button>
      <button class="tab-btn ${PRAC.mode === "weak" ? "active" : ""}" data-act="prac-mode" data-m="weak">薄弱考点优先</button>
      <button class="tab-btn ${PRAC.mode === "wrong" ? "active" : ""}" data-act="prac-mode" data-m="wrong">错题本重练（${wrongCount}）</button>
    </div>`;
  const catTabs = `<div class="tabs" style="margin-top:0">
    <button class="tab-btn ${PRAC.catIdx === -1 ? "active" : ""}" data-act="prac-cat" data-ci="-1">全部七大考点</button>
    ${CATS.map((c, i) => `<button class="tab-btn ${PRAC.catIdx === i ? "active" : ""}" data-act="prac-cat" data-ci="${i}">${esc(c)}</button>`).join("")}
  </div>`;
  const diffTabs = `<div class="tabs" style="margin-top:0">
    ${[[0, "全部难度"], [1, "★ 基础入门"], [2, "★★ 进阶理解"], [3, "★★★ 综合难点"]].map(([d, lbl]) =>
      `<button class="tab-btn ${PRAC.diff === d ? "active" : ""}" data-act="prac-diff" data-d="${d}">${lbl}</button>`).join("")}
  </div>`;

  // 七大考点掌握度卡
  const mastery = CATS.map((cn, i) => {
    const ok = st.cat_correct[cn] || 0, no = st.cat_wrong[cn] || 0, tot = ok + no;
    const acc = tot ? Math.round(ok / tot * 100) : 0;
    return `<div class="card clickable ${PRAC.catIdx === i ? "selected" : ""}" data-act="prac-cat" data-ci="${i}" style="padding:11px 12px">
      <div class="row between"><span style="font-size:12.5px">${esc(cn)}</span><span class="small ${acc >= 75 ? "c-green" : (tot ? "c-gold" : "muted")}">${tot ? acc + "%" : "未练"}</span></div>
      <div class="bar" style="margin-top:6px;height:6px"><div class="bar-fill ${acc >= 75 ? "bar-hp" : "bar-exp"}" style="width:${acc}%"></div></div>
      <div class="tiny muted" style="margin-top:4px">答对 ${ok} · 错题 ${no}</div>
    </div>`;
  }).join("");

  let qArea = "";
  const q = PRAC.q;
  if (!q) {
    qArea = `<div class="panel frame" style="padding:34px;text-align:center;margin-top:12px">
      <div class="serif c-gold" style="font-size:22px">当前筛选条件下暂无题目</div>
      <p class="muted" style="margin-top:10px">${PRAC.mode === "wrong" ? "太棒了，错题本中的题目已全部被攻克！答对错题会自动从错题本移出。换个分类看看，或去挑战新题。" : "可尝试切换其他分类或放宽难度条件。"}</p>
      <button class="btn btn-gold" data-act="prac-reset-filter" style="margin-top:12px">重置筛选并刷题</button>
    </div>`;
  } else {
    const opts = [0, 1, 2, 3].map(i => {
      let cls = "opt-btn";
      if (PRAC.answered) {
        if (i === q.ans) cls += " opt-correct";
        else if (i === PRAC.picked) cls += " opt-wrong";
        else cls += " opt-dim";
      }
      return `<button class="${cls}" data-act="prac-opt" data-i="${i}" ${PRAC.answered ? "disabled" : ""}>
        <span class="opt-letter">${"ABCD"[i]}</span><span class="opt-txt">${esc(q.opts[i])}</span></button>`;
    }).join("");
    const isWb = !!wrongBook[q.idx];
    qArea = `<div class="panel frame q-panel">
      <div class="row between">
        <div class="row" style="gap:6px">
          <span class="chip">${esc(CATS[q.cat])}</span><span class="chip">${stars(q.diff)}</span>
          ${isWb ? '<span class="chip" style="color:#ff9db0;border-color:rgba(255,143,163,.4)">错题本重点题（答对即攻克）</span>' : ""}
        </div>
        <div class="row" style="gap:6px">
          <button class="btn btn-xs btn-ghost" data-act="prac-refresh">换一题</button>
        </div>
      </div>
      <div class="q-stem" style="margin-top:10px">${esc(q.q)}</div>
      <div class="opts-grid">${opts}</div>
      <div class="row between" style="margin-top:10px">
        <span class="small muted">键盘快捷键：<b class="c-gold">A / B / C / D</b> 或 <b class="c-gold">1 / 2 / 3 / 4</b> 作答；${PRAC.answered ? "按 <b class='c-gold'>空格 / Enter</b> 进入下一题" : ""}</span>
        ${PRAC.answered ? `<button class="btn btn-gold" data-act="prac-next">下一题（Space）</button>` : `<span class="small muted">请选择你认为正确的选项</span>`}
      </div>
      ${PRAC.answered ? (PRAC.picked === q.ans
        ? `<div class="row between" style="margin-top:12px;padding:10px 14px;border-radius:9px;background:rgba(36,110,72,.22);border:1px solid rgba(88,226,151,.35)">
             <span class="c-green"><b>✓ 回答正确！</b>金币 +${8 + q.diff * 3}，学派修为与答题统计已增长。</span>
             <button class="btn btn-sm btn-gold" data-act="prac-next">继续下一题</button></div>${explainHtml(q)}`
        : `<div style="margin-top:12px;padding:10px 14px;border-radius:9px;background:rgba(130,30,48,.2);border:1px solid rgba(255,143,163,.35)">
             <span class="c-red"><b>✗ 回答错误</b>，已自动收入错题本。正确答案：<b class="c-green">${"ABCD"[q.ans]} — ${esc(q.opts[q.ans])}</b></span></div>${explainHtml(q)}`) : ""}
    </div>`;
  }

  return `${headHtml}
    <div class="grid-auto-sm" style="margin:14px 0 10px">${mastery}</div>
    <div class="grid-2" style="margin-bottom:8px">
      <div class="card" style="padding:10px 14px"><div class="row between small"><span>本次修炼：<b>${PRAC.sAns}</b> 题</span><span>正确率 <b class="c-gold">${sAcc}%</b></span><span>当前连对 <b class="c-blue">${PRAC.sStreak}</b>（最佳 ${PRAC.sBest}）</span></div></div>
      <div class="card" style="padding:10px 14px"><div class="row between small"><span>历史累计答对 <b class="c-gold">${fmt(st.total_correct)}</b></span><span>错题本剩余 <b class="c-red">${wrongCount}</b></span><span>错题攻克累计 <b class="c-green">${st.wrong_cleared || 0}</b></span></div></div>
    </div>
    ${tabs}${catTabs}${diffTabs}
    ${qArea}`;
}
