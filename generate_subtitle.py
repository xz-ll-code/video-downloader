import os
import sys
import glob
import subprocess
import time
import re

# ============================================================
# 🛠️ 环境配置（必须放在导入 transformers 之前）
# ============================================================
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

try:
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    import torch

    HAS_TRANSFORMER = True
except ImportError:
    HAS_TRANSFORMER = False

# ============================================================
# 🛠️ 默认配置
# ============================================================
DEFAULT_MODEL_DIR = r"E:\Pycharm-Projects\WhisperModels"
DEFAULT_VIDEO_DIR = r"E:\Pycharm-Projects\bilibili\MP4"
DEFAULT_OUTPUT_DIR = r"E:\Pycharm-Projects\bilibili\MP4"


# ============================================================
# 目录 / 文件选择
# ============================================================
def get_directory(prompt, default_dir, must_exist=False):
    print(f"\n📂 {prompt}")
    print(f"   默认: {default_dir}")
    user_input = input("请输入目录路径（直接回车使用默认）: ").strip()
    target_dir = user_input if user_input else default_dir

    if not os.path.exists(target_dir):
        if must_exist:
            print(f"❌ 目录不存在: {target_dir}")
            return None
        create = input(f"⚠️ 目录不存在，是否创建？(y/n): ").strip().lower()
        if create == 'y':
            os.makedirs(target_dir, exist_ok=True)
            print(f"✅ 已创建目录: {target_dir}")
        else:
            return None
    return target_dir


def list_video_files(directory):
    video_extensions = ['*.mp4', '*.mkv', '*.avi', '*.mov', '*.flv', '*.wmv', '*.webm', '*.m4v']
    all_videos = []
    for ext in video_extensions:
        all_videos.extend(glob.glob(os.path.join(directory, ext)))
    if not all_videos:
        print("⚠️ 该目录中没有找到任何视频文件")
        return None
    print(f"\n📁 找到 {len(all_videos)} 个视频文件:")
    for i, f in enumerate(all_videos, 1):
        size_mb = os.path.getsize(f) // (1024 * 1024)
        print(f"   {i}. {os.path.basename(f)} ({size_mb} MB)")
    return all_videos


def select_file(file_list, prompt):
    print(f"\n🎬 {prompt}")
    while True:
        try:
            choice = input(f"请输入序号 (1-{len(file_list)}): ").strip()
            if not choice:
                print("❌ 必须选择一个文件")
                continue
            idx = int(choice) - 1
            if 0 <= idx < len(file_list):
                return file_list[idx]
            print(f"⚠️ 请输入 1 到 {len(file_list)} 之间的数字")
        except ValueError:
            print("⚠️ 请输入有效的数字")


# ============================================================
# 选项获取 (已加入 large-v2)
# ============================================================
def get_model_choice():
    print("\n" + "=" * 60)
    print("🤖 请选择 Whisper 模型 (日语视频强烈推荐 large-v2)")
    print("=" * 60)
    print("   1. tiny     (极快，准确率低)")
    print("   2. base     (很快，准确率一般)")
    print("   3. small    (较快，准确率较好)")
    print("   4. medium   (较慢，准确率一般，易出幻觉)")
    print("   5. large-v2 (极慢，日语准确率最高) [强烈推荐]")
    print("   6. large-v3 (极慢，但日语容易脑补乱编)")

    choice = input("\n请输入序号 (1-6，直接回车使用默认 large-v2): ").strip()

    models = {
        '1': 'tiny',
        '2': 'base',
        '3': 'small',
        '4': 'medium',
        '5': 'large-v2',
        '6': 'large-v3'
    }
    return models.get(choice, "large-v2")


def get_source_language_choice():
    print("\n" + "=" * 60)
    print("🌐 请选择视频【原声语言】（Whisper 按此语言转录）")
    print("=" * 60)
    print("   1. auto (自动检测)")
    print("   2. zh   (中文)")
    print("   3. en   (英文)")
    print("   4. ja   (日文) [强烈推荐直接选 4]")
    print("   5. ko   (韩文)")
    choice = input("\n请输入序号 (1-5，直接回车使用默认 ja): ").strip()
    langs = {'1': None, '2': 'zh', '3': 'en', '4': 'ja', '5': 'ko'}
    if choice in langs:
        return langs[choice]
    print("✅ 使用默认: ja（日文）")
    return 'ja'


def get_translate_choice(source_language):
    print("\n" + "=" * 60)
    print("🌏 是否翻译成中文字幕？")
    print("=" * 60)
    print("   1. 不翻译，只输出原语言字幕")
    print("   2. 翻译成中文（只保留中文）")
    print("   3. 翻译成中文（双语：原文 + 中文）")

    choice = input("\n请输入序号 (1-3，直接回车默认 1 不翻译): ").strip()
    if choice == '2': return 'zh'
    if choice == '3': return 'bilingual'
    return 'none'


