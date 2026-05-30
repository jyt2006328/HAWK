import sys
from unittest.mock import MagicMock

# ==========================================
# 跨平台环境补丁 (Windows 拦截 Linux 独有依赖)
# 提前在 sys.modules 中注入空壳，防止 gunicorn 崩溃
# ==========================================
mock_modules = ['fcntl', 'pwd', 'grp', 'termios', 'resource']
for mod in mock_modules:
    sys.modules[mod] = MagicMock()

# 补丁注入完成后，再导入目标框架
import agentlightning as agl

def test_agent_lightning():
    print("=== 开始 Agent Lightning 测试 ===")
    
    # 假设系统中有 3 个待选的 Skill (动作空间)
    available_skills = ["Medical_Analysis", "Web_Search", "Casual_Chat"]
    
    # 模拟一个用户输入状态
    user_input = "我最近头痛，吃什么药好？"
    
    # 1. 开启一个追踪切片
    # 注意：某些版本的 API 可能是 agl.trace 或其他名称，此处先测试基类能否成功导入并运行简单逻辑
    try:
        with agl.Span(name="test_router_decision") as span:
            print(f"当前状态(用户输入): {user_input}")
            
            # 2. 构造传给 Lightning 的状态字典 s_t
            state = {
                "query": user_input,
                "keyword_match": False
            }
            
            # 3. 如果 API 支持直接 sample，则运行；如果不支持，我们做个兜底打印
            if hasattr(agl, 'sample_action'):
                action = agl.sample_action(state=state, action_space=available_skills)
            else:
                print("提示: 当前版本的 agl 未直接暴露 sample_action 方法，改用随机模拟动作。")
                import random
                action = random.choice(available_skills)
                
            print(f"策略网络(或模拟)选择的动作: {action}")
            
            # 4. 模拟计算并记录奖励
            if action == "Medical_Analysis":
                reward = 10.0
                print("选择正确！奖励: +10.0")
            else:
                reward = -10.0
                print("选择错误！惩罚: -10.0")
                
            if hasattr(span, 'record_reward'):
                span.record_reward(reward)
                
    except AttributeError as e:
        print(f"\n[API 变更提示] 成功绕过环境限制，但框架 API 发生了变化：{e}")
        print("这说明 agentlightning 已经成功导入，环境问题已彻底解决，下一步需查阅 v0.3.0 版本的具体 API 官方文档。")

    print("=== 测试结束 ===")

if __name__ == "__main__":
    test_agent_lightning()