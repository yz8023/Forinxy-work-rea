#!/usr/bin/env python3
"""抓取 GitHub Release 元数据，用于自动确认靶场目标与要求。

用法:
    GITHUB_TOKEN=<token> python3 tools/fetch_release.py <tag 或 release 地址>

输入支持:
    - release 页面地址: https://github.com/<owner>/<repo>/releases/tag/<tag>
    - API 地址:          https://api.github.com/repos/<owner>/<repo>/releases/tags/<tag>
    - 纯 tag 名:         v01-mobile-apk

输出: 标题、tag、发布时间、正文、附件清单（名称/大小/下载地址）。
"""
import json
import os
import re
import sys
import urllib.request


def parse_input(s):
    m = re.match(
        r"https?://github\.com/([^/]+)/([^/]+)/releases/tag/([^/]+)", s)
    if m:
        return m.group(1), m.group(2), m.group(3)
    m = re.match(
        r"https?://api\.github\.com/repos/([^/]+)/([^/]+)/releases/tags/([^/]+)", s)
    if m:
        return m.group(1), m.group(2), m.group(3)
    return None, None, s


def fetch_release(owner, repo, tag):
    url = f"https://api.github.com/repos/{owner}/{repo}/releases/tags/{tag}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"token {os.environ['GITHUB_TOKEN']}",
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    if "GITHUB_TOKEN" not in os.environ:
        print("错误：请设置环境变量 GITHUB_TOKEN", file=sys.stderr)
        sys.exit(1)
    owner, repo, tag = parse_input(sys.argv[1])
    if owner is None:
        print("错误：无法解析输入，请使用 release 地址或 tag 名", file=sys.stderr)
        sys.exit(1)
    d = fetch_release(owner, repo, tag)
    print(f"名称   : {d['name']}")
    print(f"Tag    : {d['tag_name']}")
    print(f"发布于 : {d['published_at']}")
    print(f"状态   : {'draft' if d['draft'] else 'published'}")
    body = d["body"] or ""
    print(f"正文   : {len(body)} 字符")
    print("--- 正文预览（前 500 字符） ---")
    print(body[:500])
    print("--- 附件清单 ---")
    assets = d.get("assets", [])
    if not assets:
        print("（无附件）")
    for a in assets:
        print(f"  {a['name']}  {a['size']} 字节")
        print(f"    下载: {a['browser_download_url']}")


if __name__ == "__main__":
    main()
