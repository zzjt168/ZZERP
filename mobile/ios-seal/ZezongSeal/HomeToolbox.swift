import PDFKit
import SwiftUI
import UIKit
import UniformTypeIdentifiers

enum ToolboxTool: String, Identifiable {
    case scan, album, file, seals
    case esign, watermark, removeMark, aiErase, hd, compress, pageSort, merge, extract, encrypt
    case toWord, toExcel, toPPT, pagesToImages, longImage
    case ocr, printDoc, qrCode
    case idCard, idPhoto, scanBook

    var id: String { rawValue }

    var titleKey: String {
        switch self {
        case .scan: return "home.scan"
        case .album: return "home.album"
        case .file: return "home.import"
        case .seals: return "home.my_seals"
        case .esign: return "tools.esign"
        case .watermark: return "tools.watermark"
        case .removeMark: return "tools.remove_mark"
        case .aiErase: return "tools.ai_erase"
        case .hd: return "tools.hd"
        case .compress: return "tools.compress"
        case .pageSort: return "tools.page_sort"
        case .merge: return "tools.merge"
        case .extract: return "tools.extract"
        case .encrypt: return "tools.encrypt"
        case .toWord: return "tools.to_word"
        case .toExcel: return "tools.to_excel"
        case .toPPT: return "tools.to_ppt"
        case .pagesToImages: return "tools.pages_images"
        case .longImage: return "tools.long_image"
        case .ocr: return "tools.ocr"
        case .printDoc: return "tools.print"
        case .qrCode: return "tools.qr"
        case .idCard: return "tools.id_card"
        case .idPhoto: return "tools.id_photo"
        case .scanBook: return "tools.scan_book"
        }
    }

    var icon: String {
        switch self {
        case .scan: return "doc.viewfinder"
        case .album: return "photo.on.rectangle"
        case .file: return "doc.badge.plus"
        case .seals: return "seal.fill"
        case .esign: return "signature"
        case .watermark: return "drop.triangle.fill"
        case .removeMark: return "xmark.seal.fill"
        case .aiErase: return "eraser.fill"
        case .hd: return "sparkles"
        case .compress: return "arrow.down.right.and.arrow.up.left"
        case .pageSort: return "arrow.up.arrow.down.square"
        case .merge: return "doc.on.doc.fill"
        case .extract: return "square.and.arrow.up.on.square"
        case .encrypt: return "lock.doc.fill"
        case .toWord: return "doc.richtext"
        case .toExcel: return "tablecells"
        case .toPPT: return "rectangle.on.rectangle.angled"
        case .pagesToImages: return "photo.stack"
        case .longImage: return "doc.plaintext"
        case .ocr: return "text.viewfinder"
        case .printDoc: return "printer.fill"
        case .qrCode: return "qrcode.viewfinder"
        case .idCard: return "person.text.rectangle"
        case .idPhoto: return "person.crop.square"
        case .scanBook: return "book.fill"
        }
    }

    var tint: Color {
        switch self {
        case .scan, .ocr, .hd: return Color(red: 0.08, green: 0.65, blue: 0.58)
        case .album, .file, .pagesToImages, .longImage: return Color(red: 0.20, green: 0.45, blue: 0.95)
        case .seals, .esign, .watermark: return Color(red: 0.95, green: 0.45, blue: 0.15)
        case .toWord: return Color(red: 0.20, green: 0.45, blue: 0.90)
        case .toExcel: return Color(red: 0.15, green: 0.65, blue: 0.35)
        case .toPPT: return Color(red: 0.90, green: 0.40, blue: 0.15)
        case .compress, .merge, .extract, .pageSort: return Color(red: 0.25, green: 0.40, blue: 0.85)
        case .printDoc, .qrCode: return Color(red: 0.10, green: 0.55, blue: 0.55)
        case .removeMark, .aiErase, .encrypt: return Color(red: 0.55, green: 0.35, blue: 0.85)
        case .idCard, .idPhoto, .scanBook: return Color(red: 0.15, green: 0.55, blue: 0.75)
        }
    }

    /// Ready now / needs doc / coming soon
    enum Availability { case ready, needsDoc, soon }
    var availability: Availability {
        switch self {
        case .scan, .album, .file, .seals, .esign, .idCard, .idPhoto, .scanBook, .merge, .qrCode:
            return .ready
        case .watermark, .hd, .compress, .pagesToImages, .longImage, .ocr, .printDoc,
                .extract, .pageSort, .removeMark, .aiErase, .encrypt, .toWord, .toExcel, .toPPT:
            return .needsDoc
        }
    }
}

