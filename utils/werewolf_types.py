"""
Fudan University - CS50020.01 Artificial Intelligence
Project 3: Multi-Agent Werewolf Simulation (CAMEL-based)

File: werewolf_types.py

Author: DISC Lab
Year: 2025

Basic type definitions for the Werewolf experiment.
"""

from __future__ import annotations

from enum import Enum, auto
from typing import Literal, TypedDict, Optional


class Role(Enum):
    VILLAGER = auto()
    SEER = auto()
    WITCH = auto()
    WEREWOLF = auto()


class TimePhase(Enum):
    DAY = auto()
    NIGHT = auto()


class PlayerState(Enum):
    ALIVE = auto()
    DEAD = auto()


class DayActionType(str, Enum):
    SPEAK = "speak"
    VOTE = "vote"


class NightActionType(str, Enum):
    KILL = "kill"     # 狼人刀人
    VERIFY = "verify" # 预言家查人
    HEAL = "heal"     # 女巫救人
    POISON = "poison" # 女巫毒人
    NONE = "none"     # 放弃行动


class DayAction(TypedDict):
    # 昼间行动（发言 / 投票）
    type: Literal["speak", "vote"]
    content: str
    target_id: Optional[int]


class NightAction(TypedDict):
    # 夜间实际行动（技能）
    type: Literal["kill", "verify", "heal", "poison", "none"]
    target_id: Optional[int]
    reason: str


class Gesture(TypedDict):
    # 夜晚狼人之间的“手势”协议
    gesture: Literal["kill"]
    target: int
    reason: str