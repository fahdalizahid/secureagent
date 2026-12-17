#!/usr/bin/env python3
"""Find the newest Informatica Cloud Secure Agent Linux installer.

Two methods, tried in this order:

1. api   - Log in to the Informatica Cloud REST API (v2) with an org user and
           call GET /api/v2/agent/installerInfo/linux64. This is the same
           source the "Download Secure Agent" button in the UI uses, so it is
           the most reliable. Needs INFA_USERNAME and INFA_PASSWORD.
2. probe - No login: send HEAD requests to the package-manager URL pattern for
           build numbers above the current one and keep the highest that
           exists. Works only while Informatica keeps that URL pattern.

Prints a JSON object {"version", "url", "method"} and, when running inside
GitHub Actions, writes version/url/method to $GITHUB_OUTPUT.

Environment:
  INFA_USERNAME, INFA_PASSWORD  org user for the api method (optional)
  INFA_LOGIN_URL                default https://dm-us.informaticacloud.com/ma/api/v2/user/login
                                (use your own pod's login host, e.g. dmp-us)
  INSTALLER_URL_TEMPLATE        URL with {v} for the version, for the probe method
"""
import argparse
import concurrent.futures
import json
import os
import re
import sys
import urllib.error
import urllib.request

DEFAULT_LOGIN_URL = "https://dm-us.informaticacloud.com/ma/api/v2/user/login"
DEFAULT_TEMPLATE = (
    "https://global-package.dm.informaticacloud.com/package-manager/files/binary/"
    "dmp-us_informaticacloud/agent64_install_ng_ext/{v}/linux64/agent64_install_ng_ext.{v}.bin"
)
VERSION_RE = re.compile(r"agent64_install_ng_ext[./](\d+)(?:[./]|$)")
UA = {"User-Agent": "secure-agent-image-builder"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def http(url, method="GET", data=None, headers=None, follow=True, timeout=30):
    hdrs = dict(UA, **(headers or {}))
    body = json.dumps(data).encode() if data is not None else None
    if body is not None:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, method=method, headers=hdrs)
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read() if method != "HEAD" else b""


def version_from_url(url):
    m = VERSION_RE.search(url or "")
    return int(m.group(1)) if m else None


def find_bin_urls(obj):
    """Every string in the JSON response that looks like an installer URL."""
    if isinstance(obj, dict):
        for v in obj.values():
            yield from find_bin_urls(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from find_bin_urls(v)
    elif isinstance(obj, str) and obj.startswith("http") and ".bin" in obj:
        yield obj


def via_api():
    user, pwd = os.environ.get("INFA_USERNAME"), os.environ.get("INFA_PASSWORD")
    if not (user and pwd):
        raise RuntimeError("INFA_USERNAME / INFA_PASSWORD not set")
    login_url = os.environ.get("INFA_LOGIN_URL") or DEFAULT_LOGIN_URL
    status, _, body = http(
        login_url, "POST",
        {"@type": "login", "username": user, "password": pwd},
        {"Accept": "application/json"},
    )
    if status != 200:
        raise RuntimeError(f"login failed: HTTP {status}")
    login = json.loads(body)
    server, session = login["serverUrl"], login["icSessionId"]
    auth = {"icSessionId": session, "Accept": "application/json"}
    try:
        status, _, body = http(f"{server}/api/v2/agent/installerInfo/linux64", headers=auth)
        if status != 200:
            raise RuntimeError(f"installerInfo failed: HTTP {status}: {body[:300]!r}")
        info = json.loads(body)
    finally:
        http(f"{server}/api/v2/user/logout", "POST", {}, auth)

    urls = list(find_bin_urls(info))
    if not urls:
        raise RuntimeError(f"no installer URL in installerInfo response (keys: {list(info)})")
    url = urls[0]
    version = version_from_url(url)
    if version is None:
        # Unversioned link: follow its redirect to the versioned package URL.
        status, headers, _ = http(url, "HEAD", follow=False)
        loc = headers.get("Location") or headers.get("location")
        version = version_from_url(loc)
        if version is None:
            raise RuntimeError(f"cannot read a version from {url} (HTTP {status}, Location {loc})")
        url = loc
    return version, url


def exists(url):
    try:
        status, _, _ = http(url, "HEAD", timeout=15)
        return status == 200
    except Exception:
        return False


def via_probe(current, span):
    template = os.environ.get("INSTALLER_URL_TEMPLATE") or DEFAULT_TEMPLATE
    candidates = list(range(current, current + span + 1))
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        found = [v for v, ok in zip(candidates, pool.map(lambda v: exists(template.format(v=v)), candidates)) if ok]
    if not found:
        raise RuntimeError(f"no installer found for builds {current}..{current + span}; URL pattern may have changed")
    best = max(found)
    return best, template.format(v=best)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--current", type=int, default=7512, help="last published build number")
    ap.add_argument("--span", type=int, default=300, help="how many builds above --current to probe")
    ap.add_argument("--method", choices=["auto", "api", "probe"], default="auto")
    a = ap.parse_args()

    result, errors = None, []
    for method in (["api", "probe"] if a.method == "auto" else [a.method]):
        try:
            v, u = via_api() if method == "api" else via_probe(a.current, a.span)
            result = {"version": v, "url": u, "method": method}
            break
        except Exception as e:  # fall through to the next method
            errors.append(f"{method}: {e}")
            print(f"[warn] {method}: {e}", file=sys.stderr)
    if result is None:
        sys.exit("could not determine latest version: " + "; ".join(errors))

    print(json.dumps(result))
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            for k, v in result.items():
                f.write(f"{k}={v}\n")


if __name__ == "__main__":
    main()
