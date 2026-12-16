import Combine
import Foundation

/// Mac 手机服务地址（同一 Wi‑Fi；数据线可用 USB 调试也可改本机 IP）
final class ServerModel: ObservableObject {
    static let wifiURL = URL(string: "http://192.168.2.114:8765/")!
    static let publicURL = URL(string: "https://cn.zzjt.net:8443/web/")!

    private static let urlKey = "zezong.server.url.v3"
    private static let legacyKeys = ["zezong.server.url.v2", "zezong.server.url"]

    @Published var homeURL: URL {
        didSet { UserDefaults.standard.set(homeURL.absoluteString, forKey: Self.urlKey) }
    }

    init() {
        if let raw = UserDefaults.standard.string(forKey: Self.urlKey),
           let url = URL(string: raw), !raw.isEmpty {
            homeURL = url
            return
        }
        for key in Self.legacyKeys {
            if let raw = UserDefaults.standard.string(forKey: key),
               let url = URL(string: raw), !raw.isEmpty {
                homeURL = url
                UserDefaults.standard.set(raw, forKey: Self.urlKey)
                return
            }
        }
        // 优先编译进包的地址；兜底局域网常见两口
        if let built = Bundle.main.object(forInfoDictionaryKey: "ZEZONG_SERVER_URL") as? String,
           let url = URL(string: built) {
            homeURL = url
        } else {
            homeURL = Self.publicURL
        }
    }

    func resetToWifi() {
        homeURL = Self.wifiURL
    }

    func resetToPublic() {
        homeURL = Self.publicURL
    }
}
