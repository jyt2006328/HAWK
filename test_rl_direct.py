# 运行环境：Windows 端
import os
import logging
from stdlib.agents.qwen import QwenAgent

# 加上这行，强制让 INFO 级别的日志输出到控制台
logging.basicConfig(level=logging.INFO)

def main():
    print("[Client] 初始化带有 RL 探针的 Qwen Agent...")
    
    # 显式传入硅基流动的配置
    agent = QwenAgent.create({
        "model": "Qwen/Qwen2.5-7B-Instruct",
        "api_key": "sk-nrartzeptqiiywmpburqtnbvtlmqudhjqtjkwuuvllliykyl", # 替换为你真实的 API Key
        "base_url": "https://api.siliconflow.cn/v1", # 硅基流动的 OpenAI 兼容 Base URL
        "temperature": 0.7
    })

    # 这个 Prompt 极大概率会诱导较小参数模型在输出 JSON 时犯错
    prompt = "请帮我查一下阿司匹林的最新医学文献。请必须严格以纯JSON格式输出，包含 tool 和 query 字段，例如 {'tool': 'pubmed_search', 'query': 'aspirin'}，不要输出任何其他文本。"

    print("[Client] 开始向硅基流动 Qwen 模型发起请求...")
    try:
        # 执行调用！
        result = agent.execute(prompt=prompt)
        print("\n[Client] 调用成功，未发生幻觉，返回结果：\n", result["response"])
    except Exception as e:
        print(f"\n[Client] 成功捕获到异常（幻觉探针已生效）：\n{e}")
        print("\n👉 现在请去检查你 Linux/WSL2 端的 rl_daemon.py 的控制台，看看是否收到了 Reward=-10 的 TCP 数据包！")

if __name__ == "__main__":
    main()