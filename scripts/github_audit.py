#!/usr/bin/env python3
"""Read-only GitHub repository activity snapshot (stdlib only).

Usage: python github_audit.py owner/repo [owner/repo ...] [--markdown]
Optional GITHUB_TOKEN environment variable for rate limits. No writes or commands run.
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "oss-project-due-diligence-skill/1.1", "X-GitHub-Api-Version": "2022-11-28"}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"


def get(path, params=None):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=20) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        if exc.code == 403:
            raise RuntimeError("GitHub API 403（可能触发限流）。稍后重试或设置环境变量 GITHUB_TOKEN。") from exc
        if exc.code == 404:
            raise RuntimeError("GitHub API 404（仓库不存在、私有或路径有误）。") from exc
        raise RuntimeError(f"GitHub API HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"网络失败: {exc}") from exc


def as_date(date_str):
    return date_str[:10] if date_str else "未知"


def audit(full_name):
    if full_name.count("/") != 1 or any(ch.isspace() for ch in full_name):
        raise ValueError("仓库格式应为 owner/repo")
    today = dt.datetime.now(dt.timezone.utc)
    since_90 = (today - dt.timedelta(days=90)).isoformat().replace("+00:00", "Z")
    since_30 = (today - dt.timedelta(days=30)).isoformat().replace("+00:00", "Z")
    repo = get("/repos/" + full_name)
    full = repo["full_name"]
    commits = get(f"/repos/{full}/commits", {"since": since_90, "per_page": 100})
    # This is a lower bound when 90d > 100 commits; avoid false precision.
    truncated = len(commits) == 100
    recent_30 = sum(1 for c in commits if ((c.get("commit") or {}).get("committer") or {}).get("date", "") >= since_30)
    authors = set((c.get("author") or {}).get("login") or ((c.get("commit") or {}).get("author") or {}).get("name") for c in commits)
    authors.discard(None)
    # /releases/latest excludes prereleases; list recent releases separately.
    # Search indexes may be stale. Inspect the tag + APK/EXE asset on the exact release.
    def release_summary(rel):
        if not rel:
            return None
        return {
            "tag": rel.get("tag_name"),
            "published_at_utc": rel.get("published_at"),
            "prerelease": rel.get("prerelease"),
            "draft": rel.get("draft"),
            "url": rel.get("html_url"),
            "assets": [
                {"name": a.get("name"), "size_bytes": a.get("size"),
                 "download_url": a.get("browser_download_url"),
                 "digest": a.get("digest")}
                for a in rel.get("assets", [])
            ],
        }

    try:
        stable = get(f"/repos/{full}/releases/latest")
    except RuntimeError as exc:
        if "404" not in str(exc):
            raise
        stable = None
    recent_releases = get(f"/repos/{full}/releases", {"per_page": 20})
    # API usually returns newest creation time first; sort by publication date
    # to expose more recently *published* prereleases when relevant.
    published = sorted(
        [r for r in recent_releases if r.get("published_at") and not r.get("draft")],
        key=lambda r: r["published_at"], reverse=True)
    most_recent_published = published[0] if published else None
    return {
        "repo": full, "url": repo["html_url"], "collected_at_utc": today.isoformat(timespec="seconds"),
        "stars": repo["stargazers_count"], "forks": repo["forks_count"],
        "open_issues_including_prs": repo["open_issues_count"],
        "created_at": as_date(repo.get("created_at")), "pushed_at": as_date(repo.get("pushed_at")),
        "updated_at": as_date(repo.get("updated_at")), "default_branch": repo.get("default_branch"),
        "archived": repo["archived"], "is_fork": repo["fork"],
        "license": ((repo.get("license") or {}).get("spdx_id")),
        "commits_90d_lower_bound": len(commits), "commits_90d_capped_at_100": truncated,
        "commits_30d_lower_bound": recent_30, "distinct_authors_90d_in_sample": len(authors),
        "latest_stable_release": release_summary(stable),
        "most_recent_published_release_among_20": release_summary(most_recent_published),
        "caveat": "REST commit endpoint samples at most 100 recent commits; 30/90-day counts are lower bounds. Open issues include PRs. Release list samples up to 20. Times UTC. Verify real code quality, signatures, issues and user reports manually."
    }


def print_markdown(rows):
    print("| 仓库 | Stars | Forks | 90天提交(下界) | 30天提交(下界) | 最近Release | pushed_at UTC | archived |")
    print("|---|---:|---:|---:|---:|---|---|---|")
    for r in rows:
        rel = r["latest_stable_release"] or {}
        newer = r["most_recent_published_release_among_20"] or {}
        tag = (rel.get("tag") or "无") + (" (" + as_date(rel["published_at_utc"]) + ")" if rel.get("published_at_utc") else "")
        if newer.get("tag") and newer.get("tag") != rel.get("tag"):
            tag += "；近期发布 " + newer["tag"] + (" [预发布]" if newer.get("prerelease") else "")
        bound = "+" if r["commits_90d_capped_at_100"] else ""
        print(f'| [{r["repo"]}]({r["url"]}) | {r["stars"]} | {r["forks"]} | {r["commits_90d_lower_bound"]}{bound} | {r["commits_30d_lower_bound"]}{bound} | {tag} | {r["pushed_at"]} | {r["archived"]} |')
    print("\n> 注意：只读 GitHub 元数据快照；`releases/latest` 是最新正式版，可能不同于最近发布的预发布版本。30/90 天提交采样最多100条，为下界。还需核查相关 issues、真机实测、签名及 Linux.do 反馈。")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repos", nargs="+", help="owner/repo")
    p.add_argument("--markdown", action="store_true", help="Render markdown summary table")
    args = p.parse_args()
    results = []
    for name in args.repos:
        try:
            results.append(audit(name))
        except (ValueError, RuntimeError) as exc:
            print(f"{name}: {exc}", file=sys.stderr)
    if results:
        if args.markdown:
            print_markdown(results)
        else:
            print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if len(results) == len(args.repos) else 1


if __name__ == "__main__":
    sys.exit(main())
