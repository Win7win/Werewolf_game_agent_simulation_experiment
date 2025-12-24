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

    for round_idx in range(1, max_rounds + 1):
        targets = []
        current_gestures = {} # 暂存本轮手势
        
        # 记录本轮的发言缓存（用于不同阶段的展示）
        current_round_log: List[Dict] = []
        current_round_log.append({"speaker_id": 0, "content": f"--- Round {round_idx} ---"})

        # ==========================================
        # 策略分歧点
        # ==========================================
        
        # ======== STUDENT TODO: Task 3 实现狼人共识协商 ========

        if round_idx == 1:
            # === Round 1: 并行模式 (已提供) ===
            # 代码已预置，学生只需阅读理解：
            # 在这一轮，狼人互不可见，current_round_log 在循环后才合并。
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
            # === Round 2+: 串行模式 (你的任务) ===
            # 任务：打破死锁。让后置位的狼人能看到前置位队友“刚刚”做出的决定。
            
            for i, w in enumerate(wolves):
                # 1. 构造视野：需要包含历史记录(night_discussion_log) + 本轮刚刚发生的对话(current_round_log)
                # [YOUR CODE HERE]
                full_view = ... 
                
                w.observe(full_view, TimePhase.NIGHT)
                gesture = w.next_night_gesture()
                
                # 2. 关键步骤：立刻将发言加入 current_round_log，让下一个狼人能看到
                # [YOUR CODE HERE]
                # ... append to current_round_log ...

            # 更新总记录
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