// Legacy shell kept for reference; app entry is StampLocalApp in StampLocalRootView.swift
// (Chinese internal UI retired — iOS is now StampLocal commercial English build)

import PhotosUI
import SwiftUI
import UniformTypeIdentifiers
import VisionKit

enum WxGuideKind { case doc, image }

private let zzNavy = Color(red: 0.12, green: 0.23, blue: 0.54)
private let zzTeal = Color(red: 0.08, green: 0.72, blue: 0.65)

/// 扫描全能王式壳：首页 / 全部文档 / 中间扫描+ / 工具 / 我的
struct MainShellView: View {
    var onLogout: (() -> Void)? = nil
    @StateObject private var hub = StampHub()
    @State private var tab = 0
    @State private var showScan = false

    var body: some View {
        ZStack(alignment: .bottom) {
            Group {
                switch tab {
                case 0:
                    HomeCamStyleView(
                        hub: hub,
                        onScan: { showScan = true },
                        onOpenDocs: { tab = 1 },
                        onOpenTools: { tab = 3 },
                        onOpenMe: { tab = 4 }
                    )
                case 1: VaultHomeView()
                case 3: ToolsCamStyleView(hub: hub)
                default: PrivacySettingsView(onLogout: onLogout)
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)

            CamTabBar(tab: $tab, onScan: { showScan = true })
        }
        .ignoresSafeArea(.keyboard)
        .fullScreenCover(isPresented: $showScan) {
            if VNDocumentCameraViewController.isSupported {
                DocumentCameraView(
                    onFinish: { pages in
                        showScan = false
                        hub.ingestImages(pages, namePrefix: "扫描")
                        tab = 0
                        hub.showStampSheet = true
                    },
                    onCancel: { showScan = false }
                )
                .ignoresSafeArea()
            } else {
                CameraPicker { img in
                    showScan = false
                    if let img {
                        hub.ingestImages([img], namePrefix: "拍照")
                        hub.showStampSheet = true
                    }
                }
            }
        }
        .sheet(isPresented: $hub.showStampSheet) {
            StampSheetView(hub: hub)
        }
        .onOpenURL { url in
            hub.ingestFile(url)
            hub.showStampSheet = true
        }
        .environmentObject(hub)
    }
}

final class StampHub: ObservableObject {
    @Published var seals = SealCatalog.all
    @Published var selectedIndex = 0
    @Published var pendingName: String?
    @Published var pendingURL: URL?
    @Published var preview: UIImage?
    @Published var enhanceMode: ScanEnhance.Mode = .enhance
    @Published var status = ""
    @Published var errorText = ""
    @Published var busy = false
    @Published var resultURL: URL?
    @Published var showStampSheet = false
    @Published var showDocSheet = false
    @Published var showImgSheet = false
    @Published var showWxGuide = false
    @Published var wxGuideKind: WxGuideKind = .doc
    @Published var showFileImporter = false
    @Published var fileImporterTypes: [UTType] = [.pdf, .image]
    @Published var showPhotoPicker = false
    @Published var photoItem: PhotosPickerItem?
    @Published var shareItems: [Any] = []
    @Published var showShare = false
    @Published var placement: SealPlacement = .default
    @Published var placePageImage: UIImage?

    var selectedSeal: SealItem? {
        guard !seals.isEmpty else { return nil }
        return seals[min(max(0, selectedIndex), seals.count - 1)]
    }

    func stepSeal(_ d: Int) {
        guard !seals.isEmpty else { return }
        let n = seals.count
        selectedIndex = ((selectedIndex + d) % n + n) % n
    }

    func clearResult() {
        preview = nil
        resultURL = nil
        status = ""
        errorText = ""
    }

    func preparePlacementPreview() {
        if let url = pendingURL {
            placePageImage = StampEngine.previewPage(fileURL: url) ?? preview
        } else {
            placePageImage = preview
        }
        if placePageImage == nil, let preview {
            placePageImage = preview
        }
    }

