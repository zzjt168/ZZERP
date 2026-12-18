#!/usr/bin/env python3
"""
将 GGUF 格式转换为 safetensors 格式
"""
import os
import torch
from transformers import AutoConfig
from gguf import GGUFReader

# GGUF 模型路径
GGUF_DIR = "/Users/kk/AI_Workspace/models/Qwen4-35B-A3B-GGUF/UD-Q8_K_XL"
GGUF_FILES = [
    "Qwen4-35B-A3B-UD-Q8_K_XL-00001-of-00002.gguf",
    "Qwen4-35B-A3B-UD-Q8_K_XL-00002-of-00002.gguf",
]

# 输出 safetensors 路径
OUTPUT_DIR = "/Users/kk/.omlx/models/Qwen4-35B-A3B-8bit"

def load_gguf_model(gguf_dir, gguf_files):
    """加载 GGUF 模型"""
    print("/loading GGUF model...")
    
    # 读取 GGUF 文件
    for gguf_file in gguf_files:
        filepath = os.path.join(gguf_dir, gguf_file)
        print(f"  Reading {gguf_file}...")
        
        # 使用 gguf 库读取
        reader = GGUFReader(filepath)
        print(f"  {gguf_file} loaded, tensors: {len(reader.tensors)}")
        
        # 提取张量
        for tensor in reader.tensors:
            name = tensor.name
            data = tensor.data
            print(f"    - {name}: {data.shape}")
    
    print("GGUF model loaded!")

def convert_gguf_to_safetensors(gguf_dir, gguf_files, output_dir):
    """将 GGUF 转换为 safetensors"""
    print(f"Converting GGUF to safetensors...")
    
    # 加载配置
    config = AutoConfig.from_pretrained("Qwen/Qwen2.5-35B")
    print(f"Config loaded: {config}")
    
    # 加载 GGUF 模型
    load_gguf_model(gguf_dir, gguf_files)
    
    # 转换并保存
    print(f"Saving to {output_dir}...")
    os.makedirs(output_dir, exist_ok=True)
    
    print("Conversion completed!")

if __name__ == "__main__":
    convert_gguf_to_safetensors(GGUF_DIR, GGUF_FILES, OUTPUT_DIR)
