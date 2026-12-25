
// =========================================================================
// Canvas 渲染层与战斗 DOM 面板
// =========================================================================
function rrect(ctx, x, y, w, h, r) {
  const rr = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.arcTo(x + w, y, x + w, y + h, rr);
  ctx.arcTo(x + w, y + h, x, y + h, rr);
  ctx.arcTo(x, y + h, x, y, rr);
  ctx.arcTo(x, y, x + w, y, rr);
  ctx.closePath();
}
function drawCoverBg(ctx, im, w, h) {
  if (!im) {
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, "#142238"); g.addColorStop(1, "#0b1220");
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h); return;
  }
  const s = Math.max(w / im.naturalWidth, h / im.naturalHeight);
  const dw = im.naturalWidth * s, dh = im.naturalHeight * s;
  ctx.drawImage(im, (w - dw) / 2, (h - dh) / 2, dw, dh);
}
function drawGroundShadow(ctx, x, y, rx, alpha) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(1, 0.24);
  const g = ctx.createRadialGradient(0, 0, rx * 0.1, 0, 0, rx);
  g.addColorStop(0, `rgba(3,6,12,${alpha !== undefined ? alpha : 0.5})`);
  g.addColorStop(1, "rgba(3,6,12,0)");
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(0, 0, rx, 0, Math.PI * 2); ctx.fill();
  ctx.restore();
}
function drawGroundCircle(ctx, im, x, y, radius, rot, alpha) {
  if (!im) return;
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(1, 0.34);
  ctx.rotate(rot);
  ctx.globalAlpha = alpha !== undefined ? alpha : 0.75;
  ctx.globalCompositeOperation = "screen";
  ctx.drawImage(im, -radius, -radius, radius * 2, radius * 2);
  ctx.restore();
}
function drawBarOnCanvas(ctx, x, y, w, h, ratio, c0, c1, text) {
  rrect(ctx, x, y, w, h, h / 2);
  ctx.fillStyle = "rgba(6,11,20,.88)"; ctx.fill();
  ctx.strokeStyle = "rgba(232,199,123,.28)"; ctx.lineWidth = 1; ctx.stroke();
  const rw = Math.max(0, Math.min(1, ratio)) * (w - 4);
  if (rw > 0.5) {
    const g = ctx.createLinearGradient(x, y, x + w, y);
    g.addColorStop(0, c0); g.addColorStop(1, c1);
    rrect(ctx, x + 2, y + 2, rw, h - 4, (h - 4) / 2);
    ctx.fillStyle = g; ctx.fill();
    ctx.fillStyle = "rgba(255,255,255,.18)";
    ctx.fillRect(x + 6, y + 3, Math.max(0, rw - 8), 2);
  }
  if (text) {
    ctx.save();
    ctx.font = '700 12px "Noto Sans SC", sans-serif';
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillStyle = "#ffffff";
    ctx.shadowColor = "rgba(0,0,0,.85)"; ctx.shadowBlur = 5;
    ctx.fillText(text, x + w / 2, y + h / 2 + 0.5);
    ctx.restore();
  }
}
function drawCanvasPanel(ctx, x, y, w, h) {
  rrect(ctx, x, y, w, h, 11);
  ctx.fillStyle = "rgba(12,20,36,.84)"; ctx.fill();
  ctx.strokeStyle = "rgba(232,199,123,.58)"; ctx.lineWidth = 1.2; ctx.stroke();
  // 细金线角饰
  ctx.strokeStyle = "rgba(248,230,184,.85)"; ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(x + 6, y + 18); ctx.lineTo(x + 6, y + 6); ctx.lineTo(x + 18, y + 6);
  ctx.moveTo(x + w - 18, y + h - 6); ctx.lineTo(x + w - 6, y + h - 6); ctx.lineTo(x + w - 6, y + h - 18);
  ctx.stroke();
}

function seqFrames(pack) {
  const raw = [pack.idle1, pack.idle2, pack.idle3, pack.idle2].filter(Boolean);
  const seq = [];
  for (const k of raw) if (!seq.length || seq[seq.length - 1] !== k) seq.push(k);
  if (!seq.length) seq.push(null);
  return seq;
}

function drawHeroWithIdle(ctx, pack, cx, feetY, targetH, pose, tSec, opts) {
  opts = opts || {};
  let im = null;
  if (pose === "attack") im = getImg(pack.attack || pack.idle1);
  else if (pose === "cast") im = getImg(pack.cast || pack.attack || pack.idle1);
  else if (pose === "hurt") im = getImg(pack.hurt || pack.idle1);

  if (im) {
    const pulse = pose === "attack" ? (1 + 0.04 * Math.sin(tSec * 20)) : 1;
    drawSprite(ctx, im, cx, feetY, targetH * pulse, {glow: opts.glow, glowSize: 26});
    return;
  }
  // 待机：多帧序列平滑交叉淡化，脚底始终贴地不漂浮
  const seq = seqFrames(pack).map(k => getImg(k)).filter(Boolean);
  if (!seq.length) {
    im = getImg(pack.show || pack.idle1);
    drawSprite(ctx, im, cx, feetY, targetH, {glow: opts.glow});
    return;
  }
  const cyc = tSec * 1.65; // 每秒约 1.65 帧节奏，自然呼吸站桩
  const i0 = Math.floor(cyc) % seq.length;
  const i1 = (i0 + 1) % seq.length;
  const frac = cyc - Math.floor(cyc);
  const blend = frac > 0.72 ? (frac - 0.72) / 0.28 : 0;
  const breathe = 1 + 0.013 * Math.sin(tSec * 3.1);
  const h = targetH * breathe;
  if (blend > 0 && i1 !== i0) {
    drawSprite(ctx, seq[i0], cx, feetY, h, {alpha: 1 - blend, glow: opts.glow});
    drawSprite(ctx, seq[i1], cx, feetY, h, {alpha: blend, glow: opts.glow});
  } else {
    drawSprite(ctx, seq[i0], cx, feetY, h, {glow: opts.glow});
  }
}

