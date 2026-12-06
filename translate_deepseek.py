import os
import re
import glob
import json
import time
from openai import OpenAI

# ============================================================
# 🛠️ 默认配置
# ============================================================
import os
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

# 自动读取环境变量中的 API Key
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
if not DEEPSEEK_API_KEY:
    print("❌ 错误: 未找到 DEEPSEEK_API_KEY。请检查根目录下的 .env 文件是否配置正确。")
    exit(1)

DEFAULT_SRT_DIR = r"E:\Pycharm-Projects\bilibili\MP4"

# 初始化客户端
client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")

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
        blocks.append({'index': int(idx), 'start': start, 'end': end, 'text': text.strip()})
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
# 文件选择
# ============================================================
def select_srt_file():
    print("\n📂 请输入 SRT 文件所在目录")
    print(f"   默认: {DEFAULT_SRT_DIR}")
    dir_input = input("请输入目录路径（直接回车使用默认）: ").strip()
    target_dir = dir_input if dir_input else DEFAULT_SRT_DIR
    target_dir = target_dir.strip('"').strip("'")

    if not os.path.isdir(target_dir):
        print(f"❌ 目录不存在: {target_dir}")
        return None

    all_srts = glob.glob(os.path.join(target_dir, "*.srt"))
    valid_srts = [f for f in all_srts if not (f.endswith(".zh.srt") or f.endswith("_bilingual.srt"))]

    if not valid_srts:
        print(f"⚠️ 该目录下没有找到需要翻译的 .srt 文件")
        return None

    print(f"\n📁 找到 {len(valid_srts)} 个待翻译字幕文件:")
    for i, f in enumerate(valid_srts, 1):
        print(f"   {i}. {os.path.basename(f)}")

    while True:
        choice = input(f"\n请输入序号 (1-{len(valid_srts)}) 或直接拖入文件: ").strip()
        if choice.endswith(".srt"):
            path = choice.strip('"').strip("'")
            if os.path.exists(path): return path
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(valid_srts): return valid_srts[idx]
        except ValueError:
            pass
        print("⚠️ 输入无效，请重试")


# ============================================================
# 核心翻译逻辑 (DeepSeek API)
# ============================================================
def translate_srt():
    print("\n" + "=" * 60)
    print("📝 DeepSeek 大模型字幕翻译工具 (极速自然版)")
    print("=" * 60)

    srt_path = select_srt_file()
    if not srt_path: return

    print(f"\n✅ 已选择文件: {os.path.basename(srt_path)}")

    print("\n🌏 请选择翻译模式:")
    print("   1. 纯中文 [默认]")
    print("   2. 双语（原文 + 中文）")
    bilingual = input("请输入序号 (1-2，直接回车默认 1): ").strip() == '2'

    with open(srt_path, 'r', encoding='utf-8') as f:
        blocks = parse_srt(f.read())

    total = len(blocks)
    print(f"\n📊 成功读取 {total} 条字幕，准备打包发给 DeepSeek...")

    # 每次打包 20 条发给模型，利用上下文
    batch_size = 20
    start_time = time.time()

    for i in range(0, total, batch_size):
        batch_blocks = blocks[i:i + batch_size]
        # 提取纯文本列表
        texts = [b['text'] for b in batch_blocks]

        # 构造 Prompt
        prompt = f"""你是一个专业的字幕组翻译。
请将以下日文字幕列表翻译成自然、流畅、口语化的中文。
如果包含 ASMR 或亲密场景的语气词（如喘息、呻吟、感叹），请如实、自然地翻译，不要生硬转换或忽略。
请严格返回一个 JSON 数组，长度必须与输入完全一致。不要包含任何 markdown 标记或其他解释。

输入数据：
{json.dumps(texts, ensure_ascii=False)}

输出 JSON 数组格式示例：
["翻译1", "翻译2", "翻译3"]"""

        # 调用 DeepSeek API
        try:
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是一个精通中文和日文的专业字幕翻译。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,  # 稍微降低温度保证格式稳定
                response_format={"type": "json_object"} if False else None  # 直接用普通的即可
            )

            # 解析返回的 JSON
            result_text = response.choices[0].message.content.strip()
            # 清理可能存在的 markdown 代码块标记
            if result_text.startswith("```json"):
                result_text = result_text[7:-3]
            if result_text.startswith("```"):
                result_text = result_text[3:-3]

            zh_texts = json.loads(result_text.strip())

            # 确保返回长度一致
            if len(zh_texts) != len(texts):
                raise ValueError("API 返回的条数与原字幕不匹配")

            # 填回字幕块
            for j, zh in enumerate(zh_texts):
                if bilingual:
                    batch_blocks[j]['text'] = f"{texts[j]}\n{zh}"
                else:
                    batch_blocks[j]['text'] = zh

        except Exception as e:
            print(f"\n   ⚠️ 第 {i + 1} 到 {i + len(batch_blocks)} 条翻译失败: {e}")
            # 失败时保留原文，防止程序崩溃
            for b in batch_blocks:
                if bilingual:
                    b['text'] = f"{b['text']}\n（翻译失败）"

        progress = min(i + batch_size, total)
        print(f"   📝 翻译进度: {progress}/{total}")
        time.sleep(1)  # 稍微休眠，防止触发接口并发限制

    # 6. 保存结果
    base, ext = os.path.splitext(srt_path)
    suffix = "_bilingual_AI" if bilingual else ".zh_AI"
    output_path = f"{base}{suffix}{ext}"

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(build_srt(blocks))

    cost_time = time.time() - start_time
    print("\n" + "=" * 60)
    print(f"🎉 翻译完成！耗时 {cost_time:.1f} 秒")
    print(f"📄 输出文件: {os.path.basename(output_path)}")
    print("=" * 60)


if __name__ == "__main__":
    translate_srt()