    func ingestFile(_ url: URL) {
        clearResult()
        placement = .default
        placePageImage = nil
        let accessed = url.startAccessingSecurityScopedResource()
        defer { if accessed { url.stopAccessingSecurityScopedResource() } }
        do {
            let data = try Data(contentsOf: url)
            let name = url.lastPathComponent
            let tmp = FileManager.default.temporaryDirectory.appendingPathComponent(name)
            try data.write(to: tmp)
            _ = try? LocalVault.saveOriginal(from: tmp, preferredName: name)
            if ["png", "jpg", "jpeg", "heic"].contains(url.pathExtension.lowercased()),
               let img = UIImage(data: data) {
                let processed = ScanEnhance.apply(ScanEnhance.autoCropDocument(img), mode: enhanceMode)
                if let jpg = processed.jpegData(compressionQuality: 0.92) {
                    let outName = (name as NSString).deletingPathExtension + "_扫描.jpg"
                    let out = FileManager.default.temporaryDirectory.appendingPathComponent(outName)
                    try jpg.write(to: out)
                    pendingURL = out
                    pendingName = outName
                    preview = processed
                    placePageImage = processed
                    status = "已导入：\(outName)"
                    return
                }
            }
            pendingURL = tmp
            pendingName = name
            placePageImage = StampEngine.previewPage(fileURL: tmp)
            status = "已导入：\(name)"
        } catch {
            errorText = error.localizedDescription
        }
    }

    func ingestImages(_ images: [UIImage], namePrefix: String) {
        clearResult()
        placement = .default
        placePageImage = nil
        guard !images.isEmpty else { return }
        let processed = images.map { ScanEnhance.apply(ScanEnhance.autoCropDocument($0), mode: enhanceMode) }
        if processed.count == 1, let img = processed.first, let data = img.jpegData(compressionQuality: 0.92) {
            let name = "\(namePrefix)_\(Self.stampTime()).jpg"
            let tmp = FileManager.default.temporaryDirectory.appendingPathComponent(name)
            do {
                try data.write(to: tmp)
                _ = try? LocalVault.saveOriginal(data: data, filename: name)
                pendingURL = tmp
                pendingName = name
                preview = img
                placePageImage = img
                status = "已准备：\(name)"
            } catch { errorText = error.localizedDescription }
            return
        }
        guard let pdf = PDFBuilder.pdfData(from: processed) else {
            errorText = "生成扫描 PDF 失败"
            return
        }
        let name = "\(namePrefix)_\(Self.stampTime()).pdf"
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent(name)
        do {
            try pdf.write(to: tmp)
            _ = try? LocalVault.saveOriginal(data: pdf, filename: name)
            pendingURL = tmp
            pendingName = name
            preview = processed.last
            placePageImage = processed.last
            status = "已扫描 \(processed.count) 页"
        } catch { errorText = error.localizedDescription }
    }

    func runStamp() {
        errorText = ""
        status = ""
        guard let seal = selectedSeal else { errorText = "请先选章"; return }
        guard let url = pendingURL else { errorText = "请先扫描或导入合同"; return }
        var place = placement
        place.clamp()
        busy = true
        DispatchQueue.global(qos: .userInitiated).async {
            do {
                let result = try StampEngine.stamp(
                    fileURL: url,
                    seal: seal.image,
                    sealId: seal.id,
                    placement: place
                )
                let saved = try LocalVault.saveStamped(data: result.data, filename: result.filename)
                DispatchQueue.main.async {
                    self.busy = false
                    self.resultURL = saved
                    self.preview = result.preview
                    self.placePageImage = result.preview
                    self.status = "搞定了：\(saved.lastPathComponent)"
                    self.shareItems = [saved]
                }
            } catch {
                DispatchQueue.main.async {
                    self.busy = false
                    self.errorText = error.localizedDescription
                }
            }
        }
    }

    private static func stampTime() -> String {
        let df = DateFormatter()
        df.dateFormat = "yyyyMMdd_HHmmss"
        return df.string(from: Date())
    }
}

// MARK: - 底栏（中间凸起扫描键）

struct CamTabBar: View {
    @Binding var tab: Int
    var onScan: () -> Void

