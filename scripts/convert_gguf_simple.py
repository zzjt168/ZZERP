#!/usr/bin/env python3
"""
直接将 GGUF 格式转换为 safetensors 格式（无 Hugging Face 依赖）
"""
import os
import torch
from gguf import GGUFReader

# GGUF 模型路径
GGUF_DIR = "/Users/kk/AI_Workspace/models/Qwen4-35B-A3B-GGUF/UD-Q8_K_XL"

def load_gguf_tensors(gguf_dir):
    """加载 GGUF 张量"""
    print("/loading GGUF tensors...")
    
    tensors = {}
    for filename in sorted(os.listdir(gguf_dir)):
        if filename.endswith('.gguf'):
            filepath = os.path.join(gguf_dir, filename)
            print(f"  Reading {filename}...")
            
            reader = GGUFReader(filepath)
            print(f"    tensors: {len(reader.tensors)}")
            
            for tensor in reader.tensors:
                name = tensor.name
                data = tensor.data
                
                # 将 numpy 数组转换为 torch tensor
                if not isinstance(data, torch.Tensor):
                    data = torch.from_numpy(data)
                
                tensors[name] = data
                print(f"      - {name}: {data.shape}")
    
    print(f"Total tensors loaded: {len(tensors)}")
    return tensors

def save_as_safetensors(tensors, output_path):
    """保存为 safetensors 格式"""
    print(f"\nSaving to {output_path}...")
    
    # 使用 safetensors 保存
    from safetensors.torch import save_file
    save_file(tensors, output_path)
    
    print(f"Saved: {output_path}")
    
    # 检查文件大小
    file_size = os.path.getsize(output_path) / (1024**3)
    print(f"File size: {file_size:.2f} GB")

if __name__ == "__main__":
    # 加载 GGUF 张量
    tensors = load_gguf_tensors(GGUF_DIR)
    
    # 保存为 safetensors
    output_path = "/Users/kk/.omlx/models/Qwen4-35B-A3B-8bit/model-00001-of-00012.safetensors"
    save_as_safetensors(tensors, output_path)
    
    print("\nConversion completed!")
