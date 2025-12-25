"""
Fudan University - CS50020.01 Artificial Intelligence
Project 3: Multi-Agent Werewolf Simulation (CAMEL-based)

File: consensus.py

Author: DISC Lab
Year: 2025

Night-time consensus logic for werewolf agents (Task 3).
"""

from __future__ import annotations

import random
from typing import List, Dict, Tuple, Any
from collections import Counter

from camel_agent import CamelWerewolfAgent
from utils.werewolf_types import TimePhase


def run_werewolf_consensus(
    wolves: List[CamelWerewolfAgent],
    max_rounds: int = 3,
) -> Tuple[int, List[Dict], List[Dict]]:
    """
    让 N 个狼人在黑夜通过 Gesture 达成“刀谁”的共识。
    
    【混合决策机制】
    - Round 1: 并行（Parallel）。所有狼人同时盲投，互不可见，模拟真实的初始意图。
    - Round 2+: 串行（Sequential）。为了快速收敛，采用链式发言。后置位狼人可以看到
      前置位狼人本轮刚刚做出的修改，从而迅速跟票。
    """
    if not wolves:
        return None, [], []

    # 初始化状态
    for w in wolves:
        w.time_phase = TimePhase.NIGHT

    last_gestures = {}
    night_discussion_log: List[Dict] = [] # 记录全过程

    # ======== STUDENT TODO: Task 3 ========
    for round_idx in range(1, max_rounds + 1):
        targets = []
        current_gestures = {} # 暂存本轮手势
        
        # 记录本轮的发言缓存（用于不同阶段的展示）
        current_round_log: List[Dict] = []
        current_round_log.append({"speaker_id": 0, "content": f"--- Round {round_idx} ---"})

        # ==========================================
        # 策略分歧点
        # ==========================================
        
        if round_idx == 1:
            # === Round 1: 并行模式 (Blind Vote) ===
            # 所有人只能看到之前的历史（Round 1时为空），看不到队友本轮的选择
            for w in wolves:
                w.observe(night_discussion_log, TimePhase.NIGHT)
                
                gesture = w.next_night_gesture()
                
                # 记录
                current_gestures[w.player_id] = gesture
                targets.append(gesture["target"])
                
                # 将发言暂存，但在本轮循环结束前，其他狼人是看不到的
                msg = f"提议刀 {gesture['target']}，理由：{gesture['reason']}"
                current_round_log.append({
                    "speaker_id": w.player_id, 
                    "content": msg
                })

            # 并行结束后，统一将本轮发言归档到总记录，供下一轮看
            night_discussion_log.extend(current_round_log)

        else:
            # === Round 2+: 串行模式 (Chain of Thought) ===
            # 引入顺序，打破死锁。后置位可以直接看到前置位“刚刚”改的票
            
            # 这里 current_round_log 会随着循环实时增长
            # 我们先把它的一部分（Header）加进总览视图里
            
            for i, w in enumerate(wolves):
                # 视野 = 历史记录 + 本轮目前为止的发言
                # 注意：night_discussion_log 包含 Round 1 的所有内容
                # current_round_log 包含 Round 2 Header 和 Round 2 里排在当前狼前面的队友发言
                full_view = night_discussion_log + current_round_log
                
                # 添加一点系统提示引导收敛
                if i == 0:
                    full_view.append({"speaker_id": 0, "content": "系统提示：上一轮意见不一。你是本轮带头人，请做出决定。"})
                else:
                    full_view.append({"speaker_id": 0, "content": "系统提示：参考前置位队友本轮的最新表态，尽量统一行动。"})

                w.observe(full_view, TimePhase.NIGHT)
                
                gesture = w.next_night_gesture()
                
                # 记录
                current_gestures[w.player_id] = gesture
                targets.append(gesture["target"])
                
                # 【关键】串行模式下，立刻把发言加入本轮 log，让下一个狼人立刻看到
                msg = f"提议刀 {gesture['target']}，理由：{gesture['reason']}"
                new_entry = {"speaker_id": w.player_id, "content": msg}
                
                current_round_log.append(new_entry)
            
            # 循环结束后，更新总记录（其实在串行过程中已经逻辑上更新了，这里是物理存储）
            # 注意不要重复添加，因为 current_round_log 是新的
            night_discussion_log.extend(current_round_log)

        # ======== END STUDENT TODO ========
        # ==========================================
        # 通用结算逻辑
        # ==========================================
        last_gestures = current_gestures
        
        # 检查共识
        if len(set(targets)) == 1:
            final_target = targets[0]
            night_discussion_log.append({
                "speaker_id": 0,
                "content": f"✅ 意见统一，锁定目标: {final_target}"
            })
            return final_target, list(last_gestures.values()), night_discussion_log

        # 未达成，且不是最后一轮
        if round_idx < max_rounds:
             night_discussion_log.append({
                "speaker_id": 0,
                "content": "⚠️ 意见不一，进入下一轮协商..."
            })

    # --- 强制结算 ---
    final_targets = [g["target"] for g in last_gestures.values()]
    counts = Counter(final_targets)
    max_freq = counts.most_common(1)[0][1]
    candidates = [t for t, count in counts.items() if count == max_freq]
    agreed_target = random.choice(candidates)
    
    night_discussion_log.append({
        "speaker_id": 0,
        "content": f"🛑 协商超时，强制结算。随机选择: {agreed_target}"
    })
    
    return agreed_target, list(last_gestures.values()), night_discussion_log