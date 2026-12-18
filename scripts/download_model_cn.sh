#!/bin/bash
# 使用国内镜像加速下载 oMLX 模型
# 配置国内镜像源

export HF_ENDPOINT="https://hf-mirror.com"

echo "========================================"
echo "oMLX 模型下载器 - 国内镜像加速版"
echo "========================================"
echo "镜像源: $HF_ENDPOINT"
echo "模型: mlx-community/Qwen4-35B-A3B-oQ4e-mtp"
echo "========================================"

# 创建目录
mkdir -p /Users/kk/.omlx/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp

# 检查是否有进行中的下载
cd /Users/kk/.omlx/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp

# 使用 huggingface-hub 的 download 命令
echo ""
echo "开始下载模型文件..."

python3 << 'PYTHON_EOF'
import os
from huggingface_hub import snapshot_download

# 配置国内镜像
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

model_id = "mlx-community/Qwen4-35B-A3B-oQ4e-mtp"
local_dir = "/Users/kk/.omlx/models/mlx-community/Qwen4-35B-A3B-oQ4e-mtp"

print(f"开始从国内镜像下载模型...")
print(f"模型: {model_id}")
print(f"本地目录: {local_dir}")
print(f"镜像: {os.environ['HF_ENDPOINT']}")

try:
    # 下载整个仓库，包括所有文件
    local_path = snapshot_download(
        repo_id=model_id,
        local_dir=local_dir,
        local_dir_use_symlinks=False,
        max_workers=8,  # 8个线程并行下载
        resume_download=True,  # 断点续传
    )
    print(f"\n下载完成! 文件位置: {local_path}")
    
    # 列出下载的文件
    import subprocess
    result = subprocess.run(["ls", "-lh", local_dir], capture_output=True, text=True)
    print("\n下载的文件:")
    print(result.stdout)
    
except Exception as e:
    print(f"下载失败: {e}")
    import traceback
    traceback.print_exc()
PYTHON_EOF

echo ""
echo "========================================"
echo "下载完成！"
echo "========================================"
