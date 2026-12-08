# -*- coding: utf-8 -*-
"""一键部署个人主页到 GitHub Pages。用法: python _deploy.py <PAT>"""
import sys, json, urllib.request, urllib.error, subprocess, os, re

TOKEN = sys.argv[1].strip() if len(sys.argv) > 1 else ""
if not TOKEN:
    print("ERROR: 缺少 PAT 参数"); sys.exit(1)

API = "https://api.github.com"
HEADERS = {
    "Authorization": f"token {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "portfolio-deploy",
}

def req(url, method="GET", data=None):
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=body, headers=HEADERS, method=method)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            raw = resp.read().decode()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: info = json.loads(raw)
        except: info = raw
        return e.code, info

# 1) 确认令牌有效 + 拿用户名
code, user = req(f"{API}/user")
if code != 200 or not isinstance(user, dict) or "login" not in user:
    print(f"ERROR: 令牌无效或过期 (HTTP {code}): {user}"); sys.exit(1)
username = user["login"]
print(f"[1/5] 令牌有效，GitHub 用户名: {username}")

repo = f"{username}.github.io"
pages_url = f"https://{username}.github.io/"

# 2) 创建仓库（已存在则跳过）
code, info = req(f"{API}/repos", "POST", {
    "name": repo, "private": False,
    "description": "供应链产品经理 · 个人作品集", "auto_init": False,
})
if code == 201:
    print(f"[2/5] 仓库已创建: {repo}")
elif code == 422:
    print(f"[2/5] 仓库已存在，复用: {repo}")
else:
    print(f"WARN: 建仓库返回 {code}: {info}（尝试继续推送）")

# 3) 回填主页里的 GitHub 链接占位符
idx = os.path.join(os.path.dirname(__file__), "index.html")
s = open(idx, encoding="utf-8").read()
s = s.replace("GITHUB_URL", f"https://github.com/{username}")
open(idx, "w", encoding="utf-8").write(s)
print("[3/5] 已回填主页 GitHub 链接")

# 4) 提交并推送
subprocess.run(["git", "add", "-A"], cwd=os.path.dirname(__file__), check=True)
subprocess.run(["git", "commit", "-m", "backfill github url"], cwd=os.path.dirname(__file__))
remote = f"https://{username}:{TOKEN}@github.com/{username}/{repo}.git"
subprocess.run(["git", "remote", "remove", "origin"], cwd=os.path.dirname(__file__))
subprocess.run(["git", "remote", "add", "origin", remote], cwd=os.path.dirname(__file__))
subprocess.run(["git", "branch", "-M", "main"], cwd=os.path.dirname(__file__))
r = subprocess.run(["git", "push", "-u", "origin", "main"], cwd=os.path.dirname(__file__),
                   capture_output=True, text=True)
# 推完立刻把带令牌的 remote 换成干净地址，避免令牌留在 .git/config
subprocess.run(["git", "remote", "set-url", "origin", f"https://github.com/{username}/{repo}.git"],
               cwd=os.path.dirname(__file__))
if r.returncode != 0:
    print(f"ERROR: 推送失败:\n{r.stdout}\n{r.stderr}"); sys.exit(1)
print("[4/5] 主页已推送到 GitHub")

# 5) 开启 Pages
code, info = req(f"{API}/repos/{username}/{repo}/pages", "POST",
                 {"source": {"branch": "main", "path": "/"}})
if code in (201, 204):
    print(f"[5/5] Pages 已开启")
elif code == 409:
    print("[5/5] Pages 之前已开启")
else:
    print(f"WARN: Pages 返回 {code}: {info}（可手动在 Settings > Pages 开启）")

print("\n===== 完成 =====")
print(f"主页地址: {pages_url}")
print(f"仓库地址: https://github.com/{username}/{repo}")
print("注意: Pages 首次部署约需 1-2 分钟生效")