    var body: some View {
        HStack(alignment: .bottom, spacing: 0) {
            tabBtn(0, "首页", "house.fill")
            tabBtn(1, "全部文档", "doc.on.doc.fill")
            Button(action: onScan) {
                ZStack {
                    Circle()
                        .fill(zzTeal)
                        .frame(width: 58, height: 58)
                        .shadow(color: zzTeal.opacity(0.35), radius: 8, y: 3)
                    Image(systemName: "camera.fill")
                        .font(.system(size: 22, weight: .semibold))
                        .foregroundStyle(.white)
                }
                .offset(y: -14)
            }
            .frame(maxWidth: .infinity)
            tabBtn(3, "工具箱", "square.grid.2x2.fill")
            tabBtn(4, "我的", "person.fill")
        }
        .padding(.horizontal, 6)
        .padding(.top, 8)
        .padding(.bottom, 10)
        .background(
            Color.white
                .shadow(color: .black.opacity(0.06), radius: 8, y: -2)
                .ignoresSafeArea(edges: .bottom)
        )
    }

    private func tabBtn(_ id: Int, _ title: String, _ icon: String) -> some View {
        Button {
            tab = id
        } label: {
            VStack(spacing: 4) {
                Image(systemName: icon)
                    .font(.system(size: 18))
                Text(title)
                    .font(.system(size: 10))
            }
            .foregroundStyle(tab == id ? zzTeal : Color.gray)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 4)
        }
        .buttonStyle(.plain)
    }
}

// MARK: - 首页（圆标网格 + 最近文档）

struct HomeCamStyleView: View {
    @ObservedObject var hub: StampHub
    var onScan: () -> Void
    var onOpenDocs: () -> Void
    var onOpenTools: () -> Void
    var onOpenMe: () -> Void
    @State private var recent: [LocalVault.Item] = []
    @State private var query = ""

    private let tools: [(String, String, Color, String)] = [
        ("智能扫描", "doc.viewfinder", zzTeal, "scan"),
        ("导入图片", "photo.on.rectangle.angled", Color.blue, "img"),
        ("导入文档", "doc.badge.plus", Color.indigo, "doc"),
        ("盖公章", "checkmark.seal.fill", Color.red.opacity(0.85), "seal"),
        ("已盖章", "folder.fill", Color.orange, "vault"),
        ("扫描增强", "slider.horizontal.3", Color.cyan, "enhance"),
        ("本机保密", "lock.shield.fill", Color.green, "privacy"),
        ("全部", "ellipsis.circle.fill", Color.gray, "all"),
    ]

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    // 搜索
                    HStack {
                        Image(systemName: "magnifyingglass").foregroundStyle(.secondary)
                        TextField("搜索本机合同、已盖章文件", text: $query)
                            .textInputAutocapitalization(.never)
                    }
                    .padding(12)
                    .background(Color(white: 0.95))
                    .clipShape(RoundedRectangle(cornerRadius: 14))

                    // 保密条
                    HStack(spacing: 8) {
                        Image(systemName: "lock.shield.fill").foregroundStyle(zzTeal)
                        Text("公司自用 · 数据只在本机，不走外部云")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    }
                    .padding(10)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(zzTeal.opacity(0.08))
                    .clipShape(RoundedRectangle(cornerRadius: 12))