struct ToolboxSection: Identifiable {
    let id: String
    let titleKey: String
    let tools: [ToolboxTool]
}

enum HomeToolboxCatalog {
    static let sections: [ToolboxSection] = [
        ToolboxSection(id: "import", titleKey: "tools.sec_import", tools: [
            .scan, .album, .file, .seals
        ]),
        ToolboxSection(id: "scan", titleKey: "tools.sec_scan", tools: [
            .idCard, .ocr, .idPhoto, .scanBook
        ]),
        ToolboxSection(id: "edit", titleKey: "tools.sec_edit", tools: [
            .esign, .aiErase, .watermark, .removeMark,
            .hd, .compress, .pageSort, .merge, .extract, .encrypt
        ]),
        ToolboxSection(id: "convert", titleKey: "tools.sec_convert", tools: [
            .toWord, .toExcel, .toPPT, .pagesToImages, .longImage
        ]),
        ToolboxSection(id: "util", titleKey: "tools.sec_util", tools: [
            .printDoc, .qrCode
        ])
    ]
}

// MARK: - Home toolbox block

struct HomeToolboxView: View {
    @ObservedObject var hub: StampHubEN
    var onScan: () -> Void
    var onPaywall: () -> Void
    var onOpenSeals: () -> Void
    var onOpenFiles: () -> Void

    @EnvironmentObject var lang: LanguageStore
    @EnvironmentObject var pro: ProStore

    @State private var soonTool: ToolboxTool?
    @State private var busy = false
    @State private var status = ""
    @State private var errorText = ""
    @State private var ocrText = ""
    @State private var showOCR = false
    @State private var showMergeImporter = false
    @State private var previewURL: URL?
    @State private var showEncrypt = false
    @State private var encryptURL: URL?
    @State private var showQR = false
    @State private var showPageSort = false
    @State private var pageSortURL: URL?

    private let columns = Array(repeating: GridItem(.flexible(), spacing: 8), count: 4)

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack {
                Text(lang.t("tools.title"))
                    .font(.title3.bold())
                Spacer()
                if busy {
                    ProgressView()
                }
            }

            if !status.isEmpty {
                Text(status)
                    .font(.caption)
                    .foregroundStyle(Color(red: 0.08, green: 0.65, blue: 0.58))
            }
            if !errorText.isEmpty {
                Text(errorText)
                    .font(.caption)
                    .foregroundStyle(.red)
            }

