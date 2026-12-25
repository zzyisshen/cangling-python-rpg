# -*- coding: utf-8 -*-
"""
通过 GitHub REST Git Data API 将网页版 (docs/) 与相关工具源码发布到公开仓库并自动开启/校验 GitHub Pages。
说明：本机直连 github.com 的 git push 常出现 Connection reset，api.github.com 稳定，因此走 REST API。
"""
import base64
import concurrent.futures as cf
import hashlib
import http.client
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJ = Path(r"C:\Users\zhangzhiyuan\DoubaoWork\chats\2026-12-24\new-chat-3")
REPO = "zzyisshen/cangling-python-rpg"
OWNER_NAME = "张致远"
OWNER_EMAIL = "315374681+zzyisshen@users.noreply.github.com"
BASE_ANCESTOR = "9934bbd1d26ee32dadf806e2c6e472dbd2f252b4"
SITE_URL = "https://zzyisshen.github.io/cangling-python-rpg/"

token = subprocess.check_output(["gh", "auth", "token"], cwd=str(PROJ)).decode("utf-8").strip()


def api(method, endpoint, body=None, timeout=180, raw=False):
    url = f"https://api.github.com/repos/{REPO}{endpoint}" if endpoint.startswith("/") else endpoint
    data = None
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "cangling-pages-publish",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    for attempt in range(1, 7):
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_b = resp.read()
                return raw_b if raw else (json.loads(raw_b.decode("utf-8")) if raw_b else {})
        except urllib.error.HTTPError as e:
            eb = e.read().decode("utf-8", "replace")
            if e.code in (403, 429) and "rate limit" in eb.lower() and attempt < 6:
                time.sleep(15 * attempt)
                continue
            if e.code in (500, 502, 503, 504) and attempt < 6:
                time.sleep(3 * attempt)
                continue
            raise RuntimeError(f"GitHub API {method} {endpoint} HTTP {e.code}: {eb[:400]}")
        except Exception as ex:
            if attempt == 6:
                raise
            print(f"  [网络重试 {attempt}/6] {method} {endpoint}: {type(ex).__name__}", flush=True)
            time.sleep(3 * attempt)


def blob_exists(sha):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/git/blobs/{sha}", method="HEAD",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "cangling-pages-publish"}
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.status == 200
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            time.sleep(2)
        except Exception:
            time.sleep(2)
    return False


def git_blob_sha(content: bytes) -> str:
    return hashlib.sha1(f"blob {len(content)}\0".encode("ascii") + content).hexdigest()


