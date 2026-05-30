"""
AWDL Standard Library - Qwen Agent

This module provides the Qwen LLM Agent implementation for AWDL workflows.
"""

from __future__ import annotations

import os
import json
import socket
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from openai import OpenAI

logger = logging.getLogger(__name__)

def _send_rl_feedback_to_daemon(state_context: str, action_output: str, reward: float):
    """
    [RL 探针] 向 Agent Lightning RL Daemon 发送 (S, A, R) 数据
    目标地址: 运行在 Linux/WSL2 (Server) 的 127.0.0.1:50051 端口
    """
    payload = {
        "type": "reward_step",
        "state": state_context,
        "action": action_output,
        "reward": reward
    }
    
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client_socket:
            client_socket.settimeout(2.0)
            # 连接到 Linux/WSL2 端的守护进程
            client_socket.connect(('127.0.0.1', 50051))
            client_socket.sendall(json.dumps(payload).encode('utf-8'))
            logger.info(f"[RL Probe] 成功向 Daemon 发送反馈: Reward = {reward}")
    except (ConnectionRefusedError, socket.timeout) as e:
        logger.warning(f"[RL Probe] 无法连接到 Linux 端的 RL Daemon (127.0.0.1:50051). Error: {e}")


@dataclass
class QwenAgent:
    """
    Qwen LLM Agent.

    Inputs:
        prompt: The main prompt/query to send to the LLM
        context: Optional context to provide to the LLM
        system_prompt: Optional system prompt to set behavior

    Outputs:
        response: The LLM's text response
    """

    model: str = "qwen-plus"
    temperature: float = 0.7
    max_tokens: int = 1024
    base_url: Optional[str] = None
    api_key: Optional[str] = None

    _client: Optional[OpenAI] = None

    def _get_client(self) -> OpenAI:
        """
        获取（并缓存）底层 OpenAI 兼容客户端（通义千问）。

        - Qwen: base_url=https://dashscope.aliyuncs.com/compatible-mode/v1
        - api_key: 优先 QWEN_API_KEY，其次 DASHSCOPE_API_KEY
        """
        if self._client is not None:
            return self._client

        api_key = self.api_key or os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
        base_url = self.base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1"

        if not api_key:
            raise ValueError("Missing API key for Qwen. Please set QWEN_API_KEY or DASHSCOPE_API_KEY.")

        self._client = OpenAI(api_key=api_key, base_url=base_url)
        return self._client

    def execute(
        self,
        prompt: str,
        context: Optional[str] = None,
        system_prompt: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Execute the Qwen agent."""
        messages: List[dict] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        if context:
            prompt = f"上下文：\n{context}\n\n任务：\n{prompt}"

        messages.append({"role": "user", "content": prompt})

        client = self._get_client()
        
        # 组装 OpenAI 规范的请求参数
        request_kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        
        # 如果当前工作流传递了 Tool (如 web_fetch)
        if tools:
            request_kwargs["tools"] = tools

        resp = client.chat.completions.create(**request_kwargs)
        message = resp.choices[0].message
        response_text = (message.content or "").strip()

        # =========================================================
        # 强化学习格式幻觉拦截区 (Format Hallucination Interception)
        # =========================================================
        
        # 场景 1: 模型返回了官方的 tool_calls
        if hasattr(message, "tool_calls") and message.tool_calls:
            for tool_call in message.tool_calls:
                raw_args = tool_call.function.arguments
                try:
                    # 尝试解析 JSON 参数
                    parsed_args = json.loads(raw_args)
                    # 解析成功，给予正向 Reward
                    _send_rl_feedback_to_daemon(state_context=prompt, action_output=raw_args, reward=1.0)
                except json.JSONDecodeError as e:
                    # 捕获漏写大括号等 invalid_json 幻觉！
                    logger.error(f"[HAWK Agent] JSON 解析失败(tool_calls): {e}")
                    # 触发 RL Daemon 的强烈惩罚
                    _send_rl_feedback_to_daemon(state_context=prompt, action_output=raw_args, reward=-10.0)
                    raise ValueError(f"invalid_json in tool_call arguments: {raw_args}") from e

        # 场景 2: 模型没有按规范触发 tool_calls，而是直接在文本里输出了 JSON 字符串
        elif response_text.startswith("{") or response_text.startswith("["):
            try:
                parsed_json = json.loads(response_text)
                _send_rl_feedback_to_daemon(state_context=prompt, action_output=response_text, reward=1.0)
            except json.JSONDecodeError as e:
                logger.error(f"[HAWK Agent] JSON 解析失败(文本输出): {e}")
                _send_rl_feedback_to_daemon(state_context=prompt, action_output=response_text, reward=-10.0)
                raise ValueError(f"invalid_json in response text: {response_text}") from e

        # 如果顺利通过或仅仅是普通的闲聊文本，则返回给 HAWK Runtime
        return {
            "response": response_text,
            "raw_message": message  # 保留原始对象供上层可能的 fallback 逻辑使用
        }

    @classmethod
    def create(cls, config: Optional[Dict[str, Any]] = None) -> "QwenAgent":
        """Create a Qwen agent with configuration."""
        config = config or {}
        return cls(
            model=config.get("model") or os.getenv("QWEN_MODEL") or "qwen-plus",
            temperature=config.get("temperature", 0.7),
            max_tokens=config.get("max_tokens", 1024),
            base_url=config.get("base_url"),
            api_key=config.get("api_key")
        )