            ForEach(HomeToolboxCatalog.sections) { section in
                VStack(alignment: .leading, spacing: 10) {
                    Text(lang.t(section.titleKey))
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(.secondary)
                    LazyVGrid(columns: columns, spacing: 14) {
                        ForEach(section.tools) { tool in
                            toolButton(tool)
                        }
                    }
                }
            }
        }
        .sheet(item: $soonTool) { tool in
            ComingSoonSheet(tool: tool, onPaywall: onPaywall)
        }
        .sheet(isPresented: $showOCR) {
            OCRResultSheet(text: ocrText)
        }
        .sheet(item: Binding(
            get: { previewURL.map { IdentifiedURL(url: $0) } },
            set: { previewURL = $0?.url }
        )) { item in
            FilePreviewSheet(url: item.url) {
                previewURL = nil
            }
        }
        .fileImporter(
            isPresented: $showMergeImporter,
            allowedContentTypes: [.pdf],
            allowsMultipleSelection: true
        ) { result in
            if case .success(let urls) = result {
                runMerge(urls)
            }
        }
        .sheet(isPresented: $showEncrypt) {
            if let url = encryptURL {
                EncryptPasswordSheet(url: url) { out in
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        }
        .sheet(isPresented: $showQR) {
            QRToolSheet(seedText: hub.pendingName ?? "ContractScan")
        }
        .sheet(isPresented: $showPageSort) {
            if let url = pageSortURL {
                PageSortSheet(url: url) { out in
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                    hub.ingestFile(out)
                }
            }
        }
    }

    private func toolButton(_ tool: ToolboxTool) -> some View {
        Button {
            handle(tool)
        } label: {
            VStack(spacing: 6) {
                ZStack {
                    RoundedRectangle(cornerRadius: 14)
                        .fill(tool.tint.opacity(0.12))
                        .frame(width: 52, height: 52)
                    Image(systemName: tool.icon)
                        .font(.system(size: 22, weight: .semibold))
                        .foregroundStyle(tool.tint)
                }
                Text(lang.t(tool.titleKey))
                    .font(.caption2)
                    .foregroundStyle(.primary)
                    .multilineTextAlignment(.center)
                    .lineLimit(2)
                    .frame(height: 28)
            }
            .frame(maxWidth: .infinity)
        }
        .buttonStyle(.plain)
        .disabled(busy)
    }

    private func handle(_ tool: ToolboxTool) {
        errorText = ""
        status = ""
        switch tool.availability {
        case .soon:
            soonTool = tool
            return
        case .ready, .needsDoc:
            break
        }

        switch tool {
        case .scan, .idCard, .idPhoto, .scanBook:
            onScan()
        case .album:
            hub.showPhotoPicker = true
        case .file:
            hub.fileImporterTypes = [.pdf, .image]
            hub.showFileImporter = true
        case .seals, .esign:
            onOpenSeals()
        case .watermark:
            guard hub.pendingURL != nil else { needDoc(); return }
            hub.useSig = false
            hub.useSeal = true
            hub.showStampSheet = true
            status = lang.t("tools.watermark_hint")
        case .hd:
            runFileTool { url in
                let out = try DocToolkit.enhanceHD(url: url)
                await MainActor.run {
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        case .compress:
            runFileTool { url in
                let out = try DocToolkit.compressFile(url: url)
                await MainActor.run {
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        case .pagesToImages:
            runFileTool { url in
                let imgs = try DocToolkit.pdfPagesAsImages(url: url)
                let outs = try DocToolkit.savePagesAsImages(imgs, namePrefix: url.deletingPathExtension().lastPathComponent)
                await MainActor.run {
                    status = lang.tf("tools.pages_done", outs.count)
                    previewURL = outs.first
                }
            }
        case .longImage:
            runFileTool { url in
                let imgs = try DocToolkit.pdfPagesAsImages(url: url)
                let long = try DocToolkit.makeLongImage(imgs)
                guard let data = long.jpegData(compressionQuality: 0.85) else {
                    throw DocToolkit.ToolkitError.failed("Conversion failed.")
                }
                let name = url.deletingPathExtension().lastPathComponent + "_long.jpg"
                let out = try LocalVault.saveStamped(data: data, filename: name)
                await MainActor.run {
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        case .ocr:
            runFileTool { url in
                let text = try await DocToolkit.extractText(fromFile: url)
                await MainActor.run {
                    ocrText = text
                    showOCR = true
                    status = lang.t("tools.ocr_done")
                }
            }
        case .printDoc:
            guard let url = hub.pendingURL ?? LocalVault.listStamped().first?.url else {
                needDoc(); return
            }
            PrintHelper.printFile(url)
        case .merge:
            showMergeImporter = true
        case .extract:
            runFileTool { url in
                let out = try DocToolkit.extractFirstPages(url: url, count: 1)
                await MainActor.run {
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        case .pageSort:
            guard let url = hub.pendingURL ?? LocalVault.listStamped().first(where: {
                $0.url.pathExtension.lowercased() == "pdf"
            })?.url else {
                needDoc(); return
            }
            pageSortURL = url
            showPageSort = true
        case .removeMark:
            runFileTool { url in
                let out = try DocToolkit.removeRedMarks(url: url)
                await MainActor.run {
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        case .aiErase:
            runFileTool { url in
                let out = try DocToolkit.smartClean(url: url)
                await MainActor.run {
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        case .encrypt:
            guard let url = hub.pendingURL ?? LocalVault.listStamped().first?.url else {
                needDoc(); return
            }
            encryptURL = url
            showEncrypt = true
        case .toWord:
            runFileTool { url in
                let out = try await DocToolkit.exportRTF(fromFile: url)
                await MainActor.run {
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        case .toExcel:
            runFileTool { url in
                let out = try await DocToolkit.exportCSV(fromFile: url)
                await MainActor.run {
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        case .toPPT:
            runFileTool { url in
                let out = try DocToolkit.exportSlidesPDF(url: url)
                await MainActor.run {
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                }
            }
        case .qrCode:
            showQR = true
        default:
            soonTool = tool
        }
    }

    private func needDoc() {
        errorText = lang.t("tools.need_doc")
    }

    private func runFileTool(_ work: @escaping (URL) async throws -> Void) {
        guard let url = hub.pendingURL ?? LocalVault.listStamped().first?.url else {
            needDoc()
            return
        }
        busy = true
        Task {
            do {
                try await work(url)
            } catch {
                await MainActor.run { errorText = error.localizedDescription }
            }
            await MainActor.run { busy = false }
        }
    }

    private func runMerge(_ urls: [URL]) {
        guard urls.count >= 2 else {
            errorText = lang.t("tools.merge_need")
            return
        }
        busy = true
        DispatchQueue.global(qos: .userInitiated).async {
            do {
                // Copy security-scoped into temp first
                var local: [URL] = []
                for u in urls {
                    let accessed = u.startAccessingSecurityScopedResource()
                    defer { if accessed { u.stopAccessingSecurityScopedResource() } }
                    let data = try Data(contentsOf: u)
                    let tmp = FileManager.default.temporaryDirectory.appendingPathComponent(u.lastPathComponent)
                    try data.write(to: tmp)
                    local.append(tmp)
                }
                let out = try DocToolkit.mergePDFs(local)
                DispatchQueue.main.async {
                    busy = false
                    status = lang.tf("tools.saved", out.lastPathComponent)
                    previewURL = out
                    onOpenFiles()
                }
            } catch {
                DispatchQueue.main.async {
                    busy = false
                    errorText = error.localizedDescription
                }
            }
        }
    }
}

private struct IdentifiedURL: Identifiable {
    let url: URL
    var id: String { url.path }
}

struct ComingSoonSheet: View {
    let tool: ToolboxTool
    var onPaywall: () -> Void
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject var lang: LanguageStore
    @EnvironmentObject var pro: ProStore

    var body: some View {
        NavigationStack {
            VStack(spacing: 18) {
                Image(systemName: tool.icon)
                    .font(.system(size: 44))
                    .foregroundStyle(tool.tint)
                    .padding(.top, 24)
                Text(lang.t(tool.titleKey))
                    .font(.title2.bold())
                Text(lang.t("tools.soon_body"))
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
                    .padding(.horizontal, 24)
                if !pro.isPro {
                    Button(lang.t("settings.upgrade"), action: onPaywall)
                        .buttonStyle(.borderedProminent)
                        .tint(Color(red: 0.08, green: 0.65, blue: 0.58))
                }
                Spacer()
            }
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(lang.t("stamp.done")) { dismiss() }
                }
            }
        }
        .presentationDetents([.medium])
    }
}

struct OCRResultSheet: View {
    let text: String
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject var lang: LanguageStore

    var body: some View {
        NavigationStack {
            ScrollView {
                Text(text)
                    .font(.body)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .textSelection(.enabled)
            }
            .navigationTitle(lang.t("tools.ocr"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(lang.t("stamp.done")) { dismiss() }
                }
                ToolbarItem(placement: .primaryAction) {
                    Button(lang.t("tools.copy")) {
                        UIPasteboard.general.string = text
                    }
                }
            }
        }
    }
}

struct EncryptPasswordSheet: View {
    let url: URL
    var onDone: (URL) -> Void
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject var lang: LanguageStore
    @State private var password = ""
    @State private var errorText = ""
    @State private var busy = false

    var body: some View {
        NavigationStack {
            Form {
                Section(lang.t("tools.encrypt")) {
                    SecureField(lang.t("tools.encrypt_hint"), text: $password)
                        .textContentType(.newPassword)
                    Text(lang.t("tools.encrypt_tip"))
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
                if !errorText.isEmpty {
                    Text(errorText).foregroundStyle(.red).font(.footnote)
                }
                Button {
                    busy = true
                    errorText = ""
                    DispatchQueue.global(qos: .userInitiated).async {
                        do {
                            let out = try DocToolkit.encryptPDF(url: url, password: password)
                            DispatchQueue.main.async {
                                busy = false
                                onDone(out)
                                dismiss()
                            }
                        } catch {
                            DispatchQueue.main.async {
                                busy = false
                                errorText = error.localizedDescription
                            }
                        }
                    }
                } label: {
                    if busy { ProgressView() } else { Text(lang.t("tools.encrypt_go")) }
                }
                .disabled(busy || password.count < 4)
            }
            .navigationTitle(lang.t("tools.encrypt"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(lang.t("stamp.done")) { dismiss() }
                }
            }
        }
        .presentationDetents([.medium])
    }
}

struct QRToolSheet: View {
    let seedText: String
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject var lang: LanguageStore
    @State private var text: String = ""
    @State private var qr: UIImage?
    @State private var shareItems: [Any] = []
    @State private var showShare = false

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                TextField(lang.t("tools.qr_input"), text: $text, axis: .vertical)
                    .textFieldStyle(.roundedBorder)
                    .lineLimit(3...6)
                    .padding(.horizontal)
                if let qr {
                    Image(uiImage: qr)
                        .interpolation(.none)
                        .resizable()
                        .scaledToFit()
                        .frame(width: 220, height: 220)
                        .padding(12)
                        .background(Color.white)
                        .clipShape(RoundedRectangle(cornerRadius: 12))
                        .shadow(color: .black.opacity(0.08), radius: 6, y: 2)
                }
                Button(lang.t("tools.qr_make")) {
                    qr = DocToolkit.makeQRCodeImage(from: text.isEmpty ? seedText : text)
                }
                .buttonStyle(.borderedProminent)
                .tint(Color(red: 0.08, green: 0.65, blue: 0.58))
                if qr != nil {
                    Button(lang.t("stamp.share")) {
                        if let qr, let data = qr.pngData() {
                            let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("qr.png")
                            try? data.write(to: tmp)
                            shareItems = [tmp]
                            showShare = true
                        }
                    }
                    .buttonStyle(.bordered)
                }
                Spacer()
            }
            .padding(.top, 12)
            .onAppear {
                text = seedText
                qr = DocToolkit.makeQRCodeImage(from: seedText)
            }
            .navigationTitle(lang.t("tools.qr"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(lang.t("stamp.done")) { dismiss() }
                }
            }
            .sheet(isPresented: $showShare) { ShareSheet(items: shareItems) }
        }
        .presentationDetents([.medium, .large])
    }
}

struct PageSortSheet: View {
    let url: URL
    var onDone: (URL) -> Void
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject var lang: LanguageStore
    @State private var order: [Int] = []
    @State private var thumbs: [UIImage] = []
    @State private var busy = false
    @State private var errorText = ""

    var body: some View {
        NavigationStack {
            Group {
                if thumbs.isEmpty {
                    ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
                } else {
                    List {
                        ForEach(Array(order.enumerated()), id: \.offset) { _, pageIdx in
                            HStack(spacing: 12) {
                                Image(uiImage: thumbs[pageIdx])
                                    .resizable()
                                    .scaledToFit()
                                    .frame(width: 56, height: 72)
                                    .background(Color(white: 0.95))
                                    .clipShape(RoundedRectangle(cornerRadius: 6))
                                Text(lang.tf("tools.page_n", pageIdx + 1))
                                Spacer()
                                Image(systemName: "line.3.horizontal")
                                    .foregroundStyle(.secondary)
                            }
                        }
                        .onMove { from, to in
                            order.move(fromOffsets: from, toOffset: to)
                        }
                    }
                    .environment(\.editMode, .constant(.active))
                }
            }
            .navigationTitle(lang.t("tools.page_sort"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(lang.t("stamp.done")) { dismiss() }
                }
                ToolbarItem(placement: .primaryAction) {
                    Button(lang.t("tools.page_sort_save")) {
                        busy = true
                        DispatchQueue.global(qos: .userInitiated).async {
                            do {
                                let out = try DocToolkit.reorderPDF(url: url, order: order)
                                DispatchQueue.main.async {
                                    busy = false
                                    onDone(out)
                                    dismiss()
                                }
                            } catch {
                                DispatchQueue.main.async {
                                    busy = false
                                    errorText = error.localizedDescription
                                }
                            }
                        }
                    }
                    .disabled(busy || order.count < 2)
                }
            }
            .overlay {
                if !errorText.isEmpty {
                    Text(errorText).foregroundStyle(.red).padding()
                }
            }
            .onAppear { load() }
        }
    }

    private func load() {
        DispatchQueue.global(qos: .userInitiated).async {
            let imgs = (try? DocToolkit.pdfPagesAsImages(url: url, maxPages: 40)) ?? []
            DispatchQueue.main.async {
                thumbs = imgs
                order = Array(imgs.indices)
            }
        }
    }
}

enum PrintHelper {
    static func printFile(_ url: URL) {
        let vc = UIPrintInteractionController.shared
        let info = UIPrintInfo.printInfo()
        info.outputType = .general
        info.jobName = url.lastPathComponent
        vc.printInfo = info
        vc.printingItem = url
        vc.present(animated: true)
    }
}
