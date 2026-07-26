# Fastlane 预置（会员激活后使用）

```bash
cd mobile/ios-seal
# 需先：asc.env + Distribution 证书
source signing/asc.env
fastlane ios beta
```

当前优先用：`bash scripts/upload-seal-testflight.sh`（不依赖 Fastlane 额外配置）。
本 Fastfile 留给以后自动化扩容。
