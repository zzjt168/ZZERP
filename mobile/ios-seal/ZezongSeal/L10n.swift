import Foundation
import SwiftUI

/// 20 App Store locales + system follow / in-app override.
/// Strings load from bundled `L10nCatalog.json` (reliable with in-app language switch).
@MainActor
final class LanguageStore: ObservableObject {
    static let shared = LanguageStore()
    private static let key = "stamplocal_lang_mode"

    /// (code, native name)
    static let catalogs: [(code: String, name: String)] = [
        ("en", "English"),
        ("zh-Hans", "简体中文"),
        ("zh-Hant", "繁體中文"),
        ("ja", "日本語"),
        ("ko", "한국어"),
        ("es", "Español"),
        ("fr", "Français"),
        ("de", "Deutsch"),
        ("pt-BR", "Português (Brasil)"),
        ("it", "Italiano"),
        ("ru", "Русский"),
        ("ar", "العربية"),
        ("hi", "हिन्दी"),
        ("th", "ไทย"),
        ("vi", "Tiếng Việt"),
        ("id", "Bahasa Indonesia"),
        ("tr", "Türkçe"),
        ("pl", "Polski"),
        ("nl", "Nederlands"),
        ("ms", "Bahasa Melayu"),
    ]

    /// `system` or a catalog code
    @Published var mode: String {
        didSet {
            UserDefaults.standard.set(mode, forKey: Self.key)
            objectWillChange.send()
        }
    }

    private let table: [String: [String: String]]

    init() {
        if let url = Bundle.main.url(forResource: "L10nCatalog", withExtension: "json"),
           let data = try? Data(contentsOf: url),
           let obj = try? JSONSerialization.jsonObject(with: data) as? [String: [String: String]] {
            table = obj
        } else {
            table = [:]
        }

        // Product default = follow system. One-time reset after prior forced-language tests.
        let migratedKey = "stamplocal_lang_follow_system_v1"
        if !UserDefaults.standard.bool(forKey: migratedKey) {
            UserDefaults.standard.set("system", forKey: Self.key)
            UserDefaults.standard.set(true, forKey: migratedKey)
        }

        let raw = UserDefaults.standard.string(forKey: Self.key) ?? "system"
        switch raw {
        case "zh": mode = "zh-Hans"
        case "en": mode = "en"
        case "system", "": mode = "system"
        default:
            mode = Self.catalogs.contains(where: { $0.code == raw }) ? raw : "system"
        }
    }

    var code: String {
        if mode != "system", Self.catalogs.contains(where: { $0.code == mode }) {
            return mode
        }
        return Self.resolveSystemCode()
    }

    static func resolveSystemCode() -> String {
        let prefs = Locale.preferredLanguages
        for pref in prefs {
            let lower = pref.lowercased()
            if lower.hasPrefix("zh-hant") || lower.hasPrefix("zh-tw") || lower.hasPrefix("zh-hk") || lower.hasPrefix("zh-mo") {
                return "zh-Hant"
            }
            if lower.hasPrefix("zh") { return "zh-Hans" }
            if lower.hasPrefix("pt-br") || lower.hasPrefix("pt_br") { return "pt-BR" }
            if lower.hasPrefix("pt") { return "pt-BR" }
            let short = String(pref.prefix(2))
            let map: [String: String] = [
                "en": "en", "ja": "ja", "ko": "ko", "es": "es", "fr": "fr", "de": "de",
                "it": "it", "ru": "ru", "ar": "ar", "hi": "hi", "th": "th", "vi": "vi",
                "id": "id", "tr": "tr", "pl": "pl", "nl": "nl", "ms": "ms",
            ]
            if let c = map[short] { return c }
        }
        return "en"
    }

    func t(_ key: String) -> String {
        if let v = table[code]?[key], !v.isEmpty { return v }
        if let v = table["en"]?[key], !v.isEmpty { return v }
        // Fallback: classic lproj if present in bundle
        if let path = Bundle.main.path(forResource: code, ofType: "lproj"),
           let b = Bundle(path: path) {
            let s = NSLocalizedString(key, tableName: "Localizable", bundle: b, value: "", comment: "")
            if !s.isEmpty, s != key { return s }
        }
        return key
    }

    func tf(_ key: String, _ args: CVarArg...) -> String {
        String(format: t(key), locale: Locale(identifier: code), arguments: args)
    }
}

enum L10n {
    @MainActor
    static func t(_ key: String) -> String { LanguageStore.shared.t(key) }

    @MainActor
    static func tf(_ key: String, _ args: CVarArg...) -> String {
        String(format: LanguageStore.shared.t(key), locale: Locale(identifier: LanguageStore.shared.code), arguments: args)
    }
}
