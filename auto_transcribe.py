import os
import sys
import glob
import subprocess

# ============================================================
# 🛠️ 默认配置
# ============================================================
DEFAULT_VIDEO_DIR = r"E:\Pycharm-Projects\bilibili\MP4"
VIDEO_EXTENSIONS = ['*.mp4', '*.mkv', '*.avi', '*.mov', '*.flv', '*.wmv', '*.webm', '*.m4v']


# ============================================================

def get_directory():
    print("\n" + "=" * 60)
    print("📂 请输入视频文件所在目录")
    print(f"   默认: {DEFAULT_VIDEO_DIR}")
    dir_input = input("请输入目录路径（直接回车使用默认）: ").strip()

    target_dir = dir_input if dir_input else DEFAULT_VIDEO_DIR
    target_dir = target_dir.strip('"').strip("'")

    if not os.path.isdir(target_dir):
        print(f"❌ 目录不存在: {target_dir}")
        return None
    return target_dir


def list_video_files(directory):
    all_videos = []
    for ext in VIDEO_EXTENSIONS:
        all_videos.extend(glob.glob(os.path.join(directory, ext)))

    if not all_videos:
        print("⚠️ 该目录下没有找到任何视频文件")
        return None

    print(f"\n📁 找到 {len(all_videos)} 个视频文件:")
    for i, f in enumerate(all_videos, 1):
        size_mb = os.path.getsize(f) // (1024 * 1024)
        filename = os.path.basename(f)
        print(f"   {i}. {filename} ({size_mb} MB)")

    return all_videos


def select_file(file_list):
    print("\n" + "-" * 40)
    while True:
        try:
            choice = input(f"请输入序号 (1-{len(file_list)}) 或直接拖入文件: ").strip()
            if choice.endswith(('.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', '.webm', '.m4v')):
                dragged_path = choice.strip('"').strip("'")
                if os.path.exists(dragged_path):
                    return dragged_path
                else:
                    print("⚠️ 拖入的文件路径不存在，请重试")
                    continue
            idx = int(choice) - 1
            if 0 <= idx < len(file_list):
                return file_list[idx]
            else:
                print(f"⚠️ 请输入 1 到 {len(file_list)} 之间的数字")
        except ValueError:
            print("⚠️ 请输入有效的数字或文件路径")


def get_language_choice():
    print("\n" + "=" * 60)
    print("🌐 请选择视频中的【原声语言】")
    print("=" * 60)
    print("   1. zh   (中文)")
    print("   2. ja   (日文)")
    print("   3. en   (英文)")
    print("   4. ko   (韩文)")
    print("   5. auto (自动检测，适用于其他语言)")

    # 🌟 提示语改为默认自动检测
    choice = input("\n请输入序号 (1-5，直接回车默认自动检测): ").strip()
    languages = {'1': 'zh', '2': 'ja', '3': 'en', '4': 'ko', '5': 'auto'}

    # 🌟 如果直接回车或输入无效，返回 'auto'
    return languages.get(choice, 'auto')


def get_model_choice():
    print("\n" + "=" * 60)
    print("🤖 请选择转录模型")
    print("=" * 60)
    print("   1. large-v3       (精度最高，识别最准) [默认]")
    print("   2. large-v3-turbo (速度极快，精度略低一点点)")
    choice = input("\n请输入序号 (1-2，直接回车默认 1 large-v3): ").strip()
    return 'large-v3-turbo' if choice == '2' else 'large-v3'


def main():
    print("\n" + "=" * 60)
    print("🎯 Babelscribe 极速转录工具 (AMD 显卡专属)")
    print("=" * 60)

    target_dir = get_directory()
    if not target_dir: sys.exit(1)

    videos = list_video_files(target_dir)
    if not videos: sys.exit(1)

    target_video = select_file(videos)
    print(f"\n✅ 已选择视频: {os.path.basename(target_video)}")

    language = get_language_choice()
    model = get_model_choice()

    print("\n" + "=" * 60)
    print("📋 转录配置确认")
    print("=" * 60)
    print(f"📄 目标文件: {os.path.basename(target_video)}")
    print(f"🌐 识别语言: {language}")
    print(f"🤖 使用模型: {model}")
    print(f"🚀 加速引擎: Vulkan (AMD GPU)")
    print("-" * 60)

    confirm = input("✅ 确认开始转录？(y/n): ").strip().lower()
    if confirm != 'y':
        print("❌ 已取消")
        sys.exit(0)

    # 构建基础命令
    command = ['babelscribe', target_video, '-l', language, '-m', model]

    # 如果明确选了中文，强加简体提示词，防止繁体字
    if language == 'zh':
        command.extend(
            ['--prompt', '以下是纯中文的ASMR音频转录。请只输出简体中文，绝对不要输出任何英文，也不要把中文翻译成英文。'])

    print("\n" + "=" * 60)
    print("🚀 开始转录...")
    print(f"📋 执行命令: {' '.join(command)}")
    print("💡 提示: 转录过程中 AMD 显卡占用率会飙升，请耐心等待。")
    print("💡 注意: Windows 终端下进度条可能无法实时刷新，请以任务管理器 GPU 占用为准。")
    print("=" * 60 + "\n")

    try:
        subprocess.run(command, check=True, stdout=sys.stdout, stderr=sys.stderr)

        print("\n" + "=" * 60)
        print("🎉 转录完成！字幕文件已保存在视频同目录下。")
        print("=" * 60)

    except subprocess.CalledProcessError as e:
        print(f"\n❌ 转录失败: {e}")
    except FileNotFoundError:
        print("\n❌ 找不到 babelscribe 命令，请确保你已经在虚拟环境中安装了它 (pip install babelscribe)。")


if __name__ == "__main__":
    main()