#!/usr/bin/env python3
"""
视频 URL 刷新脚本 — 对已采集的视频数据刷新过期的 CDN 链接

抖音 CDN URL 有时效性（通常几小时到一天），过期后返回 403。
本脚本通过 TikHub API 用已有的 aweme_id（_feed_id）重新拉取详情，
仅更新 videoUrl 字段，不重复采集评论和其他元数据。

用法：
  python scripts/refresh_video_urls.py ./data/墨鱼日记_videos_details.json
  python scripts/refresh_video_urls.py ./data/墨鱼日记_videos_details.json --no-skip

前置要求：
  ~/.xiaohongshu/tikhub_config.json 中配置了 tikhub_token

跨 Agent 使用：
  任何能执行 Python 的 agent 都可用此脚本刷新 URL。
  与 transcribe_existing.py 配合使用：先刷新 URL，再转写口播。
"""

import os
import sys
import json
import time
import argparse
import urllib.request
import urllib.error

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".xiaohongshu", "tikhub_config.json")
API_BASE = "https://api.tikhub.io"
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def load_token():
    """从配置文件加载 TikHub token"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
            cfg = json.load(f)
        return cfg.get("tikhub_token", "") or cfg.get("tikhub_api_token", "")
    except Exception:
        return ""


def save_json(data, filepath):
    """原子写入 JSON"""
    tmp = filepath + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, filepath)


def test_url_valid(url):
    """快速 HEAD 测试 URL 是否有效"""
    if not url:
        return False
    try:
        headers = {
            "Referer": "https://www.douyin.com/",
            "User-Agent": BROWSER_UA,
        }
        req = urllib.request.Request(url, headers=headers, method="HEAD")
        resp = urllib.request.urlopen(req, timeout=10)
        return resp.status == 200
    except Exception:
        return False


def fetch_fresh_video_url(aweme_id, token):
    """
    调用 TikHub API 获取视频详情，提取新鲜的 videoUrl。
    直接使用 urllib，不依赖 TikHubClient（避免初始化开销）。

    Returns: (url, error_msg)  url 为空表示失败
    """
    endpoint = f"/api/v1/douyin/app/v3/fetch_one_video?aweme_id={aweme_id}"
    url = f"{API_BASE}{endpoint}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "User-Agent": BROWSER_UA,
    }

    try:
        req = urllib.request.Request(url, headers=headers, method="GET")
        resp = urllib.request.urlopen(req, timeout=30)
        body = resp.read().decode("utf-8")
        result = json.loads(body)

        # 导航: result -> data -> data -> aweme_detail -> video -> play_addr -> url_list
        d1 = result.get("data", {})
        # aweme_detail 可能在 data.data.aweme_detail 或 data.aweme_detail
        aweme = d1.get("aweme_detail")
        if aweme is None:
            d2 = d1.get("data", {})
            if isinstance(d2, dict):
                aweme = d2.get("aweme_detail")

        if not aweme or not isinstance(aweme, dict):
            return "", "aweme_detail 为空（视频可能已删除或受限）"

        video = aweme.get("video", {})
        if not isinstance(video, dict):
            return "", "video 字段无效"

        # 优先 play_addr.url_list
        play_addr = video.get("play_addr", {})
        if isinstance(play_addr, dict):
            url_list = play_addr.get("url_list", [])
            if url_list:
                return url_list[0], ""

        # 备选：download_addr
        download_addr = video.get("download_addr", {})
        if isinstance(download_addr, dict):
            dl_urls = download_addr.get("url_list", [])
            if dl_urls:
                return dl_urls[0], ""

        return "", "未找到 play_addr.url_list"

    except urllib.error.HTTPError as e:
        return "", f"HTTP {e.code}"
    except Exception as e:
        return "", str(e)[:60]


def refresh_video_urls(filepath, skip_existing=True, checkpoint_every=20):
    """对已有的视频详情数据刷新 videoUrl。"""
    token = load_token()
    if not token:
        print(f"❌ 未找到 TikHub Token，请配置 {CONFIG_PATH}")
        return

    with open(filepath, "r", encoding="utf-8-sig") as f:
        data = json.load(f)

    total = len(data)
    print(f"\n{'='*60}")
    print(f"🔄 视频 URL 刷新")
    print(f"   数据文件: {filepath}")
    print(f"   总计: {total} 条")
    print(f"{'='*60}")

    refreshed = 0
    skipped = 0
    failed = 0
    t_start = time.time()

    for i, entry in enumerate(data):
        feed_id = entry.get("_feed_id", "")
        if not feed_id:
            continue

        old_url = entry.get("video", {}).get("videoUrl", "")

        # 如果 URL 仍有效，跳过
        if skip_existing and old_url and test_url_valid(old_url):
            skipped += 1
            continue

        idx = f"[{i+1}/{total}]"
        desc = entry.get("video", {}).get("desc", "")[:30]
        print(f"  {idx} 🔄 {desc}...", end="", flush=True)

        new_url, err = fetch_fresh_video_url(feed_id, token)

        if new_url:
            entry["video"]["videoUrl"] = new_url
            refreshed += 1
            print(f" ✅")
        else:
            failed += 1
            print(f" ⚠️ {err}")

        time.sleep(0.3)

        # Checkpoint
        if (refreshed + failed) % checkpoint_every == 0 and (refreshed + failed) > 0:
            save_json(data, filepath)
            print(f"  --- checkpoint: {refreshed}✅ {failed}❌ {skipped}⏭️ ---")

    # 最终保存
    save_json(data, filepath)

    elapsed = round(time.time() - t_start, 1)
    print(f"\n{'='*60}")
    print(f"✅ URL 刷新完成! 用时 {elapsed}s")
    print(f"   刷新成功: {refreshed} 条")
    print(f"   仍有效(跳过): {skipped} 条")
    print(f"   失败: {failed} 条")
    print(f"   数据文件: {filepath}")
    print(f"{'='*60}")


def main():
    parser = argparse.ArgumentParser(description="刷新已采集视频数据的过期 CDN URL")
    parser.add_argument("filepath", help="videos_details.json 路径")
    parser.add_argument("--skip-existing", action="store_true", default=True,
                        help="跳过 URL 仍有效的条目（默认开启）")
    parser.add_argument("--no-skip", dest="skip_existing", action="store_false",
                        help="强制刷新所有条目的 URL")
    parser.add_argument("--checkpoint", type=int, default=20,
                        help="每N条保存一次（默认20）")
    args = parser.parse_args()

    if not os.path.isfile(args.filepath):
        print(f"❌ 文件不存在: {args.filepath}")
        sys.exit(1)

    refresh_video_urls(args.filepath, skip_existing=args.skip_existing,
                       checkpoint_every=args.checkpoint)


if __name__ == "__main__":
    main()
