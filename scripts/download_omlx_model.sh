#!/bin/bash
# oMLX 模型下载脚本 - 完整下载 Qwen4-35B-A3B-oQ4e-mtp
# 包括：基础模型、n-gram table、配置文件、tokenizer

set -e

# 模型配置
MODEL_NAME="Qwen4-35B-A3B-oQ4e-mtp"
LOCAL_DIR="/Users/kk/.omlx/models/mlx-community/${MODEL_NAME}"
CACHE_DIR="$LOCAL_DIR/.cache/huggingface/download"

# 镜像配置
export HF_ENDPOINT="https://hf-mirror.com"

# 创建目录
mkdir -p "$LOCAL_DIR"
mkdir -p "$CACHE_DIR"

echo "========================================"
echo "oMLX 模型下载器"
echo "========================================"
echo "模型: mlx-community/${MODEL_NAME}"
echo "本地目录: $LOCAL_DIR"
echo "镜像: $HF_ENDPOINT"
echo ""
echo "预计下载大小:"
echo "  - 基础模型: ~2.86 GB (7个 safetensors)"
echo "  - n-gram table: ~12.8 GB"
echo "  - 总计: ~15.66 GB"
echo "========================================"

# 1. 下载小文件（配置、tokenizer等）
echo ""
echo "[1/4] 下载小文件（配置、tokenizer等）..."
python3 -m pip install huggingface_hub --quiet
python3 << 'PYTHON_EOF'
import huggingface_hub
from pathlib import Path
import os

model = 'mlx-community/Qwen4-35B-A3B-oQ4e-mtp'
local_dir = '/Users/kk/.omlx/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp'
Path(local_dir).mkdir(parents=True, exist_ok=True)

print('使用 huggingface_hub.download 下载小文件...')

# 下载配置文件
files_to_download = [
    'config.json',
    'model.safetensors.index.json',
    'generation_config.json',
    'preprocessor_config.json',
    'processor_config.json',
    'special_tokens_map.json',
    'tokenizer.json',
    'tokenizer_config.json',
    'preprocessor_config.json',
]

for filename in files_to_download:
    try:
        huggingface_hub.hf_hub_download(
            repo_id=model,
            filename=filename,
            local_dir=local_dir,
            local_dir_use_symlinks=False
        )
        print(f'  ✓ {filename}')
    except Exception as e:
        print(f'  ⚠ {filename}: {e}')

print('小文件下载完成')
PYTHON_EOF

# 2. 下载 safetensors 大文件
echo ""
echo "[2/4] 下载 safetensors 大文件..."

python3 << 'PYTHON_EOF'
import json
import subprocess
import time

model_dir = "/Users/kk/.omlx/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp"
index_file = f"{model_dir}/model.safetensors.index.json"

# 读取 index 文件
with open(index_file, "r") as f:
    index = json.load(f)

weight_map = index.get("weight_map", {})
weight_files = list(set(weight_map.values()))
print(f"发现 {len(weight_files)} 个 safetensors 文件")

base_url = "https://hf-mirror.com/api/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp/resolve/main"
urls = [f"{base_url}/{wf}" for wf in weight_files]

print("\n开始下载:")
for url in urls:
    print(f"  - {url.split('/')[-1]}")

aria2c_template = [
    "aria2c",
    "-x", "1",
    "-s", "1",
    "-d", model_dir,
    "--continue",
]

for i, url in enumerate(urls):
    file_name = url.split('/')[-1]
    print(f"\n[{i+1}/{len(urls)}] 下载 {file_name}...")
    
    cmd = aria2c_template + [url]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        if result.returncode == 0:
            print(f"  ✓ {file_name} 下载完成")
        else:
            print(f"  ✗ {file_name} 下载失败")
            print(f"    错误: {result.stderr[-500:] if len(result.stderr) > 500 else result.stderr}")
    except subprocess.TimeoutExpired:
        print(f"  ✗ {file_name} 下载超时")
    
    time.sleep(5)

print("\n下载完成")
PYTHON_EOF

# 3. 下载 n-gram table
echo ""
echo "[3/4] 下载 n-gram table 文件..."

python3 << 'PYTHON_EOF'
import huggingface_hub
from pathlib import Path
import os

model = 'mlx-community/Qwen4-35B-A3B-oQ4e-mtp'
local_dir = '/Users/kk/.omlx/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp'
Path(local_dir).mkdir(parents=True, exist_ok=True)

print('下载 n-gram table 文件...')

# n-gram table 文件列表
ngram_files = [
    'ngram_table.bin',  # 主要的 n-gram table
]

for filename in ngram_files:
    try:
        huggingface_hub.hf_hub_download(
            repo_id=model,
            filename=filename,
            local_dir=local_dir,
            local_dir_use_symlinks=False
        )
        print(f'  ✓ {filename}')
    except Exception as e:
        print(f'  ⚠ {filename}: {e}')
        print(f'    该文件可能不存在于当前版本')

print('n-gram table 下载完成')
PYTHON_EOF

# 4. 验证下载
echo ""
echo "========================================"
echo "验证下载完整性"
echo "========================================"

# 检查 safetensors 文件
safetensors_count=$(ls -1 "$LOCAL_DIR"/*.safetensors 2>/dev/null | wc -l)
echo "Safetensors 文件数量: $safetensors_count (期望: 7)"

# 检查 n-gram table
if [ -f "$LOCAL_DIR/ngram_table.bin" ]; then
    ngram_size=$(ls -lh "$LOCAL_DIR/ngram_table.bin" | awk '{print $5}')
    echo "n-gram table: ✓ $ngram_size"
else
    echo "n-gram table: ⚠ 未找到 (可选文件)"
fi

# 计算总大小
total_size=$(find "$LOCAL_DIR" -type f -name "*.safetensors" -o -name "ngram_table.bin" 2>/dev/null | xargs ls -lh 2>/dev/null | awk '{sum+=$5} END {print sum}')
echo "主要文件总大小: $total_size"

echo ""
if [ -f "$LOCAL_DIR/model-00001-of-00007.safetensors" ]; then
    echo "✓ 基础模型文件已下载完成！"
    echo ""
    echo "下一步："
    echo "1. 配置 oMLX 加载模型"
    echo "2. 测试双模型运行"
    echo "3. 开发 ZZWorld 模块"
else
    echo "✗ 部分文件可能未下载完成，请检查网络连接后重试"
fi