                    // 圆标网格 2×4
                    LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 12), count: 4), spacing: 16) {
                        ForEach(tools, id: \.0) { item in
                            Button { tap(item.3) } label: {
                                VStack(spacing: 8) {
                                    ZStack {
                                        Circle().fill(item.2.opacity(0.15)).frame(width: 54, height: 54)
                                        Image(systemName: item.1)
                                            .font(.system(size: 22, weight: .semibold))
                                            .foregroundStyle(item.2)
                                    }
                                    Text(item.0)
                                        .font(.system(size: 12))
                                        .foregroundStyle(.primary)
                                        .lineLimit(1)
                                }
                            }
                            .buttonStyle(.plain)
                        }
                    }
                    .padding(.vertical, 4)

                    // 最近文档
                    HStack {
                        Text("最近文档").font(.headline)
                        Spacer()
                        Button("全部文档 ›") { onOpenDocs() }
                            .font(.subheadline)
                            .foregroundStyle(zzTeal)
                    }

                    let filtered = recent.filter {
                        query.isEmpty || $0.name.localizedCaseInsensitiveContains(query)
                    }
                    if filtered.isEmpty {
                        VStack(spacing: 12) {
                            Image(systemName: "doc.text.magnifyingglass")
                                .font(.system(size: 48))
                                .foregroundStyle(.secondary.opacity(0.5))
                            Text("最近还没有扫描和盖章过的文档")
                                .font(.subheadline)
                                .foregroundStyle(.secondary)
                            Text("点下方相机开始扫描，或点「导入图片 / 导入文档」")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                                .multilineTextAlignment(.center)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 36)
                    } else {
                        ForEach(filtered.prefix(20)) { item in
                            Button {
                                hub.pendingURL = item.url
                                hub.pendingName = item.name
                                hub.placement = .default
                                hub.preparePlacementPreview()
                                hub.showStampSheet = true
                            } label: {
                                recentDocRow(item)
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
                .padding(16)
                .padding(.bottom, 90)
            }
            .background(Color(white: 0.98))
            .navigationTitle("合同盖章")
            .navigationBarTitleDisplayMode(.inline)
            .onAppear { reload() }
            .confirmationDialog("导入文档", isPresented: $hub.showDocSheet, titleVisibility: .visible) {
                Button("微信文件") { hub.wxGuideKind = .doc; hub.showWxGuide = true }
                Button("手机文件") {
                    hub.fileImporterTypes = [.pdf, .image, .data]
                    hub.showFileImporter = true
                }
                Button("取消", role: .cancel) {}
            }
            .confirmationDialog("导入图片", isPresented: $hub.showImgSheet, titleVisibility: .visible) {
                Button("微信图片") { hub.wxGuideKind = .image; hub.showWxGuide = true }
                Button("系统相册") { hub.showPhotoPicker = true }
                Button("取消", role: .cancel) {}
            }
            .sheet(isPresented: $hub.showWxGuide) {
                WeChatImportGuide(kind: hub.wxGuideKind) {
                    hub.showWxGuide = false
                    hub.fileImporterTypes = hub.wxGuideKind == .doc ? [.pdf, .image, .data] : [.image, .png, .jpeg, .heic]
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) { hub.showFileImporter = true }
                }
            }
            .fileImporter(isPresented: $hub.showFileImporter, allowedContentTypes: hub.fileImporterTypes, allowsMultipleSelection: false) { result in
                if case .success(let urls) = result, let url = urls.first {
                    hub.ingestFile(url)
                    hub.showStampSheet = true
                }
            }
            .photosPicker(isPresented: $hub.showPhotoPicker, selection: $hub.photoItem, matching: .images)
            .onChange(of: hub.photoItem) { item in
                guard let item else { return }
                Task {
                    if let data = try? await item.loadTransferable(type: Data.self), let img = UIImage(data: data) {
                        await MainActor.run {
                            hub.ingestImages([img], namePrefix: "相册")
                            hub.showStampSheet = true
                        }
                    }
                }
            }
        }
    }

    private func recentDocRow(_ item: LocalVault.Item) -> some View {
        HStack(spacing: 12) {
            RoundedRectangle(cornerRadius: 8)
                .fill(item.isStamped ? Color.red.opacity(0.12) : Color.blue.opacity(0.12))
                .frame(width: 44, height: 54)
                .overlay(
                    Image(systemName: item.isStamped ? "checkmark.seal.fill" : "doc.fill")
                        .foregroundStyle(item.isStamped ? Color.red : Color.blue)
                )
            VStack(alignment: .leading, spacing: 4) {
                Text(item.name).font(.subheadline.weight(.medium)).lineLimit(1)
                Text("\(item.sizeText) · \(item.date.formatted(date: .abbreviated, time: .shortened))")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            Spacer()
            Image(systemName: "chevron.right").font(.caption).foregroundStyle(.tertiary)
        }
        .padding(10)
        .background(Color.white)
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }

    private func reload() {
        recent = (LocalVault.listStamped() + LocalVault.listOriginals()).sorted { $0.date > $1.date }
    }

    private func tap(_ id: String) {
        switch id {
        case "scan": onScan()
        case "img": hub.showImgSheet = true
        case "doc": hub.showDocSheet = true
        case "seal": hub.showStampSheet = true
        case "vault": onOpenDocs()
        case "enhance", "all": onOpenTools()
        case "privacy": onOpenMe()
        default: break
        }
    }
}

