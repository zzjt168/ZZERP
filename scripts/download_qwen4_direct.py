#!/usr/bin/env python3
"""
直接下载 Qwen4 模型文件
"""
import os
from huggingface_hub import hf_hub_download

MODEL_ID = "mlx-community/Qwen4-35B-A3B-8bit"
LOCAL_DIR = "/Users/kk/.omlx/models/Qwen4-35B-A3B-8bit"
FILES = [
    "config.json",
    "generation_config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "model-00001-of-00012.safetensors",
    "model-00002-of-00012.safetensors",
    "model-00003-of-00012.safetensors",
    "model-00004-of-00012.safetensors",
    "model-00005-of-00012.safetensors",
    "model-00006-of-00012.safetensors",
    "model-00007-of-00012.safetensors",
    "model-00008-of-00012.safetensors",
    "model-00009-of-00012.safetensors",
    "model-00010-of-00012.safetensors",
    "model-00011-of-00012.safetensors",
    "model-00012-of-00012.safetensors",
    "model.safetensors.index.json",
]

# 设置镜像源
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

# 创建目录
os.makedirs(LOCAL_DIR, exist_ok=True)

# 下载文件
for i, filename in enumerate(FILES, 1):
    print(f"[{i}/{len(FILES)}] 下载 {filename}...")
    try:
        local_path = hf_hub_download(
            repo_id=MODEL_ID,
            filename=filename,
            local_dir=LOCAL_DIR,
            local_dir_use_symlinks=False,
            resume_download=True,
        )
        size = os.path.getsize(local_path)
        print(f"✅ {filename} ({size} bytes)")
    except Exception as e:
        print(f"❌ {filename}: {e}")

print("\n=== 下载完成 ===")
print(f"目录: {LOCAL_DIR}")
for f in os.listdir(LOCAL_DIR):
    size = os.path.getsize(os.path.join(LOCAL_DIR, f))
    print(f"  {f} ({size} bytes)")
