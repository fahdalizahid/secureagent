# Weekly Informatica Secure Agent image

Every Monday 06:00 UTC a GitHub Actions job:

1. Reads the highest numeric tag already on Docker Hub (`fahdalizahid/informatica-secureagent`).
2. Finds the newest Linux Secure Agent installer (`scripts/find_latest_agent.py`).
3. If it is newer, builds the Dockerfile with that installer and pushes it as e.g. `:77.45` and `:latest`.

Run it by hand any time from **Actions → Weekly Secure Agent image → Run workflow** (tick *force* to rebuild the same version).

## How the latest version is found

`scripts/find_latest_agent.py --method probe` sends HEAD requests to Informatica's public package server
(`global-package.dm.informaticacloud.com/.../agent64_install_ng_ext/<build>/linux64/agent64_install_ng_ext.<build>.bin`)
for every build number from the last published one up to +300 and keeps the highest that exists. No login is needed.

Checked on 2026-12-17: from 7512 it finds 7617, 7728, 7739, 7744 and 7745, and picks 7745. Gaps between releases
were up to ~110 build numbers, so +300 leaves room.

Fallback, if Informatica ever changes that URL pattern: `--method api` logs in to the Informatica REST API v2 and calls
`GET /api/v2/agent/installerInfo/linux64` (needs `INFA_USERNAME` / `INFA_PASSWORD` secrets and, outside `dm-us`,
an `INFA_LOGIN_URL` variable such as `https://dmp-us.informaticacloud.com/ma/api/v2/user/login`).

## Tags

Docker Hub tags follow the existing style: build 7745 is pushed as `77.45` and `latest`. Older versions keep their own
tags (`75.12`, `74.09`, ...); `latest` moves to the newest build.

## Setup

1. Create a GitHub repo and add these files (keep the folder layout).
2. **Settings → Secrets and variables → Actions → Secrets**:
   - `DOCKERHUB_USERNAME` = `fahdalizahid`
   - `DOCKERHUB_TOKEN` = a Docker Hub access token with Read & Write scope (Docker Hub → Account settings → Personal access tokens)
3. Run the workflow once by hand (Actions → Weekly Secure Agent image → Run workflow).

## Building locally

```
docker build -t fahdalizahid/informatica-secureagent:7512 .
docker build --build-arg AGENT_VERSION=7600 -t fahdalizahid/informatica-secureagent:7600 .
```
