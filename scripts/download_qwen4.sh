#!/bin/bash
# 下载 Qwen4-35B-A3B-8bit 模型到 oMLX

set -e

MODEL_NAME="mlx-community/Qwen4-35B-A3B-8bit"
OUTPUT_DIR="$HOME/.omlx/models/Qwen4-35B-A3B-8bit"

echo "🚀 开始下载 Qwen4-35B-A3B-8bit 模型..."
echo "📦 模型仓库: $MODEL_NAME"
echo "📁 目标目录: $OUTPUT_DIR"

# 检查是否已存在
if [ -d "$OUTPUT_DIR" ]; then
  echo "⚠️  模型目录已存在: $OUTPUT_DIR"
  ls -la "$OUTPUT_DIR" | head -20
  echo "跳过下载"
  exit 0
fi

# 创建目录
mkdir -p "$OUTPUT_DIR"
cd "$OUTPUT_DIR"

# 使用 huggingface-cli 下载（支持断点续传）
echo "📥 使用 huggingface-cli 下载模型..."
echo "💡 如果 huggingface-cli 未安装，请运行: pip install huggingface_hub"

# 检查 huggingface-cli 是否可用
if command -v huggingface-cli &> /dev/null; then
  echo "✅ huggingface-cli 可用"
  
  # 下载关键文件
  huggingface-cli download mlx-community/Qwen4-35B-A3B-8bit \
    --include "*.json" \
    --local-dir "$OUTPUT_DIR" \
    --local-dir-use-symlinks False
  
  echo "✅ JSON 文件下载完成"
  
  # 下载 safetensors 文件
  huggingface-cli download mlx-community/Qwen4-35B-A3B-8bit \
    --include "*.safetensors" \
    --local-dir "$OUTPUT_DIR" \
    --local-dir-use-symlinks False
  
  echo "✅ safetensors 文件下载完成"
else
  echo "⚠️  huggingface-cli 未安装，尝试使用 Python 下载"
  
  python3 << 'PYTHON_SCRIPT'
import os
from huggingface_hub import snapshot_download

model_id = "mlx-community/Qwen4-35B-A3B-8bit"
output_dir = os.path.expanduser("~/.omlx/models/Qwen4-35B-A3B-8bit")

print(f"Downloading {model_id} to {output_dir}...")
os.makedirs(output_dir, exist_ok=True)

# Download only the essential files (no largebin/other formats)
snapshot_download(
    repo_id=model_id,
    local_dir=output_dir,
    local_dir_use_symlinks=False,
    allow_patterns=["*.json", "*.safetensors", "tokenizer*", "preprocessor*", "vocab.json"]
)

print(f"✅ Download completed to {output_dir}")
PYTHON_SCRIPT
fi

# 验证下载
echo "🔍 验证下载完整性..."
ls -la "$OUTPUT_DIR"

echo "🎉 Qwen4 模型下载完成！"
echo "📁 位置: $OUTPUT_DIR"