def get_final_format(need_translate):
    if not need_translate:
        print("\n" + "=" * 60)
        print("📝 请选择字幕输出格式")
        print("=" * 60)
        print("   1. srt  (最通用) [默认]")
        print("   2. vtt  (WebVTT)")
        print("   3. txt  (纯文本)")
        choice = input("\n请输入序号 (1-3，直接回车默认 srt): ").strip()
        return {'1': 'srt', '2': 'vtt', '3': 'txt'}.get(choice, 'srt')

    print("\n" + "=" * 60)
    print("📝 中文字幕额外输出格式（中文 srt 一定会生成）")
    print("=" * 60)
    print("   1. 只输出 srt [默认]")
    print("   2. 额外输出 txt")
    print("   3. 额外输出 vtt")
    print("   4. srt + txt + vtt 全都要")
    choice = input("\n请输入序号 (1-4，直接回车默认 1): ").strip()
    return {'1': 'srt', '2': 'srt+txt', '3': 'srt+vtt', '4': 'all'}.get(choice, 'srt')


def confirm_generation(info):
    print("\n" + "=" * 60)
    print("📋 请确认以下配置信息")
    print("=" * 60)
    print(f"\n📂 模型存放目录: {info['model_dir']}")
    print(f"🤖 使用模型: {info['model']}")
    print(f"🌐 原声语言: {info['source_language'] if info['source_language'] else '自动检测'}")
    print(f"📂 视频文件: {os.path.basename(info['video_file'])}")
    print(f"📂 字幕输出目录: {info['output_dir']}")

    if info['translate'] == 'none':
        print("🌏 翻译: ❌ 不翻译")
        print(f"📝 输出格式: {info['final_format']}")
    else:
        mode = '双语' if info['translate'] == 'bilingual' else '纯中文'
        print(f"🌏 翻译: ✅ 翻译成中文（{mode}）")
        print(f"📝 输出格式: 中文 srt" + ("" if info['final_format'] == 'srt' else f" + {info['final_format']}"))

    print("\n" + "-" * 40)
    confirm = input("✅ 确认以上信息，开始执行？(y/n): ").strip().lower()
    return confirm == 'y'


# ============================================================
# Whisper 转录
# ============================================================
def run_whisper_transcribe(config_info):
    whisper_format = 'srt' if config_info['translate'] != 'none' else config_info['final_format']

    command = [
        'whisper',
        config_info['video_file'],
        '--model', config_info['model'],
        '--model_dir', config_info['model_dir'],
        '--output_format', whisper_format,
        '--output_dir', config_info['output_dir'],
        '--condition_on_previous_text', 'False',  # 🌟 防止幻觉乱编
    ]
    if config_info['source_language']:
        command.extend(['--language', config_info['source_language']])

    base_name = os.path.basename(config_info['video_file']).rsplit('.', 1)[0]
    expected_file = os.path.join(config_info['output_dir'], f"{base_name}.{whisper_format}")

    print("\n" + "=" * 60)
    print("🚀 开始转录...")
    print("=" * 60)
    print(f"📋 执行命令: {' '.join(command)}")
    print(f"📄 预期输出: {expected_file}")
    print("─" * 50)

    try:
        subprocess.run(command, check=True)
        time.sleep(1)

        if os.path.exists(expected_file):
            print(f"✅ 转录完成: {expected_file}")
            return expected_file

        found = glob.glob(os.path.join(config_info['output_dir'], f"{base_name}*.{whisper_format}"))
        if found:
            print(f"✅ 转录完成: {found[0]}")
            return found[0]

        print("❌ 未找到转录输出文件")
        return None
    except subprocess.CalledProcessError as e:
        print(f"\n❌ 转录失败: {e}")
        return None


# ============================================================
# SRT 解析 / 生成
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


def build_vtt(blocks):
    lines = ['WEBVTT', '']
    for b in blocks:
        start = b['start'].replace(',', '.')
        end = b['end'].replace(',', '.')
        lines.append(f"{start} --> {end}")
        lines.append(b['text'])
        lines.append('')
    return '\n'.join(lines)


