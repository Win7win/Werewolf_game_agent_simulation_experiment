import streamlit as st
import pandas as pd
import json
import time
import os

from utils.werewolf_types import Role, TimePhase, PlayerState
from game_manager import GameManager

# ==========================================
# 1. 页面基本配置与 CSS 样式 (Fix: 字体颜色与死亡样式)
# ==========================================
st.set_page_config(
    page_title="🐺 Werewolf MAS Inspector",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    /* 全局标题样式 */
    .main-title { font-size: 2.5rem; color: #1E88E5; font-weight: 700; margin-bottom: 0px; }
    .sub-header { font-size: 1.5rem; color: #e0e0e0; border-bottom: 2px solid #555; padding-bottom: 5px; margin-top: 20px; }

    /* 玩家卡片 (Player Card) - 修复字体颜色 */
    .player-card {
        background-color: #ffffff;
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 15px;
        text-align: center;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        transition: transform 0.2s;
        min-height: 140px;
        
        /* 强制卡片内字体为黑色，防止在暗色模式下看不清 */
        color: #000000 !important; 
    }
    
    .player-card h4 {
        color: #000000 !important;
        margin: 0;
        padding-bottom: 5px;
    }
    
    .player-card:hover { transform: translateY(-2px); box-shadow: 0 4px 8px rgba(0,0,0,0.1); }
    
    /* 存活状态指示条 & 背景样式 */
    .status-alive { 
        border-top: 5px solid #4CAF50; /* 绿色顶部 */
    }
    
    /* 死亡状态：明显的灰色背景 + 透明度，一看就知道挂了 */
    .status-dead { 
        border-top: 5px solid #9E9E9E; /* 灰色顶部 */
        background-color: #dcdcdc;     /* 卡片变灰 */
        opacity: 0.6;                  /* 整体半透明 */
        filter: grayscale(100%);       /* 灰度滤镜 */
    }
    
    /* 身份徽章 */
    .badge {
        display: inline-block; padding: 4px 10px; border-radius: 12px;
        color: white; font-size: 0.85rem; font-weight: bold; margin: 8px 0;
    }
    .badge-wolf { background-color: #D32F2F; }    /* 红 */
    .badge-good { background-color: #388E3C; }    /* 绿 */
    .badge-god  { background-color: #7B1FA2; }    /* 紫 */
    .badge-unknown { background-color: #757575; } /* 灰 */

    /* 思考与行动气泡 */
    .bubble-think {
        background-color: #E3F2FD; border-left: 4px solid #2196F3;
        padding: 10px 15px; border-radius: 0 8px 8px 0;
        font-family: 'Georgia', serif; font-style: italic; color: #0D47A1;
        margin-bottom: 8px;
    }
    .bubble-action {
        background-color: #FFF3E0; border-left: 4px solid #FF9800;
        padding: 10px 15px; border-radius: 0 8px 8px 0;
        font-family: 'Courier New', monospace; color: #E65100;
        font-weight: bold;
    }
    
    /* 阶段指示器 */
    .phase-tag { font-size: 1.2rem; font-weight: bold; padding: 5px 10px; border-radius: 4px; color: white; }
    .phase-night { background-color: #2c3e50; }
    .phase-day { background-color: #f39c12; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 2. 辅助数据结构
# ==========================================
# 建立映射，不要直接显示 1,2,3
ROLE_MAP = {
    Role.WEREWOLF: "🐺 狼人",
    Role.VILLAGER: "👤 村民",
    Role.SEER: "🔮 预言家",
    Role.WITCH: "🧪 女巫"
}

# ==========================================
# 3. 状态管理
# ==========================================
if "game_manager" not in st.session_state:
    st.session_state.game_manager = GameManager(seed=os.getenv("GAME_SEED"))
    st.session_state.game_manager.phase = TimePhase.NIGHT 
    st.session_state.game_manager.round = 1

manager = st.session_state.game_manager

# ==========================================
# 4. 侧边栏：控制台
# ==========================================
with st.sidebar:
    st.title("🎮 控制台")
    
    current_phase = manager.phase.name
    phase_emoji = "🌙" if manager.phase == TimePhase.NIGHT else "☀️"
    phase_class = "phase-night" if manager.phase == TimePhase.NIGHT else "phase-day"
    
    st.markdown(f"""
    <div style='text-align: center; margin-bottom: 20px;'>
        <h2 style='margin:0'>Round {manager.round}</h2>
        <span class='phase-tag {phase_class}'>{phase_emoji} {current_phase}</span>
    </div>
    """, unsafe_allow_html=True)
    
    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        step_label = "▶ 执行黑夜" if manager.phase == TimePhase.NIGHT else "▶ 执行白天"
        if st.button(step_label, type="primary", use_container_width=True):
            with st.spinner(f"正在模拟 {current_phase} 阶段..."):
                try:
                    msg = manager.step_phase()
                    st.success(f"执行完成: {msg}")
                    time.sleep(0.5) 
                    st.rerun()
                except Exception as e:
                    st.error(f"出错: {e}")
                    st.exception(e)

    with col_btn2:
        if st.button("🔄 重置游戏", use_container_width=True):
            st.session_state.game_manager = GameManager()
            st.rerun()

    st.divider()
    
    # 上帝模式默认开启
    show_roles = st.toggle("🕵️ 上帝模式 (显示身份)", value=True)
    
    st.subheader("📊 存活统计")
    alive_pids = manager.get_alive_players()
    if show_roles:
        # 使用中文名统计
        roles = [ROLE_MAP.get(manager.roles[pid], str(manager.roles[pid])) for pid in alive_pids]
        st.write(pd.Series(roles).value_counts())
    else:
        st.metric("存活人数", f"{len(alive_pids)} / 8")

# ==========================================
# 5. 主界面
# ==========================================
# === 游戏结束检测与展示 ===
is_game_over, game_msg = manager.check_game_over()
if is_game_over:
    if "Good side wins" in game_msg:
        st.balloons() # 放气球
        st.success(f"🎉 游戏结束！好人阵营胜利！\n\n{game_msg}")
    else:
        st.error(f"😈 游戏结束！狼人阵营胜利！\n\n{game_msg}")
        
st.markdown("<div class='main-title'>🐺 Werewolf MAS Inspector</div>", unsafe_allow_html=True)
st.caption("基于 CAMEL 多智能体框架的狼人杀可视化环境")

# --- Area 1: 玩家状态网格 ---
st.markdown("<div class='sub-header'>👥 玩家状态 (Players Status)</div>", unsafe_allow_html=True)

cols = st.columns(4)
for i, pid in enumerate(manager.player_ids):
    with cols[i % 4]:
        state = manager.states[pid]
        role = manager.roles[pid]
        agent = manager.agents[pid]
        
        # 判定状态
        is_dead = (state == PlayerState.DEAD)
        
        # 样式选择
        status_css = "status-dead" if is_dead else "status-alive"
        # 文字显示：如果是Dead，显式写“已阵亡”
        status_text = "💀 已阵亡 (DEAD)" if is_dead else "🟢 存活 (ALIVE)"
        
        # 判定身份显示内容
        if show_roles or is_dead: # 死人明牌
            # 使用字典映射获取中文名
            role_display = ROLE_MAP.get(role, str(role.value))
            
            if role == Role.WEREWOLF: badge_css = "badge-wolf"
            elif role == Role.VILLAGER: badge_css = "badge-good"
            else: badge_css = "badge-god"
        else:
            role_display = "未知"
            badge_css = "badge-unknown"

        # 渲染卡片
        # style='color: black' 双重保险
        st.markdown(f"""
        <div class='player-card {status_css}'>
            <h4>Player {pid}</h4>
            <span class='badge {badge_css}'>{role_display}</span>
            <div style='color: #333; font-weight: bold; font-size: 0.85rem; margin-top: 8px;'>
                {status_text}<br>
                <span style='font-weight: normal; font-style: italic; font-size: 0.75rem; color: #555;'>
                   {agent.persona.split('：')[0]}
                </span>
            </div>
        </div>
        """, unsafe_allow_html=True)

# --- Area 2: 决策链 ---
st.markdown(f"<div class='sub-header'>🧠 决策链回放 ({current_phase} Phase)</div>", unsafe_allow_html=True)

logs = manager.current_phase_logs

if not logs:
    st.info("👋 当前阶段尚未执行，请点击侧边栏按钮。")
else:
    for idx, log in enumerate(logs):
        pid = log["pid"]
        sub_phase = log["sub_phase"]
        think_text = log["think"]
        action_data = log["action"]
        
        # 日志标题里的身份也做汉化
        raw_role = log["role"] # 这里可能是 enum value (int) 或者 string
        # 尝试反查或者直接显示
        role_str = str(raw_role)
        # 如果能匹配到 Role Enum 的话更好，但在 log 里可能是存的 int。
        # 这里做个简单的处理
        
        if pid == 0:
            avatar = "🐺"
            title = f"【{sub_phase}】狼人阵营 (Wolves)"
        else:
            avatar = "👤"
            # 尝试在标题显示中文名
            curr_role = manager.roles[pid]
            role_cn = ROLE_MAP.get(curr_role, str(curr_role)) if show_roles else "???"
            title = f"【{sub_phase}】Player {pid} ({role_cn})"

        with st.expander(f"{avatar} {title}", expanded=True):
            c1, c2 = st.columns([7, 3])
            with c1:
                if think_text:
                    st.markdown("**💭 Inner Thought:**")
                    st.markdown(f"<div class='bubble-think'>{think_text}</div>", unsafe_allow_html=True)
                if action_data:
                    st.markdown("**🎬 Action:**")
                    st.code(json.dumps(action_data, ensure_ascii=False, indent=2), language="json")
            with c2:
                if log.get("observation"):
                    if st.checkbox("查看视野", key=f"obs_{idx}"):
                        st.text_area("Prompt Context", log["observation"], height=200)

# --- Area 3: 日志 ---
st.markdown("<div class='sub-header'>📜 全局文本日志</div>", unsafe_allow_html=True)
with st.container(height=300):
    if not manager.log_lines:
        st.text("(暂无日志)")
    else:
        st.text("\n".join(manager.log_lines))