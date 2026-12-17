#!/bin/bash
# 使用 Hugging Face API 正确下载 Qwen4 模型

MODEL_DIR="$HOME/.omlx/models/Qwen4-35B-A3B-8bit"
REPO_ID="mlx-community/Qwen4-35B-A3B-8bit"

echo "🚀 开始使用 Hugging Face API 下载 Qwen4 模型..."
echo "目录: $MODEL_DIR"

mkdir -p "$MODEL_DIR"
cd "$MODEL_DIR"

# 清理错误的文件
rm -f *.json *.safetensors 2>/dev/null

# 使用 huggingface-cli 下载
echo "📥 正在下载模型..."

# 尝试安装 hf-transfer 加速下载
pip3 install -q hf-transfer 2>/dev/null

# 设置镜像源
export HF_ENDPOINT=https://hf-mirror.com

# 下载模型文件
if command -v hf-transfer &> /dev/null; then
  echo "使用 hf-transfer 加速下载..."
  hf-transfer download $REPO_ID --local-dir .
else
  echo "使用 huggingface-cli 下载..."
  pip3 install -q huggingface_hub
  huggingface-cli download $REPO_ID --local-dir .
fi

echo ""
echo "=== 下载完成 ==="
ls -lh "$MODEL_DIR"

# 验证模型
echo ""
echo "🔍 验证模型..."
if [ -f "model-00012-of-00012.safetensors" ]; then
  size=$(stat -f%z "model-00012-of-00012.safetensors" 2>/dev/null || echo 0)
  echo "✅ model-00012-of-00012.safetensors 大小: $size bytes"
  
  if [ $size -gt 1000000000 ]; then
    echo "✅ 模型文件完整 (约 55GB)"
  else
    echo "❌ 模型文件不完整"
  fi
else
  echo "❌ 模型文件缺失"
fi