// MARK: - 工具箱（精简全能王 PDF 工具感）

struct ToolsCamStyleView: View {
    @ObservedObject var hub: StampHub

    private let rows: [(String, [(String, String, Color)])] = [
        ("合同盖章", [
            ("盖公章", "checkmark.seal.fill", .red),
            ("选公司章", "checkmark.seal", zzNavy),
            ("扫描增强", "wand.and.stars", .cyan),
        ]),
        ("本机处理", [
            ("合并说明", "square.on.square", .blue),
            ("导出分享", "square.and.arrow.up", .indigo),
            ("清空缓存", "trash", .gray),
        ]),
    ]

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    Text("只保留公司合同所需能力，不做外部云转换，保证保密。")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                        .padding(.horizontal, 4)

                    ForEach(rows, id: \.0) { section in
                        Text(section.0).font(.headline)
                        LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 4), spacing: 16) {
                            ForEach(section.1, id: \.0) { t in
                                Button {
                                    if t.0.contains("盖") || t.0.contains("章") {
                                        hub.showStampSheet = true
                                    } else if t.0.contains("清空") {
                                        try? LocalVault.clearAll()
                                    } else if t.0.contains("分享"), let u = hub.resultURL ?? hub.pendingURL {
                                        hub.shareItems = [u]
                                        hub.showShare = true
                                    } else {
                                        hub.showStampSheet = true
                                    }
                                } label: {
                                    VStack(spacing: 8) {
                                        Circle().fill(t.2.opacity(0.14)).frame(width: 52, height: 52)
                                            .overlay(Image(systemName: t.1).foregroundStyle(t.2).font(.title3))
                                        Text(t.0).font(.caption2).foregroundStyle(.primary)
                                    }
                                }
                                .buttonStyle(.plain)
                            }
                        }
                    }
                }
                .padding(16)
                .padding(.bottom, 90)
            }
            .background(Color(white: 0.98))
            .navigationTitle("工具箱")
            .navigationBarTitleDisplayMode(.inline)
            .sheet(isPresented: $hub.showShare) { ShareSheet(items: hub.shareItems) }
        }
    }
}

// MARK: - 盖章面板（导入后弹出）

