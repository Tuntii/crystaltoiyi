import json
ONLY = ["toml","radix","kemal"]
SIDES = {"after": "b466ffb318b933f2d17d593d8c8289e4e3e57eee"}
rows = []
for line in open("site/projects.txt", encoding="utf8"):
    if line.strip() and not line.startswith("#"):
        name, repo, tag, sha, *rules = line.split()
        if ONLY and name not in ONLY:
            continue
        for side, tool in SIDES.items():
            rows.append({"name": name, "repo": repo, "sha": sha, "rules": " ".join(rules), "side": side, "tool": tool})
print("rows=" + json.dumps(rows))