def collect_files():
    files = {}
    text_exts = {".html", ".js", ".py", ".mjs", ".md", ".json", ".txt", ".css"}

    def add(p: Path, rel: str):
        data = p.read_bytes()
        if p.suffix.lower() in text_exts:
            data = data.replace(b"\r\n", b"\n")
        files[rel.replace("\\", "/")] = data

    # 精选 4 张实机截图放进 docs/screenshots/ 供 README 展示
    shot_dir = PROJ / "docs" / "screenshots"
    shot_dir.mkdir(parents=True, exist_ok=True)
    picks = [
        ("01_splash_desktop.jpg", "01-splash.jpg"),
        ("12_battle_question_panel.jpg", "02-battle.jpg"),
        ("15_skills_lava_evo_lv4.jpg", "03-skills.jpg"),
        ("17_pet_evolved_stage2.jpg", "04-pets.jpg"),
    ]
    for src_name, dst_name in picks:
        sp = PROJ / "web_tools" / "qa_screens" / src_name
        if sp.exists():
            shutil.copyfile(sp, shot_dir / dst_name)

    # Pages 免 Jekyll 处理标记，部署秒级生效
    (PROJ / "docs" / ".nojekyll").write_bytes(b"")
    files["docs/.nojekyll"] = b""

    for p in (PROJ / "docs").rglob("*"):
        if p.is_file():
            rel = p.relative_to(PROJ).as_posix()
            add(p, rel)

    add(PROJ / "README.md", "README.md")
    wt = PROJ / "web_tools"
    for p in sorted(wt.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(wt).parts
        if "__pycache__" in rel_parts or "qa_screens" in rel_parts:
            continue
        if p.name.endswith((".pyc", ".json")) and p.name == "qa_report.json":
            continue
        if p.suffix.lower() not in {".py", ".js", ".mjs", ".html"}:
            continue
        add(p, p.relative_to(PROJ).as_posix())

    return files


def main():
    t0 = time.time()
    files = collect_files()
    total_mb = sum(len(v) for v in files.values()) / (1024 * 1024)
    print(f"待同步文件 {len(files)} 个，总大小 {total_mb:.2f} MB", flush=True)

    br = api("GET", "/branches/main")
    remote_sha = br["commit"]["sha"]
    remote_commit = api("GET", f"/git/commits/{remote_sha}")
    base_tree_sha = remote_commit["tree"]["sha"]
    parent_shas = [p["sha"] for p in remote_commit.get("parents", [])]
    print(f"远端 main 当前提交: {remote_sha}，父提交: {parent_shas}，信息: {remote_commit['message'][:60]!r}", flush=True)

    # 安全检查：远端顶端须是我们创建的占位提交或 BASE_ANCESTOR，防止误覆盖他人提交
    msg_low = remote_commit["message"].lower()
    if not (remote_sha == BASE_ANCESTOR or BASE_ANCESTOR in parent_shas or "pages" in msg_low):
        raise RuntimeError(f"远端 main 顶端 ({remote_sha[:12]}) 不是预期的 Pages 占位提交，已安全中止以免覆盖新提交！")

    base_tree_items = api("GET", f"/git/trees/{base_tree_sha}?recursive=1", timeout=180)["tree"]
    base_map = {it["path"]: it["sha"] for it in base_tree_items if it.get("type") == "blob"}

    entries = {}
    seen = {}
    candidates = {}
    for rel, content in sorted(files.items()):
        sha = git_blob_sha(content)
        entries[rel] = {"path": rel, "mode": "100644", "type": "blob", "sha": sha}
        if sha not in seen and base_map.get(rel) != sha:
            seen[sha] = True
            candidates[sha] = content

    print(f"并行探测 {len(candidates)} 个候选 blob 是否已在远端对象库...", flush=True)
    with cf.ThreadPoolExecutor(max_workers=24) as pool:
        exists_flags = list(pool.map(blob_exists, list(candidates.keys())))
    blob_bytes = {}
    to_upload = []
    rel_by_sha = {}
    for rel, content in files.items():
        sha = git_blob_sha(content)
        rel_by_sha.setdefault(sha, rel)
    for sha, exists in zip(candidates.keys(), exists_flags):
        if not exists:
            blob_bytes[sha] = candidates[sha]
            to_upload.append((sha, rel_by_sha.get(sha, sha)))

    print(f"远端已存在或树内同 SHA 的 blob 无需上传；本次需上传新 blob 共 {len(to_upload)} 个", flush=True)

    # 并发长连接上传 blobs（每线程复用 HTTPS 连接，免去每个文件重复的 TCP/TLS 握手）
    tls_local = threading.local()

    def get_conn():
        c = getattr(tls_local, "conn", None)
        if c is None:
            c = http.client.HTTPSConnection("api.github.com", timeout=120)
            tls_local.conn = c
        return c

    def drop_conn():
        c = getattr(tls_local, "conn", None)
        if c is not None:
            try:
                c.close()
            except Exception:
                pass
            tls_local.conn = None

    def post_blob_keepalive(payload_bytes):
        path_ep = f"/repos/{REPO}/git/blobs"
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "cangling-pages-publish",
            "Content-Type": "application/json",
        }
        conn = get_conn()
        conn.request("POST", path_ep, body=payload_bytes, headers=headers)
        resp = conn.getresponse()
        body = resp.read()
        if resp.status in (200, 201):
            return True
        drop_conn()
        if resp.status in (403, 429) and b"rate limit" in body.lower():
            time.sleep(10)
            return False
        if resp.status >= 500 or resp.status == 422:
            # 422 若因并发同 sha 已存在，后续探测或直接重试即可；抛错带状态
            if resp.status == 422 and b"already" in body.lower():
                return True
            raise RuntimeError(f"HTTP {resp.status}: {body[:200]!r}")
        raise RuntimeError(f"HTTP {resp.status}: {body[:200]!r}")

    def upload_one(item):
        sha, rel = item
        # 预编码一次，重试无需重复 base64
        payload = json.dumps({"content": base64.b64encode(blob_bytes[sha]).decode("ascii"), "encoding": "base64"}).encode("ascii")
        for attempt in range(1, 8):
            try:
                if post_blob_keepalive(payload):
                    return sha
            except Exception:
                drop_conn()
            time.sleep(min(10, 1.5 * attempt))
        # 兜底：可能已在并发中上传成功，再探一次
        if blob_exists(sha):
            return sha
        raise RuntimeError(f"上传 blob 多次重试仍失败: {rel} ({sha[:10]})")

    done_cnt = 0
    with cf.ThreadPoolExecutor(max_workers=24) as pool:
        futs = [pool.submit(upload_one, item) for item in to_upload]
        for f in cf.as_completed(futs):
            f.result()
            done_cnt += 1
            if done_cnt % 100 == 0 or done_cnt == len(to_upload):
                print(f"  blob 上传进度: {done_cnt}/{len(to_upload)}（已耗时 {time.time() - t0:.0f}s）", flush=True)

    tree_res = api("POST", "/git/trees", {"base_tree": base_tree_sha, "tree": list(entries.values())}, timeout=180)
    print(f"远端新根树创建成功: {tree_res['sha']}", flush=True)

    commit_msg = "feat: 上线苍灵神域网页在线版（GitHub Pages 即点即玩，含5.6万题库与1700+原画）"
    new_commit = api("POST", "/git/commits", {
        "message": commit_msg,
        "tree": tree_res["sha"],
        "parents": [BASE_ANCESTOR],
        "author": {"name": OWNER_NAME, "email": OWNER_EMAIL},
        "committer": {"name": OWNER_NAME, "email": OWNER_EMAIL},
    }, timeout=120)
    commit_sha = new_commit["sha"]
    print(f"远端新提交创建成功: {commit_sha}，正在更新 main 引用...", flush=True)

    api("PATCH", "/git/refs/heads/main", {"sha": commit_sha, "force": True}, timeout=60)
    print("远端 main 引用已更新！", flush=True)

    # 确保 GitHub Pages 启用且源为 main /docs，HTTPS 强制
    try:
        pages = api("GET", "/pages")
        print("Pages 当前状态:", pages.get("status"), pages.get("html_url"), pages.get("source"), flush=True)
        if pages.get("source", {}).get("branch") != "main" or pages.get("source", {}).get("path") != "/docs":
            api("PUT", "/pages", {"source": {"branch": "main", "path": "/docs"}}, timeout=60)
    except RuntimeError:
        api("POST", "/pages", {"source": {"branch": "main", "path": "/docs"}, "public": True}, timeout=60)

    # 本地 Git 对象库写入同一 commit 并对齐本地 main（不触碰任何工作区文件内容）
    try:
        import datetime
        c = new_commit
        def ts_of(d):
            return int(datetime.datetime.fromisoformat(d).timestamp())
        all_tz = []
        for mins in range(-12 * 60, 14 * 60 + 1, 15):
            sign = "+" if mins >= 0 else "-"
            am = abs(mins)
            all_tz.append(f"{sign}{am // 60:02d}{am % 60:02d}")
        ats, cts = ts_of(c["author"]["date"]), ts_of(c["committer"]["date"])
        hdrs = [f"tree {c['tree']['sha']}"] + [f"parent {p['sha']}" for p in c.get("parents", [])]
        base_hdr = "\n".join(hdrs)
        found = None
        # 常见时区优先快速匹配
        tz_quick = ["+0000", "+0800"]
        tz_search = tz_quick + [z for z in all_tz if z not in tz_quick]
        for tz in tz_search:
            for ctz in ([tz] if c["author"]["date"] == c["committer"]["date"] else tz_search):
                raw = (f"{base_hdr}\nauthor {OWNER_NAME} <{OWNER_EMAIL}> {ats} {tz}\n"
                       f"committer {OWNER_NAME} <{OWNER_EMAIL}> {cts} {ctz}\n\n{commit_msg}\n").encode("utf-8")
                if hashlib.sha1(f"commit {len(raw)}\0".encode() + raw).hexdigest() == commit_sha:
                    found = raw
                    break
            if found:
                break
        if found:
            p = subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin"], cwd=str(PROJ), input=found, capture_output=True)
            if p.returncode == 0:
                for cmd in [
                    ["git", "update-ref", "refs/heads/main", commit_sha],
                    ["git", "update-ref", "refs/remotes/origin/main", commit_sha],
                    ["git", "reset", "--mixed", commit_sha],
                    ["git", "branch", "--set-upstream-to=origin/main", "main"],
                ]:
                    subprocess.run(cmd, cwd=str(PROJ), capture_output=True)
                print("本地 main / 索引 / origin/main 已与远端对齐（工作区文件未改动）。", flush=True)
    except Exception as e:
        print("本地 ref 对齐跳过（不影响线上发布）:", e, flush=True)

    # 等待 GitHub Pages 构建完成
    print("等待 GitHub Pages 完成构建与 CDN 分发...", flush=True)
    for i in range(90):
        time.sleep(5)
        try:
            builds = api("GET", "/pages/builds?per_page=5", timeout=30)
            match = next((b for b in builds if b.get("commit") == commit_sha), None)
            latest = match or (builds[0] if builds else None)
            st = latest.get("status") if latest else "none"
            print(f"  [{i+1}] Pages build 状态: {st}", flush=True)
            if match and st == "built":
                break
            if match and st == "errored":
                raise RuntimeError(f"Pages 构建失败: {json.dumps(latest.get('error'), ensure_ascii=False)}")
        except Exception as ex:
            print("  轮询构建状态异常（继续重试）:", ex, flush=True)

    # 匿名公网验收（不带 Authorization）
    def anon_get(url, timeout=30):
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (anonymous-check)", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()

    live = False
    for i in range(60):
        try:
            st, ct, body = anon_get(f"{SITE_URL}?cb={int(time.time())}")
            if st == 200 and "pages ok" not in body.decode("utf-8", "ignore") and "张致远" in body.decode("utf-8", "ignore") and "苍灵神域" in body.decode("utf-8", "ignore"):
                print(f"✅ 公网首页已切换为正式游戏！HTML 字节数 {len(body)}", flush=True)
                live = True
                break
            print(f"  [{i+1}] 首页仍为旧缓存/占位内容，继续等待...", flush=True)
        except Exception as ex:
            print(f"  [{i+1}] 首页匿名访问重试中: {ex}", flush=True)
        time.sleep(6)

    if not live:
        raise RuntimeError("超时后公网首页仍未更新为游戏页面")

    # 匿名校验关键静态资源 200 + 字节数/Content-Type
    must_200 = [
        ("data/game_data.js", 300000, "javascript"),
        ("data/bank_meta.js", 100, "javascript"),
    ] + [(f"data/bank_{i}.js", 1000000, "javascript") for i in range(1, 9)] + [
        ("assets/hero1_battle.webp", 10000, "image/webp"),
        ("assets/hero6_battle.webp", 10000, "image/webp"),
        ("assets/hero9_battle.webp", 10000, "image/webp"),
        ("screenshots/01-splash.jpg", 20000, "image/jpeg"),
    ]
    for rel, min_bytes, ct_part in must_200:
        st, ct, body = anon_get(f"{SITE_URL}{rel}?cb={int(time.time())}")
        ok = st == 200 and len(body) >= min_bytes and ct_part.lower() in ct.lower()
        print(f"  {'✅' if ok else '❌'} {rel}: HTTP {st}, {len(body)/1024:.1f} KB, Content-Type={ct}", flush=True)
        if not ok:
            raise RuntimeError(f"公网资源校验失败: {rel}")

    # 随机抽样 30 张怪物/技能/地图原画公网匿名验证
    sample_assets = sorted([rel for rel in files if rel.startswith("docs/assets/") and rel.endswith(".webp")])[::57][:30]
    for rel in sample_assets:
        pub_rel = rel[len("docs/"):]
        st, ct, body = anon_get(f"{SITE_URL}{pub_rel}", timeout=20)
        if st != 200 or len(body) < 1000:
            raise RuntimeError(f"抽样原画公网校验失败: {pub_rel} -> {st}, {len(body)} bytes")
    print(f"✅ 随机抽样 {len(sample_assets)} 张 AI 原画公网全部 200 可达！", flush=True)

    (PROJ / "web_tools" / "publish_result.json").write_text(json.dumps({
        "ok": True, "commit": commit_sha, "site_url": SITE_URL,
        "repo_url": f"https://github.com/{REPO}", "elapsed_sec": round(time.time() - t0, 1)
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n🎉 全部公网发布与匿名验收通过！用时 {time.time() - t0:.0f} 秒\n在线地址: {SITE_URL}", flush=True)


if __name__ == "__main__":
    main()
