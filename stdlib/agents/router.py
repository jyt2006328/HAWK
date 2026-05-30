"""
AWDL Standard Library - Router Agent (RL-Enhanced via Agent Lightning)
"""

import json
import logging
import socket
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# 指向本机 (由于 WSL2 和 Windows 默认共享 localhost)
RL_DAEMON_HOST = "127.0.0.1"
RL_DAEMON_PORT = 50051

@dataclass
class RouterAgent:
    model: str = "agent-lightning-policy-v1"
    host: str = RL_DAEMON_HOST
    port: int = RL_DAEMON_PORT
    
    def _query_rl_policy(self, query: str, routes: List[str]) -> int:
        """向 RL Daemon 发送原始查询，并获取路由动作"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
                client.connect((self.host, self.port))
                
                route_features = [float(len(routes)), float(len(query))]
                payload = {
                    "type": "inference_step",
                    "query": query,
                    "action_space_size": len(routes),
                    "route_features": route_features
                }
                client.sendall(json.dumps(payload).encode('utf-8'))
                
                response_data = client.recv(65536)
                if not response_data:
                    print("\n❌ [严重错误] 连接成功，但 RL Daemon 没有返回任何动作数据！")
                    return 0
                    
                response = json.loads(response_data.decode('utf-8'))
                return int(response["action"])
        except Exception as e:
            print(f"\n❌ [网络拦截报警] HAWK 无法连接到 RL Daemon: {str(e)}")
            print(f"正在退化为默认路由(索引0)...")
            return 0 

    def send_reward(self, reward_value: float) -> bool:
        """向 RL Daemon 发送评估奖励"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
                client.connect((self.host, self.port))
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
            host=config.get("host", RL_DAEMON_HOST),
            port=config.get("port", RL_DAEMON_PORT)
        )