struct StampSheetView: View {
    @ObservedObject var hub: StampHub
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 14) {
                    Text(hub.pendingName ?? "未选择合同")
                        .font(.subheadline)
                        .padding(10)
                        .frame(maxWidth: .infinity)
                        .background(Color(white: 0.95))
                        .clipShape(RoundedRectangle(cornerRadius: 10))

                    // 左右箭头选章
                    HStack(spacing: 8) {
                        Button { hub.stepSeal(-1) } label: {
                            Image(systemName: "chevron.left")
                                .font(.title2.bold())
                                .foregroundStyle(.white)
                                .frame(width: 44, height: 88)
                                .background(zzNavy)
                                .clipShape(RoundedRectangle(cornerRadius: 12))
                        }
                        VStack(spacing: 4) {
                            if let s = hub.selectedSeal {
                                Image(uiImage: s.image).resizable().scaledToFit().frame(width: 88, height: 88)
                                Text(s.short).font(.headline)
                                Text("\(hub.selectedIndex + 1)/\(hub.seals.count) · \(s.kind)")
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                        }
                        .frame(maxWidth: .infinity)
                        Button { hub.stepSeal(1) } label: {
                            Image(systemName: "chevron.right")
                                .font(.title2.bold())
                                .foregroundStyle(.white)
                                .frame(width: 44, height: 88)
                                .background(zzNavy)
                                .clipShape(RoundedRectangle(cornerRadius: 12))
                        }
                    }

                    // 自由摆章：拖动 + 双指缩放
                    if let page = hub.placePageImage ?? hub.preview, let seal = hub.selectedSeal {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("拖到要盖的位置 · 双指缩放大小 · 也可拖右下角圆点")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                            SealPlaceCanvas(
                                pageImage: page,
                                sealImage: seal.image,
                                placement: $hub.placement
                            )
                            HStack {
                                Text("大小")
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                                Slider(
                                    value: Binding(
                                        get: { Double(hub.placement.sizeRatio) },
                                        set: {
                                            var p = hub.placement
                                            p.sizeRatio = CGFloat($0)
                                            p.clamp()
                                            hub.placement = p
                                        }
                                    ),
                                    in: 0.10...0.55
                                )
                                Button("重置位置") {
                                    hub.placement = .default
                                }
                                .font(.caption)
                            }
                        }
                    } else if hub.preview != nil {
                        Image(uiImage: hub.preview!).resizable().scaledToFit().frame(maxHeight: 220)
                            .clipShape(RoundedRectangle(cornerRadius: 12))
                    }

                    Picker("效果", selection: $hub.enhanceMode) {
                        ForEach(ScanEnhance.Mode.allCases) { Text($0.rawValue).tag($0) }
                    }
                    .pickerStyle(.segmented)

                    if !hub.status.isEmpty {
                        Text(hub.status).font(.subheadline).foregroundStyle(zzTeal)
                    }
                    if !hub.errorText.isEmpty {
                        Text(hub.errorText).font(.subheadline).foregroundStyle(.red)
                    }

                    Button {
                        hub.runStamp()
                    } label: {
                        Text(hub.busy ? "盖章中…" : "确认盖章（仅存本机）")
                            .font(.headline)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 14)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(Color(red: 0.75, green: 0.12, blue: 0.16))
                    .disabled(hub.busy || hub.pendingURL == nil)

                    if hub.resultURL != nil {
                        Button("分享已盖章文件") {
                            if let u = hub.resultURL {
                                hub.shareItems = [u]
                                hub.showShare = true
                            }
                        }
                        .buttonStyle(.bordered)
                    }
                }
                .padding(16)
            }
            .navigationTitle("摆章盖章")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("完成") { dismiss() }
                }
            }
            .onAppear {
                hub.preparePlacementPreview()
            }
            .sheet(isPresented: $hub.showShare) { ShareSheet(items: hub.shareItems) }
        }
        .presentationDetents([.large])
    }
}

// MARK: - 文件 / 设置 / 辅助（沿用）

struct VaultHomeView: View {
    @State private var stamped: [LocalVault.Item] = []
    @State private var originals: [LocalVault.Item] = []
    @State private var shareItems: [Any] = []
    @State private var showShare = false
    @State private var segment = 0

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                Picker("", selection: $segment) {
                    Text("已盖章").tag(0)
                    Text("原稿备份").tag(1)
                }
                .pickerStyle(.segmented)
                .padding()
                let rows = segment == 0 ? stamped : originals
                if rows.isEmpty {
                    VStack(spacing: 12) {
                        Image(systemName: "folder")
                            .font(.system(size: 40))
                            .foregroundStyle(.secondary)
                        Text(segment == 0 ? "还没有已盖章文件" : "还没有原稿")
                            .foregroundStyle(.secondary)
                        Text("全部只存在本机")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else {
                    List {
                        ForEach(rows) { item in
                            VStack(alignment: .leading, spacing: 4) {
                                Text(item.name).font(.subheadline.weight(.semibold))
                                Text("\(item.sizeText) · \(item.date.formatted(date: .abbreviated, time: .shortened))")
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                            .swipeActions {
                                Button(role: .destructive) {
                                    try? LocalVault.delete(item); reload()
                                } label: { Text("删除") }
                                Button {
                                    shareItems = [item.url]; showShare = true
                                } label: { Text("分享") }
                            }
                        }
                    }
                    .listStyle(.plain)
                }
            }
            .navigationTitle("全部文档")
            .navigationBarTitleDisplayMode(.inline)
            .onAppear { reload() }
            .padding(.bottom, 70)
            .sheet(isPresented: $showShare) { ShareSheet(items: shareItems) }
        }
    }

    private func reload() {
        stamped = LocalVault.listStamped()
        originals = LocalVault.listOriginals()
    }
}

struct PrivacySettingsView: View {
    var onLogout: (() -> Void)? = nil
    @State private var usage = LocalVault.diskUsageText()
    @State private var confirmClear = false

