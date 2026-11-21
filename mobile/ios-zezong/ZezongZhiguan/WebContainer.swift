import SwiftUI
import WebKit

/// WKWebView 壳：只在服务地址变化时重新 load，避免登录页闪退反复重载。
struct WebContainer: UIViewRepresentable {
    let url: URL

    func makeCoordinator() -> Coordinator {
        Coordinator()
    }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        let web = WKWebView(frame: .zero, configuration: config)
        web.navigationDelegate = context.coordinator
        web.allowsBackForwardNavigationGestures = true
        web.scrollView.contentInsetAdjustmentBehavior = .automatic
        // ZZ-115：允许双指缩放（viewport 未锁 maximum-scale；scrollView 放开 zoom）
        web.scrollView.minimumZoomScale = 1.0
        web.scrollView.maximumZoomScale = 5.0
        web.scrollView.bouncesZoom = true
        context.coordinator.loadIfNeeded(web, url: url)
        return web
    }

    func updateUIView(_ webView: WKWebView, context: Context) {
        context.coordinator.loadIfNeeded(webView, url: url)
    }

    final class Coordinator: NSObject, WKNavigationDelegate {
        private var loadedServerKey: String?

        private func serverKey(for url: URL) -> String {
            let c = URLComponents(url: url, resolvingAgainstBaseURL: false)
            return "\(c?.scheme ?? "")://\(c?.host ?? ""):\(c?.port.map(String.init) ?? "")"
        }

        func loadIfNeeded(_ webView: WKWebView, url: URL) {
            let key = serverKey(for: url)
            if loadedServerKey == key { return }
            loadedServerKey = key
            webView.load(URLRequest(url: url))
        }

        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
            // 保持当前页，不自动连环 reload
        }

        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
            // 同上
        }
    }
}
