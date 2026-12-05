import os
import sys
import glob
import subprocess
import time
import re

# 可选翻译依赖
try:
    from deep_translator import GoogleTranslator
    HAS_TRANSLATOR = True
except ImportError:
    HAS_TRANSLATOR = False

# 字幕生成 + 翻译工具
# ============================================================
# 🛠️ 默认配置
# ============================================================
DEFAULT_MODEL_DIR = r"E:\Pycharm-Projects\WhisperModels"
DEFAULT_VIDEO_DIR = r"E:\Pycharm-Projects\bilibili\MP4"
DEFAULT_OUTPUT_DIR = r"E:\Pycharm-Projects\bilibili\MP4"
DEFAULT_MODEL = "medium"
DEFAULT_SOURCE_LANGUAGE = "auto"   # 原声语言默认自动检测
# ============================================================


# ============================================================
# 目录 / 文件选择（保持原逻辑）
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


def get_model_choice():
    print("\n" + "=" * 60)
    print("🤖 请选择 Whisper 模型")
    print("=" * 60)
    print("   1. tiny     (极快，准确率低)")
    print("   2. base     (很快，准确率一般)")
    print("   3. small    (较快，准确率较好)")
    print("   4. medium   (较慢，准确率高) [默认]")
    print("   5. large    (很慢，准确率最高)")
    choice = input("\n请输入序号 (1-5，直接回车使用默认 medium): ").strip()
    models = {'1': 'tiny', '2': 'base', '3': 'small', '4': 'medium', '5': 'large'}
    return models.get(choice, "medium")


# ============================================================
# 新增：选择"原声语言"
# ============================================================
def get_source_language_choice():
    print("\n" + "=" * 60)
    print("🌐 请选择视频【原声语言】（Whisper 按此语言转录）")
    print("=" * 60)
    print("   1. auto (自动检测) [推荐，尤其外语视频]")
    print("   2. zh   (中文)")
    print("   3. en   (英文)")
    print("   4. ja   (日文)")
    print("   5. ko   (韩文)")
    choice = input("\n请输入序号 (1-5，直接回车使用默认 auto): ").strip()
    langs = {'1': None, '2': 'zh', '3': 'en', '4': 'ja', '5': 'ko'}
    if choice in langs:
        return langs[choice]
    print("✅ 使用默认: auto（自动检测）")
    return None


# ============================================================
# 新增：选择"是否翻译成中文"
# ============================================================
def get_translate_choice(source_language):
    print("\n" + "=" * 60)
    print("🌏 是否翻译成中文字幕？")
    print("=" * 60)
    print("   1. 不翻译，只输出原语言字幕")
    print("   2. 翻译成中文（只保留中文）")
    print("   3. 翻译成中文（双语：原文 + 中文）")

    if source_language == 'zh':
        print("\n💡 提示：原声已是中文，翻译成中文意义不大，建议选 1")

    choice = input("\n请输入序号 (1-3，直接回车默认 1 不翻译): ").strip()

    if choice == '2':
        return 'zh'
    if choice == '3':
        return 'bilingual'
    return 'none'


