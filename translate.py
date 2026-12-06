import os
import re
import time
import torch
from transformers import pipeline

# ============================================================
# 核心工具函数：解析和生成 SRT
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
# 翻译逻辑
# ============================================================
def translate_existing_srt():
    print("\n" + "=" * 60)
    print("📝 字幕独立翻译工具")
    print("=" * 60)

    # 1. 获取 SRT 文件路径（可以直接把文件拖进终端）
    srt_path = input("\n请输入要翻译的 SRT 文件完整路径 (或者直接把文件拖进来): ").strip()
    srt_path = srt_path.strip('"').strip("'")  # 去除可能带的引号

    if not os.path.exists(srt_path):
        print(f"❌ 找不到文件: {srt_path}")
        return

    # 2. 选择原声语言（决定使用哪个模型）
    print("\n🌐 请选择字幕的【原声语言】:")
    print("   1. ja (日文) [默认]")
    print("   2. en (英文)")
    lang_choice = input("请输入序号 (1-2，直接回车默认 1): ").strip()
    source_lang = 'en' if lang_choice == '2' else 'ja'

    # 3. 选择翻译模式
    print("\n🌏 请选择翻译模式:")
    print("   1. 纯中文")
    print("   2. 双语（原文 + 中文）")
    mode_choice = input("请输入序号 (1-2，直接回车默认 1): ").strip()
    bilingual = (mode_choice == '2')

    # 4. 读取并解析
    with open(srt_path, 'r', encoding='utf-8') as f:
        blocks = parse_srt(f.read())

    if not blocks:
        print("❌ 解析字幕失败，可能是格式不对或文件为空。")
        return

    total = len(blocks)
    print(f"\n✅ 成功读取 {total} 条字幕，准备翻译...")

    # 5. 选择模型并加载
    model_map = {
        'ja': 'Helsinki-NLP/opus-mt-ja-zh',
        'en': 'Helsinki-NLP/opus-mt-en-zh',
    }
    model_name = model_map.get(source_lang)

    print(f"\n⏳ 正在加载本地模型: {model_name}")
    print("💡 首次使用会从 Hugging Face 下载，请耐心等待...")

    device = 0 if torch.cuda.is_available() else -1
    try:
        translator = pipeline("translation", model=model_name, device=device)
    except Exception as e:
        print(f"❌ 模型加载失败: {e}")
        return

    print("✅ 模型加载完成，开始逐条翻译...\n")

    # 6. 执行翻译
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

    # 7. 保存结果
    base, ext = os.path.splitext(srt_path)
    output_path = f"{base}.zh{ext}"

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(build_srt(blocks))

    cost_time = time.time() - start_time
    print("\n" + "=" * 60)
    print(f"🎉 翻译完成！耗时 {cost_time:.1f} 秒")
    print(f"📄 输出文件: {output_path}")
    print("=" * 60)


if __name__ == "__main__":
    translate_existing_srt()