import os
# 设置 Hugging Face 镜像加速
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

import re
import time
import glob
import torch
from transformers import pipeline

# ============================================================
# 🛠️ 默认配置
# ============================================================
# 默认字幕扫描目录（已修改为你指定的路径）
DEFAULT_SRT_DIR = r"E:\Pycharm-Projects\bilibili\MP4"
# ============================================================

# ============================================================
# SRT 解析 / 生成工具
# ============================================================
SRT_BLOCK_RE = re.compile(
    r'(\d+)\s*\n'
    r'(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})\s*\n'
    r'(.*?)(?=\n\s*\n|\Z)',
    re.S
)


def parse_srt(content):
    blocks = []
    for m in SRT_BLOCK_RE.finditer(content.strip()):
        idx, start, end, text = m.groups()
        blocks.append({
            'index': int(idx),
            'start': start,
            'end': end,
            'text': text.strip(),
        })
    return blocks


def build_srt(blocks):
    lines = []
    for b in blocks:
        lines.append(str(b['index']))
        lines.append(f"{b['start']} --> {b['end']}")
        lines.append(b['text'])
        lines.append('')
    return '\n'.join(lines)


# ============================================================
# 交互辅助函数
# ============================================================
def select_srt_file():
    """扫描目录，列出 SRT 文件供选择"""
    print("\n📂 请输入 SRT 文件所在目录")
    print(f"   默认: {DEFAULT_SRT_DIR}")
    dir_input = input("请输入目录路径（直接回车使用默认）: ").strip()
    target_dir = dir_input if dir_input else DEFAULT_SRT_DIR

    # 去除可能带有的引号（比如拖拽文件夹进去）
    target_dir = target_dir.strip('"').strip("'")

    if not os.path.isdir(target_dir):
        print(f"❌ 目录不存在: {target_dir}")
        return None

    # 查找所有 srt 文件
    all_srts = glob.glob(os.path.join(target_dir, "*.srt"))

    # 过滤掉已经翻译过的文件（包含 .zh.srt 或 .bilingual.srt 的）
    valid_srts = [f for f in all_srts if not (f.endswith(".zh.srt") or f.endswith(".bilingual.srt"))]

    if not valid_srts:
        print(f"⚠️ 该目录下没有找到需要翻译的 .srt 文件")
        return None

    print(f"\n📁 找到 {len(valid_srts)} 个待翻译字幕文件:")
    for i, f in enumerate(valid_srts, 1):
        size_kb = os.path.getsize(f) // 1024
        print(f"   {i}. {os.path.basename(f)} ({size_kb} KB)")

    print("\n💡 提示：你也可以直接将 SRT 文件拖拽到此处并按回车。")

    while True:
        choice = input(f"\n请输入序号 (1-{len(valid_srts)}) 或直接拖入文件: ").strip()

        # 如果用户直接拖拽了文件路径进来
        if choice.endswith(".srt"):
            dragged_path = choice.strip('"').strip("'")
            if os.path.exists(dragged_path):
                return dragged_path
            else:
                print("⚠️ 拖入的文件路径不存在，请重试")
                continue

        # 如果用户输入了序号
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(valid_srts):
                return valid_srts[idx]
            else:
                print(f"⚠️ 请输入 1 到 {len(valid_srts)} 之间的数字")
        except ValueError:
            print("⚠️ 请输入有效的数字或文件路径")


# ============================================================
# 核心翻译逻辑
# ============================================================
def translate_existing_srt():
    print("\n" + "=" * 60)
    print("📝 字幕独立翻译工具 (目录扫描版)")
    print("=" * 60)

    srt_path = select_srt_file()
    if not srt_path:
        return

    print(f"\n✅ 已选择文件: {os.path.basename(srt_path)}")

    # 1. 选择原声语言
    print("\n🌐 请选择字幕的【原声语言】:")
    print("   1. ja (日文) [默认]")
    print("   2. en (英文)")
    lang_choice = input("请输入序号 (1-2，直接回车默认 1): ").strip()
    source_lang = 'en' if lang_choice == '2' else 'ja'

    # 2. 选择翻译模式
    print("\n🌏 请选择翻译模式:")
    print("   1. 纯中文 [默认]")
    print("   2. 双语（原文 + 中文）")
    mode_choice = input("请输入序号 (1-2，直接回车默认 1): ").strip()
    bilingual = (mode_choice == '2')

    # 3. 读取并解析
    try:
        with open(srt_path, 'r', encoding='utf-8') as f:
            blocks = parse_srt(f.read())
    except Exception as e:
        print(f"❌ 读取文件失败: {e}")
        return

    if not blocks:
        print("❌ 解析字幕失败，可能是格式不对或文件为空。")
        return

    total = len(blocks)
    print(f"\n📊 成功读取 {total} 条字幕，准备翻译...")

    # 4. 选择模型并加载
    model_map = {
        'ja': 'shun89/opus-mt-ja-zh',
        'en': 'Helsinki-NLP/opus-mt-en-zh',
    }
    model_name = model_map.get(source_lang)

    print(f"\n⏳ 正在加载本地模型: {model_name}")
    print("💡 首次使用会从 Hugging Face 下载，请耐心等待...")

    device = 0 if torch.cuda.is_available() else -1
    if device == 0:
        print("🚀 检测到 GPU，已启用 CUDA 加速")
    else:
        print("💻 未检测到 GPU，使用 CPU 运行")

    try:
        translator = pipeline("translation", model=model_name, device=device)
    except Exception as e:
        print(f"❌ 模型加载失败: {e}")
        return

    print("✅ 模型加载完成，开始逐条翻译...\n")

    # 5. 执行翻译
    start_time = time.time()
    for i, b in enumerate(blocks, 1):
        original = b['text'].strip()
        if not original:
            continue

        try:
            result = translator(original, max_length=512)
            zh = result[0]['translation_text']
        except Exception as e:
            print(f"   ⚠️ 第 {i} 条翻译失败，保留原文: {e}")
            zh = original

        if bilingual:
            b['text'] = f"{original}\n{zh}"
        else:
            b['text'] = zh

        if i % 10 == 0 or i == total:
            print(f"   📝 翻译进度: {i}/{total}")

    # 6. 保存结果
    base, ext = os.path.splitext(srt_path)
    suffix = "_bilingual" if bilingual else ".zh"
    output_path = f"{base}{suffix}{ext}"

    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(build_srt(blocks))
    except Exception as e:
        print(f"❌ 写入文件失败: {e}")
        return

    cost_time = time.time() - start_time
    print("\n" + "=" * 60)
    print(f"🎉 翻译完成！耗时 {cost_time:.1f} 秒")
    print(f"📄 输出文件: os.path.basename(output_path)")
    print("=" * 60)


if __name__ == "__main__":
    translate_existing_srt()