    var body: some View {
        NavigationStack {
            List {
                Section("账号") {
                    HStack {
                        Text("当前用户"); Spacer()
                        Text(SealAuth.user).foregroundStyle(.secondary)
                    }
                    Button("退出登录", role: .destructive) {
                        onLogout?()
                    }
                }
                Section("数据保密") {
                    Label("扫描、盖章、存档全部在本机", systemImage: "iphone")
                    Label("不接入扫描全能王等外部云", systemImage: "xmark.icloud")
                    Label("集团印章封装在 App 内", systemImage: "checkmark.seal")
                    Label("需登录才能使用，防外人乱用", systemImage: "lock.fill")
                }
                Section("本机占用") {
                    HStack { Text("文件占用"); Spacer(); Text(usage).foregroundStyle(.secondary) }
                    Button("清空本机盖章与原稿", role: .destructive) { confirmClear = true }
                }
                Section("关于") {
                    HStack {
                        Text("版本"); Spacer()
                        Text(Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "—")
                            .foregroundStyle(.secondary)
                    }
                }
            }
            .navigationTitle("我的")
            .navigationBarTitleDisplayMode(.inline)
            .padding(.bottom, 70)
            .onAppear { usage = LocalVault.diskUsageText() }
            .confirmationDialog("确定清空？", isPresented: $confirmClear, titleVisibility: .visible) {
                Button("清空", role: .destructive) {
                    try? LocalVault.clearAll()
                    usage = LocalVault.diskUsageText()
                }
                Button("取消", role: .cancel) {}
            }
        }
    }
}

struct WeChatImportGuide: View {
    let kind: WxGuideKind
    let onContinue: () -> Void
    @Environment(\.dismiss) private var dismiss
    private var title: String { kind == .doc ? "从微信导入文件" : "从微信导入图片" }

    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 16) {
                Text("和扫描全能王一样从微信取文件，但只进本公司 App：")
                    .font(.headline)
                VStack(alignment: .leading, spacing: 10) {
                    tip("1", "点下方 →「浏览」→「微信」→ 选合同")
                    tip("2", "或微信里「用其他应用打开」→「泽众盖章扫描工具」")
                }
                .padding(12)
                .background(Color(white: 0.96))
                .clipShape(RoundedRectangle(cornerRadius: 12))
                Spacer()
                Button(action: onContinue) {
                    Text("打开文件选择（含微信）")
                        .font(.headline).frame(maxWidth: .infinity).padding(.vertical, 14)
                }
                .buttonStyle(.borderedProminent)
                .tint(zzTeal)
            }
            .padding(20)
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button("关闭") { dismiss() } } }
        }
        .presentationDetents([.medium, .large])
    }

    private func tip(_ n: String, _ text: String) -> some View {
        HStack(alignment: .top, spacing: 10) {
            Text(n).font(.caption.weight(.bold)).foregroundStyle(.white)
                .frame(width: 22, height: 22)
                .background(Circle().fill(zzTeal))
            Text(text).font(.subheadline)
        }
    }
}

struct CameraPicker: UIViewControllerRepresentable {
    var onFinish: (UIImage?) -> Void
    func makeUIViewController(context: Context) -> UIImagePickerController {
        let p = UIImagePickerController()
        p.sourceType = UIImagePickerController.isSourceTypeAvailable(.camera) ? .camera : .photoLibrary
        p.delegate = context.coordinator
        return p
    }
    func updateUIViewController(_ uiViewController: UIImagePickerController, context: Context) {}
    func makeCoordinator() -> Coord { Coord(onFinish: onFinish) }
    final class Coord: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let onFinish: (UIImage?) -> Void
        init(onFinish: @escaping (UIImage?) -> Void) { self.onFinish = onFinish }
        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { onFinish(nil) }
        func imagePickerController(_ picker: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            onFinish(info[.originalImage] as? UIImage)
        }
    }
}

struct ShareSheet: UIViewControllerRepresentable {
    let items: [Any]
    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: items, applicationActivities: nil)
    }
    func updateUIViewController(_ uiViewController: UIActivityViewController, context: Context) {}
}
