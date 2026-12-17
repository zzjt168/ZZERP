#!/bin/bash
# 并行下载 Qwen4 模型的 safetensors 文件

MODEL_DIR="$HOME/.omlx/models/Qwen4-35B-A3B-8bit"
BASE_URL="https://hf-mirror.com/mlx-community/Qwen4-35B-A3B-8bit/resolve/main"

# safetensors 文件列表（不包括已下载的 model-00001）
FILES=(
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

echo "🚀 开始并行下载 Qwen4 模型..."
echo "目录: $MODEL_DIR"
echo "文件数: ${#FILES[@]}"

# 检查目录
mkdir -p "$MODEL_DIR"

# 验证已存在的文件
for file in "${FILES[@]}"; do
  filepath="$MODEL_DIR/$file"
  if [ -f "$filepath" ] && [ -s "$filepath" ]; then
    echo "✅ $file 已存在 ($(ls -lh "$filepath" | awk '{print $5}'))"
  fi
done

# 下载缺失的文件，每次并行 3 个
download_file() {
  local url="$1"
  local file="$2"
  local filepath="$MODEL_DIR/$file"
  
  if [ -f "$filepath" ] && [ -s "$filepath" ]; then
    return 0
  fi
  
  echo "📥 开始下载 $file..."
  if curl -# -f -C - -o "$filepath" "$url"; then
    echo "✅ $file 下载完成 ($(ls -lh "$filepath" | awk '{print $5}'))"
    return 0
  else
    echo "❌ $file 下载失败"
    rm -f "$filepath"
    return 1
  fi
}

# 并行下载（每次 3 个）
download_chunk() {
  local start=$1
  local count=$2
  local success=0
  
  for ((i=0; i<count; i++)); do
    local idx=$((start + i))
    if [ $idx -lt ${#FILES[@]} ]; then
      local file="${FILES[$idx]}"
      local url="$BASE_URL/$file"
      download_file "$url" "$file" &
      pids+=($!)
    fi
  done
  
  # 等待这组完成
  for pid in "${pids[@]}"; do
    wait $pid && ((success++)) || true
  done
  
  echo "组完成: $success/${#pids[@]}"
  pids=()
}

echo "并行下载模式: 每组 3 个文件"
pids=()

for ((i=0; i<${#FILES[@]}; i+=3)); do
  count=$((i + 3 > ${#FILES[@]} ? ${#FILES[@]} - i : 3))
  download_chunk $i $count
done

echo ""
echo "=== 下载完成 ==="
echo "列出文件:"
ls -lh "$MODEL_DIR"
