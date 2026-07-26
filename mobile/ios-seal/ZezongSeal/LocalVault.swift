import Foundation
import UIKit

/// 本地合同库：原稿 + 已盖章，全部在 App 沙盒，不上传云端。
enum LocalVault {
    static var root: URL {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let root = docs.appendingPathComponent("StampLocal", isDirectory: true)
        try? FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        return root
    }

    static var stampedDir: URL {
        let d = root.appendingPathComponent("Stamped", isDirectory: true)
        try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true)
        return d
    }

    static var originalsDir: URL {
        let d = root.appendingPathComponent("Originals", isDirectory: true)
        try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true)
        return d
    }

    struct Item: Identifiable, Hashable {
        let id: String
        let url: URL
        let name: String
        let date: Date
        let byteSize: Int64
        var isStamped: Bool { url.path.contains("/Stamped/") }

        var sizeText: String {
            ByteCountFormatter.string(fromByteCount: byteSize, countStyle: .file)
        }
    }

    static func listStamped() -> [Item] {
        list(in: stampedDir, stamped: true)
    }

    static func listOriginals() -> [Item] {
        list(in: originalsDir, stamped: false)
    }

    private static func list(in dir: URL, stamped: Bool) -> [Item] {
        let fm = FileManager.default
        guard let files = try? fm.contentsOfDirectory(
            at: dir,
            includingPropertiesForKeys: [.contentModificationDateKey, .fileSizeKey],
            options: [.skipsHiddenFiles]
        ) else { return [] }
        return files.compactMap { url -> Item? in
            let ext = url.pathExtension.lowercased()
            guard ["pdf", "png", "jpg", "jpeg", "heic"].contains(ext) else { return nil }
            let vals = try? url.resourceValues(forKeys: [.contentModificationDateKey, .fileSizeKey])
            return Item(
                id: url.path,
                url: url,
                name: url.lastPathComponent,
                date: vals?.contentModificationDate ?? Date.distantPast,
                byteSize: Int64(vals?.fileSize ?? 0)
            )
        }
        .sorted { $0.date > $1.date }
    }

    @discardableResult
    static func saveOriginal(from src: URL, preferredName: String? = nil) throws -> URL {
        let name = preferredName ?? src.lastPathComponent
        let dest = originalsDir.appendingPathComponent(uniqueName(name, in: originalsDir))
        if FileManager.default.fileExists(atPath: dest.path) {
            try FileManager.default.removeItem(at: dest)
        }
        try FileManager.default.copyItem(at: src, to: dest)
        return dest
    }

    @discardableResult
    static func saveOriginal(data: Data, filename: String) throws -> URL {
        let dest = originalsDir.appendingPathComponent(uniqueName(filename, in: originalsDir))
        try data.write(to: dest, options: .atomic)
        return dest
    }

    @discardableResult
    static func saveStamped(data: Data, filename: String) throws -> URL {
        let dest = stampedDir.appendingPathComponent(uniqueName(filename, in: stampedDir))
        try data.write(to: dest, options: .atomic)
        return dest
    }

    static func delete(_ item: Item) throws {
        try FileManager.default.removeItem(at: item.url)
    }

    static func clearAll() throws {
        for dir in [stampedDir, originalsDir] {
            if let files = try? FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil) {
                for f in files { try? FileManager.default.removeItem(at: f) }
            }
        }
    }

    static func diskUsageText() -> String {
        let all = listStamped() + listOriginals()
        let total = all.reduce(Int64(0)) { $0 + $1.byteSize }
        return ByteCountFormatter.string(fromByteCount: total, countStyle: .file)
    }

    private static func uniqueName(_ name: String, in dir: URL) -> String {
        let fm = FileManager.default
        var candidate = name
        var i = 1
        let base = (name as NSString).deletingPathExtension
        let ext = (name as NSString).pathExtension
        while fm.fileExists(atPath: dir.appendingPathComponent(candidate).path) {
            candidate = ext.isEmpty ? "\(base)_\(i)" : "\(base)_\(i).\(ext)"
            i += 1
        }
        return candidate
    }
}
