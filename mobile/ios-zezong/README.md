# 泽众智管 · iOS 套壳（WKWebView）

**工程路径（仓内真实）**：`mobile/ios-zezong/`  
**Bundle**：`com.zezong.zhiguan` · 展示名「泽众智管」  
**壳代码**：`ZezongZhiguan/WebContainer.swift`（WKWebView）  
**入口**：`ZezongApp.swift` → `ContentView.swift` → 加载 `ZEZONG_SERVER_URL`（默认本机 `:8765`）

> 盖章 App 是另一套：`mobile/ios-seal/`（已支持横屏），勿与本智管壳混淆。

## 郑总 / 打包要改的项（ZZ-115）

1. **横竖屏**  
   - `ZezongZhiguan/Info.plist` → `UISupportedInterfaceOrientations`  
     须含 Portrait + LandscapeLeft + LandscapeRight  
   - `ZezongZhiguan.xcodeproj/project.pbxproj` 里  
     `INFOPLIST_KEY_UISupportedInterfaceOrientations` 与上面一致（Debug/Release）  
2. **允许缩放**  
   - `WebContainer.swift`：`scrollView.minimumZoomScale = 1`、`maximumZoomScale = 5`、`bouncesZoom = true`  
   - H5 viewport 已是 `width=device-width`（未锁 `maximum-scale=1`）  
3. **服务地址**  
   - 正式包把 `ZEZONG_SERVER_URL` 指到 `https://erp.zzjt.net/`（或局域网 IP）  
4. **网页布局**  
   - 竖屏挤条问题在 H5（`gjp_web.js` AUTO 跟真实方向 + 竖屏 CSS），重装壳后拉最新静态即可；不必再改原生布局。

## 本地打开

用 Xcode 打开 `ZezongZhiguan.xcodeproj`，真机/模拟器跑；本机需 `:8765` 或改 URL。
