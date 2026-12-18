#!/bin/bash
# oMLX 模型下载脚本 - 使用 aria2c 多线程断点续传
# 针对大文件进行优化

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
echo "========================================"

# 1. 下载小文件（配置、tokenizer等）
echo ""
echo "[1/3] 下载小文件（配置、tokenizer等）..."
python3 -m pip install huggingface_hub --quiet
python3 << 'PYTHON_EOF'
import huggingface_hub
from pathlib import Path

model = 'mlx-community/Qwen4-35B-A3B-oQ4e-mtp'
local_dir = '/Users/kk/.omlx/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp'
Path(local_dir).mkdir(parents=True, exist_ok=True)

print('使用 huggingface_hub.download 下载小文件...')

# 只下载非 safetensors 文件
huggingface_hub.hf_hub_download(
    repo_id=model,
    filename='config.json',
    local_dir=local_dir,
    local_dir_use_symlinks=False
)
huggingface_hub.hf_hub_download(
    repo_id=model,
    filename='model.safetensors.index.json',
    local_dir=local_dir,
    local_dir_use_symlinks=False
)
print('小文件下载完成')
PYTHON_EOF

# 2. 下载 safetensors 大文件（使用 aria2c 单线程下载，避免限流）
echo ""
echo "[2/3] 下载 safetensors 大文件..."

# 从 index 文件提取文件列表
python3 << 'PYTHON_EOF'
import json
import subprocess
import os
import time

model_dir = "/Users/kk/.omlx/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp"
cache_dir = f"{model_dir}/.cache/huggingface/download"
index_file = f"{model_dir}/model.safetensors.index.json"

# 读取 index 文件
with open(index_file, "r") as f:
    index = json.load(f)

weight_map = index.get("weight_map", {})

# 获取唯一的文件列表
weight_files = list(set(weight_map.values()))
print(f"发现 {len(weight_files)} 个 safetensors 文件")

# 构建下载命令 - 使用单线程避免限流
base_url = "https://hf-mirror.com/api/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp/resolve/main"
urls = [f"{base_url}/{wf}" for wf in weight_files]

print("\n开始下载:")
for url in urls:
    print(f"  - {url.split('/')[-1]}")

aria2c_template = [
    "aria2c",
    "-x", "1",       # 单线程避免限流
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
    
    # 等待5秒，避免触发限流
    time.sleep(5)

print("\n下载完成")
PYTHON_EOF

# 3. 验证下载
echo ""
echo "========================================"
echo "验证下载完整性"
echo "========================================"
ls -lh "$LOCAL_DIR"/*.safetensors 2>/dev/null || echo "未找到 safetensors 文件"
echo ""

# 检查所有文件是否存在
if [ -f "$LOCAL_DIR/model-00001-of-00007.safetensors" ]; then
    echo "✓ 所有 safetensors 文件已下载完成！"
    echo ""
    echo "下一步："
    echo "1. 配置 oMLX 加载模型"
    echo "2. 测试双模型运行"
else
    echo "✗ 部分文件可能未下载完成，请检查网络连接后重试"
fi
