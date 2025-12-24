# 🐺 Project 3: Building a Multi-Agent Werewolf Simulation

> **Fudan University - CS50020.01 Artificial Intelligence**
> **Topic**: Multi-Agent Systems (MAS), Role-Playing Agents, and Consensus Protocols
> **Framework**: [CAMEL-AI](https://www.camel-ai.org/)

## 📖 实验介绍 (Introduction)

在之前的实验中，我们学习了**单智能体（Single Agent）的构建和专家系统（RAG）的应用。本次实验我们将跨越到多智能体系统（Multi-Agent System, MAS）**。

我们将基于 CAMEL 框架，构建一个包含 8 个智能体（2狼、1预言家、1女巫、4村民）的狼人杀游戏环境。你的任务不是从零写代码，而是补全智能体决策、游戏规则结算以及多智能体协作的核心逻辑，让这个“AI 剧本杀”能够自动运转起来。

### 🎯 实验目标 (Learning Objectives)

1. **System-LLM Bridging (系统与模型对接)**: 掌握如何搭建“传统程序逻辑”与“大语言模型”之间的桥梁。包括如何将游戏状态（Game State）转化为提示词（Input），以及如何将模型的生成内容解析为可执行代码（Output）。
2. **Emergent Behavior Analysis (涌现行为分析)**: 在多智能体协作中，观察并分析不同的通信拓扑（并行 vs 串行）如何导致智能体产生“从众”、“跟票”或“死锁”等社会性行为。
3. **Environment Interaction (环境交互)**: 理解上帝视角（GameManager）如何作为规则的裁决者，维护系统的稳定性与状态流转。

---

## ⚙️ 环境准备 (Setup)

### 1. 安装依赖

确保你的 Python 版本 >= 3.8。在项目根目录下运行：

```bash
pip install camel-ai streamlit openai pandas

```

### 2. 配置 API Key

本项目依赖大语言模型（OpenAI 兼容模型）。你需要将 API Key 填入启动脚本中。

打开以下三个 `.sh` 脚本文件：

* `mock_test_start.sh`
* `llm_test_start.sh`
* `game_start.sh`

找到以下行，填入你的 Key：

```bash
export OPENAI_API_KEY="sk-xxxxxxxxxxxxxxxxxxxxxxxx"
export OPENAI_BASE_URL="https://api.openai.com/v1" # 阿里百炼平台为"https://dashscope.aliyuncs.com/compatible-mode/v1"

```

---

## 📝 任务指南 (Tasks)

本次实验经过精简设计，专注于 **AI Agent 的核心逻辑**。请在代码中搜索 `STUDENT TODO`，完成以下填空任务。

### 🧩 Task 1: 智能体指令控制 (Prompt Engineering)

* **目标**: 掌握如何通过自然语言指令（Instruction）控制 Agent 的行为模式。
* **文件**: `camel_agent.py`
* **函数**: `next_day_action`
* **任务描述**:
* 我们已经为你处理了 LLM 调用和 JSON 解析的底层代码。
* **你的任务**：根据 `action_mode` ("speak" 或 "vote")，补全 `instruction` 字符串。你需要用自然语言告诉 Agent：“现在是发言环节，请点评别人” 或者 “现在是投票环节，请输出目标ID”。


* **核心考点**:
* **Prompting**: 理解提示词如何作为“软代码”驱动智能体输出符合预期的结构化数据。



### ⚖️ Task 2: 女巫的抉择 (System-LLM Bridging)

* **目标**: 打通 **Game Logic (规则)** 与 **LLM (大脑)** 之间的桥梁，并实现记忆回写。
* **文件**: `game_manager.py`
* **函数**: `night_phase` (Witch Section)
* **任务描述**:
* 我们提供了“解药 (Heal)”和“放弃 (None)”的逻辑作为参考范例。
* **你的任务**：仿照参考代码，实现 **“毒药 (Poison)”** 的结算逻辑。你需要检查毒药状态 (`witch_poison_used`)，更新状态，并调用 `add_private_event` 写入记忆。


* **核心考点**:
* **Interface Design**: 理解如何将 LLM 的文本输出 (`{"type": "poison"}`) 转化为程序内部的状态变更。
* **Memory Persistence**: 体验“写入私有记忆”的重要性——如果不记下来，女巫第二天就会忘记自己昨晚毒了谁。



### 🤝 Task 3: 狼人共识协议 (Emergent Behavior Analysis)

* **目标**: 实现狼人阵营的协商机制，观察 **通信拓扑（Parallel vs. Sequential）** 对群体决策的影响。
* **文件**: `consensus.py`
* **函数**: `run_werewolf_consensus`
* **任务描述**:
* **Round 1 (并行/盲投)** 的逻辑已提供：模拟狼人背对背决策，互不可见。
* **你的任务**：实现 **Round 2+ (串行/协商)** 的逻辑。你需要构建一个包含“前置位队友刚刚的发言”的视野，并将其传递给后置位的狼人。


* **核心考点**:
* **Sequential Decision**: 观察链式发言如何打破死锁。
* **Conformity (从众现象)**: 观察后置位的狼人是否会因为看到队友改票，而放弃自己的初始主张，表现出“跟随”行为。



### ✨ Bonus Task: 提示词工程 (Optional)

* **目标**: 修改 `camel_agent.py` 中的 `ROLE_STRATEGIES`，优化村民或神职的发言逻辑（例如让村民学会分析票型，或让预言家更强势），提高好人胜率或增加角色趣味性。
---

## ✅ 评测与运行 (Testing & Running)

本次实验采用 **单元测试 (Mock)** + **实战演练 (Real LLM)** 双重验证模式。

### 1. 阶段一：逻辑自测 (Mock Test)

**在填完代码后，首先运行此脚本。**
它不消耗 Token，使用模拟数据快速检查你的代码逻辑（格式是否正确、变量是否更新、循环是否正常）。

```bash
bash mock_test_start.sh

```

* **预期结果**: 看到 `Task 1 Pass`, `Task 2 Pass`, `Task 3 Pass` 全绿通过。

### 2. 阶段二：实战调试 (Real LLM Debug)

逻辑跑通后，运行此脚本调用真实的 GPT 模型。
你可以看到 Agent 真实的思考过程（Think）和具体的 JSON 输出，观察女巫是否真的救了人，**以及狼人是否在第二轮协商中表现出了“因为队友改票，所以我也改票”的跟随行为**。

```bash
bash llm_test_start.sh

```

### 3. 阶段三：启动游戏 (Game Start)

一切就绪后，启动 Streamlit 可视化界面，观看完整的 AI 对战。

```bash
bash game_start.sh

```

* 打开浏览器访问显示的 URL。
* 点击侧边栏的 **▶ 执行黑夜/白天** 按钮推进游戏。
* 展开 **视野** 查看每个 Agent 接受的输入是否符合游戏规则。

---

## 📂 文件结构说明

```text
.
├── app.py               # Streamlit 前端主程序
├── game_manager.py      # [Task 2] 游戏核心逻辑控制
├── camel_agent.py       # [Task 1] 基于 CAMEL 的智能体实现
├── consensus.py         # [Task 3] 狼人协商算法
├── config.py            # 模型设置
├── werewolf_types.py    # 类型定义 (Enum, TypedDict)
├── mock_test.py         # 单元测试脚本 (Mock逻辑)
├── llm_test.py          # 实战调试脚本 (真实逻辑)
├── mock_test_start.sh   # 启动脚本：单元测试
├── llm_test_start.sh    # 启动脚本：实战调试
└── game_start.sh        # 启动脚本：运行游戏

```
