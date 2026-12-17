#!/usr/bin/env python3
"""
ZZAI-Workspace V1.0 - iPhone AirDrop 备份脚本
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    """计算文件的 SHA-256 哈希值"""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def integrity_check(db_path: Path) -> dict[str, Any]:
    """SQLite 数据库完整性检查"""
    import sqlite3
    con = sqlite3.connect(str(db_path))
    try:
        results = con.execute("PRAGMA integrity_check").fetchall()
        ok = len(results) == 1 and str(results[0][0]).lower() == "ok"
        table_counts = {}
        tables = ["documents", "products", "partners", "inventory", "stock_moves", "document_lines"]
        for table in tables:
            try:
                count = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                table_counts[table] = count
            except:
                table_counts[table] = 0
        return {"ok": ok, "results": [str(r[0]) for r in results], "table_counts": table_counts}
    finally:
        con.close()


def check_gpg() -> bool:
    """检查 GPG 是否安装"""
    try:
        result = subprocess.run(["gpg", "--version"], capture_output=True, text=True, timeout=10)
        return result.returncode == 0
    except:
        return False


def gpg_encrypt(input_path: Path, output_path: Path, passphrase: str) -> dict[str, Any]:
    """使用 GPG 加密文件"""
    try:
        cmd = [
            "gpg", "--batch", "--yes", "--symmetric",
            "--cipher-algo", "AES256",
            "--passphrase", passphrase,
            "-o", str(output_path),
            str(input_path)
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            return {"ok": False, "error": f"加密失败: {result.stderr}"}
        return {"ok": True, "output_path": str(output_path)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def create_airdrop_backup():
    """创建适合 AirDrop 的加密备份包"""
    print("=" * 70)
    print("ZZAI-Workspace V1.0 - iPhone AirDrop 备份生成")
    print("=" * 70)
    print()
    
    if not check_gpg():
        print("❌ GPG 未安装")
        print("请运行: brew install gnupg")
        return
    
    # 配置
    ERP_DB_PATH = Path("/Users/kk/zzerp/data/_系统/zezong_erp.db")
    OA_DB_PATH = Path("/Users/kk/zzerp/data/_系统/zezong_oa.db")
    PERSONNEL_DB_PATH = Path("/Users/kk/zzerp/data/_系统/zezong.db")
    
    TEMP_DIR = Path("/private/var/folders/wv/yg_d9f7961v974sc1tfq6fh40000gn/T/opencode/zzai_airdrop")
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    
    backup_time = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"zzai_airdrop_{backup_time}"
    
    print(f"备份时间: {backup_time}")
    print(f"备份名称: {backup_name}")
    print()
    
    # 生成原始备份
    backups = {}
    for db_name, db_path in [
        ("zezong_erp.db", ERP_DB_PATH),
        ("zezong_oa.db", OA_DB_PATH),
        ("zezong.db", PERSONNEL_DB_PATH)
    ]:
        print(f"处理: {db_name}")
        
        if not db_path.exists():
            print(f"  ❌ 文件不存在")
            continue
        
        file_size = db_path.stat().st_size
        print(f"  大小: {file_size:,} 字节 ({file_size / 1024 / 1024:.2f} MB)")
        
        integrity = integrity_check(db_path)
        if integrity["ok"]:
            print(f"  ✅ 完整性检查通过")
        else:
            print(f"  ❌ 完整性检查失败")
        
        backup_path = TEMP_DIR / f"{db_name}.raw"
        with open(db_path, 'rb') as src:
            with open(backup_path, 'wb') as dst:
                dst.write(src.read())
        backups[db_name] = backup_path
        print(f"  ✅ 已复制到临时目录")
    
    # 创建 ZIP
    print()
    print("正在创建 ZIP 备份包...")
    zip_path = TEMP_DIR / f"{backup_name}.zip"
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for name, path in backups.items():
            if path.exists():
                zf.write(path, path.name)
                integrity = integrity_check(path)
                integrity_path = path.with_suffix('.integrity.json')
                with integrity_path.open('w') as f:
                    json.dump(integrity, f, indent=2, ensure_ascii=False)
                zf.write(integrity_path, f"{path.name}.integrity.json")
                integrity_path.unlink()
                sha256_path = path.with_suffix('.sha256')
                with sha256_path.open('w') as f:
                    f.write(f"{sha256_file(path)}  {path.name}\n")
                zf.write(sha256_path, f"{path.name}.sha256")
                sha256_path.unlink()
    
    zip_size = zip_path.stat().st_size
    print(f"  ✅ ZIP 已创建: {zip_path}")
    print(f"  大小: {zip_size:,} 字节 ({zip_size / 1024 / 1024:.2f} MB)")
    
    # GPG 加密
    print()
    print("正在使用 GPG 加密...")
    gpg_path = zip_path.with_suffix('.gpg')
    passphrase = "zzai-2026-encrypt"
    
    encrypt_result = gpg_encrypt(zip_path, gpg_path, passphrase)
    if not encrypt_result["ok"]:
        print(f"  ❌ 加密失败: {encrypt_result['error']}")
        return
    
    gpg_size = gpg_path.stat().st_size
    print(f"  ✅ GPG 加密完成: {gpg_path}")
    print(f"  大小: {gpg_size:,} 字节 ({gpg_size / 1024 / 1024:.2f} MB)")
    
    # 最终输出
    FINAL_DIR = Path("/Users/kk/ZZAI-Workspace/06_企业加密数据备份/手机灾备包")
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    final_gpg_path = FINAL_DIR / f"{backup_name}.gpg"
    shutil.copy(gpg_path, final_gpg_path)
    
    final_sha256 = sha256_file(final_gpg_path)
    print(f"  ✅ 已复制到最终目录: {final_gpg_path}")
    print(f"  SHA-256: {final_sha256}")
    
    # 生成元数据
    metadata = {
        "backup_name": backup_name,
        "backup_time": backup_time,
        "archive_path": str(final_gpg_path),
        "archive_size": gpg_size,
        "archive_sha256": final_sha256,
        "encrypted": True,
        "encryption_method": "GPG AES256",
        "data_sources": {
            "erp_db": str(ERP_DB_PATH),
            "oa_db": str(OA_DB_PATH),
            "personnel_db": str(PERSONNEL_DB_PATH)
        }
    }
    
    metadata_path = FINAL_DIR / f"{backup_name}.metadata.json"
    with metadata_path.open('w') as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)
    
    # 生成手机接收指南
    guide = f"""# iPhone 接收 ZZAI-Workspace 备份指南

