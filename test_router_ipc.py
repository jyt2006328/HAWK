import time
from stdlib.agents.router import RouterAgent

def main():
    print("1. 正在初始化强化学习 RouterAgent...")
    router = RouterAgent()
    
    query = "请帮我查一下最近的医学文献"
    routes = ["medical_search", "general_chat", "default_route"]
    
    print(f"\n2. 正在触发路由决策...")
    result = router.execute(query=query, routes=routes)
    selected = result['selected_route']
    print(f"-> 最终选择的路由: {selected}")
    
    print("\n3. 模拟下游节点执行中...")
    time.sleep(1.5)  # 模拟工具调用或模型生成的耗时
    
    # 模拟评估执行结果
    if selected == "medical_search":
        print("-> 评估: 路由完全正确，成功调用医学文献 API！")
        reward = 5.0
    else:
        print("-> 评估: 路由错误！未调用医学工具，发生幻觉。")
        reward = -2.0  # 给予负向惩罚
        
    print(f"\n4. 正在回传奖励 (Reward = {reward}) 给 Agent Lightning...")
    router.send_reward(reward_value=reward)
    print("--- 当前 Episode 闭环完成 ---")

if __name__ == "__main__":
    main()