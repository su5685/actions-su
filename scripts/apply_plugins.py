#!/usr/bin/env python3
"""Apply third-party plugins / feeds declared in plugins.json to a buildroot tree.

Usage:
    python3 scripts/apply_plugins.py <platform> <source_dir> [manifest_path]

Runs after `./scripts/feeds update -a` and before `./scripts/feeds install -a`.
Supported item types:
  - clone_replace: shallow-clone a repo and replace <source_dir>/<dest>
                   (optional "subdir": sparse-clone only that directory)
  - feed_source:   append one line (e.g. "src-git extra https://...") to feeds.conf.default
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile


def run(cmd, cwd=None):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def safe_dest(source_dir, dest):
    target = os.path.realpath(os.path.join(source_dir, dest))
    root = os.path.realpath(source_dir)
    if target != root and not target.startswith(root + os.sep):
        raise ValueError(f"dest escapes source_dir: {dest}")
    return target


def main():
    if len(sys.argv) < 3:
        print("Usage: apply_plugins.py <platform> <source_dir> [manifest_path]", file=sys.stderr)
        return 2

    platform = sys.argv[1]
    source_dir = os.path.abspath(sys.argv[2])
    script_dir = os.path.dirname(os.path.abspath(__file__))
    manifest_path = sys.argv[3] if len(sys.argv) > 3 else os.path.join(
        os.path.dirname(script_dir), "plugins.json"
    )

    if not os.path.isdir(source_dir):
        print(f"::error::源码目录不存在: {source_dir}", file=sys.stderr)
        return 1
    if not os.path.isfile(manifest_path):
        print(f"::error::插件清单不存在: {manifest_path}", file=sys.stderr)
        return 1

    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)
    items = manifest.get("items", [])
    if not isinstance(items, list):
        print("::error::plugins.json 的 items 必须是数组", file=sys.stderr)
        return 1

    def selected():
        for item in items:
            name = item.get("name", "(unnamed)")
            if item.get("enabled", True) is False:
                print(f"[skip] {name}: enabled=false")
                continue
            platforms = item.get("platforms")
            if platforms is not None and "*" not in platforms and platform not in platforms:
                print(f"[skip] {name}: 不适用于平台 {platform}")
                continue
            yield item

    items = list(selected())
    applied = 0

    # 第一轮：追加 feed 源并单独 update 该 feed，避免影响后续 clone_replace
    for item in items:
        if item.get("type", "clone_replace") != "feed_source":
            continue
        name = item["name"]
        line = item["line"].strip()
        conf = os.path.join(source_dir, "feeds.conf.default")
        if not os.path.isfile(conf):
            print(f"::error::feeds.conf.default 不存在: {conf}", file=sys.stderr)
            return 1
        with open(conf, encoding="utf-8") as f:
            existing = [l.strip() for l in f if l.strip()]
        if line in existing:
            print(f"[skip] {name}: feeds.conf.default 已包含该行")
            continue
        with open(conf, "a", encoding="utf-8") as f:
            f.write("\n" + line + "\n")
        parts = line.split()
        if len(parts) >= 3 and parts[0].startswith("src-"):
            feed_name = parts[1]
            run(["sh", "./scripts/feeds", "update", feed_name], cwd=source_dir)
        print(f"[ok] {name} -> feeds.conf.default")
        applied += 1

    # 第二轮：克隆替换 feeds 包或 package/ 下的插件目录
    for item in items:
        kind = item.get("type", "clone_replace")
        if kind == "feed_source":
            continue
        name = item["name"]
        if kind != "clone_replace":
            print(f"::error::{name}: 未知 type={kind}", file=sys.stderr)
            return 1
        repo = item["repo"]
        dest = item["dest"]
        target = safe_dest(source_dir, dest)
        tmp = tempfile.mkdtemp(prefix="plugin-")
        try:
            checkout = os.path.join(tmp, "src")
            subdir = (item.get("subdir") or "").strip("/")
            cmd = ["git", "clone", "--depth=1"]
            if subdir:
                # 只取指定子目录：blobless + sparse 克隆，避免拉整个大仓库
                cmd += ["--filter=blob:none", "--sparse"]
            if item.get("branch"):
                cmd += ["-b", item["branch"]]
            cmd += [repo, checkout]
            run(cmd)
            if subdir:
                run(["git", "-C", checkout, "sparse-checkout", "set", subdir])
                src = os.path.join(checkout, subdir)
                src_real = os.path.realpath(src)
                checkout_real = os.path.realpath(checkout)
                if src_real == checkout_real or not src_real.startswith(checkout_real + os.sep):
                    print(f"::error::{name}: subdir 越界: {subdir}", file=sys.stderr)
                    return 1
            else:
                src = checkout
            if not os.path.isfile(os.path.join(src, "Makefile")):
                print(f"::error::{name}: 克隆结果缺少 Makefile: {src}", file=sys.stderr)
                return 1
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.islink(target) or os.path.isfile(target):
                os.remove(target)
            elif os.path.isdir(target):
                shutil.rmtree(target)
            copy_ignore = shutil.ignore_patterns(".git") if item.get("strip_git") else None
            shutil.copytree(src, target, ignore=copy_ignore)
            print(f"[ok] {name} -> {dest}")
            applied += 1
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    print(f"=== 应用完成：{applied} 项（平台 {platform}）===", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