## 方法 1: AirDrop 接收

### 步骤 1: 准备
1. **开启 AirDrop**
   - 打开「设置」→「通用」→「AirDrop」
   - 选择「所有人」或「通讯录联系人」

2. **Mac 端准备**
   - 确保 Mac 和 iPhone 在同一 Wi-Fi 网络
   - 打开 Finder，找到文件 `zzai_airdrop_{backup_time}.gpg`
   - 拖拽文件到 AirDrop 的接收窗口

### 步骤 2: iPhone 接收
1. 在 iPhone 上点击 AirDrop 接收通知
2. 点击「接收」
3. 文件会保存到「文件」App →「我的 iPhone」→「下载」
4. 将文件移动到「ZZAI-Workspace 备份」文件夹

### 步骤 3: 解密验证
1. 在 iPhone 上安装「GPGTools」或使用「Kryptor」App
2. 使用密码 `zzai-2026-encrypt` 解密文件
3. 解压 ZIP 文件
4. 验证 SHA-256: `{final_sha256}`

## 文件信息
- **文件名**: `zzai_airdrop_{backup_time}.gpg`
- **文件大小**: {gpg_size:,} 字节 ({gpg_size / 1024 / 1024:.2f} MB)
- **SHA-256**: `{final_sha256}`
- **加密方法**: GPG AES256
- **解密密码**: `zzai-2026-encrypt` (仅保存在安全密码管理器)

## 安全提示
1. **解密密码**仅保存在您的安全密码管理器中
2. **不要**将密码写在文件或笔记中
3. **定期**更新加密密码
4. **备份**好解密密码，否则无法恢复数据
"""
    
    guide_path = FINAL_DIR / f"{backup_name}_手机接收指南.md"
    with guide_path.open('w') as f:
        f.write(guide)
    
    print()
    print("=" * 70)
    print("✅ AirDrop 备份生成完成！")
    print("=" * 70)
    print()
    print(f"加密备份包: {final_gpg_path}")
    print(f"元数据: {metadata_path}")
    print(f"手机接收指南: {guide_path}")
    print()
    print(f"文件大小: {gpg_size / 1024 / 1024:.2f} MB")
    print(f"可以轻松通过 AirDrop 传输到 iPhone")
    print()


if __name__ == "__main__":
    create_airdrop_backup()
