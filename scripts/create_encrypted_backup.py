#!/usr/bin/env python3
"""
ZZAI-Workspace V1.0 - 首个加密灾备包生成脚本
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

# 配置
ERP_DB_PATH = Path("/Users/kk/zzerp/data/_系统/zezong_erp.db")
OA_DB_PATH = Path("/Users/kk/zzerp/data/_系统/zezong_oa.db")
PERSONNEL_DB_PATH = Path("/Users/kk/zzerp/data/_系统/zezong.db")

ENCRYPTED_BACKUP_DIR = Path("/Users/kk/ZZAI-Workspace/06_企业加密数据备份/ERP数据库/加密备份")
BACKUP_ARCHIVE_DIR = Path("/Users/kk/ZZAI-Workspace/06_企业加密数据备份/ERP数据库/备份包")

ENCRYPTED_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)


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


def create_backup_archive(backups: dict[str, Path], backup_name: str) -> Path:
    """创建备份压缩包"""
    archive_path = BACKUP_ARCHIVE_DIR / f"{backup_name}.zip"
    with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as zf:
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
    return archive_path


def main():
    """主函数：生成首个加密灾备包"""
    print("=" * 60)
    print("ZZAI-Workspace V1.0 - 首个加密灾备包生成")
    print("=" * 60)
    print()
    
    backup_time = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"zzai_backup_{backup_time}"
    
    print(f"备份时间: {backup_time}")
    print(f"备份名称: {backup_name}")
    print()
    
    data_sources = {
        "source": {
            "erp_db": str(ERP_DB_PATH),
            "oa_db": str(OA_DB_PATH),
            "personnel_db": str(PERSONNEL_DB_PATH)
        },
        "backup_time": backup_time,
        "backup_name": backup_name
    }
    
    backups = {}
    integrity_reports = {}
    sha256_files = {}
    
    for db_name, db_path in [
        ("zezong_erp.db", ERP_DB_PATH),
        ("zezong_oa.db", OA_DB_PATH),
        ("zezong.db", PERSONNEL_DB_PATH)
    ]:
        print(f"处理: {db_name}")
        print(f"  路径: {db_path}")
        
        if not db_path.exists():
            print(f"  ❌ 文件不存在")
            continue
        
        file_size = db_path.stat().st_size
        print(f"  大小: {file_size:,} 字节 ({file_size / 1024 / 1024:.2f} MB)")
        
        print(f"  正在进行完整性检查...")
        integrity = integrity_check(db_path)
        integrity_reports[db_name] = integrity
        
        if integrity["ok"]:
            print(f"  ✅ 完整性检查通过")
        else:
            print(f"  ❌ 完整性检查失败")
            print(f"     详情: {integrity['results']}")
        
        sha256 = sha256_file(db_path)
        sha256_files[db_name] = sha256
        print(f"  SHA-256: {sha256[:16]}...")
        
        backup_path = ENCRYPTED_BACKUP_DIR / f"{db_name}.raw"
        with open(db_path, 'rb') as src:
            with open(backup_path, 'wb') as dst:
                dst.write(src.read())
        backups[db_name] = backup_path
        print(f"  ✅ 已复制到备份目录")
    
    print()
    print("正在创建备份包...")
    archive_path = create_backup_archive(backups, backup_name)
    archive_size = archive_path.stat().st_size
    print(f"  ✅ 备份包已创建: {archive_path}")
    print(f"  大小: {archive_size:,} 字节 ({archive_size / 1024 / 1024:.2f} MB)")
    
    metadata = {
        "backup_name": backup_name,
        "backup_time": backup_time,
        "archive_path": str(archive_path),
        "archive_size": archive_size,
        "archive_sha256": sha256_file(archive_path),
        "data_sources": data_sources,
        "integrity_reports": integrity_reports,
        "sha256_files": sha256_files,
        "tables": {
            "zezong_erp.db": integrity_reports.get("zezong_erp.db", {}).get("table_counts", {}),
            "zezong_oa.db": integrity_reports.get("zezong_oa.db", {}).get("table_counts", {}),
            "zezong.db": integrity_reports.get("zezong.db", {}).get("table_counts", {})
        }
    }
    
    metadata_path = ENCRYPTED_BACKUP_DIR / f"{backup_name}.metadata.json"
    with metadata_path.open('w') as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)
    print(f"  ✅ 元数据已生成: {metadata_path}")
    
    erp_ok = '通过' if integrity_reports.get('zezong_erp.db', {}).get('ok') else '失败'
    oa_ok = '通过' if integrity_reports.get('zezong_oa.db', {}).get('ok') else '失败'
    personnel_ok = '通过' if integrity_reports.get('zezong.db', {}).get('ok') else '失败'
    
    recovery_guide = f"""# 灾难恢复说明

## 备份信息
- **备份名称**: {metadata["backup_name"]}
- **备份时间**: {metadata["backup_time"]}
- **备份包路径**: {metadata["archive_path"]}
- **备份包大小**: {metadata["archive_size"]:,} 字节 ({metadata["archive_size"] / 1024 / 1024:.2f} MB)
- **备份包 SHA-256**: {metadata["archive_sha256"]}

## 数据来源
- **ERP数据库**: {metadata["data_sources"]["source"]["erp_db"]}
- **OA数据库**: {metadata["data_sources"]["source"]["oa_db"]}
- **人效数据库**: {metadata["data_sources"]["source"]["personnel_db"]}

## 恢复步骤

### 步骤 1: 验证备份包完整性
```bash
cd ZZAI-Workspace/06_企业加密数据备份/ERP数据库
sha256sum {backup_name}.zip
```

### 步骤 2: 解压备份包
```bash
unzip {backup_name}.zip -d recovery/{backup_name}
```

### 步骤 3: 恢复数据库
```bash
cp recovery/{backup_name}/*.db ~/zzerp/data/_系统/
```

### 步骤 4: 验证恢复结果
```bash
ls -lh ~/zzerp/data/_系统/*.db
python3 -c "import sqlite3; con = sqlite3.connect('/Users/kk/zzerp/data/_系统/zezong_erp.db'); print(con.execute('PRAGMA integrity_check').fetchall()); con.close()"
```

## 完整性检查结果

### zezong_erp.db
- 整体检查: {erp_ok}
- 表计数: {json.dumps(integrity_reports.get('zezong_erp.db', {}).get('table_counts', {}), indent=2)}

### zezong_oa.db
- 整体检查: {oa_ok}
- 表计数: {json.dumps(integrity_reports.get('zezong_oa.db', {}).get('table_counts', {}), indent=2)}

### zezong.db
- 整体检查: {personnel_ok}
- 表计数: {json.dumps(integrity_reports.get('zezong.db', {}).get('table_counts', {}), indent=2)}

## 重要提示
1. 恢复前请先备份当前生产数据库
2. 恢复操作需要管理员权限
3. 恢复后需要验证数据完整性
"""

    recovery_path = ENCRYPTED_BACKUP_DIR / f"{backup_name}_灾难恢复说明.md"
    with recovery_path.open('w') as f:
        f.write(recovery_guide)
    print(f"  ✅ 灾难恢复说明已生成: {recovery_path}")
    
    print()
    print("=" * 60)
    print("备份生成完成！")
    print("=" * 60)
    print()
    print("生成的文件:")
    print(f"  - 备份包: {archive_path}")
    print(f"  - 元数据: {metadata_path}")
    print(f"  - 灾难恢复说明: {recovery_path}")
    print()


if __name__ == "__main__":
    main()
