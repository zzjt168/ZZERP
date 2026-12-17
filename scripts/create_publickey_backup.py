#!/usr/bin/env python3
"""
ZZAI-Workspace V1.0 - 使用GPG公钥加密的灾备包生成脚本

优势：
- 公钥加密，私钥不离开安全环境
- 无需在备份脚本中存储密码
- 更高的安全性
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


def gpg_encrypt_with_public_key(input_path: Path, output_path: Path, recipient: str) -> dict[str, Any]:
    """使用GPG公钥加密文件"""
    try:
        cmd = ["gpg", "--batch", "--yes", "-e", "-r", recipient, "-o", str(output_path), str(input_path)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            return {"ok": False, "error": f"加密失败: {result.stderr}"}
        return {"ok": True, "output_path": str(output_path)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def gpg_decrypt_with_private_key(input_path: Path, output_path: Path, passphrase: str) -> dict[str, Any]:
    """使用GPG私钥解密文件"""
    try:
        cmd = ["gpg", "--batch", "--yes", "--pinentry-mode", "loopback", "--passphrase", passphrase, "-d", "-o", str(output_path), str(input_path)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            return {"ok": False, "error": f"解密失败: {result.stderr}"}
        return {"ok": True, "output_path": str(output_path)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def create_publickey_backup():
    """创建使用GPG公钥加密的灾备包"""
    print("=" * 70)
    print("ZZAI-Workspace V1.0 - 使用GPG公钥加密的灾备包生成")
    print("=" * 70)
    print()
    
    # 配置
    ERP_DB_PATH = Path("/Users/kk/zzerp/data/_系统/zezong_erp.db")
    OA_DB_PATH = Path("/Users/kk/zzerp/data/_系统/zezong_oa.db")
    PERSONNEL_DB_PATH = Path("/Users/kk/zzerp/data/_系统/zezong.db")
    
    TEMP_DIR = Path("/private/var/folders/wv/yg_d9f7961v974sc1tfq6fh40000gn/T/opencode/zzai_publickey_backup")
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    
    FINAL_DIR = Path("/Users/kk/ZZAI-Workspace/06_企业加密数据备份/ERP数据库/公钥加密备份")
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    
    backup_time = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"zzai_pk_backup_{backup_time}"
    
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
    
    # GPG 公钥加密
    print()
    print("正在使用 GPG 公钥加密...")
    gpg_path = zip_path.with_suffix('.gpg')
    
    encrypt_result = gpg_encrypt_with_public_key(zip_path, gpg_path, "backup@zzai.local")
    if not encrypt_result["ok"]:
        print(f"  ❌ 加密失败: {encrypt_result['error']}")
        return
    
    gpg_size = gpg_path.stat().st_size
    print(f"  ✅ GPG 公钥加密完成: {gpg_path}")
    print(f"  大小: {gpg_size:,} 字节 ({gpg_size / 1024 / 1024:.2f} MB)")
    
    # 复制到最终目录
    final_gpg_path = FINAL_DIR / f"{backup_name}.gpg"
    shutil.copy(gpg_path, final_gpg_path)
    print(f"  ✅ 已复制到最终目录: {final_gpg_path}")
    
    # 计算 SHA-256
    final_sha256 = sha256_file(final_gpg_path)
    print(f"  SHA-256: {final_sha256}")
    
    # 生成元数据
    metadata = {
        "backup_name": backup_name,
        "backup_time": backup_time,
        "archive_path": str(final_gpg_path),
        "archive_size": gpg_size,
        "archive_sha256": final_sha256,
        "encrypted": True,
        "encryption_method": "GPG RSA2048 Public Key",
        "public_key_fingerprint": "49F06D04E14D9AB4082D560E037DA8ED6F7272D0",
        "original_zip_sha256": sha256_file(zip_path),
        "data_sources": {
            "erp_db": str(ERP_DB_PATH),
            "oa_db": str(OA_DB_PATH),
            "personnel_db": str(PERSONNEL_DB_PATH)
        },
        "integrity_reports": {
            db_name: integrity_check(db_path) for db_name, db_path in [
                ("zezong_erp.db", ERP_DB_PATH),
                ("zezong_oa.db", OA_DB_PATH),
                ("zezong.db", PERSONNEL_DB_PATH)
            ]
        }
    }
    
    metadata_path = FINAL_DIR / f"{backup_name}.metadata.json"
    with metadata_path.open('w') as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)
    print(f"  ✅ 元数据已生成: {metadata_path}")
    
    # 生成恢复指南
    recovery_guide = f"""# 灾难恢复指南 (公钥加密版本)

