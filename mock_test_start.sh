# zsh / bash
export OPENAI_API_KEY=""
export OPENAI_API_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"  # 或你的代理地址
export MODEL_TYPE="qwen3-max"
export GAME_SEED=42

export PYTHONPATH=$PYTHONPATH:.
python ./test/mock_test.py