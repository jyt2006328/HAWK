"""
AWDL Standard Library - Router Agent (RL-Enhanced via Agent Lightning)
"""

import json
import logging
import socket
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)
AGENT_LIGHTNING_SOCKET_PATH = "/tmp/agent_lightning_router.sock"

@dataclass
class RouterAgent:
    model: str = "agent-lightning-policy-v1"
    socket_path: str = AGENT_LIGHTNING_SOCKET_PATH
    
    def _query_rl_policy(self, query: str, routes: List[str]) -> int:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.connect(self.socket_path)
                
                route_features = [float(len(routes)), float(len(query))]
                payload = {
                    "type": "inference_step",
                    "query": query,
                    "action_space_size": len(routes),
                    "route_features": route_features
                }
                # 发送特征数据
                client.sendall(json.dumps(payload).encode('utf-8'))
                
                # 接收决策动作
                response_data = client.recv(4096)
                if not response_data:
                    print("\n❌ [严重错误] 连接成功，但 RL Daemon 没有返回任何动作数据！")
                    return 0
                    
                response = json.loads(response_data.decode('utf-8'))
                return int(response["action"])
        except Exception as e:
            # 强制用红色打印出被吞掉的底层错误
            print(f"\n❌ [网络拦截报警] HAWK 无法连接到 RL Daemon: {str(e)}")
            print(f"正在退化为默认路由(索引0)...")
            return 0 

    def send_reward(self, reward_value: float) -> bool:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.connect(self.socket_path)
                payload = {
                    "type": "reward_step",
                    "reward": reward_value
                }
                client.sendall(json.dumps(payload).encode('utf-8'))
                client.recv(1024)
                return True
        except Exception as e:
            print(f"\n❌ [网络拦截报警] Reward 奖励无法发送给 RL Daemon: {str(e)}")
            return False

    def execute(self, query: str, routes: List[str]) -> Dict[str, Any]:
        if not routes:
            return {"selected_route": "default"}
        if len(routes) == 1:
            return {"selected_route": routes[0]}
            
        action_idx = self._query_rl_policy(query, routes)
        safe_action_idx = max(0, min(action_idx, len(routes) - 1))
        return {"selected_route": routes[safe_action_idx]}
    
    @classmethod
    def create(cls, config: Optional[Dict[str, Any]] = None) -> "RouterAgent":
        config = config or {}
        return cls(
            model=config.get("model", "agent-lightning-policy-v1"),
            socket_path=config.get("socket_path", AGENT_LIGHTNING_SOCKET_PATH)
        )