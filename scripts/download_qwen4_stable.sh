#!/bin/bash
# 稳定下载 Qwen4 模型，支持断点续传

MODEL_DIR="$HOME/.omlx/models/Qwen4-35B-A3B-8bit"
BASE_URL="https://hf-mirror.com/mlx-community/Qwen4-35B-A3B-8bit/resolve/main"

# 文件列表
FILES=(
  "config.json"
  "generation_config.json"
  "tokenizer.json"
  "tokenizer_config.json"
  "model.safetensors.index.json"
  "model-00001-of-00012.safetensors"
  "model-00002-of-00012.safetensors"
  "model-00003-of-00012.safetensors"
  "model-00004-of-00012.safetensors"
  "model-00005-of-00012.safetensors"
  "model-00006-of-00012.safetensors"
  "model-00007-of-00012.safetensors"
  "model-00008-of-00012.safetensors"
  "model-00009-of-00012.safetensors"
  "model-00010-of-00012.safetensors"
  "model-00011-of-00012.safetensors"
  "model-00012-of-00012.safetensors"
)

echo "🚀 开始下载 Qwen4 模型..."
echo "目录: $MODEL_DIR"
echo "文件数: ${#FILES[@]}"

mkdir -p "$MODEL_DIR"

total_size=0
downloaded_size=0

# 下载单个文件（支持断点续传）
download_file() {
  local file="$1"
  local url="$BASE_URL/$file"
  local filepath="$MODEL_DIR/$file"
  
  if [ -f "$filepath" ]; then
    local size=$(stat -f%z "$filepath" 2>/dev/null || echo 0)
    if [ $size -gt 1000 ]; then
      echo "✅ $file 已存在 ($(echo "scale=2; $size/1024/1024" | bc) MB)"
      downloaded_size=$((downloaded_size + size))
      return 0
    fi
  fi
  
  echo "📥 开始下载 $file..."
  if curl -# -f -C - -o "$filepath" "$url"; then
    local size=$(stat -f%z "$filepath" 2>/dev/null || echo 0)
    echo "✅ $file 下载完成 ($(echo "scale=2; $size/1024/1024" | bc) MB)"
    downloaded_size=$((downloaded_size + size))
    return 0
  else
    echo "❌ $file 下载失败，重试..."
    if curl -# -f -C - -o "$filepath" "$url"; then
      local size=$(stat -f%z "$filepath" 2>/dev/null || echo 0)
      echo "✅ $file 重试成功 ($(echo "scale=2; $size/1024/1024" | bc) MB)"
      downloaded_size=$((downloaded_size + size))
      return 0
    else
      echo "❌ $file 重试失败"
      rm -f "$filepath"
      return 1
    fi
  fi
}

# 依次下载（避免服务器限流）
failed=0
for file in "${FILES[@]}"; do
  if ! download_file "$file"; then
    ((failed++))
  fi
  sleep 2  # 避免服务器限流
done

echo ""
echo "=== 下载完成 ==="
echo "成功: $((${#FILES[@]} - failed))/${#FILES[@]} 个文件"
echo "失败: $failed 个文件"
echo ""
echo "📊 总计下载: $(echo "scale=2; $downloaded_size/1024/1024" | bc) MB"
echo ""
echo "📁 文件列表:"
ls -lh "$MODEL_DIR"
