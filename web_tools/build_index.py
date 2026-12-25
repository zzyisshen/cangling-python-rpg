# -*- coding: utf-8 -*-
"""把 web_tools/src/ 下的分块源码拼成单文件网页 docs/index.html，并用 Node 做语法检查。"""
import subprocess
from pathlib import Path

PROJ = Path(r"C:\Users\zhangzhiyuan\DoubaoWork\chats\2026-12-24\new-chat-3")
SRC = PROJ / "web_tools" / "src"
OUT = PROJ / "docs" / "index.html"

head = (SRC / "01_head.html").read_text(encoding="utf-8")
assert head.rstrip().endswith("<script>"), "01_head.html 必须以 <script> 结尾"

js_files = sorted(SRC.glob("*.js"), key=lambda p: p.name)
parts = [head.rstrip(), ""]
js_chunks = []
for f in js_files:
    txt = f.read_text(encoding="utf-8")
    parts.append(txt)
    # 最后一个文件（08_events_boot.js）带 </script></body></html> 收尾，提取纯 JS 时去掉
    js_chunks.append(txt.split("</script>")[0])
    print(f"  + {f.name}: {len(txt)/1024:.1f} KB")

full_html = "\n".join(parts)
if "</html>" not in full_html[-200:]:
    full_html += "\n</script>\n</body>\n</html>\n"

OUT.write_text(full_html, encoding="utf-8", newline="\n")
print(f"\n生成 {OUT}  大小 {OUT.stat().st_size / 1024 / 1024:.2f} MB")

# 用 node --check 校验内联脚本语法
tmp_js = PROJ / "web_tools" / "_check_inline.js"
tmp_js.write_text("\n\n".join(js_chunks), encoding="utf-8", newline="\n")
node = "node"
res = subprocess.run([node, "--check", str(tmp_js)], capture_output=True, text=True, encoding="utf-8")
if res.returncode != 0:
    print("JS 语法检查失败！")
    print(res.stdout)
    print(res.stderr)
    raise SystemExit(1)
print("Node --check JS 语法检查通过！")
tmp_js.unlink(missing_ok=True)
