import Foundation
import UIKit

enum MarkKind: String, CaseIterable, Hashable {
    case seal
    case signature
}

/// User-uploaded seals & personal signatures (kept on-device).
@MainActor
final class UserSealStore: ObservableObject {
    static let shared = UserSealStore()

    struct Mark: Identifiable, Hashable {
        let id: String
        var name: String
        let kind: MarkKind
        let image: UIImage
        let fileURL: URL
    }

    /// Backward-compatible alias
    typealias Seal = Mark

    @Published private(set) var marks: [Mark] = []

    var seals: [Mark] { marks.filter { $0.kind == .seal } }
    var signatures: [Mark] { marks.filter { $0.kind == .signature } }

    private var dir: URL {
        let d = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("MySeals", isDirectory: true)
        try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true)
        return d
    }

    private var metaURL: URL { dir.appendingPathComponent("meta.json") }

    private var isPro: Bool {
        UserDefaults.standard.bool(forKey: "stamplocal_pro_unlocked")
    }

    init() {
        reload()
        rematteOpaqueMarksIfNeeded()
        // One-shot: boss asked to restore free delete chances
        Self.resetFreeDeleteCountIfNeeded()
    }

    /// Clears used free-delete counter (restores 2 chances). Runs once per install flag.
    private static func resetFreeDeleteCountIfNeeded() {
        let flag = "stamplocal_free_deletes_reset_20260726"
        guard !UserDefaults.standard.bool(forKey: flag) else { return }
        UserDefaults.standard.set(0, forKey: freeDeleteUsedKey)
        UserDefaults.standard.set(true, forKey: flag)
    }

    /// Manual reset (e.g. from settings later).
    func resetFreeDeleteCount() {
        UserDefaults.standard.set(0, forKey: Self.freeDeleteUsedKey)
        objectWillChange.send()
    }

    func reload() {
        let meta = loadMeta()
        var list: [Mark] = []
        let files = (try? FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil)) ?? []
        for url in files where ["png", "jpg", "jpeg"].contains(url.pathExtension.lowercased()) {
            guard let img = UIImage(contentsOfFile: url.path) else { continue }
            let id = url.deletingPathExtension().lastPathComponent
            let entry = meta[id] ?? [:]
            let name = entry["name"] ?? (id.hasPrefix("sig_") ? "Signature" : "Seal")
            let kind = MarkKind(rawValue: entry["kind"] ?? "")
                ?? (id.hasPrefix("sig_") ? .signature : .seal)
            list.append(Mark(id: id, name: name, kind: kind, image: img, fileURL: url))
        }
        marks = list.sorted { $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending }
    }

    /// Auto-clean older uploads that still have white paper backgrounds.
    private func rematteOpaqueMarksIfNeeded() {
        var changed = false
        for mark in marks {
            guard MarkMatte.needsMatting(mark.image) else { continue }
            let cleaned = MarkMatte.makeTransparent(mark.image, kind: mark.kind)
            guard let data = cleaned.pngData() else { continue }
            let dest = mark.fileURL.deletingPathExtension().appendingPathExtension("png")
            do {
                try data.write(to: dest, options: .atomic)
                if dest.path != mark.fileURL.path {
                    try? FileManager.default.removeItem(at: mark.fileURL)
                }
                changed = true
            } catch { continue }
        }
        if changed { reload() }
    }

    @discardableResult
    func add(image: UIImage, name: String, kind: MarkKind) throws -> Mark {
        let count = marks.filter { $0.kind == kind }.count
        let freeLimit = kind == .seal ? 2 : 1
        if !isPro && count >= freeLimit {
            throw NSError(domain: "StampLocal", code: 1, userInfo: [
                NSLocalizedDescriptionKey: L10n.t(kind == .signature ? "err.free_sig" : "err.free_seal")
            ])
        }
        if isPro && count >= 20 {
            throw NSError(domain: "StampLocal", code: 2, userInfo: [
                NSLocalizedDescriptionKey: L10n.t(kind == .signature ? "err.max_sig" : "err.max_seal")
            ])
        }
        // Always bake to transparent PNG so white paper never covers contract text.
        let cleaned = MarkMatte.makeTransparent(image, kind: kind)
        guard let data = cleaned.pngData() else {
            throw NSError(domain: "StampLocal", code: 3, userInfo: [
                NSLocalizedDescriptionKey: L10n.t("err.save_seal")
            ])
        }
        let prefix = kind == .signature ? "sig" : "seal"
        let id = "\(prefix)_\(Int(Date().timeIntervalSince1970))_\(UUID().uuidString.prefix(6))"
        let url = dir.appendingPathComponent("\(id).png")
        try data.write(to: url)
        var meta = loadMeta()
        let fallback = L10n.t(kind == .signature ? "stamp.default_sig" : "stamp.default_name")
        let finalName = name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? fallback : name
        meta[id] = ["name": finalName, "kind": kind.rawValue]
        saveMeta(meta)
        reload()
        guard let created = marks.first(where: { $0.id == id }) else {
            throw NSError(domain: "StampLocal", code: 4, userInfo: [
                NSLocalizedDescriptionKey: L10n.t("err.reload_seal")
            ])
        }
        return created
    }

    /// Legacy API — defaults to seal.
    @discardableResult
    func add(image: UIImage, name: String) throws -> Mark {
        try add(image: image, name: name, kind: .seal)
    }

    func delete(_ mark: Mark) throws {
        if !isPro {
            let used = UserDefaults.standard.integer(forKey: Self.freeDeleteUsedKey)
            if used >= Self.freeDeleteLimit {
                throw NSError(domain: "StampLocal", code: 5, userInfo: [
                    NSLocalizedDescriptionKey: L10n.t("err.free_delete")
                ])
            }
        }
        try? FileManager.default.removeItem(at: mark.fileURL)
        var meta = loadMeta()
        meta.removeValue(forKey: mark.id)
        saveMeta(meta)
        if !isPro {
            let used = UserDefaults.standard.integer(forKey: Self.freeDeleteUsedKey)
            UserDefaults.standard.set(used + 1, forKey: Self.freeDeleteUsedKey)
            objectWillChange.send()
        }
        reload()
    }

    /// Free plan: 2 lifetime seal/signature deletes. Pro: unlimited.
    private static let freeDeleteUsedKey = "stamplocal_free_deletes_used"
    private static let freeDeleteLimit = 2

    var freeDeletesRemaining: Int {
        if isPro { return 999 }
        let used = UserDefaults.standard.integer(forKey: Self.freeDeleteUsedKey)
        return max(0, Self.freeDeleteLimit - used)
    }

    var freeDeleteHint: String {
        if isPro { return L10n.t("seals.delete_unlimited") }
        return L10n.tf("seals.delete_left", freeDeletesRemaining)
    }

    func rename(_ mark: Mark, to name: String) {
        var meta = loadMeta()
        var entry = meta[mark.id] ?? [:]
        entry["name"] = name
        entry["kind"] = mark.kind.rawValue
        meta[mark.id] = entry
        saveMeta(meta)
        reload()
    }

    private func loadMeta() -> [String: [String: String]] {
        guard let data = try? Data(contentsOf: metaURL),
              let obj = try? JSONSerialization.jsonObject(with: data) else { return [:] }
        // New format: { id: { name, kind } }
        if let dict = obj as? [String: [String: String]] { return dict }
        // Old format: { id: name }
        if let flat = obj as? [String: String] {
            var migrated: [String: [String: String]] = [:]
            for (k, v) in flat {
                let kind = k.hasPrefix("sig_") ? MarkKind.signature.rawValue : MarkKind.seal.rawValue
                migrated[k] = ["name": v, "kind": kind]
            }
            saveMeta(migrated)
            return migrated
        }
        return [:]
    }

    private func saveMeta(_ meta: [String: [String: String]]) {
        guard let data = try? JSONSerialization.data(withJSONObject: meta, options: [.prettyPrinted]) else { return }
        try? data.write(to: metaURL)
    }
}

/// Where to apply stamp on multi-page PDFs.
enum StampPageTarget: String, CaseIterable, Identifiable {
    case lastPage
    case firstPage
    case allPages
    var id: String { rawValue }
}
