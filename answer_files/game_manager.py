"""
Fudan University - CS50020.01 Artificial Intelligence
Project 3: Multi-Agent Werewolf Simulation (CAMEL-based)

File: game_manager.py

Author: DISC Lab
Year: 2025

GameManager for a simplified 8-player Werewolf game.
"""

from __future__ import annotations

import random
import json
from typing import Dict, List, Tuple, Any

from camel_agent import CamelWerewolfAgent
from consensus import run_werewolf_consensus
from utils.werewolf_types import Role, TimePhase, PlayerState


class GameManager:
    def __init__(self, seed: int = 42, log_path: str = "game_log.txt") -> None:
        random.seed(seed)
        self.log_path = log_path
        self.log_lines: List[str] = []

        # --- 配置玩家与身份 ---
        # 玩家编号 1 ~ 8
        self.player_ids = [1, 2, 3, 4, 5, 6, 7, 8]

        # 2 狼 + 1 预言家 + 1 女巫 + 4 村民
        role_list = (
            [Role.WEREWOLF] * 2
            + [Role.SEER]
            + [Role.WITCH]
            + [Role.VILLAGER] * 4
        )
        random.shuffle(role_list)

        self.roles: Dict[int, Role] = {
            pid: role_list[i] for i, pid in enumerate(self.player_ids)
        }

        self.states: Dict[int, PlayerState] = {
            pid: PlayerState.ALIVE for pid in self.player_ids
        }

        self.agents: Dict[int, CamelWerewolfAgent] = {}
        self._init_agents()

        # Witch 技能是否已用
        self.witch_heal_used: bool = False
        self.witch_poison_used: bool = False

        # 方便查询角色id
        self.wolf_ids = [pid for pid, r in self.roles.items() if r == Role.WEREWOLF]
        
        # 鲁棒性处理：万一随机随没了（极小概率），这里做个防御
        try:
            self.seer_id = next(pid for pid, r in self.roles.items() if r == Role.SEER)
        except StopIteration:
            self.seer_id = -1
            
        try:
            self.witch_id = next(pid for pid, r in self.roles.items() if r == Role.WITCH)
        except StopIteration:
            self.witch_id = -1

        # Seer 等人的“私人系统消息”（例如查验结果）
        self.private_messages: Dict[int, List[str]] = {
            pid: [] for pid in self.player_ids
        }
        
        # 【修改】不再只存 last_day，而是存全量历史
        self.chat_history: List[Dict] = []

        # 记录上一天的公共讨论板（供夜晚观察用）
        self.last_day_board: List[Dict] = []

        # === [新增] 前端交互状态 ===
        self.phase = TimePhase.NIGHT # 初始相位
        self.round = 1               # 初始轮次
        
        # 暂存当前阶段的结构化日志（供前端 Timeline 渲染）
        # 每次进入新的 Night 或 Day 会清空，只保留“当下”
        self.current_phase_logs: List[Dict] = []
        
        # 暂存夜晚结算数据，以便传递给白天
        self.current_night_victims: List[int] = []
        self.current_night_report: List[Dict] = []

    # -------------------------
    # 初始化 Agent
    # -------------------------
    def _init_agents(self) -> None:
        # 定义一些性格模板
        personas = [
            "激进派（Aggressive）：喜欢带节奏，只要有一点怀疑就死咬不放。",
            "逻辑流（Logical）：只相信事实和证据，发言条理清晰，不喜欢情绪化。",
            "直觉派（Intuitive）：主要靠直觉，经常说“我看他不做好”。",
            "老好人（Passive）：谁都想保，谁都不想得罪。",
            "混乱邪恶（Chaos）：喜欢把水搅浑，发布虚假信息（如果是狼）或假跳神职（如果是民）或不按套路出牌（如果是预言家或者女巫）。"
        ]
        
        for i, pid in enumerate(self.player_ids):
            role = self.roles[pid]
            if role == Role.WEREWOLF:
                teammates = [wid for wid in self.player_ids
                             if self.roles[wid] == Role.WEREWOLF and wid != pid]
            else:
                teammates = None
            
            # 随机分配一个性格
            persona = personas[random.randint(0, len(personas)-1)]
            
            self.agents[pid] = CamelWerewolfAgent(
                player_id=pid,
                role=role,
                teammates=teammates,
                persona=persona
            )

    # -------------------------
    # 日志工具
    # -------------------------
    def log(self, text: str) -> None:
        """记录纯文本日志 (System Log)"""
        self.log_lines.append(text)
        print(text)

    def write_log(self) -> None:
        with open(self.log_path, "w", encoding="utf-8") as f:
            for line in self.log_lines:
                f.write(line + "\n")

    def add_structured_log(self, sub_phase: str, pid: int, think: str, action: Dict, obs: str = "") -> None:
        """
        [新增] 记录结构化日志，供前端 Inspector 回放思维链。
        :param sub_phase: 子阶段名称 (e.g. "预言家行动", "投票")
        :param pid: 玩家 ID (0 表示系统或狼人集体)
        :param think: 思考过程
        :param action: 最终动作 JSON
        :param obs: 当时的观察 (Prompt) 快照
        """
        role_val = self.roles[pid].value if pid in self.roles else "System"
        self.current_phase_logs.append({
            "sub_phase": sub_phase,
            "pid": pid,
            "role": role_val,
            "think": think,
            "action": action,
            "observation": obs
        })

    # 【新增】辅助函数：获取 Agent 的全视角（System + Obs）
    # 【修改】辅助函数：支持传入 instruction
    def _capture_agent_view(self, agent: CamelWerewolfAgent, instruction: str = "") -> str:
        """
        拼接 System Prompt + Instruction + Current Observation，用于前端完整回放。
        """
        obs = agent._build_observation_prompt()
        return (
            f"=== 【SYSTEM PROMPT (固有设定)】 ===\n"
            f"{agent.system_prompt_str}\n\n"
            f"=== 【INSTRUCTION (当前指令)】 ===\n"
            f"{instruction}\n\n"  # 这里把指令显式加上
            f"=== 【CURRENT OBSERVATION (当前视野)】 ===\n"
            f"{obs}"
        )

    # -------------------------
    # 工具函数
    # -------------------------
    def get_alive_players(self) -> List[int]:
        return [pid for pid in self.player_ids if self.states[pid] == PlayerState.ALIVE]

    def count_alive_by_role(self, role: Role) -> int:
        return sum(
            1
            for pid in self.player_ids
            if self.states[pid] == PlayerState.ALIVE and self.roles[pid] == role
        )

    def check_game_over(self) -> Tuple[bool, str]:
        alive_wolves = self.count_alive_by_role(Role.WEREWOLF)
        alive_nonwolves = len(self.get_alive_players()) - alive_wolves

        if alive_wolves == 0:
            return True, "Good side wins! All werewolves are dead."
        if alive_wolves >= alive_nonwolves and alive_wolves > 0:
            return True, "Werewolves win! They are at least as many as non-wolves."
        return False, ""

    # === [新增] 类型安全辅助函数 ===
    def _safe_get_target(self, action: Dict) -> Optional[int]:
        """防止 LLM 输出字符串类型的 ID (e.g. "3" -> 3)"""
        val = action.get("target_id")
        if val is None:
            return None
        try:
            return int(val)
        except (ValueError, TypeError):
            return None
    # -------------------------
    # 夜晚阶段
    # -------------------------
    def night_phase(self, round_id: int) -> Tuple[List[int], List[Dict]]:
        self.current_phase_logs = [] 
        self.log(f"=== Night {round_id} ===")
        alive_players = self.get_alive_players()
        night_victims: List[int] = []
        night_report_board: List[Dict] = []

        # 1) 预言家查验
        if self.seer_id in alive_players:
            seer = self.agents[self.seer_id]
            # 【修改】传入全量历史
            seer.observe(self.chat_history, TimePhase.NIGHT)
            
            instruction = f"Night {round_id}: 请查验 (verify)。"
            full_view = self._capture_agent_view(seer, instruction)
            think, action = seer.next_night_action()
            
            target = self._safe_get_target(action)
            feedback = "无有效操作"
            if target in alive_players:
                real_role = self.roles[target]
                is_wolf = (real_role == Role.WEREWOLF)
                result_str = "狼人" if is_wolf else "好人"
                
                res_text = f"第 {round_id} 夜查验: Player {target} 是 {result_str}"
                self.log(f"[Seer] {res_text}")
                feedback = res_text
                
                # 【关键修复】写入预言家永久记忆
                seer.add_private_event(res_text)
            
            action["__feedback__"] = feedback
            self.add_structured_log("预言家行动", self.seer_id, think, action, full_view)

        # 2) 狼人共识
        alive_wolves = [pid for pid in alive_players if self.roles[pid] == Role.WEREWOLF]
        wolf_target = None

        if alive_wolves:
            active_wolf_agents = [self.agents[pid] for pid in alive_wolves]
            
            # 这里不需要再单独 observe 了，consensus 内部会处理 observe
            # 但为了保证第一轮视野正确，可以保留一次初始化
            for w in active_wolf_agents:
                w.observe(self.chat_history, TimePhase.NIGHT)

            leader_wolf = active_wolf_agents[0]
            instruction = "【狼人频道】请输出你想刀的目标..."
            full_view = self._capture_agent_view(leader_wolf, instruction)
            
            # 【修改】接收 3 个返回值
            target, gestures, discussion_log = run_werewolf_consensus(active_wolf_agents, max_rounds=3)
            wolf_target = target
            
            # --- 格式化讨论过程，供前端显示 ---
            # 我们把 discussion_log 转成一段可读的文本
            discussion_text_lines = []
            for item in discussion_log:
                if item['speaker_id'] == 0:
                    discussion_text_lines.append(f"【系统】{item['content']}")
                else:
                    discussion_text_lines.append(f"🐺 Wolf {item['speaker_id']}: {item['content']}")
            
            formatted_discussion = "\n".join(discussion_text_lines)
            
            # 记录日志
            # 我们把“协商过程”放在 `think` 字段里显示，因为这本质上是狼队的“集体思考”
            self.add_structured_log(
                "狼人共识", 
                0, 
                f"=== 🐺 狼队加密频道 ===\n{formatted_discussion}", # 这里显示对话流
                {
                    "type": "consensus", 
                    "target": target, 
                    "final_gestures": gestures,
                    "__feedback__": f"最终锁定: Player {target}"
                },
                full_view
            )
            self.log(f"[Werewolf Consensus] Target: {wolf_target}")

        # 3) 女巫决策
        heal_target = None
        poison_target = None

        if self.witch_id in alive_players:
            witch = self.agents[self.witch_id]
            # 构建女巫专属视野 (全量历史 + 今夜刀口)
            witch_view = list(self.chat_history)
            if wolf_target in alive_players:
                witch_view.append(
                    {"speaker_id": 0, "content": f"系统（仅女巫可见）：今夜狼人袭击了 Player {wolf_target}。"}
                )
            
            witch.observe(witch_view, TimePhase.NIGHT)
            
            instruction = f"Night {round_id}: 请用药。你当前状态: 解药[{'已用' if self.witch_heal_used else '可用'}], 毒药[{'已用' if self.witch_poison_used else '可用'}]"
            full_view = self._capture_agent_view(witch, instruction)
            think, action = witch.next_night_action()
            
            atype = action.get("type", "none")
            atarget = self._safe_get_target(action)
            feedback = "放弃行动"
            
            # ======== STUDENT TODO: Task 2 女巫技能结算逻辑 ========
            if atype == "heal" and not self.witch_heal_used:
                if wolf_target is not None:
                     heal_target = wolf_target # 女巫只能救被刀的人
                     self.witch_heal_used = True
                     feedback = f"使用解药救活 Player {heal_target}"
                     self.log(f"[Witch] heals {heal_target}")
                     # 【关键修复】写入记忆和状态
                     witch.add_private_event(f"第 {round_id} 夜: 使用解药救了 Player {heal_target}")
                     witch.update_witch_status(heal_used=True)
                else:
                     feedback = "今夜无人被刀，无法使用解药"

            elif atype == "poison" and not self.witch_poison_used:
                poison_target = atarget
                self.witch_poison_used = True
                feedback = f"使用毒药毒死 Player {poison_target}"
                self.log(f"[Witch] poisons {poison_target}")
                # 【关键修复】
                witch.add_private_event(f"第 {round_id} 夜: 使用毒药毒死 Player {poison_target}")
                witch.update_witch_status(poison_used=True)
            
            # ======== END STUDENT TODO ========
            
            elif atype == "none" and wolf_target is not None:
                 # 见死不救也要记下来，否则她会以为空刀
                 witch.add_private_event(f"第 {round_id} 夜: 狼人刀 Player {wolf_target}，你选择不救")

            action["__feedback__"] = feedback
            self.add_structured_log("女巫行动", self.witch_id, think, action, full_view)

        # 4) 结算死亡 (保持不变)
        if wolf_target in alive_players:
            if heal_target == wolf_target:
                self.log(f"[Night Result] Player {wolf_target} healed.")
            else:
                night_victims.append(wolf_target)
        if poison_target in alive_players:
            night_victims.append(poison_target)

        night_victims = [pid for pid in set(night_victims) if self.states[pid] == PlayerState.ALIVE]
        for pid in night_victims:
            self.states[pid] = PlayerState.DEAD
            # Clear private memory
            for agent in self.agents.values():
                agent.private_memory.mark_dead(pid)

        if not night_victims:
            night_report_board.append({"speaker_id": 0, "content": "系统公告：昨夜平安夜。"})
        else:
            v_str = ", ".join(map(str, night_victims))
            night_report_board.append({"speaker_id": 0, "content": f"系统公告：昨夜死亡玩家：{v_str}。"})

        return night_victims, night_report_board

    # -------------------------
    # 白天阶段
    # -------------------------
    def day_phase(self, round_id: int, night_victims: List[int], night_report_board: List[Dict]) -> None:
        """
        执行白天流程：
        1. 整合昨夜公告到全量历史
        2. 死亡玩家发表遗言
        3. 存活玩家轮流发言
        4. 投票环节（过程隐秘，结果公示）
        5. 处决结算
        """
        # [前端] 清空上一阶段的详细日志，只关注当下
        self.current_phase_logs = [] 
        self.log(f"=== Day {round_id} ===")
        
        # 0) 【关键修改】将昨夜的系统公告（平安夜/死人）同步到全量历史
        self.chat_history.extend(night_report_board)

        # 1) 遗言 (Last Words)
        for pid in night_victims:
            if pid not in self.player_ids: continue
            
            agent = self.agents[pid]
            # 给死者构造上下文：全量历史 + 系统提示
            dead_view = list(self.chat_history) + [
                {"speaker_id": 0, "content": "系统：你已经死亡，请发表遗言。"}
            ]
            agent.observe(dead_view, TimePhase.DAY)
            
            # 手动构建指令
            instruction = "任务：发表遗言。"
            full_view = self._capture_agent_view(agent, instruction)
            
            think, action = agent.next_day_action()
            self.add_structured_log("发表遗言", pid, think, action, full_view)
            
            content = action.get("content", "...")
            self.log(f"[Last Words] Player {pid}: {content}")
            
            # 【关键修改】遗言存入全量历史
            self.chat_history.append({"speaker_id": pid, "content": f"[遗言] {content}"})

        # 2) 存活玩家发言 (Discussion)
        alive_players = self.get_alive_players()
        
        # 发布发言开始公告
        start_speak_msg = {
            "speaker_id": 0,
            "content": f"系统公告：存活玩家{alive_players}。现在按顺序发言，请勿投票。"
        }
        self.chat_history.append(start_speak_msg)

        for i, pid in enumerate(alive_players):
            agent = self.agents[pid]
            
            # 注入私信 (比如昨晚系统回溯的“你救了人”等信息)
            # 这里作为当轮临时的 prompt 补充，不一定要存入 chat_history
            personal_view = list(self.chat_history)
            for msg in self.private_messages.get(pid, []):
                personal_view.append({"speaker_id": 0, "content": msg})
            self.private_messages[pid] = [] # 清空已读

            agent.observe(personal_view, TimePhase.DAY)
            
            # 构建动态指令
            instruction = f"当前已有 {i} 人发言。任务：进行发言 (speak)。"
            full_view = self._capture_agent_view(agent, instruction)
            
            think, action = agent.next_day_action(action_mode="speak")
            self.add_structured_log("轮流发言", pid, think, action, full_view)
            
            content = action.get("content", "...")
            self.log(f"[Speak] Player {pid}: {content}")
            
            # 【关键修改】发言存入全量历史
            self.chat_history.append({"speaker_id": pid, "content": content})

        # 3) 投票环节 (Voting) - 过程隐秘，结果公开
        self.log("--- Voting Phase ---")
        
        # 发布投票开始公告
        vote_start_msg = {
            "speaker_id": 0,
            "content": f"系统公告：发言结束，开始投票。合法目标：{alive_players}。"
        }
        self.chat_history.append(vote_start_msg)

        votes = {}
        vote_details_log = [] # 暂存每一票的详情，用于最后公示

        for pid in alive_players:
            agent = self.agents[pid]
            # 让 Agent 看到最新的全量历史（包含刚才所有人的发言）
            agent.observe(self.chat_history, TimePhase.DAY) 
            
            instruction = "任务：投票 (vote)。请选择目标 ID (只能选活着的人)。"
            full_view = self._capture_agent_view(agent, instruction)
            
            think, action = agent.next_day_action(action_mode="vote")
            
            target = self._safe_get_target(action)
            
            # 记录票型
            vote_info = "弃票/无效"
            if isinstance(target, int) and target in alive_players:
                votes[target] = votes.get(target, 0) + 1
                vote_info = f"投给 Player {target}"
            else:
                self.log(f"[System] Player {pid} voted invalid: {target}")
                vote_info = f"弃票 (Target: {target})"
            
            # 存入暂存列表，不直接写入 history
            vote_details_log.append(f"Player {pid} -> {vote_info}")
            
            # 给前端日志一个反馈
            action["__feedback__"] = vote_info
            self.add_structured_log("投票", pid, think, action, full_view)
            self.log(f"[Vote] Player {pid}: {vote_info}")

        # --- 投票结束，生成公示 ---
        vote_summary_str = "；".join(vote_details_log)
        public_vote_msg = {
            "speaker_id": 0, 
            "content": f"系统公告：投票结果公示：\n{vote_summary_str}。"
        }
        # 【关键修改】将公示结果写入全量历史
        self.chat_history.append(public_vote_msg)

        # 4) 结算投票 (Settlement)
        executed_name = "无"
        if not votes:
            self.log("[Voting] No valid votes. Peace day.")
            result_msg = {"speaker_id": 0, "content": "系统公告：平票或无人投票，无人出局。"}
            self.chat_history.append(result_msg)
        else:
            max_votes = max(votes.values())
            candidates = [pid for pid, v in votes.items() if v == max_votes]
            
            # 平票处理（简化为随机）
            if len(candidates) > 1:
                executed = random.choice(candidates)
                reason = "（平票随机）"
            else:
                executed = candidates[0]
                reason = ""
            
            self.states[executed] = PlayerState.DEAD
            executed_name = f"Player {executed}"
            
            # 更新所有人的私有记忆（标记死亡）
            for agent in self.agents.values():
                agent.private_memory.mark_dead(executed)

            self.log(f"[Voting Result] {executed_name} executed.")
            
            # 【关键修改】处决结果写入全量历史
            result_msg = {
                "speaker_id": 0, 
                "content": f"系统公告：决议生效{reason}，{executed_name} 被处决。"
            }
            self.chat_history.append(result_msg)

    # -------------------------
    # 主循环 (Batch Mode)
    # -------------------------
    def run_game(self, max_rounds: int = 5) -> None:
        """
        一次性跑完整个游戏 (Command Line Usage)
        """
        self.round = 1
        while self.round <= max_rounds:
            night_victims, night_report = self.night_phase(self.round)
            if self.check_game_over()[0]: break
            
            self.day_phase(self.round, night_victims, night_report)
            if self.check_game_over()[0]: break
            
            self.round += 1
        
        _, msg = self.check_game_over()
        self.log(f"Game End: {msg}")
        self.write_log()

    # -------------------------
    # 单步接口 (Streamlit Mode)
    # -------------------------
    # -------------------------
    # 单步接口 (Streamlit Mode)
    # -------------------------
    def step_phase(self) -> str:
        """
        执行当前 Phase 的逻辑，并自动切换到下一 Phase。
        返回执行结果的摘要字符串。
        """
        if self.phase == TimePhase.NIGHT:
            # 执行黑夜
            victims, report = self.night_phase(self.round)
            
            # 暂存数据传给白天
            self.current_night_victims = victims
            self.current_night_report = report
            
            # 检查游戏结束
            over, msg = self.check_game_over()
            if over:
                # 【新增】写入结构化日志，确保前端能看到最后一条记录
                self.add_structured_log("游戏结束", 0, "裁判判定", {"result": msg, "winner": "Good" if "Good" in msg else "Wolf"}, "Game Over Triggered")
                return f"Game Over: {msg}"
            
            # 状态流转 -> DAY
            self.phase = TimePhase.DAY
            return f"Night {self.round} 完成。死亡: {victims}"
            
        elif self.phase == TimePhase.DAY:
            # 执行白天 (使用之前暂存的黑夜数据)
            self.day_phase(
                self.round, 
                self.current_night_victims, 
                self.current_night_report
            )
            
            # 检查游戏结束
            over, msg = self.check_game_over()
            if over:
                # 【新增】写入结构化日志
                self.add_structured_log("游戏结束", 0, "裁判判定", {"result": msg, "winner": "Good" if "Good" in msg else "Wolf"}, "Game Over Triggered")
                return f"Game Over: {msg}"
            
            # 状态流转 -> NIGHT (下一轮)
            self.phase = TimePhase.NIGHT
            self.round += 1
            return f"Day {self.round - 1} 完成。"
            
        return "Unknown Phase"