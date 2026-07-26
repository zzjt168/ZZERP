# Seal Global（通用全球版）· 工程骨架说明

状态：未开发功能，仅锁定分叉点，等内部 TestFlight 稳定后再开干。

## 目标

- 不内置任何泽众/集团印章
- 用户导入自己的 PNG/透明章
- 上架卖全球；独立 Bundle / 独立商店账号

## 建议包名

| 平台 | Bundle / applicationId |
|------|-------------------------|
| iOS | `com.zezong.stamp.global`（待定品牌名可再改） |
| Android | `com.zezong.stamp.global` |

## 可从内部版直接复用

- `SealPlacement` / 摆章手势画布
- `StampEngine`（图片/PDF 末页盖章）
- 扫描增强、本机存档、分享

## 必须删掉或关掉

- `assets/seals/*` 集团章与 manifest
- 公司登录 admin/zz123456（可改为可选本地锁，或不做）
- 所有「泽众集团内部」文案与品牌强制绑定

## 必须新增

- 「从相册导入我的印章」
- 多枚用户章管理
- 买断/订阅（StoreKit / Play Billing）— 用香港等收款账号
- 英文为主的 UI + 多语言

## 目录预留

后续新建：

```
mobile/ios-stamp-global/
mobile/android-stamp-global/
```

内部版仓库路径保持：`mobile/ios-seal/`、`mobile/harmony-seal/`。
