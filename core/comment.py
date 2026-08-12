import logging
from openai import OpenAI
import random
from config.settings import DEEPSEEK_API_KEY

logger = logging.getLogger(__name__)


styles = ["自然", "严谨", "幽默", "深刻", "生活"]

def _build_prompt(text):
    """
    构造统一 Prompt
    """
    word_count = random.randint(15, 40)
    style = random.choice(styles)
    return f"""
            请根据下面内容生成一条短评:
            {text}

            要求:
            1. 内容积极向上，不要出现政治内容
            2. 字数约 {word_count} 字
            3. 风格：{style}
            4.要有生活气息,不要模板化
            """

def gen_comment(text: str) -> str:
    """
    根据新闻内容 / 视频标题生成评论

    :return: 生成的评论，调用失败返回 "unknown"
    """
    # 基本验证
    if not text or not isinstance(text, str) or text.strip() == "":
        return "unknown"
    client = OpenAI(
        api_key=DEEPSEEK_API_KEY,
        base_url="https://api.deepseek.com")

    prompt = _build_prompt(text)

    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "user", "content": prompt},
            ],
            stream=False
        )
        if response.choices[0] is None:
            return "unknown"
        logger.info("生成评论: %s", response.choices[0].message.content)
        return response.choices[0].message.content
    except Exception as e:
        logger.error("DeepSeek API 调用失败: %s", e)
        return "unknown"

if __name__ == "__main__":
    demo_text = "国产新能源车销量持续增长，技术创新推动行业升级。"

    print("=== DeepSeek 官方 ===")
    print(gen_comment(demo_text))