function drawBattleCanvas(nowMs) {
  const b = CUR_B;
  const cv = document.getElementById("battleCanvas");
  if (!cv || !b) return;
  const ctx = cv.getContext("2d");
  const t = (nowMs || performance.now()) / 1000;

  // 平滑血蓝条过渡
  const dt = b._lastDraw ? Math.min(0.1, (nowMs - b._lastDraw) / 1000) : 0.016;
  b._lastDraw = nowMs;
  b.hpDisp = b.hpDisp === undefined ? b.hp : b.hpDisp + (b.hp - b.hpDisp) * Math.min(1, dt * 9);
  b.mpDisp = b.mpDisp === undefined ? b.mp : b.mpDisp + (b.mp - b.mpDisp) * Math.min(1, dt * 9);
  b.monHpDisp = b.monHpDisp === undefined ? b.monHp : b.monHpDisp + (b.monHp - b.monHpDisp) * Math.min(1, dt * 9);

  // 位置补间
  if (b.heroMove) {
    const m = b.heroMove, p = clamp((nowSec() - m.t0) / m.dur, 0, 1);
    const e = 1 - Math.pow(1 - p, 2);
    b.heroX = m.x0 + (m.x1 - m.x0) * e;
    b.heroFloorY = m.y0 + (m.y1 - m.y0) * e - Math.sin(p * Math.PI) * (m.arc || 0);
    if (p >= 1) { b.heroX = m.x1; b.heroFloorY = m.y1; b.heroMove = null; }
  }
  if (b.monMove) {
    const m = b.monMove, p = clamp((nowSec() - m.t0) / m.dur, 0, 1);
    const e = 1 - Math.pow(1 - p, 2);
    b.monX = m.x0 + (m.x1 - m.x0) * e;
    if (p >= 1 && !m.back) { b.monX = MX0; b.monMove = null; }
  }
  let pose = b.heroPose;
  if (pose !== "idle" && nowSec() > b.heroPoseUntil && b.phase !== "anim") pose = "idle";
  else if (pose !== "idle" && nowSec() > b.heroPoseUntil && !b.dying) { b.heroPose = "idle"; pose = "idle"; }

  ctx.save();
  // 震屏
  if (nowSec() < b.shakeUntil) {
    ctx.translate((Math.random() - 0.5) * 2 * b.shakeMag, (Math.random() - 0.5) * 2 * b.shakeMag);
  }

  // 1. 场景原画
  drawCoverBg(ctx, getImg(b.rg.bg), BW, BH);
  let gTop = ctx.createLinearGradient(0, 0, 0, 175);
  gTop.addColorStop(0, "rgba(8,13,24,.72)"); gTop.addColorStop(1, "rgba(8,13,24,0)");
  ctx.fillStyle = gTop; ctx.fillRect(0, 0, BW, 175);
  let gBot = ctx.createLinearGradient(0, BH - 140, 0, BH);
  gBot.addColorStop(0, "rgba(8,13,24,0)"); gBot.addColorStop(1, "rgba(8,13,24,.58)");
  ctx.fillStyle = gBot; ctx.fillRect(0, BH - 140, BW, 140);

  // 环境光尘粒子
  for (const m of b.motes) {
    const mx = (m.x + Math.sin(t * 0.4 + m.ph) * 24 + BW) % BW;
    const my = ((m.y - t * m.sp) % BH + BH) % BH;
    ctx.fillStyle = "rgba(255,232,170,0.32)";
    ctx.beginPath(); ctx.arc(mx, my, m.r, 0, Math.PI * 2); ctx.fill();
  }

  const pack = heroArtPackCurrent();
  const ringIm = getImg(GD.commonVfx.vfx_magic_circle_ring);

  // 2. 召唤物法阵与驻场灵体（主角侧后方）
  b.summons.forEach((sm, i) => {
    const si = SCHOOLS[sm.school];
    const sx = HX0 - 125 - i * 98 + (sm.lungeUntil && nowSec() < sm.lungeUntil ? 36 : 0);
    drawGroundCircle(ctx, ringIm, sx, HFLOOR + 2, 74, t * (i % 2 ? -0.9 : 0.9), 0.65);
    drawGroundShadow(ctx, sx, HFLOOR + 4, 56, 0.32);
    const bob = Math.sin(t * 2.3 + i * 1.5) * 5;
    drawSprite(ctx, getImg(si.summonArt), sx, HFLOOR - 12 + bob, 172, {alpha: 0.92, glow: si.color, glowSize: 20});
  });

  // 3. 坐骑（主角骑乘其上，冲锋时坐骑紧随）
  let heroRideLift = 0;
  if (st.active_mount && st.mounts[String(st.active_mount)]) {
    const m = GD.mountMap[String(st.active_mount)];
    if (m) {
      heroRideLift = 32;
      const mMountX = HX0 + (b.heroX - HX0) * 0.86;
      drawGroundShadow(ctx, mMountX, HFLOOR + 6, 108, 0.45);
      const mPoseImg = getImg((b.heroPose === "attack" || b.heroMove) ? m.runArt : m.art) || getImg(m.art);
      drawSprite(ctx, mPoseImg, mMountX, HFLOOR + 4, 184, {glow: "rgba(232,199,123,.25)", glowSize: 16});
    }
  }

  // 4. 主角本体与坐骑脚下阴影、附魔阵
  const heroDrawFloor = b.heroMove ? (b.heroFloorY - heroRideLift * 0.7) : (HFLOOR - heroRideLift);
  drawGroundShadow(ctx, HX0 + (b.heroX - HX0) * 0.35, HFLOOR + 3, 88, 0.42);
  if (b.enchant) {
    drawGroundCircle(ctx, ringIm, HX0, HFLOOR + 3, 92, -t * 1.2, 0.75);
  }
  const heroGlow = b.enchant ? SCHOOLS[b.enchant.school].color : null;
  drawHeroWithIdle(ctx, pack, b.heroX, heroDrawFloor, 292, pose, t, {glow: heroGlow});

  // 主角手持武器图标（悬浮在身侧，强化职业辨识度）
  const wIcon = getImg(sttWpnIcon());
  if (wIcon) {
    ctx.save();
    ctx.translate(b.heroX + 86, heroDrawFloor - 148 + Math.sin(t * 2.6) * 3);
    ctx.rotate(-0.25 + (pose === "attack" ? 0.5 : Math.sin(t * 2) * 0.05));
    ctx.shadowColor = "rgba(232,199,123,.5)"; ctx.shadowBlur = 14;
    ctx.drawImage(wIcon, -26, -26, 52, 52);
    ctx.restore();
  }

  // 主角护盾罩
  if (b.shield > 0) {
    ctx.save();
    const sg = ctx.createRadialGradient(b.heroX, heroDrawFloor - 130, 20, b.heroX, heroDrawFloor - 130, 125);
    sg.addColorStop(0, "rgba(120,210,255,.03)");
    sg.addColorStop(0.8, "rgba(120,210,255,.14)");
    sg.addColorStop(1, "rgba(160,230,255,.32)");
    ctx.fillStyle = sg;
    ctx.beginPath(); ctx.ellipse(b.heroX, heroDrawFloor - 130, 105, 140, 0, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = `rgba(160,230,255,${0.35 + 0.15 * Math.sin(t * 4)})`; ctx.lineWidth = 1.6; ctx.stroke();
    ctx.restore();
  }
  if (nowSec() < b.heroFlashUntil) {
    ctx.save();
    ctx.fillStyle = `rgba(255,60,80,${(b.heroFlashUntil - nowSec()) * 0.7})`;
    ctx.beginPath(); ctx.ellipse(b.heroX, heroDrawFloor - 135, 105, 150, 0, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }

  // 5. 灵宠（助战时带残影扑击）
  if (st.active_pet && st.pets[st.active_pet] && st.pets[st.active_pet].owned) {
    const pinfo = GD.petMap[st.active_pet], pst = st.pets[st.active_pet];
    const sa = pinfo.stagesArt[clamp(pst.stage - 1, 0, 3)] || pinfo.stagesArt[0];
    const homeX = HX0 - 128, homeY = HFLOOR - 28;
    drawGroundShadow(ctx, homeX, HFLOOR + 4, 42, 0.3);
    if (b.petTween) {
      const p = clamp((nowSec() - b.petTween.t0) / b.petTween.dur, 0, 1);
      let px, py, atkMode = true;
      if (p < 0.28) {
        const k = p / 0.28, e = 1 - Math.pow(1 - k, 2);
        px = homeX + (b.monX - 125 - homeX) * e;
        py = homeY + ((b.monFloorY - 85) - homeY) * e - Math.sin(k * Math.PI) * 55;
      } else if (p < 0.46) {
        px = b.monX - 125 + (Math.random() - 0.5) * 8;
        py = b.monFloorY - 85;
      } else {
        const k = (p - 0.46) / 0.54, e = k * k;
        px = (b.monX - 125) + (homeX - (b.monX - 125)) * e;
        py = (b.monFloorY - 85) + (homeY - (b.monFloorY - 85)) * e - Math.sin(k * Math.PI) * 45;
      }
      // 扑击残影
      for (let g = 1; g <= 4; g++) {
        drawSprite(ctx, getImg(sa.atk), px - g * 30, py + 82, 108, {alpha: Math.max(0.06, 0.3 - g * 0.06)});
      }
      drawSprite(ctx, getImg(sa.atk) || getImg(sa.show), px, py + 82, 112, {glow: SCHOOLS[pinfo.school_v3 || "fire"].color});
    } else {
      const pb = Math.sin(t * 2.8) * 3.5;
      drawSprite(ctx, getImg(sa.show) || getImg(sa.atk), homeX, homeY + pb + 40, 108, {glow: "rgba(255,210,120,.18)"});
    }
  }

  // 6. 怪物（含二阶真身、狂暴、蓄力）
  drawGroundShadow(ctx, b.monX, b.monFloorY + 3, 112, 0.5);
  if (b.p2Done || b.bossEnrage) {
    drawGroundCircle(ctx, ringIm, b.monX, b.monFloorY + 2, 118, t * 1.1, b.p2Done ? 0.65 : 0.4);
    if (Math.random() < 0.45) bBurst(b.monX + (Math.random() - 0.5) * 120, b.monFloorY - Math.random() * 90, b.p2Done ? "#c86bff" : "#ff3b5e", 1, 50);
  }
  if (b.bossChargeNext) {
    const pulse = 0.55 + 0.4 * Math.sin(t * 9);
    drawGroundCircle(ctx, ringIm, b.monX, b.monFloorY, 135, -t * 2.2, pulse);
  }
  const mBaseArt = (b.p2Done && b.mon.p2Art) ? b.mon.p2Art : b.mon.art;
  const mAttacking = b.monPose === "attack" && nowSec() < b.monPoseUntil;
  let mImgKey = mBaseArt;
  if (mAttacking && !b.p2Done && b.mon.atkArt) mImgKey = b.mon.atkArt;
  const mIm = getImg(mImgKey) || getImg(b.mon.art);
  const mSy = 1 + 0.016 * Math.sin(t * 2.5 + 1.2) + (mAttacking ? 0.03 : 0);
  let mAlpha = 1, mRise = 0;
  if (b.dying && b.monHp <= 0) {
    if (!b.deathStart) b.deathStart = nowSec();
    const dp = clamp((nowSec() - b.deathStart) / 1.1, 0, 1);
    mAlpha = 1 - dp; mRise = -dp * 55;
  }
  const siMon = SCHOOLS[b.monSchool] || SCHOOLS.fire;
  drawSprite(ctx, mIm, b.monX, b.monFloorY + mRise, b.monDrawH * mSy, {
    alpha: mAlpha, glow: b.p2Done ? "rgba(200,90,255,.7)" : (b.bossEnrage ? "rgba(255,60,90,.65)" : (["G", "S", "X"].includes(b.monRank) ? siMon.color : null)), glowSize: 28
  });
  if (nowSec() < b.monFlashUntil && mAlpha > 0.1) {
    const wIm = getImg((b.p2Done && b.mon.p2Wht) ? b.mon.p2Wht : b.mon.wht);
    if (wIm) drawSprite(ctx, wIm, b.monX, b.monFloorY, b.monDrawH, {alpha: clamp((b.monFlashUntil - nowSec()) / 0.22, 0, 1) * 0.9});
  }
  if (b.bossChargeNext) {
    ctx.save();
    ctx.font = '700 21px "Noto Serif SC", serif'; ctx.textAlign = "center";
    ctx.shadowColor = "rgba(0,0,0,.9)"; ctx.shadowBlur = 10;
    ctx.fillStyle = `rgba(255,218,110,${0.7 + 0.3 * Math.sin(t * 9)})`;
    ctx.fillText("⚠ 蓄力奥义中 · 下回合爆发 ⚠", b.monX, b.monFloorY - b.monDrawH - 24);
    ctx.restore();
  }

  // 7. 弹道
  b.projectiles = b.projectiles.filter(pj => {
    const p = (nowSec() - pj.start) / pj.dur;
    if (p >= 1) return false;
    const e = p, px = pj.x0 + (pj.x1 - pj.x0) * e, py = pj.y0 + (pj.y1 - pj.y0) * e - Math.sin(p * Math.PI) * pj.arc;
    const si = SCHOOLS[pj.school] || SCHOOLS.fire;
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    for (let k = 7; k >= 1; k--) {
      const pp = Math.max(0, p - k * 0.045);
      const tx = pj.x0 + (pj.x1 - pj.x0) * pp, ty = pj.y0 + (pj.y1 - pj.y0) * pp - Math.sin(pp * Math.PI) * pj.arc;
      ctx.fillStyle = si.color; ctx.globalAlpha = (1 - k / 8) * 0.45;
      ctx.beginPath(); ctx.arc(tx, ty, 11 * (1 - k / 9), 0, Math.PI * 2); ctx.fill();
    }
    ctx.globalAlpha = 1;
    if (pj.type === "arrow") {
      const ang = Math.atan2(pj.y1 - pj.y0, pj.x1 - pj.x0);
      ctx.translate(px, py); ctx.rotate(ang);
      ctx.fillStyle = "#fff4cf";
      ctx.beginPath(); ctx.moveTo(20, 0); ctx.lineTo(-14, -5); ctx.lineTo(-8, 0); ctx.lineTo(-14, 5); ctx.closePath(); ctx.fill();
      ctx.shadowColor = si.color; ctx.shadowBlur = 16;
    } else {
      const rg2 = ctx.createRadialGradient(px, py, 1, px, py, 20);
      rg2.addColorStop(0, "#ffffff"); rg2.addColorStop(0.35, si.light || "#ffe8a3"); rg2.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = rg2;
      ctx.beginPath(); ctx.arc(px, py, 20, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
    return true;
  });

  // 8. 技能特效原画（screen 滤黑发光 + lighter 辉光加亮）
  b.vfx = b.vfx.filter(v => {
    const p = (nowSec() - v.start) / v.dur;
    if (p >= 1) return false;
    const im = getImg(v.key);
    if (!im) return true;
    const e = 1 - Math.pow(1 - p, 2.2);
    const sc = v.s0 + (v.s1 - v.s0) * e;
    const rot = v.r0 + (v.r1 - v.r0) * e;
    const a = Math.pow(1 - p, 0.75) * v.alpha;
    const w = v.size * sc, h = im.naturalHeight / im.naturalWidth * w;
    ctx.save();
    ctx.translate(v.x, v.y); ctx.rotate(rot);
    ctx.globalCompositeOperation = "screen";
    ctx.globalAlpha = a;
    ctx.drawImage(im, -w / 2, -h / 2, w, h);
    if (v.s1 >= 1.6) {
      ctx.globalCompositeOperation = "lighter";
      ctx.globalAlpha = a * 0.28;
      ctx.drawImage(im, -w * 0.48, -h * 0.48, w * 0.96, h * 0.96);
    }
    ctx.restore();
    return true;
  });

  // 9. 粒子
  b.particles = b.particles.filter(pt => {
    pt.life += dt;
    if (pt.life >= pt.max) return false;
    pt.x += pt.vx * dt; pt.y += pt.vy * dt;
    pt.vx *= 0.97; pt.vy = pt.vy * 0.97 + 120 * dt;
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    ctx.globalAlpha = (1 - pt.life / pt.max) * 0.9;
    ctx.fillStyle = pt.color;
    ctx.beginPath(); ctx.arc(pt.x, pt.y, pt.size * (1 - pt.life / pt.max * 0.5), 0, Math.PI * 2); ctx.fill();
    ctx.restore();
    return true;
  });

  // 10. 飘字（纯 fillText + 柔和投影，拒绝粗黑描边）
  b.floats = b.floats.filter(f => {
    const p = (nowSec() - f.start) / f.dur;
    if (p >= 1) return false;
    const y = f.y - (1 - Math.pow(1 - p, 2)) * 62;
    const sc = p < 0.12 ? (0.7 + p / 0.12 * 0.42) : 1.12 - (p - 0.12) * 0.1;
    ctx.save();
    ctx.translate(f.x, y); ctx.scale(sc, sc);
    ctx.font = `700 ${f.size}px "Noto Serif SC", "Songti SC", serif`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.shadowColor = "rgba(0,0,0,.85)"; ctx.shadowBlur = 9;
    ctx.fillStyle = f.color;
    ctx.globalAlpha = clamp((1 - p) * 2.2, 0, 1);
    ctx.fillText(f.text, 0, 0);
    ctx.restore();
    return true;
  });

  // 11. 顶部 HUD 面板
  drawBattleHud(ctx, b, t);
  ctx.restore();

  // 12. Cut-in 特写横幅（全屏级）
  if (b.cutin) drawCutin(ctx, b.cutin, nowSec());
}

function sttWpnIcon() {
  const w = getWeapon(st.equipped_weapon);
  return (st.weapon_awaken && st.weapon_awaken.includes(w.id) && w.awIconLg) ? w.awIconLg : (w.iconLg || w.iconKey);
}

function drawBattleHud(ctx, b, t) {
  // 左上：主角
  drawCanvasPanel(ctx, 20, 16, 405, 124);
  ctx.save();
  ctx.fillStyle = "#f8e6b8"; ctx.font = '700 19px "Noto Serif SC", serif'; ctx.textBaseline = "alphabetic";
  ctx.fillText(st.name, 36, 44);
  ctx.fillStyle = "#e8c77b"; ctx.font = '700 14px "Noto Sans SC", sans-serif';
  ctx.fillText(`Lv.${st.level}`, 36 + Math.min(150, ctx.measureText(st.name).width + 16), 43);
  ctx.fillStyle = "#b3bfd4"; ctx.font = '12px "Noto Sans SC", sans-serif';
  const skinNm = st.active_skin !== "default" ? getSkin(st.active_skin).name.replace("时装", "") : getForm(st.hero_form).name;
  ctx.fillText(skinNm.slice(0, 12), 36, 64);
  drawBarOnCanvas(ctx, 36, 72, 373, 18, b.hpDisp / b.maxHp, "#279959", "#7eeea8", `生命 ${Math.ceil(Math.max(0, b.hpDisp))} / ${b.maxHp}`);
  if (b.shield > 0) {
    const sw = Math.min(373, 373 * (b.shield / b.maxHp));
    ctx.fillStyle = "rgba(120,215,255,.55)";
    ctx.fillRect(36 + 373 - sw, 73, sw, 5);
  }
  drawBarOnCanvas(ctx, 36, 96, 373, 13, b.mpDisp / b.maxMp, "#2462a8", "#7cc8ff", `灵力 ${Math.floor(b.mp)} / ${b.maxMp}`);

  // 状态徽记
  let bx = 38;
  const chipDraw = (txt, col) => {
    ctx.font = '600 11px "Noto Sans SC", sans-serif';
    const tw = ctx.measureText(txt).width + 12;
    rrect(ctx, bx, 114, tw, 19, 9);
    ctx.fillStyle = "rgba(30,45,72,.9)"; ctx.fill();
    ctx.strokeStyle = col; ctx.lineWidth = 1; ctx.stroke();
    ctx.fillStyle = col; ctx.fillText(txt, bx + 6, 127);
    bx += tw + 5;
  };
  if (b.shield > 0) chipDraw(`护盾 ${fmt(b.shield)}`, "#8ad0ff");
  if (b.enchant) chipDraw(`${SCHOOLS[b.enchant.school].short || ""}附魔 ${b.enchant.turns}回合`, SCHOOLS[b.enchant.school].light);
  if (sttRegen() > 0) chipDraw(`回春 +${sttRegen()}`, "#8ce8b2");
  if (b.heroStatus.poison > 0) chipDraw(`中毒×${b.heroStatus.poison}`, "#b5ff3d");
  if (b.heroStatus.burn > 0) chipDraw(`灼烧×${b.heroStatus.burn}`, "#ff9d6b");
  if (b.heroStatus.curse > 0) chipDraw(`诅咒×${b.heroStatus.curse}`, "#d6a2ff");
  if (b.combo >= 2) chipDraw(`连对 ×${b.combo}`, "#ffd25e");

  // 右上：怪物
  const mx = BW - 20 - 430;
  drawCanvasPanel(ctx, mx, 16, 430, 124);
  const mDisplayName = (b.p2Done && b.mon.nameP2) ? b.mon.nameP2 : b.monName;
  ctx.fillStyle = b.p2Done ? "#ffb3c8" : "#f8e6b8"; ctx.font = '700 19px "Noto Serif SC", serif';
  ctx.fillText(mDisplayName.slice(0, 14), mx + 16, 44);
  // 位阶徽章与学派徽章（右对齐）
  ctx.font = '700 12px "Noto Sans SC", sans-serif';
  const rkTxt = b.rkInfo.name;
  const rw = ctx.measureText(rkTxt).width + 16;
  rrect(ctx, mx + 414 - rw, 28, rw, 23, 11);
  ctx.fillStyle = "rgba(15,24,40,.95)"; ctx.fill();
  ctx.strokeStyle = b.rkInfo.color; ctx.stroke();
  ctx.fillStyle = b.rkInfo.color; ctx.fillText(rkTxt, mx + 414 - rw + 8, 44);

  ctx.fillStyle = siColor(b.monSchool); ctx.font = '12px "Noto Sans SC", sans-serif';
  ctx.fillText(`${SCHOOLS[b.monSchool] ? SCHOOLS[b.monSchool].name : "元素"}系 · 攻击 ${b.monAtk} · 防御 ${b.monDf}`, mx + 16, 66);

  drawBarOnCanvas(ctx, mx + 16, 74, 398, 20, b.monHpDisp / b.monMaxHp, "#b3213b", "#ff7386", `生命 ${fmt(Math.ceil(Math.max(0, b.monHpDisp)))} / ${fmt(b.monMaxHp)}`);

  bx = mx + 16;
  const ms = b.monStatus;
  const mchip = (txt, col) => {
    ctx.font = '600 11px "Noto Sans SC", sans-serif';
    const tw = ctx.measureText(txt).width + 12;
    if (bx + tw > mx + 420) return;
    rrect(ctx, bx, 103, tw, 22, 11);
    ctx.fillStyle = "rgba(30,45,72,.92)"; ctx.fill();
    ctx.strokeStyle = col; ctx.stroke();
    ctx.fillStyle = col; ctx.fillText(txt, bx + 6, 118);
    bx += tw + 6;
  };
  if (ms.burn > 0) mchip(`灼烧 ${ms.burn}`, "#ff9d6b");
  if (ms.poison > 0) mchip(`剧毒 ${ms.poison}`, "#b5ff3d");
  if (ms.bleed > 0) mchip(`流血 ${ms.bleed}`, "#ff6b7e");
  if (ms.freeze > 0) mchip(`冰冻 ${ms.freeze}`, "#9fe8ff");
  if (ms.stun > 0) mchip(`眩晕 ${ms.stun}`, "#ffd25e");
  if (ms.curse > 0) mchip(`诅咒 ${ms.curse}`, "#d6a2ff");
  if (b.p2Done) mchip("真身形态", "#f293ff");
  if (b.bossEnrage) mchip("狂暴化", "#ff526b");

  // 顶部中央回合牌
  const lbl = `第 ${b.roundNo} 回合 · ${b.modeLabel}`;
  ctx.font = '700 13px "Noto Serif SC", serif';
  const lw = ctx.measureText(lbl).width + 30;
  rrect(ctx, BW / 2 - lw / 2, 16, lw, 30, 15);
  ctx.fillStyle = "rgba(12,20,36,.84)"; ctx.fill();
  ctx.strokeStyle = "rgba(232,199,123,.5)"; ctx.lineWidth = 1; ctx.stroke();
  ctx.fillStyle = "#f8e6b8"; ctx.textAlign = "center";
  ctx.fillText(lbl, BW / 2, 36);
  ctx.textAlign = "left";
  ctx.restore();
}
function siColor(sk) { return SCHOOLS[sk] ? SCHOOLS[sk].light : "#f8e6b8"; }
function sttRegen() { return CUR_B ? (bs().regen + (CUR_B.regenBuff || 0)) : 0; }

function drawCutin(ctx, c, nowMs) {
  const p = clamp((nowSec() - c.start) / c.dur, 0, 1);
  if (p >= 1) { CUR_B.cutin = null; return; }
  const inP = clamp(p / 0.16, 0, 1), outP = clamp((1 - p) / 0.2, 0, 1);
  const a = Math.min(inP, outP);
  const slide = (1 - (1 - Math.pow(inP, 3))) * 180;
  ctx.save();
  // 暗场压角
  ctx.fillStyle = `rgba(6,10,20,${0.62 * a})`;
  ctx.fillRect(0, 0, BW, BH);

  // 斜切横幅色带
  ctx.save();
  ctx.globalAlpha = a * 0.95;
  const bandG = ctx.createLinearGradient(0, 150, BW, 500);
  bandG.addColorStop(0, c.dark || "#1b2944"); bandG.addColorStop(0.55, c.color || "#e8c77b"); bandG.addColorStop(1, c.dark || "#1b2944");
  ctx.fillStyle = bandG;
  ctx.beginPath();
  ctx.moveTo(-100, 205); ctx.lineTo(BW + 100, 140); ctx.lineTo(BW + 100, 520); ctx.lineTo(-100, 585);
  ctx.closePath(); ctx.fill();
  // 金线上下边
  ctx.strokeStyle = `rgba(255,232,170,${0.9 * a})`; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(-100, 205); ctx.lineTo(BW + 100, 140);
  ctx.moveTo(-100, 585); ctx.lineTo(BW + 100, 520); ctx.stroke();
  // 半透明深色内衬
  ctx.fillStyle = `rgba(12,18,32,${0.62 * a})`;
  ctx.beginPath(); ctx.moveTo(0, 232); ctx.lineTo(BW, 170); ctx.lineTo(BW, 490); ctx.lineTo(0, 552); ctx.closePath(); ctx.fill();
  ctx.restore();

  // 立绘切入（左侧半身像）
  const artIm = getImg(c.art);
  if (artIm) {
    ctx.save();
    ctx.globalAlpha = a;
    ctx.shadowColor = c.color; ctx.shadowBlur = 35;
    const hh = 590, ww = artIm.naturalWidth / artIm.naturalHeight * hh;
    ctx.drawImage(artIm, 85 + slide - ww / 2, BH - hh + 20, ww, hh);
    ctx.restore();
  }

  // 右侧书法衬线技能大字
  ctx.save();
  ctx.globalAlpha = a;
  ctx.translate(560 + slide * 0.6, 285);
  ctx.fillStyle = c.light || "#ffe8a3";
  ctx.font = '700 20px "Noto Serif SC", serif';
  ctx.fillText(c.sub || "ULTIMATE ARTS", 4, 0);
  ctx.font = `900 ${c.name.length > 9 ? 48 : (c.name.length > 6 ? 58 : 68)}px "Noto Serif SC", "Songti SC", serif`;
  ctx.shadowColor = c.color; ctx.shadowBlur = 26;
  const tg = ctx.createLinearGradient(0, -50, 0, 20);
  tg.addColorStop(0, "#fff9e6"); tg.addColorStop(1, "#f0c969");
  ctx.fillStyle = tg;
  ctx.fillText(c.name, 0, 75);
  ctx.fillStyle = "rgba(255,232,170,.8)";
  ctx.fillRect(2, 102, Math.min(520, c.name.length * 56), 2);
  ctx.restore();

  ctx.restore();
}

// ---------------- 战斗页面 DOM（动作栏 / 题板 / 解析 / 结算） ----------------
function renderBattleScreen() {
  const b = CUR_B;
  if (!b) { showScreen("map"); return; }
  const app = document.getElementById("app");
  document.body.classList.add("in-battle");
  app.innerHTML = `
    <div class="wrap battle-compact" style="max-width:1380px;padding-top:8px">
      <div class="battle-head">
        <div class="row">
          <span class="serif c-gold" style="font-size:19px">${esc(b.rg.name)}</span>
          <span class="chip">${esc(b.modeLabel)}</span>
          <span class="chip">题目模式 · 答对出招 / 答错破绽</span>
        </div>
        <div class="row">
          <button class="btn btn-sm btn-ghost" data-act="toggle-sound">${SoundFX.enabled ? "音效：开" : "音效：关"}</button>
          <button class="btn btn-sm btn-danger" data-act="battle-retreat">${b.over ? "离开战场" : "撤退（保命）"}</button>
        </div>
      </div>
      <div class="stage-wrap">
        <canvas id="battleCanvas" width="${BW}" height="${BH}"></canvas>
        <div id="stageOverlay"></div>
      </div>
      <div id="actBar"></div>
      <div id="qPanel"></div>
      <div class="panel" style="margin-top:12px;padding:10px 16px">
        <div class="row between" style="margin-bottom:4px"><span class="small c-gold serif">✦ 战斗实录</span><span class="tiny muted" id="battleStatLine">答对题涨修为 · 本场答对 ${b.correct} / ${b.answered}</span></div>
        <div id="battleLogBox" style="font-size:12.5px;line-height:1.65;max-height:92px;overflow-y:auto"></div>
      </div>
    </div>`;
  renderBattleLogOnly();
  renderBattlePanels();
  renderBattleOverlay();
}

function renderBattleLogOnly() {
  const box = document.getElementById("battleLogBox");
  if (!box || !CUR_B) return;
  box.innerHTML = CUR_B.log.slice(-5).map(l => `<div style="color:${l.color}">· ${esc(l.text)}</div>`).join("");
  box.scrollTop = box.scrollHeight;
  const stat = document.getElementById("battleStatLine");
  if (stat) stat.textContent = `答对题涨修为 · 本场答对 ${CUR_B.correct} / ${CUR_B.answered} · 最高连击 ${CUR_B.maxCombo}`;
}

function skillSlotLabel(slotKey, keyBadge) {
  const sid = st[slotKey];
  if (!sid) return {title: `空技能槽（${slotKey.slice(-1).toUpperCase()}）`, sub: "去学派装配战技", disabled: true};
  const parts = sid.split("_"), sc = parts[0], idx = parseInt(parts[1], 10);
  const sk = SCHOOLS[sc].skills[idx], lv = st.skills[sid] || 1;
  const nm = skillName(sk, sc, lv);
  const okMp = CUR_B ? CUR_B.mp >= sk.mp : true;
  return {title: nm, sub: `${sk.kindLabel || ""} · MP ${sk.mp}${sk.mp ? "" : ""}${!okMp ? "（蓝量不足）" : ""} · ${sk.fxDesc ? sk.fxDesc.slice(3, 20) : ""}`, disabled: !okMp, school: sc};
}

function renderBattlePanels() {
  const b = CUR_B;
  const ab = document.getElementById("actBar"), qp = document.getElementById("qPanel");
  if (!ab || !qp || !b) return;
  if (b.over) { ab.innerHTML = ""; qp.innerHTML = ""; return; }

  const canAct = b.phase === "choose";
  const wpn = getWeapon(st.equipped_weapon);
  const pk = st.active_pet;
  const hasPet = pk && st.pets[pk] && st.pets[pk].owned;
  const pInfo = hasPet ? GD.petMap[pk] : null;

  const slots = [["a", "slot_a", "W"], ["b", "slot_b", "E"], ["c", "slot_c", "R"], ["d", "slot_d", "T"]];
  ab.innerHTML = `<div class="act-bar">
    <button class="act-btn" data-act="act-basic" ${!canAct ? "disabled" : ""}>
      <span class="act-key">Q</span><div class="act-title">普攻 · ${esc(wpn.name.slice(0, 7))}</div>
      <div class="act-sub">${wpn.wtype || "武器"}攻击 · 回灵力 +12 · 0 消耗</div></button>
    ${slots.map(([k, sk, hot]) => {
      const info = skillSlotLabel(sk, k);
      return `<button class="act-btn" data-act="act-skill" data-slot="${k}" ${(!canAct || info.disabled) ? "disabled" : ""} title="${esc(info.sub)}">
        <span class="act-key">${hot}</span><div class="act-title">${esc(info.title)}</div><div class="act-sub">${esc(info.sub)}</div></button>`;
    }).join("")}
    <button class="act-btn" data-act="act-pet" ${(!canAct || !hasPet || b.petCd > 0 || b.mp < 15) ? "disabled" : ""}>
      <span class="act-key">Z</span><div class="act-title">${hasPet ? "灵宠助战 · " + esc(pInfo.name.slice(0, 4)) : "灵宠助战"}</div>
      <div class="act-sub">${!hasPet ? "未携带灵宠" : (b.petCd > 0 ? `冷却 ${b.petCd} 回合` : `MP 15 · 扑击协战`)}</div></button>
    <button class="act-btn" data-act="act-potion" ${st.potions <= 0 || b.potionsUsed >= 4 ? "disabled" : ""} title="即饮回血，不消耗回合">
      <span class="act-key" style="border-color:rgba(255,143,163,.5);color:#ffb3c0">药</span><div class="act-title">生命药水 ×${st.potions}</div>
      <div class="act-sub">回 38% 生命+净化 · 即饮不耗回合 (${b.potionsUsed}/4)</div></button>
  </div>`;

  if (b.phase === "choose") {
    const sc0 = SCHOOLS[b.monSchool];
    qp.innerHTML = `<div class="panel frame q-panel">
      <div class="row between">
        <div class="row">
          <span class="serif c-gold" style="font-size:17px">✦ 选择你的出招</span>
          <span class="small muted">选招后将抽取 Python 题：<b class="c-green">答对释放招式</b>，<b class="c-red">答错露破绽挨反击</b></span>
        </div>
        <div class="row small muted">
          <span>快捷键：<b class="c-gold">Q</b> 普攻 · <b class="c-gold">W/E/R/T</b> 四槽战技 · <b class="c-gold">Z</b> 灵宠</span>
        </div>
      </div>
      <div class="row between" style="margin-top:10px;padding-top:10px;border-top:1px solid rgba(232,199,123,.14)">
        <div class="small muted">
          敌方属性：<b style="color:${sc0.light}">${sc0.name}系</b> · 被 <b class="c-green">${strongAgainstText(b.monSchool)}</b> 克制（×1.38 伤害）；
          ${b.bossChargeNext ? '<b class="c-red">首领下回合蓄力爆发！建议用护盾/冰冻/控制或速杀！</b>' : "首领每 3 回合有招式循环与蓄力节奏，注意看状态提示。"}
        </div>
        ${b.swapsLeft < 3 ? "" : '<span class="tiny muted">每场赠 3 次免费「换一道题」机会</span>'}
      </div>
    </div>`;
  } else if (b.phase === "answer" && b.currentQ) {
    const q = b.currentQ;
    let intent = "普攻·" + wpn.name;
    if (b.pendingAction && b.pendingAction.type === "skill") intent = skillName(SCHOOLS[b.pendingAction.sc].skills[b.pendingAction.idx], b.pendingAction.sc, b.pendingAction.lv);
    else if (b.pendingAction && b.pendingAction.type === "pet") intent = "灵宠助战扑击";
    qp.innerHTML = `<div class="panel frame q-panel">
      <div class="row between">
        <div class="row" style="gap:6px">
          <span class="chip">即将释放：<b class="c-gold">${esc(intent)}</b></span>
          <span class="chip">${esc(CATS[q.cat])}</span>
          <span class="chip">${stars(q.diff)}</span>
        </div>
        <button class="btn btn-xs btn-ghost" data-act="act-swap-q">换一道题（剩 ${b.swapsLeft} 次）</button>
      </div>
      <div class="q-stem" style="margin-top:10px">${esc(q.q)}</div>
      <div class="opts-grid">
        ${[0, 1, 2, 3].map(i => `<button class="opt-btn" data-act="battle-opt" data-i="${i}"><span class="opt-letter">${"ABCD"[i]}</span><span class="opt-txt">${esc(q.opts[i])}</span></button>`).join("")}
      </div>
      <div class="small muted" style="margin-top:8px">按 <b class="c-gold">A / B / C / D</b> 或 <b class="c-gold">1 / 2 / 3 / 4</b> 快速作答 · 不会的题可换题或喝药水调整，避免盲目猜错</div>
    </div>`;
  } else {
    // 动画演出中 / 答错解析阶段
    const q = b.currentQ;
    let statusHtml = `<div class="row between"><span class="serif c-gold">招式演出中，留意战场特效…</span><span class="small muted">系统正在结算回合</span></div>`;
    if (q && b.lastPick !== undefined && b.lastOk !== null) {
      const right = b.lastOk;
      const opts = [0, 1, 2, 3].map(i => {
        let cls = "opt-btn";
        if (i === q.ans) cls += " opt-correct";
        else if (i === b.lastPick) cls += " opt-wrong";
        else cls += " opt-dim";
        return `<button class="${cls}" disabled><span class="opt-letter">${"ABCD"[i]}</span><span class="opt-txt">${esc(q.opts[i])}</span></button>`;
      }).join("");
      statusHtml = `
        <div class="row between" style="margin-bottom:10px">
          <div>${right
            ? '<span class="c-green" style="font-size:15px;font-weight:700">✓ 回答正确！招式成功释放！</span>'
            : `<span class="c-red" style="font-size:15px;font-weight:700">✗ 回答失误，露出破绽！正确答案：${"ABCD"[q.ans]} — ${esc(q.opts[q.ans])}</span>`}</div>
          <div class="row">
            ${!right ? `<button class="btn btn-sm ${b.wrongAcked ? "btn-gold" : "btn-gold"}" data-act="ack-wrong">${b.phase === "wrongReview" ? "我已看懂，进入下一回合（Space）" : "我已看懂（怪物反击结束后生效）"}</button>` : '<span class="small muted">答对自动连战</span>'}
          </div>
        </div>
        <div class="q-stem" style="font-size:14.5px;padding:11px 14px">${esc(q.q)}</div>
        <div class="opts-grid">${opts}</div>
        ${!right ? explainHtml(q) : ""}`;
    }
    qp.innerHTML = `<div class="panel frame q-panel">${statusHtml}</div>`;
  }
}
function strongAgainstText(defSchool) {
  const arr = SCHOOL_ORDER.filter(s => (STRONG[s] || []).includes(defSchool)).map(s => SCHOOLS[s].short || SCHOOLS[s].name);
  return arr.join(" / ") || "对应";
}

function renderBattleOverlay() {
  const b = CUR_B;
  const ov = document.getElementById("stageOverlay");
  if (!ov || !b) return;
  if (!b.over || !b.result) { ov.innerHTML = ""; return; }
  const r = b.result;
  const acc = r.answered ? Math.round(r.correct / r.answered * 100) : 0;
  // 查找下一可挑战目标
  let nextBtnHtml = "";
  if (r.won) {
    if (!b.isArena && b.stage !== "hunt") {
      const nStage = Number(b.stage) + 1;
      if (nStage <= 3) nextBtnHtml = `<button class="btn btn-gold" data-act="battle-next" data-rid="${b.rg.id}" data-stage="${nStage}">挑战本区域第 ${nStage} 关</button>`;
      else {
        const nextRg = GD.maps[b.rg.orderIdx + 1];
        if (nextRg && regionUnlocked(nextRg)) nextBtnHtml = `<button class="btn btn-gold" data-act="battle-next" data-rid="${nextRg.id}" data-stage="1">前往下一地图【${esc(nextRg.name.slice(0, 8))}】</button>`;
      }
    }
  }
  ov.innerHTML = `<div class="battle-overlay"><div class="result-box frame">
    <div class="serif" style="font-size:36px;letter-spacing:.12em;color:${r.won ? "#ffe08a" : "#ff8fa3"};text-shadow:0 0 28px ${r.won ? "rgba(255,210,90,.35)" : "rgba(255,100,120,.3)"}">
      ${r.won ? "✦ 试炼胜利 · VICTORY ✦" : "✦ 历练受挫 · 虽败犹荣 ✦"}
    </div>
    <div class="muted small" style="margin-top:6px">${esc(b.rg.name)} · ${esc(b.modeLabel)} — 击败目标：${esc(r.won ? (b.p2Done && b.mon.nameP2 ? b.mon.nameP2 : b.monName) : b.monName)}</div>

    <div class="grid-3-stats" style="margin-top:18px;text-align:left">
      <div class="card" style="padding:10px 12px"><div class="tiny muted">当前等级</div><div class="serif c-gold" style="font-size:21px">Lv.${r.level}${r.level > r.oldLv ? ` <span class="small c-green">↑升级</span>` : ""}</div></div>
      <div class="card" style="padding:10px 12px"><div class="tiny muted">击败领主累计</div><div class="serif c-gold" style="font-size:21px">${r.kills} 只</div></div>
      <div class="card" style="padding:10px 12px"><div class="tiny muted">本场答题表现</div><div class="serif c-blue" style="font-size:19px">${r.correct}/${r.answered}（${acc}%）</div></div>
      <div class="card" style="padding:10px 12px"><div class="tiny muted">剩余血量</div><div class="serif ${r.hpLeft > 0 ? "c-green" : "c-red"}" style="font-size:21px">${Math.round(r.hpLeft)} / ${r.maxHp}</div></div>
      <div class="card" style="padding:10px 12px"><div class="tiny muted">当前金币</div><div class="serif c-gold" style="font-size:21px">${fmt(r.goldLeft)}</div></div>
      <div class="card" style="padding:10px 12px"><div class="tiny muted">本场最大连对 / 最高伤害</div><div class="serif c-gold" style="font-size:19px">${r.maxCombo} 连 · ${fmt(b.maxHit)}</div></div>
    </div>

    <div class="card" style="margin-top:14px;text-align:left;padding:12px 14px">
      <div class="serif c-gold small" style="margin-bottom:6px">战利品与收获</div>
      <div class="row" style="gap:7px">${r.rewards.map(s => `<span class="chip" style="font-size:12px">${esc(s)}</span>`).join("")}</div>
      ${r.unlocks.length ? `<div class="small" style="margin-top:9px;line-height:1.6;color:#c9e8d6">${r.unlocks.map(s => `✦ ${esc(s)}`).join("<br>")}</div>` : ""}
    </div>

    <div class="row" style="margin-top:18px;justify-content:center;gap:10px">
      <button class="btn" data-act="battle-leave">${b.isArena ? "返回领主领域" : "返回世界地图"}</button>
      <button class="btn ${nextBtnHtml ? "" : "btn-gold"}" data-act="battle-retry" data-rid="${b.rg.id}" data-stage="${b.stage}">再次挑战本关</button>
      ${nextBtnHtml}
    </div>
  </div></div>`;
}
