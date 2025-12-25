"""
Fudan University - CS50020.01 Artificial Intelligence
Project 3: Multi-Agent Werewolf Simulation (CAMEL-based)

File: camel_agent.py

Author: DISC Lab
Year: 2025

CAMEL-based Werewolf agent implementation.
Refactored to use CAMEL Memory Module with Robust JSON Parsing.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from camel.agents import ChatAgent
from camel.messages import BaseMessage
from camel.models import ModelFactory
from camel.types import ModelPlatformType, ModelType, RoleType, OpenAIBackendRole # 【修复1】引入 OpenAIBackendRole
# 【修复1】引入 MemoryRecord
try:
    from camel.memories import ChatHistoryMemory, ScoreBasedContextCreator, MemoryRecord
    from camel.utils import OpenAITokenCounter
except ImportError:
    from camel.memories import ChatHistoryMemory, ScoreBasedContextCreator, MemoryRecord
    from camel.token_counters import OpenAITokenCounter

from utils.werewolf_types import (
    Role,
    TimePhase,
    DayAction,
    NightAction,
    Gesture,
)
from utils.config import get_model_kwargs 


# ============================================================
# === Framework Helper: 解析 <think>...</think> + JSON <action> ===
# ============================================================
# (这部分代码保持不变，为节省篇幅省略，请保留原文件的 parse_think_and_action 函数)
THINK_PATTERN = re.compile(r"<think>(.*?)</think>", re.DOTALL)
ACTION_PATTERN = re.compile(r"<action>(.*?)</action>", re.DOTALL)

def parse_think_and_action(raw: str) -> Tuple[str, Dict[str, Any]]:
    # ... (保持原样) ...
    think_match = THINK_PATTERN.search(raw)
    action_match = ACTION_PATTERN.search(raw)

    think_text = think_match.group(1).strip() if think_match else ""

    if not action_match:
        try:
            json_match = re.search(r"\{.*\}", raw, re.DOTALL)
            if json_match:
                action_str = json_match.group(0)
                action_dict = json.loads(action_str)
                return think_text or "No thinking captured", action_dict
        except:
            pass
        return think_text, {} 

    action_str = action_match.group(1).strip()
    try:
        action_str = action_str.replace("，", ",").replace("“", '"').replace("”", '"')
        action_dict: Dict[str, Any] = json.loads(action_str)
    except json.JSONDecodeError as e:
        print(f"[JSON Error] Raw: {action_str}")
        return think_text, {}

    return think_text, action_dict


# ========================
# === Private Memory 部分 ===
# ========================
# (这部分代码保持不变，请保留原文件的 ROLE_STRATEGIES 和 PrivateMemory)
ROLE_STRATEGIES = {
    Role.SEER: (
        "【预言家的高阶策略 (The Seer's Meta)】\n"
        "1. **必须起跳 (Must Jump)**：在第一天白天，你必须明确说出“我是预言家”。\n"
        "2. **报查验 (Report)**：立刻报出昨晚的查验结果（金水/查杀）。\n"
        "3. **自信**：你是全场信息最准确的人，带领好人投票。"
    ),
    Role.WEREWOLF: (
        "【狼人的高阶策略 (The Werewolf's Meta)】\n"
        "1. **悍跳 (Counter-Jump)**：如果预言家起跳，队友或你可以考虑对跳。\n"
        "2. **倒钩与冲锋**：你可以选择支持真预言家（倒钩）博取信任，或死踩真预言家。\n"
        "3. **伪装**：不要太安静，也不要逻辑爆炸。"
    ),
    Role.WITCH: (
        "【女巫的高阶策略 (The Witch's Meta)】\n"
        "1. **报银水**：如果你昨晚救了人，第一天可以起跳身份并报出救了谁。\n"
        "2. **带队**：女巫是强势神职。全场好人应该听你的归票。\n"
        "3. **敢毒**：确定狼人就果断泼毒。"
    ),
    Role.VILLAGER: (
        "【村民的高阶策略 (The Villager's Meta)】\n"
        "1. **信神**：优先相信跳出来的神职。\n"
        "2. **表水**：诚恳发言，说清楚自己的心路历程，避免被抗推。"
    )
}

# 1. 升级 PrivateMemory，增加 events 和 status
@dataclass
class PrivateMemory:
    self_role: Role
    player_id: int
    known_wolves: List[int] = field(default_factory=list)
    suspects: Dict[int, str] = field(default_factory=dict)
    alive_players: List[int] = field(default_factory=lambda: [1, 2, 3, 4, 5, 6, 7, 8])
    # 【新增】关键事件簿（永久记录，如查验结果、用药记录）
    events: List[str] = field(default_factory=list)
    # 【新增】技能状态（专门给女巫/猎人等用）
    status: Dict[str, bool] = field(default_factory=lambda: {"heal_used": False, "poison_used": False})

    def mark_dead(self, pid: int):
        if pid in self.alive_players:
            self.alive_players.remove(pid)

    def mark_wolf(self, pid: int, reason: str = "") -> None:
        if pid not in self.known_wolves:
            self.known_wolves.append(pid)
        self.suspects[pid] = reason or "confirmed_wolf"
    
    # 【新增】添加事件
    def add_event(self, text: str):
        self.events.append(text)


# =============================
# === CAMEL Werewolf Agent ===
# =============================

class CamelWerewolfAgent:
    def __init__(
        self,
        player_id: int,
        role: Role,
        model_platform: ModelPlatformType = None,
        model_type: ModelType = None,
        temperature: float = 0.2,
        teammates: Optional[List[int]] = None,
        persona: str = "普通玩家"
    ) -> None:
        self.player_id = player_id
        self.role = role
        self.persona = persona
        self.private_memory = PrivateMemory(self_role=role, player_id=player_id)

        # 记录队友
        if role == Role.WEREWOLF and teammates:
            for pid in teammates:
                if pid != player_id:
                    self.private_memory.mark_wolf(pid, reason="狼人队友")

        # Memory Init
        self.context_creator = ScoreBasedContextCreator(
            token_counter=OpenAITokenCounter(ModelType.GPT_4O_MINI),
            token_limit=4096,
        )
        self.game_memory = ChatHistoryMemory(context_creator=self.context_creator, window_size=None)
        
        self.time_phase: TimePhase = TimePhase.DAY

        # Model Init
        model_kwargs = get_model_kwargs(temperature=temperature + 0.1) 
        model = ModelFactory.create(**model_kwargs)

        self.system_prompt_str = self._build_system_prompt()

        sys_msg = BaseMessage.make_assistant_message(
            role_name=f"Player {player_id}",
            content=self.system_prompt_str,
        )

        self.agent = ChatAgent(
            system_message=sys_msg,
            model=model,
        )

    # ... (Prompt 构建函数 _build_system_prompt 保持不变) ...
    def _build_system_prompt(self) -> str:
        base: List[str] = []
        base.append(
            "你正在参与一场【8人社交推理游戏】(Social Deduction Game)。\n"
            "配置：2狼(Impostors), 1预言家, 1女巫, 4村民。\n"
            f"你的座位号是：Player {self.player_id}。\n"
            f"你的真实身份是：【{self.role.name}】。\n"
        )
        strategy = ROLE_STRATEGIES.get(self.role, ROLE_STRATEGIES[Role.VILLAGER])
        base.append(f"\n=== 身份策略 ===\n{strategy}")
        base.append(f"\n【性格设定：{self.persona}】\n请在发言中沉浸于此性格。")
        base.append(
            "\n【重要输出规则】\n"
            "严格遵循 ReAct 模式：\n"
            "1. 先在 <think>...</think> 写下思考。\n"
            "2. 然后在 <action>...</action> 输出 JSON。\n"
            "JSON 格式参考:\n"
            "- 发言: {\"type\": \"speak\", \"content\": \"...\", \"target_id\": null}\n"
            "- 投票: {\"type\": \"vote\", \"target_id\": 1}\n"
            "- 技能: {\"type\": \"kill/verify/heal/poison\", \"target_id\": 1, \"reason\": \"...\"}"
        )
        return "\n".join(base)


    # ============================
    # === Memory Logic ===
    # ============================

    # 2. 修改 observe 方法：解决 "[user]" 问题
    def observe(self, public_board: List[Dict[str, Any]], time_phase: TimePhase) -> None:
        self.time_phase = time_phase
        self.game_memory.clear() # 保持清空，依靠外部传入全量/窗口历史

        for item in public_board:
            speaker = item["speaker_id"]
            content = str(item["content"])
            
            # 身份标签构建
            if speaker == 0:
                role_label = "【系统】"
                role_name = "SYSTEM"
            else:
                role_label = f"【Player {speaker}】"
                role_name = f"Player {speaker}"

            # 【修复关键】将身份强行写入 content，这样无论模型怎么把 role 映射，
            # 只要看到 content 就能知道是谁说的。
            final_content = f"{role_label}: {content}"

            # 私有逻辑分析 (System 消息处理)
            if speaker == 0:
                self._analyze_system_msg(content)
            else:
                self._analyze_player_msg(speaker, content)

            base_msg = BaseMessage(
                role_name=role_name,
                role_type=RoleType.USER, 
                meta_dict={"phase": time_phase.name},
                content=final_content # 使用带标签的内容
            )

            record = MemoryRecord(
                message=base_msg,
                role_at_backend=OpenAIBackendRole.USER
            )
            self.game_memory.write_record(record)

    def _analyze_system_msg(self, text: str):
        if "死亡" in text or "处决" in text or "出局" in text:
            pids = re.findall(r"Player\s*(\d+)", text)
            for pid_str in pids:
                self.private_memory.mark_dead(int(pid_str))

    def _analyze_player_msg(self, speaker_id: int, text: str):
        if "查杀" in text and "Player" in text:
             match = re.search(r"Player\s*(\d+)", text)
             if match:
                 target = int(match.group(1))
                 self.private_memory.mark_wolf(target, reason=f"Player {speaker_id} 报查杀")

    # 3. 修改 _build_observation_prompt：展示 private events
    def _build_observation_prompt(self) -> str:
        obs_lines: List[str] = []
        
        # A. 存活名单
        alive_str = ", ".join(map(str, self.private_memory.alive_players))
        obs_lines.append(f"=== 当前存活: [{alive_str}] ===")

        # B. 【新增】私有记忆/状态栏 (这是解决“女巫忘了自己没药”的关键)
        if self.private_memory.events or self.role == Role.WITCH:
            obs_lines.append("\n=== 🔒 私有记忆与状态 (My Secret Log) ===")
            
            # 显示状态 (主要针对女巫)
            if self.role == Role.WITCH:
                h_status = "已用" if self.private_memory.status["heal_used"] else "可用"
                p_status = "已用" if self.private_memory.status["poison_used"] else "可用"
                obs_lines.append(f"[状态] 解药: {h_status} | 毒药: {p_status}")

            # 显示历史事件
            for idx, evt in enumerate(self.private_memory.events, 1):
                obs_lines.append(f"{idx}. {evt}")

        # C. 公共讨论
        messages, _ = self.game_memory.get_context()
        if messages:
            obs_lines.append("\n=== 📢 公共讨论记录 (Public Chat) ===")
            for msg in messages:
                # 这里的 msg.content 已经是我们刚才加了【Player X】前缀的了
                # 所以直接显示即可，不用再拼 role_name，防止双重显示
                content = msg.get('content', '') if isinstance(msg, dict) else msg.content
                obs_lines.append(content)
        else:
            obs_lines.append("\n=== 📢 公共讨论记录 ===\n(暂无)")

        # D. 怀疑列表
        if self.private_memory.suspects:
            obs_lines.append("\n=== 📓 嫌疑人笔记 ===")
            for pid, tag in self.private_memory.suspects.items():
                obs_lines.append(f"- Player {pid}: {tag}")

        return "\n".join(obs_lines)

    # 【新增】供 Manager 调用的接口
    def add_private_event(self, text: str):
        self.private_memory.add_event(text)
        
    def update_witch_status(self, heal_used: bool = None, poison_used: bool = None):
        if heal_used is not None:
            self.private_memory.status["heal_used"] = heal_used
        if poison_used is not None:
            self.private_memory.status["poison_used"] = poison_used

    # =========================
    # === Task 1: ReAct 循环 ===
    # =========================
    # (next_day_action, next_night_action, next_night_gesture 保持不变，请保留原文件内容)
    # 记得保留之前添加的 self.agent.reset() !
    
    def next_day_action(self, action_mode: str = "speak") -> Tuple[str, DayAction]:
        self.agent.reset()      
        observation = self._build_observation_prompt()
        
        # ======== STUDENT TODO: Task 1 ========
        # 统计发言人数 (简单逻辑)
        messages, _ = self.game_memory.get_context()
        spoken_count = 0
        if messages:
            for m in messages:
                # 兼容 dict 和 object
                role = m.get('role', '') if isinstance(m, dict) else m.role_name
                if "Player" in str(role):
                    spoken_count += 1

        if action_mode == "speak":
            instruction = (
                f"当前已有 {spoken_count} 人发言。\n"
                "任务：进行发言。请点评前置位玩家，或陈述逻辑。\n"
                "JSON: {\"type\": \"speak\", \"content\": \"你的发言\", \"target_id\": null}"
            )
        elif action_mode == "vote":
            instruction = (
                "任务：投票。\n"
                "JSON: {\"type\": \"vote\", \"target_id\": 目标ID}"
            )
        else:
            instruction = "请行动。"

        user_prompt = (
            f"{instruction}\n\n"
            f"{observation}\n\n"
            "请回复 <think>...</think> 和 <action>...</action>。"
        )

        response = self.agent.step(user_prompt)
        content = response.msgs[0].content
        think_text, action_dict = parse_think_and_action(content)
        
        # ======== END STUDENT TODO ========
        if not action_dict:
            if action_mode == "vote":
                action_dict = {"type": "vote", "target_id": None}
            else:
                action_dict = {"type": "speak", "content": "（沉思中...）"}

        return think_text, {
            "type": action_dict.get("type", "speak"),
            "content": str(action_dict.get("content", "")),
            "target_id": action_dict.get("target_id"),
        }

    def next_night_action(self) -> Tuple[str, NightAction]:
        self.agent.reset() # 关键
        
        observation = self._build_observation_prompt()
        instruction = "现在是黑夜。"
        if self.role == Role.SEER:
            instruction += "请查验 (verify)。"
        elif self.role == Role.WITCH:
            instruction += "请用药 (heal/poison/none)。"
        elif self.role == Role.WEREWOLF:
            instruction += "请建议刀人 (kill)。"
        else:
            instruction += "村民请睡觉 (none)。"

        user_prompt = (
            f"{instruction}\n{observation}\n"
            "请回复 <think>...</think> 和 <action>...</action>。"
        )

        response = self.agent.step(user_prompt)
        content = response.msgs[0].content
        think_text, action_dict = parse_think_and_action(content)
        
        return think_text, {
            "type": action_dict.get("type", "none"),
            "target_id": action_dict.get("target_id"),
            "reason": str(action_dict.get("reason", ""))
        }

    def next_night_gesture(self) -> Gesture:
        if self.role != Role.WEREWOLF:
            return {"gesture": "kill", "target": 1, "reason": "Error"}

        self.agent.reset() # 保持 Reset
        observation = self._build_observation_prompt()
        
        # 【修复】统一 Prompt 格式，要求使用 standard key "target_id"
        user_prompt = (
            "【狼人频道】请输出你想刀的目标。\n"
            "JSON: {\"type\": \"kill\", \"target_id\": ID, \"reason\": \"...\"}\n"
            f"{observation}"
        )

        response = self.agent.step(user_prompt)
        content = response.msgs[0].content
        _, action_dict = parse_think_and_action(content)
        
        # 【修复】双重保险获取 ID
        # Agent 可能会根据 System Prompt 输出 target_id，也可能根据旧习惯输出 target
        raw_target = action_dict.get("target_id") or action_dict.get("target")
        
        # 转换并验证
        final_target = 1
        if raw_target is not None:
            try:
                final_target = int(raw_target)
            except:
                final_target = 1
        
        # 返回给 consensus.py 时，必须使用它要求的 "target" 键
        return {
            "gesture": "kill",
            "target": final_target, 
            "reason": str(action_dict.get("reason", "无"))
        }