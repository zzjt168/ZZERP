# 泽众智管 ERP（ZZERP）

**GitHub SSOT：** [zzjt168/ZZERP](https://github.com/zzjt168/ZZERP)

公司智能工作台 + 进销存（对标管家婆 iShop）+ 合同盖章/扫描 + 人效薪酬等智管扩展。  
**本仓库是代码权威源**：日常改代码 → 提交推送本库；本机运行目录与此同步。

## 模块一览（都在本库）

| 区域 | 路径 / 入口 | 说明 |
|------|-------------|------|
| 进销存网页壳 | `zezong/static/gjp_web.html` · `:8765` | 管家婆同款左侧栏（商品～短信 + 智管区） |
| 菜单 SSOT | `zezong/erp_menu.py` | 业务流程图飞出、live/soon |
| 岗位分权 | `zezong/erp_rbac.py` · `docs/ERP_RBAC_FROM_GRASP.md` | 对齐管家婆操作员/岗位权限 |
| 单据与库存 | `zezong/erp_store.py` · `zezong/erp_api.py` | 开单、过账、报表、档案 |
| 吸收管家婆 | `zezong/gjp_*.py` · `zezong/absorb.py` | 导出/同步/探针 |
| 合同盖章扫描 | `mobile/ios-seal/` · `mobile/harmony-seal/` | 手机盖章/扫描（源码；构建产物不进库） |
| iOS 智管壳 | `mobile/ios-zezong/` | 手机工作台壳 |
| 人效 / 司令台 | `zezong/analyzer.py` · `zezong/command_ui.py` 等 | 汇报分析、资金风控等 |
| 设计 / 产品 | `DESIGN.md` · `PRODUCT_PLAN.md` | 品牌与路线 |

## 本机打开（稳定方式）

```bash
cd /Users/admin/AI_Workspace/zezong-zhiguan   # 或本仓库 clone 路径
cp -n config.example.json config.json         # 首次：复制配置后按本机改路径
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. python -m zezong.seal_mobile_server
```

- 电脑：`http://127.0.0.1:8765/`
- 手机同 WiFi：`http://<本机IP>:8765/`
- LaunchAgent 保活（可选）：`com.zezong.seal-mobile`

## 配置与密钥

- 提交：`config.example.json`（无密钥）
- 本机：`config.json`（已 `.gitignore`，勿推）
- `*.local.json` / 签名证书 / `.env`：**禁止进库**

## 不推什么（防爆仓）

`.venv/`、`tmp/`、`dist/`、`mobile/**/build/`、`docs/graspishop-shots/`、数据库 `*.db` —— 见 `.gitignore`。

## 双 App 策略

管家婆继续租用（日常开单正本）；泽众智管 = 同款菜单备份壳 + 智管扩展。详见 `docs/DUAL_APP_GUANJIAPO.md`。
