import json
ONLY = ["color","kemal"]
SIDES = {"after": "97c91e9c41b5ed40bfabdd00f3cf4b7fdf2f7dd9"}
rows = []
for line in open("site/projects.txt", encoding="utf8"):
    if line.strip() and not line.startswith("#"):
        name, repo, tag, sha, *rules = line.split()
        if ONLY and name not in ONLY:
            continue
        for side, tool in SIDES.items():
            rows.append({"name": name, "repo": repo, "sha": sha, "rules": " ".join(rules), "side": side, "tool": tool})
print("rows=" + json.dumps(rows))
