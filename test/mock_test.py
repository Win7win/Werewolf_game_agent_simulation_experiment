"""
Werewolf Lab Unit Tests
使用方法: python test_lab.py
"""
import sys
import unittest
from unittest.mock import MagicMock
from typing import Dict, Any

# 引入学生代码
try:
    from camel_agent import CamelWerewolfAgent
    from game_manager import GameManager
    from utils.werewolf_types import Role, TimePhase, PlayerState
    from consensus import run_werewolf_consensus
except ImportError as e:
    print(f"❌ 导入错误: {e}")
    print("请确保你在项目根目录下运行此脚本。")
    sys.exit(1)

print("🔍 开始自动化评分测试...\n")

class TestWerewolfLab(unittest.TestCase):

    # ==========================================
    # Task 1: 测试 Agent 的 ReAct 循环
    # ==========================================
    def test_task1_agent_reaction(self):
        print(">>> 正在测试 Task 1: Agent ReAct Loop...")
        try:
            # 1. 初始化一个测试用的村民 Agent
            agent = CamelWerewolfAgent(player_id=1, role=Role.VILLAGER)
            
            # 2. 强制调用 next_day_action
            # 注意：这会消耗真实的 Token，但为了验证 Prompt 构建是必须的
            print("    正在调用 LLM，请稍候...")
            think, action = agent.next_day_action(action_mode="speak")
            
            # 3. 验证返回格式
            print(f"    Agent Output Action: {action}")
            
            self.assertIsInstance(think, str, "Think 必须是字符串")
            self.assertIsInstance(action, dict, "Action 必须是字典")
            self.assertIn("type", action, "Action 字典缺少 'type' 字段")
            self.assertIn("content", action, "Action 字典缺少 'content' 字段")
            
            if action["type"] == "speak":
                print("✅ Task 1 Pass: Agent 能够正确接收指令并输出 JSON。")
            else:
                print("⚠️ Task 1 Warning: 输出了非 speak 类型，但格式正确。")

        except Exception as e:
            self.fail(f"❌ Task 1 Failed: {str(e)}")

    # ==========================================
    # Task 2: 测试女巫的结算逻辑 (Mock Agent)
    # ==========================================
    def test_task2_witch_logic(self):
        print("\n>>> 正在测试 Task 2: 女巫结算逻辑...")
        
        # 建立一个干净的 GM
        gm = GameManager()
        # 强制设置 ID
        gm.player_ids = [1, 2, 3]
        gm.states = {1: PlayerState.ALIVE, 2: PlayerState.ALIVE, 3: PlayerState.ALIVE}
        gm.roles = {1: Role.WEREWOLF, 2: Role.VILLAGER, 3: Role.WITCH}
        gm.witch_id = 3
        
        # 场景 A: 狼刀了 2 号，女巫开解药
        print("    [场景 A] 狼刀 Player 2，女巫开解药")
        
        # Mock 女巫 Agent
        mock_witch = MagicMock()
        mock_witch.player_id = 3
        # 模拟女巫的输出：思考为空，动作为 heal 2
        mock_witch.next_night_action.return_value = ("Mock Think", {"type": "heal", "target_id": 2})
        # 模拟 observe 和私有记忆接口
        mock_witch.observe = MagicMock() 
        mock_witch.private_memory = MagicMock()
        mock_witch.add_private_event = MagicMock() 
        
        # 注入 GM
        gm.agents[3] = mock_witch
        
        # Mock 狼人
        gm.roles[1] = Role.WEREWOLF
        gm.agents[1] = MagicMock() 
        
        # --- 【修复重点】 ---
        # 这里的 lambda 参数改成了 *args, **kwargs，这样无论 game_manager 怎么传参（传位置参数还是关键字参数）都能接住
        # 返回值保持 3 个：(target, gestures, logs)
        import game_manager
        original_consensus = game_manager.run_werewolf_consensus
        
        # 修改前: lambda w, r: ... (报错)
        # 修改后: lambda w, **kwargs: ... (通过)
        game_manager.run_werewolf_consensus = lambda w, **kwargs: (2, [], [])
        
        try:
            # 执行黑夜
            victims, _ = gm.night_phase(round_id=1)
            
            # 验证结果
            self.assertTrue(gm.witch_heal_used, "❌ 女巫解药状态未更新 (self.witch_heal_used 应为 True)")
            self.assertNotIn(2, victims, "❌ Player 2 被救了但仍在死亡名单中")
            # 检查是否回写了记忆
            mock_witch.add_private_event.assert_called()
            print("✅ Task 2 (Heal) Pass: 解药逻辑正确。")

        except Exception as e:
            # 打印更详细的错误堆栈以便调试
            import traceback
            traceback.print_exc()
            self.fail(f"❌ Task 2 Failed: {str(e)}")
        finally:
            # 还原
            game_manager.run_werewolf_consensus = original_consensus

    # ==========================================
    # Task 3: 测试狼人共识 (Mock Gestures)
    # ==========================================
    def test_task3_consensus(self):
        print("\n>>> 正在测试 Task 3: 狼人共识协议...")
        
        # Mock 两个狼人 Agent
        wolf1 = MagicMock()
        wolf1.player_id = 1
        wolf2 = MagicMock()
        wolf2.player_id = 2
        
        # 场景：Round 1 意见不一，Round 2 统一
        # Wolf 1: Round1->Target 4, Round2->Target 5
        # Wolf 2: Round1->Target 6, Round2->Target 5
        
        # 设置 side_effect 模拟多次调用返回不同值
        wolf1.next_night_gesture.side_effect = [
            {"gesture": "kill", "target": 4, "reason": "A"}, # R1
            {"gesture": "kill", "target": 5, "reason": "B"}  # R2
        ]
        wolf2.next_night_gesture.side_effect = [
            {"gesture": "kill", "target": 6, "reason": "C"}, # R1
            {"gesture": "kill", "target": 5, "reason": "D"}  # R2
        ]
        
        wolves = [wolf1, wolf2]
        
        try:
            target, gestures, logs = run_werewolf_consensus(wolves)
            
            print(f"    Consensus Result: {target}")
            
            self.assertEqual(target, 5, f"❌ 共识失败，期望目标 5，实际得到 {target}")
            self.assertEqual(wolf1.next_night_gesture.call_count, 2, "❌ 循环次数不对，应该进行了 2 轮")
            
            # 检查是否调用了 observe (验证并行/串行逻辑是否让狼人看到了信息)
            wolf1.observe.assert_called()
            
            print("✅ Task 3 Pass: 狼人能够通过多轮协商达成一致。")
            
        except Exception as e:
            self.fail(f"❌ Task 3 Failed: {str(e)}")

if __name__ == '__main__':
    # 使用自定义的 TestRunner 来美化输出，或者直接用 main
    suite = unittest.TestSuite()
    suite.addTest(TestWerewolfLab('test_task1_agent_reaction'))
    suite.addTest(TestWerewolfLab('test_task2_witch_logic'))
    suite.addTest(TestWerewolfLab('test_task3_consensus'))
    
    runner = unittest.TextTestRunner(verbosity=0)
    result = runner.run(suite)
    
    if result.wasSuccessful():
        print("\n🎉🎉🎉 所有任务测试通过！你可以开始运行 game_start.sh 了！ 🎉🎉🎉")
    else:
        print("\n🛑 测试未通过，请修复上述报错。")