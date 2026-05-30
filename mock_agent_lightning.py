import socket
import os
import json

SOCKET_PATH = "/tmp/agent_lightning_router.sock"

if os.path.exists(SOCKET_PATH):
    os.remove(SOCKET_PATH)

server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(SOCKET_PATH)
server.listen(1)

print(f"Mock Agent Lightning 正在监听 {SOCKET_PATH}...")

try:
    while True:
        conn, addr = server.accept()
        with conn:
            data = conn.recv(4096)
            if data:
                payload = json.loads(data.decode('utf-8'))
                
                # 路由选择请求
                if payload.get("type") == "inference_step":
                    print(f"\n[推断阶段] 收到状态向量, 长度: {len(payload['state'])}")
                    response = {"action": 1}
                    conn.sendall(json.dumps(response).encode('utf-8'))
                    print("-> 已返回动作索引: 1")
                    
                # 奖励接收请求
                elif payload.get("type") == "reward_step":
                    reward = payload.get("reward")
                    print(f"\n[反馈阶段] 收到本轮 Episode 奖励: {reward}")
                    # 在真实的 RL 框架中，这里会触发 replay_buffer.add() 和 optimizer.step()
                    
except KeyboardInterrupt:
    print("\n服务关闭")
finally:
    if os.path.exists(SOCKET_PATH):
        os.remove(SOCKET_PATH)
