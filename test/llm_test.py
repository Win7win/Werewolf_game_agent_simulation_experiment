"""
Werewolf Lab - Real LLM Debugger
这个脚本会调用真实的 LLM API。请确保你已配置好 API Key。
用途：在完成 Task 1 后，用真实的智能体来验证 Task 2 和 Task 3 的效果。
"""
import sys
import time
from typing import List

try:
    from camel_agent import CamelWerewolfAgent
    from game_manager import GameManager
    from utils.werewolf_types import Role, TimePhase, PlayerState
    from consensus import run_werewolf_consensus
except ImportError:
    print("❌ 请在项目根目录下运行此脚本。")
    sys.exit(1)

def print_separator(title):
    print(f"\n{'='*20} {title} {'='*20}")

def debug_witch_decision():
    print_separator("🔮 调试 Task 2: 女巫的真实抉择")
    
    # 1. 初始化环境
    gm = GameManager()
    witch_id = gm.witch_id
    if witch_id == -1:
        print("⚠️ 初始化失败：本局没有分配女巫角色，重试中...")
        return

    print(f"🕵️ 女巫 ID: {witch_id}")
    witch = gm.agents[witch_id]
    
    # 2. 构造一个危机场景：狼人刀了 1 号玩家
    victim_id = 1
    wolf_target = victim_id
    
    # 模拟 GameManager 中的视野构建逻辑
    board_for_witch = [
        {"speaker_id": 0, "content": f"系统（仅女巫可见）：狼人袭击了 Player {wolf_target}。"}
    ]
    
    print(f"📥 给女巫的输入: {board_for_witch}")
    print("🤖 正在呼叫 LLM (请等待)...")
    
    # --- 真实调用 Agent (依赖 Task 1 完成) ---
    start_time = time.time()
    # 必须确保 Agent 进入正确的 Phase
    witch.observe(board_for_witch, TimePhase.NIGHT)
    think, action = witch.next_night_action()
    duration = time.time() - start_time
    
    # 3. 打印 LLM 的真实输出
    print(f"⏱️ 耗时: {duration:.2f}s")
    print(f"💭 Inner Thought (思维链):\n{think}")
    print(f"🎬 JSON Action:\n{action}")
    
    # 4. 验证 Task 2 (Manager 结算逻辑)
    print("-" * 40)
    print("⚙️ 正在执行 Task 2 (结算逻辑)...")
    
    # 这里的代码逻辑模拟 game_manager.py 里的写法
    # 我们把学生写的逻辑在这里“影子运行”一遍，看是否生效
    
    # 模拟环境状态
    gm.witch_heal_used = False
    gm.witch_poison_used = False
    
    atype = action.get("type", "none")
    atarget = action.get("target_id")
    
    # --- 模拟 Task 2 的验证 ---
    success = False
    log_msg = "逻辑未触发"
    
    if atype == "heal":
        if not gm.witch_heal_used and wolf_target is not None:
            # 这是一个简单的检查，实际上学生要在 game_manager.py 里写
            success = True
            log_msg = f"✅ 女巫选择救人 (Player {atarget})，逻辑判定通过。"
        else:
            log_msg = "❌ 女巫选择救人，但条件不满足 (无刀口或药已用)。"
            
    elif atype == "poison":
        success = True
        log_msg = f"🧪 女巫选择毒人 (Player {atarget})，够狠！"
        
    elif atype == "none":
        success = True
        log_msg = "🤷‍♀️ 女巫选择不作为 (可能是为了留药)。"
        
    print(f"结果: {log_msg}")


def debug_wolf_consensus():
    print_separator("🐺 调试 Task 3: 狼人共识 (真实 LLM 对话)")
    
    # 1. 初始化两个狼人
    wolves = [
        CamelWerewolfAgent(1, Role.WEREWOLF, teammates=[2]),
        CamelWerewolfAgent(2, Role.WEREWOLF, teammates=[1])
    ]
    
    print("👥 狼队成员: Player 1, Player 2")
    print("🤖 正在启动协商 (这将产生多次 LLM 调用)...")
    
    # 2. 运行共识 (依赖 Task 3 完成)
    try:
        target, gestures, logs = run_werewolf_consensus(wolves, max_rounds=2)
        
        print(f"\n🎯 最终共识目标: Player {target}")
        
        # 3. 打印对话过程
        print("\n📜 协商过程回放:")
        for log in logs:
            speaker = "🔔 系统" if log['speaker_id'] == 0 else f"🐺 Wolf {log['speaker_id']}"
            print(f"[{speaker}]: {log['content']}")
            
    except Exception as e:
        print(f"❌ 运行出错: {e}")
        print("提示: 请先完成 Task 3 代码填空。")

if __name__ == "__main__":
    print("正在启动实战调试模式...")
    
    # 调试女巫
    debug_witch_decision()
    
    # 调试狼人 (可选，因为比较慢)
    user_input = input("\n是否继续调试狼人共识? (消耗较多 Token) [y/N]: ")
    if user_input.lower() == 'y':
        debug_wolf_consensus()