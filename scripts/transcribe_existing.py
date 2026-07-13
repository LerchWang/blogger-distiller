#!/usr/bin/env python3
"""
独立口播转写脚本 — 对已采集的视频数据补充口播文字稿

不需要重新采集，直接读取已有的 videos_details.json，
对每条视频下载→提取音频→API转写→写回JSON。

用法：
  python scripts/transcribe_existing.py ./data/墨鱼日记_videos_details.json
  python scripts/transcribe_existing.py ./data/墨鱼日记_videos_details.json --provider groq
  python scripts/transcribe_existing.py ./data/墨鱼日记_videos_details.json --skip-existing

前置要求：
  1. ffmpeg 已安装
  2. openai Python 包已安装 (pip install openai)
  3. ~/.xiaohongshu/tikhub_config.json 中配置了 provider 和 api_key

配置文件示例：
{
  "transcript_provider": "groq",
  "groq_api_key": "gsk_xxxxxxxxxxxx",
  "whisper_model": "whisper-large-v3-turbo"
}

跨 Agent 使用：
  本脚本不依赖任何特定 AI 平台，任何能执行 Python 的 agent 都可用：
  - ChatGPT (Code Interpreter / function calling)
  - Claude Code / WorkBuddy
  - QoderWork
  - Codex
  只需读取配置文件中的 provider 和 api_key 即可。
"""

import os
import sys
import json
import time
import argparse

# 确保可以 import utils 模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.transcript import (
    transcribe_from_url,
    get_transcript_provider,
    is_transcript_available,
    _load_config,
    _download_video,
    _get_video_duration,
)

CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".xiaohongshu", "tikhub_config.json")


def load_data(filepath):
    """加载已有的视频详情 JSON"""
    with open(filepath, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def save_data(data, filepath):
    """保存数据（带原子写入）"""
    tmp = filepath + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, filepath)


def extract_video_url(entry):
    """从条目中提取视频URL"""
    return entry.get("video", {}).get("videoUrl", "")


def transcribe_existing(filepath, skip_existing=True, checkpoint_every=10):
    """
    对已有的视频详情数据补充口播转写。

    Args:
        filepath: videos_details.json 路径
        skip_existing: 跳过已有 transcript 的条目
        checkpoint_every: 每N条保存一次
    """
    # 检查 provider
    provider = get_transcript_provider()
    if not provider:
        print("❌ 未配置转写 provider")
        print(f"请编辑 {CONFIG_FILE}：")
        print('{"transcript_provider":"groq","groq_api_key":"gsk_xxx"}')
        return

    if not is_transcript_available():
        print(f"❌ Provider '{provider}' 的 API Key 未配置")
        key_fields = {
            "groq": "groq_api_key",
            "openai": "openai_api_key",
            "custom": "custom_api_key",
        }
        field = key_fields.get(provider, f"{provider}_api_key")
        print(f"请在 {CONFIG_FILE} 中设置 '{field}' 字段")
        return

    print(f"\n{'='*60}")
    print(f"🎙 独立口播转写")
    print(f"   Provider: {provider}")
    print(f"   数据文件: {filepath}")
    print(f"{'='*60}")

    # 加载数据
    data = load_data(filepath)
    total = len(data)

    # 统计已有转写
    has_transcript = sum(1 for d in data if d.get("transcript"))
    need_transcript = sum(
        1 for d in data
        if not d.get("transcript") and not d.get("_transcript_error")
    )
    print(f"   总计: {total} 条")
    print(f"   已有转写: {has_transcript} 条")
    print(f"   待转写: {need_transcript} 条")
    if skip_existing:
        print(f"   模式: 跳过已有转写")
    print()

    # 检查代理设置
    cfg = _load_config()
    proxy = cfg.get("proxy", "")
    if proxy:
        os.environ["HTTP_PROXY"] = proxy
        os.environ["HTTPS_PROXY"] = proxy
        print(f"   代理: {proxy}")

    consecutive_fails = 0
    max_consecutive_fails = 5
    success_count = 0
    fail_count = 0
    t_start = time.time()

    for i, entry in enumerate(data):
        # 跳过已有转写
        if skip_existing and entry.get("transcript"):
            continue

        # 跳过错误条目
        if entry.get("_transcript_error") == "duration_exceeded":
            continue

        url = extract_video_url(entry)
        if not url:
            continue

        idx = f"[{i+1}/{total}]"
        desc = entry.get("video", {}).get("desc", "")[:30]

        print(f"  {idx} 🎙 {desc}...", end="", flush=True)

        t0 = time.time()
        try:
            result = transcribe_from_url(url)

            if result:
                consecutive_fails = 0
                elapsed = round(time.time() - t0, 1)
                wc = result["word_count"]
                print(f" ✅ ({elapsed}s, {wc}字)")
                entry["transcript"] = result
                success_count += 1
            else:
                consecutive_fails += 1
                fail_count += 1
                print(f" ⚠️ 转写失败")
                entry["_transcript_error"] = "transcribe_failed"

                if consecutive_fails >= max_consecutive_fails:
                    print(f"\n⚠️ 连续 {max_consecutive_fails} 次失败，可能是网络问题")
                    print("已保存当前进度，可稍后重新运行")
                    save_data(data, filepath)
                    return

        except Exception as e:
            consecutive_fails += 1
            fail_count += 1
            print(f" ❌ {e}")
            entry["_transcript_error"] = str(e)[:100]

        # Checkpoint
        if (success_count + fail_count) % checkpoint_every == 0:
            save_data(data, filepath)
            print(f"  --- checkpoint: {success_count}✅ {fail_count}❌ ---")

    # 最终保存
    save_data(data, filepath)

    elapsed_total = round(time.time() - t_start, 1)
    print(f"\n{'='*60}")
    print(f"✅ 转写完成! 用时 {elapsed_total}s")
    print(f"   成功: {success_count} 条")
    print(f"   失败: {fail_count} 条")
    print(f"   已有转写(跳过): {has_transcript} 条")
    print(f"   总转写: {has_transcript + success_count}/{total} 条")
    print(f"   数据文件: {filepath}")
    print(f"{'='*60}")


def main():
    parser = argparse.ArgumentParser(description="对已采集的视频数据补充口播转写")
    parser.add_argument("filepath", help="videos_details.json 路径")
    parser.add_argument("--provider", choices=["groq", "openai", "custom", "local"],
                        help="指定 provider（覆盖配置文件）")
    parser.add_argument("--skip-existing", action="store_true", default=True,
                        help="跳过已有 transcript 的条目（默认开启）")
    parser.add_argument("--no-skip", dest="skip_existing", action="store_false",
                        help="重新转写所有条目（包括已有的）")
    parser.add_argument("--checkpoint", type=int, default=10,
                        help="每N条保存一次（默认10）")

    args = parser.parse_args()

    if not os.path.isfile(args.filepath):
        print(f"❌ 文件不存在: {args.filepath}")
        sys.exit(1)

    # 如果命令行指定了 provider，临时写入配置
    if args.provider:
        cfg = _load_config()
        cfg["transcript_provider"] = args.provider
        # 写回配置文件
        os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)

    transcribe_existing(args.filepath, skip_existing=args.skip_existing,
                       checkpoint_every=args.checkpoint)


if __name__ == "__main__":
    main()