## 备份信息
- **备份名称**: {metadata["backup_name"]}
- **备份时间**: {metadata["backup_time"]}
- **备份包路径**: {metadata["archive_path"]}
- **备份包大小**: {metadata["archive_size"]:,} 字节 ({metadata["archive_size"] / 1024 / 1024:.2f} MB)
- **备份包 SHA-256**: {metadata["archive_sha256"]}
- **加密方法**: GPG RSA2048 Public Key
- **公钥指纹**: {metadata["encryption_method"]}

## 数据来源
- **ERP数据库**: {metadata["data_sources"]["erp_db"]}
- **OA数据库**: {metadata["data_sources"]["oa_db"]}
- **人效数据库**: {metadata["data_sources"]["personnel_db"]}

## 恢复步骤

### 步骤 1: 准备私钥
1. 确保您的私钥文件 `私钥.asc` 已导入到GPG
2. 导入命令: `gpg --import 私钥.asc`
3. 私钥文件由老板独立安全保管

### 步骤 2: 解密备份包
```bash
cd ZZAI-Workspace/06_企业加密数据备份/ERP数据库/公钥加密备份
gpg --batch --yes --pinentry-mode loopback --passphrase "YOUR_PRIVATE_KEY_PASSPHRASE" -d {backup_name}.gpg > {backup_name}.zip
```

### 步骤 3: 解压备份包
```bash
unzip {backup_name}.zip -d recovery/{backup_name}
```

### 步骤 4: 恢复数据库
```bash
cp recovery/{backup_name}/*.db ~/zzerp/data/_系统/
```

### 步骤 5: 验证恢复结果
```bash
ls -lh ~/zzerp/data/_系统/*.db
python3 -c "import sqlite3; con = sqlite3.connect('/Users/kk/zzerp/data/_系统/zezong_erp.db'); print(con.execute('PRAGMA integrity_check').fetchall()); con.close()"
```

## 安全说明
1. **私钥管理**: 私钥文件 `私钥.asc` 必须由老板独立安全保管
2. **公钥分发**: 公钥可以自由分发，用于加密
3. **恢复过程**: 恢复时仅需私钥，无需密码
4. **密钥备份**: 建议将私钥备份到多个安全位置

## 完整性检查结果

### zezong_erp.db
- 整体检查: {"通过" if metadata["integrity_reports"]["zezong_erp.db"]["ok"] else "失败"}

### zezong_oa.db
- 整体检查: {"通过" if metadata["integrity_reports"]["zezong_oa.db"]["ok"] else "失败"}

### zezong.db
- 整体检查: {"通过" if metadata["integrity_reports"]["zezong.db"]["ok"] else "失败"}

## 恢复测试
- **测试状态**: 待执行
- **测试命令**: 请在隔离环境执行恢复步骤
"""
    
    recovery_path = FINAL_DIR / f"{backup_name}_恢复指南.md"
    with recovery_path.open('w') as f:
        f.write(recovery_guide)
    print(f"  ✅ 恢复指南已生成: {recovery_path}")
    
    # 清理临时文件
    print()
    print("正在清理临时文件...")
    shutil.rmtree(TEMP_DIR)
    print("  ✅ 临时文件已清理")
    
    print()
    print("=" * 70)
    print("✅ GPG公钥加密备份生成完成！")
    print("=" * 70)
    print()
    print(f"加密备份包: {final_gpg_path}")
    print(f"元数据: {metadata_path}")
    print(f"恢复指南: {recovery_path}")
    print(f"公钥: /Users/kk/ZZAI-Workspace/06_企业加密数据备份/公钥.txt")
    print(f"私钥: /Users/kk/ZZAI-Workspace/99_临时中转站/私钥.asc")
    print()
    print("⚠️ 重要: 私钥文件必须由老板独立安全保管！")
    print()


if __name__ == "__main__":
    create_publickey_backup()