# ============================================================
# 本地离线翻译模块
# ============================================================
def translate_srt(input_srt, output_srt, source_lang, bilingual=False):
    if not HAS_TRANSFORMER:
        print("\n❌ 未安装本地翻译依赖，请先执行：pip install torch transformers sentencepiece sacremoses")
        return False

    try:
        with open(input_srt, 'r', encoding='utf-8') as f:
            blocks = parse_srt(f.read())
    except Exception as e:
        print(f"❌ 读取 SRT 失败: {e}")
        return False

    if not blocks:
        print("❌ 无法解析字幕文件，翻译中止")
        return False

    total = len(blocks)
    model_map = {
        'ja': 'shun89/opus-mt-ja-zh',
        'en': 'Helsinki-NLP/opus-mt-en-zh',
    }
    model_name = model_map.get(source_lang, 'shun89/opus-mt-ja-zh')

    print("\n" + "=" * 60)
    print(f"🌏 开始本地离线翻译（模型：{model_name}）")
    print(f"📊 共 {total} 条字幕需要翻译")
    print("=" * 60)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    try:
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(device)
    except Exception as e:
        print(f"\n❌ 模型加载失败: {e}")
        return False

    print("✅ 模型加载完成，开始逐条翻译...\n")

    for i, b in enumerate(blocks, 1):
        original = b['text'].strip()
        if not original: continue

        try:
            inputs = tokenizer(original, return_tensors="pt", padding=True, truncation=True, max_length=512).to(device)
            with torch.no_grad():
                outputs = model.generate(**inputs, max_length=512)
            zh = tokenizer.decode(outputs[0], skip_special_tokens=True)
        except Exception as e:
            zh = original

        if bilingual:
            b['text'] = f"{original}\n{zh}"
        else:
            b['text'] = zh

        if i % 10 == 0 or i == total:
            print(f"   📝 翻译进度: {i}/{total}")

    try:
        with open(output_srt, 'w', encoding='utf-8') as f:
            f.write(build_srt(blocks))
        print(f"\n✅ 翻译完成: {output_srt}")
        return True
    except Exception as e:
        print(f"❌ 写入翻译文件失败: {e}")
        return False


def convert_srt(srt_path, target_format):
    with open(srt_path, 'r', encoding='utf-8') as f:
        blocks = parse_srt(f.read())
    base = srt_path.rsplit('.', 1)[0]

    if target_format == 'txt':
        out = base + '.txt'
        with open(out, 'w', encoding='utf-8') as f:
            f.write('\n'.join(b['text'] for b in blocks))
    elif target_format == 'vtt':
        out = base + '.vtt'
        with open(out, 'w', encoding='utf-8') as f:
            f.write(build_vtt(blocks))
    else:
        return None

    print(f"✅ 已生成: {out}")
    return out


# ============================================================
# 主流程
# ============================================================
def main():
    print("\n" + "=" * 60)
    print("🎯 Whisper 字幕生成 + 本地翻译工具 v2.3 (Large-v2 专属版)")
    print("=" * 60)

    model_dir = get_directory("请输入 Whisper 模型存放目录", DEFAULT_MODEL_DIR, must_exist=False)
    if not model_dir: sys.exit(1)

    video_dir = get_directory("请输入视频文件所在目录", DEFAULT_VIDEO_DIR, must_exist=True)
    if not video_dir: sys.exit(1)

    video_files = list_video_files(video_dir)
    if not video_files: sys.exit(1)
    video_file = select_file(video_files, "请选择要生成字幕的视频文件")

    output_dir = get_directory("请输入字幕文件输出目录", DEFAULT_OUTPUT_DIR, must_exist=False)
    if not output_dir: sys.exit(1)

    model = get_model_choice()
    source_language = get_source_language_choice()
    translate_mode = get_translate_choice(source_language)
    final_format = get_final_format(need_translate=(translate_mode != 'none'))

    config_info = {
        'model_dir': model_dir,
        'model': model,
        'source_language': source_language,
        'video_file': video_file,
        'output_dir': output_dir,
        'translate': translate_mode,
        'final_format': final_format,
    }

    if not confirm_generation(config_info):
        print("❌ 已取消操作")
        sys.exit(0)

    srt_path = run_whisper_transcribe(config_info)
    if not srt_path: sys.exit(1)

    if translate_mode == 'none':
        print("\n🎉 完成！字幕已保存到:", output_dir)
        sys.exit(0)

    if source_language == 'zh':
        print("\n💡 原声已是中文，跳过翻译，仅保留转录结果")
        print("🎉 完成！")
        sys.exit(0)

    lang_for_model = source_language if source_language else 'ja'
    base = os.path.basename(video_file).rsplit('.', 1)[0]
    zh_srt = os.path.join(output_dir, f"{base}.zh.srt")

    ok = translate_srt(
        srt_path,
        zh_srt,
        source_lang=lang_for_model,
        bilingual=(translate_mode == 'bilingual'),
    )

    if not ok:
        print("\n⚠️ 翻译失败，原语言字幕仍可用:", srt_path)
        sys.exit(1)

    if final_format in ('srt+txt', 'all'):
        convert_srt(zh_srt, 'txt')
    if final_format in ('srt+vtt', 'all'):
        convert_srt(zh_srt, 'vtt')

    print("\n" + "=" * 60)
    print("🎉 全部完成！")
    print("=" * 60)
    print(f"📂 输出目录: {output_dir}")
    print(f"📄 原语言字幕: {os.path.basename(srt_path)}")
    print(f"📄 中文字幕:   {os.path.basename(zh_srt)}")

if __name__ == "__main__":
    main()