# ============================================================
# 新增：选择"最终输出格式"（翻译模式下额外转换）
# ============================================================
def get_final_format(need_translate):
    if not need_translate:
        # 不翻译：直接沿用原脚本的转录输出格式
        print("\n" + "=" * 60)
        print("📝 请选择字幕输出格式")
        print("=" * 60)
        print("   1. srt  (最通用) [默认]")
        print("   2. vtt  (WebVTT)")
        print("   3. txt  (纯文本)")
        choice = input("\n请输入序号 (1-3，直接回车默认 srt): ").strip()
        return {'1': 'srt', '2': 'vtt', '3': 'txt'}.get(choice, 'srt')

    # 翻译模式：中文 srt 一定生成，额外可选 txt/vtt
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
# Whisper 转录（统一输出 srt，便于后续翻译）
# ============================================================
def run_whisper_transcribe(config_info):
    """
    调用 Whisper 转录，返回生成的 srt 路径（失败返回 None）
    """
    # 翻译模式下强制先输出 srt；不翻译则按用户选择
    whisper_format = 'srt' if config_info['translate'] != 'none' else config_info['final_format']

    command = [
        'whisper',
        config_info['video_file'],
        '--model', config_info['model'],
        '--model_dir', config_info['model_dir'],
        '--output_format', whisper_format,
        '--output_dir', config_info['output_dir'],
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

        # 兜底：扫描目录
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
# 翻译模块
# ============================================================
def translate_text(text, translator, retries=3):
    """单条翻译，失败重试"""
    text = text.strip()
    if not text:
        return text
    for i in range(retries):
        try:
            result = translator.translate(text)
            return result if result else text
        except Exception as e:
            if i == retries - 1:
                print(f"   ⚠️ 翻译失败，保留原文: {text[:30]}... ({e})")
                return text
            time.sleep(1.5 * (i + 1))


def translate_srt(input_srt, output_srt, bilingual=False):
    """读取 srt -> 逐条翻译 -> 写回 srt（保持时间戳）"""
    if not HAS_TRANSLATOR:
        print("\n❌ 未安装翻译依赖，请先执行：")
        print("   pip install deep-translator")
        return False

    with open(input_srt, 'r', encoding='utf-8') as f:
        blocks = parse_srt(f.read())

    if not blocks:
        print("❌ 无法解析字幕文件，翻译中止")
        return False

    total = len(blocks)
    print("\n" + "=" * 60)
    print(f"🌏 开始翻译字幕（共 {total} 条）...")
    print("=" * 60)

    translator = GoogleTranslator(source='auto', target='zh-CN')

    for i, b in enumerate(blocks, 1):
        original = b['text']
        zh = translate_text(original, translator)
        if bilingual:
            b['text'] = f"{original}\n{zh}"
        else:
            b['text'] = zh

        if i % 10 == 0 or i == total:
            print(f"   📝 翻译进度: {i}/{total}")
        time.sleep(0.05)   # 轻微限速，避免被限流

    with open(output_srt, 'w', encoding='utf-8') as f:
        f.write(build_srt(blocks))

    print(f"✅ 翻译完成: {output_srt}")
    return True


# ============================================================
# 格式转换
# ============================================================
def convert_srt(srt_path, target_format):
    """把 srt 转成 vtt / txt"""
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
    print("🎯 Whisper 字幕生成 + 中译工具 v2.0")
    print("=" * 60)

    # 1. 模型目录
    model_dir = get_directory("请输入 Whisper 模型存放目录", DEFAULT_MODEL_DIR, must_exist=False)
    if not model_dir:
        print("❌ 未指定模型目录，程序退出")
        sys.exit(1)

    # 2. 视频目录
    video_dir = get_directory("请输入视频文件所在目录", DEFAULT_VIDEO_DIR, must_exist=True)
    if not video_dir:
        print("❌ 视频目录不存在，程序退出")
        sys.exit(1)

    # 3. 选择视频
    video_files = list_video_files(video_dir)
    if not video_files:
        print("❌ 没有找到任何视频文件，程序退出")
        sys.exit(1)
    video_file = select_file(video_files, "请选择要生成字幕的视频文件")

    # 4. 输出目录
    output_dir = get_directory("请输入字幕文件输出目录", DEFAULT_OUTPUT_DIR, must_exist=False)
    if not output_dir:
        print("❌ 未指定输出目录，程序退出")
        sys.exit(1)

    # 5. 模型
    model = get_model_choice()

    # 6. ⭐ 先选"原声语言"（告诉 Whisper 音频是什么语言）
    source_language = get_source_language_choice()

    # 7. ⭐ 再选"是否翻译成中文"
    translate_mode = get_translate_choice(source_language)

    # 8. 输出格式
    final_format = get_final_format(need_translate=(translate_mode != 'none'))

    # 9. 确认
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

    # 10. 转录
    srt_path = run_whisper_transcribe(config_info)
    if not srt_path:
        print("\n⚠️ 转录失败，请检查错误信息")
        sys.exit(1)

    # 11. 不翻译：结束
    if translate_mode == 'none':
        print("\n🎉 完成！字幕已保存到:", output_dir)
        sys.exit(0)

    # 12. 翻译成中文
    if source_language == 'zh':
        print("\n💡 原声已是中文，跳过翻译，仅保留转录结果")
        print("🎉 完成！")
        sys.exit(0)

    base = os.path.basename(video_file).rsplit('.', 1)[0]
    zh_srt = os.path.join(output_dir, f"{base}.zh.srt")

    ok = translate_srt(
        srt_path,
        zh_srt,
        bilingual=(translate_mode == 'bilingual'),
    )
    if not ok:
        print("\n⚠️ 翻译失败，原语言字幕仍可用:", srt_path)
        sys.exit(1)

    # 13. 额外格式转换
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