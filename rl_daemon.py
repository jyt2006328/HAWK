import socket
import json
import logging
import torch
import torch.nn as nn
import torch.optim as optim
from torch.distributions import Categorical

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    print("WARNING: sentence_transformers 未安装，自动降级为测试特征...")
    SentenceTransformer = None

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 使用 TCP 网络通信
HOST = "0.0.0.0"  # 允许来自 Windows 的连接
PORT = 50051

class SimplePolicyNet(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int = 128):
        super(SimplePolicyNet, self).__init__()
        self.fc1 = nn.Linear(input_dim, hidden_dim)
        self.relu = nn.ReLU()
        self.fc_shared = nn.Linear(hidden_dim, hidden_dim)
        
    def forward(self, state: torch.Tensor, action_space_size: int):
        x = self.relu(self.fc1(state))
        x = self.relu(self.fc_shared(x))
        # 动态创建一个临时输出层以匹配动作数量
        device = state.device
        dynamic_out = nn.Linear(x.shape[-1], action_space_size).to(device)
        logits = dynamic_out(x)
        return logits

class RLAgent:
    def __init__(self, embedding_dim: int = 384, route_feature_dim: int = 2):
        self.input_dim = embedding_dim + route_feature_dim
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.policy = SimplePolicyNet(input_dim=self.input_dim).to(self.device)
        self.optimizer = optim.Adam(self.policy.parameters(), lr=1e-3)
        
        # 经验回放池 
        self.saved_log_probs = []
        self.rewards = []
        
        logger.info(f"RL Agent 初始化完成. 设备: {self.device}, 输入维度: {self.input_dim}")

    def select_action(self, state_vector: list, action_space_size: int) -> int:
        state = torch.tensor(state_vector, dtype=torch.float32).unsqueeze(0).to(self.device)
        logits = self.policy(state, action_space_size)
        probs = torch.softmax(logits, dim=-1)
        m = Categorical(probs)
        action = m.sample()
        self.saved_log_probs.append(m.log_prob(action))
        return action.item()
        
    def update_policy(self, reward: float):
        self.rewards.append(reward)
        policy_loss = []
        for log_prob, r in zip(self.saved_log_probs, self.rewards):
            policy_loss.append(-log_prob * r)
            
        self.optimizer.zero_grad()

        if not policy_loss:
            logger.warning("⚠️ 动作缓存为空 (可能跳过了推断阶段直接收到了Reward)。跳过本次反向传播。")
            # 记得要清空可能的残留状态
            if hasattr(self, 'saved_log_probs'):
                self.saved_log_probs = []
            return  # 提前安全退出函数

        loss = torch.cat(policy_loss).sum()
        loss.backward()
        self.optimizer.step()
        
        logger.info(f"策略网络更新完成. 累计 Reward: {sum(self.rewards):.2f}, Loss: {loss.item():.4f}")
        
        self.saved_log_probs = []
        self.rewards = []

def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # 开启端口复用，防止调试重启时报错 "Address already in use"
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(5)
    
    encoder = None
    if SentenceTransformer is not None:
        logger.info("正在加载本地特征编码模型 (all-MiniLM-L6-v2)...")
        encoder = SentenceTransformer('all-MiniLM-L6-v2')
        embedding_dim = 384
    else:
        embedding_dim = 768 # 兼容 dummy 测试
        
    agent = RLAgent(embedding_dim=embedding_dim)

    logger.info(f"Agent Lightning RL Daemon 正在监听 TCP 端口 {HOST}:{PORT}...")

    try:
        while True:
            conn, addr = server.accept()
            with conn:
                data = conn.recv(65536)
                if not data:
                    continue
                    
                payload = json.loads(data.decode('utf-8'))
                req_type = payload.get("type")
                
                if req_type == "inference_step":
                    query = payload.get("query", "")
                    routes_count = payload.get("action_space_size", 1)
                    route_features = payload.get("route_features", [0.0, 0.0])
                    
                    if encoder:
                        q_embedding = encoder.encode(query).tolist()
                    else:
                        q_embedding = payload.get("state")[:768] if "state" in payload else [0.0]*768
                        
                    state_vector = q_embedding + route_features
                    action = agent.select_action(state_vector, routes_count)
                    
                    response = {"action": action}
                    conn.sendall(json.dumps(response).encode('utf-8'))
                    logger.info(f"推断完成 | Query: '{query[:10]}...' | 输出动作: {action}")
                    
                elif req_type == "reward_step":
                    reward = float(payload.get("reward", 0.0))
                    logger.info(f"收到 Reward: {reward} | 准备进行反向传播...")
                    agent.update_policy(reward)
                    response = {"status": "success"}
                    conn.sendall(json.dumps(response).encode('utf-8'))

    except KeyboardInterrupt:
        logger.info("收到退出信号，RL Daemon 关闭。")

if __name__ == "__main__":
    main()