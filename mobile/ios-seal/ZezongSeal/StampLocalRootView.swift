import PhotosUI
import StoreKit
import SwiftUI
import UniformTypeIdentifiers
import VisionKit

private let brand = Color(red: 0.12, green: 0.23, blue: 0.54)
private let accent = Color(red: 0.08, green: 0.65, blue: 0.58)

@main
struct StampLocalApp: App {
    @StateObject private var seals = UserSealStore.shared
    @StateObject private var pro = ProStore.shared
    @StateObject private var lang = LanguageStore.shared

    var body: some Scene {
        WindowGroup {
            StampLocalRootView()
                .environmentObject(seals)
                .environmentObject(pro)
                .environmentObject(lang)
                .id(lang.code) // force refresh on language change
                .preferredColorScheme(.light)
        }
    }
}

struct StampLocalRootView: View {
    @EnvironmentObject var seals: UserSealStore
    @EnvironmentObject var pro: ProStore
    @EnvironmentObject var lang: LanguageStore
    @StateObject private var hub = StampHubEN()
    @State private var tab = 0
    @State private var showScan = false
    @State private var showPaywall = false

    var body: some View {
        TabView(selection: $tab) {
            HomeENView(
                hub: hub,
                onScan: { showScan = true },
                onPaywall: { showPaywall = true },
                onOpenSeals: { tab = 2 },
                onOpenFiles: { tab = 1 }
            )
                .tabItem { Label(lang.t("tab.stamp"), systemImage: "checkmark.seal.fill") }
                .tag(0)
            LibraryENView()
                .tabItem { Label(lang.t("tab.files"), systemImage: "folder.fill") }
                .tag(1)
            SealsENView(onPaywall: { showPaywall = true })
                .tabItem { Label(lang.t("tab.seals"), systemImage: "tray.and.arrow.down.fill") }
                .tag(2)
            SettingsENView(onPaywall: { showPaywall = true })
                .tabItem { Label(lang.t("tab.settings"), systemImage: "gearshape.fill") }
                .tag(3)
        }
        .tint(brand)
        .fullScreenCover(isPresented: $showScan) {
            if VNDocumentCameraViewController.isSupported {
                DocumentCameraView(
                    onFinish: { pages in
                        showScan = false
                        hub.ingestImages(pages, namePrefix: lang.t("prefix.scan"))
                        hub.showStampSheet = true
                    },
                    onCancel: { showScan = false }
                )
                .ignoresSafeArea()
            } else {
                CameraPicker { img in
                    showScan = false
                    if let img {
                        hub.ingestImages([img], namePrefix: lang.t("prefix.photo"))
                        hub.showStampSheet = true
                    }
                }
            }
        }
        .sheet(isPresented: $hub.showStampSheet) {
            StampSheetENView(hub: hub, onPaywall: { showPaywall = true })
        }
        .sheet(isPresented: $showPaywall) {
            PaywallView()
        }
        .fileImporter(
            isPresented: $hub.showFileImporter,
            allowedContentTypes: hub.fileImporterTypes,
            allowsMultipleSelection: false
        ) { result in
            if case .success(let urls) = result, let url = urls.first {
                hub.ingestFile(url)
                hub.showStampSheet = true
            }
        }
        .photosPicker(isPresented: $hub.showPhotoPicker, selection: $hub.photoItem, matching: .images)
        .onChange(of: hub.photoItem) { item in
            guard let item else { return }
            Task {
                if let data = try? await item.loadTransferable(type: Data.self),
                   let img = UIImage(data: data) {
                    await MainActor.run {
                        hub.ingestImages([img], namePrefix: lang.t("prefix.album"))
                        hub.showStampSheet = true
                    }
                }
            }
        }
        // Share is presented from StampSheetENView / Library — not here (nested sheet bug).
    }
}

// MARK: - Home

struct HomeENView: View {
    @ObservedObject var hub: StampHubEN
    var onScan: () -> Void
    var onPaywall: () -> Void
    var onOpenSeals: () -> Void
    var onOpenFiles: () -> Void
    @EnvironmentObject var pro: ProStore
    @EnvironmentObject var lang: LanguageStore

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(lang.t("brand.name"))
                            .font(.largeTitle.bold())
                            .foregroundStyle(brand)
                        Text(lang.t("home.tagline"))
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                    }

                    if !pro.isPro {
                        Button(action: onPaywall) {
                            HStack {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(lang.t("home.free_banner"))
                                        .font(.subheadline.weight(.semibold))
                                    Text(lang.t("home.pro_hint"))
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                Text("Pro")
                                    .font(.caption.bold())
                                    .padding(.horizontal, 10)
                                    .padding(.vertical, 6)
                                    .background(accent)
                                    .foregroundStyle(.white)
                                    .clipShape(Capsule())
                            }
                            .padding(14)
                            .background(Color(white: 0.95))
                            .clipShape(RoundedRectangle(cornerRadius: 14))
                        }
                        .buttonStyle(.plain)
                    }

                    LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 12) {
                        actionCard(lang.t("home.scan"), "doc.viewfinder", accent, onScan)
                        actionCard(lang.t("home.album"), "photo.on.rectangle", brand) { hub.showPhotoPicker = true }
                        actionCard(lang.t("home.import"), "folder.badge.plus", brand) {
                            hub.fileImporterTypes = [.pdf, .image]
                            hub.showFileImporter = true
                        }
                        actionCard(lang.t("home.my_seals"), "tray.and.arrow.down.fill", .orange, onOpenSeals)
                    }

                    if let name = hub.pendingName {
                        Text(lang.tf("home.ready", name))
                            .font(.footnote)
                            .foregroundStyle(accent)
                        Button(lang.t("home.continue")) { hub.showStampSheet = true }
                            .buttonStyle(.borderedProminent)
                            .tint(Color(red: 0.75, green: 0.12, blue: 0.16))
                    }

                    // CamScanner-style toolbox under shortcuts
                    Divider().padding(.vertical, 4)
                    HomeToolboxView(
                        hub: hub,
                        onScan: onScan,
                        onPaywall: onPaywall,
                        onOpenSeals: onOpenSeals,
                        onOpenFiles: onOpenFiles
                    )
                }
                .padding(20)
            }
            .background(Color(white: 0.97))
            .navigationBarTitleDisplayMode(.inline)
        }
    }

    private func actionCard(_ title: String, _ icon: String, _ color: Color, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            VStack(spacing: 10) {
                Image(systemName: icon)
                    .font(.system(size: 28))
                    .foregroundStyle(color)
                Text(title)
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(.primary)
                    .multilineTextAlignment(.center)
            }
            .frame(maxWidth: .infinity, minHeight: 100)
            .background(Color.white)
            .clipShape(RoundedRectangle(cornerRadius: 16))
            .shadow(color: .black.opacity(0.05), radius: 6, y: 2)
        }
        .buttonStyle(.plain)
    }
}

// MARK: - Stamp sheet

struct StampSheetENView: View {
    @ObservedObject var hub: StampHubEN
    var onPaywall: () -> Void
    @EnvironmentObject var seals: UserSealStore
    @EnvironmentObject var pro: ProStore
    @EnvironmentObject var lang: LanguageStore
    @Environment(\.dismiss) private var dismiss
    @State private var sealPicker: PhotosPickerItem?
    @State private var sigPicker: PhotosPickerItem?

    private var selectedSeal: UserSealStore.Mark? {
        seals.seals.first(where: { $0.id == hub.selectedSealId }) ?? seals.seals.first
    }
    private var selectedSig: UserSealStore.Mark? {
        seals.signatures.first(where: { $0.id == hub.selectedSigId }) ?? seals.signatures.first
    }
    private var canStamp: Bool {
        hub.pendingURL != nil && (
            (hub.useSeal && selectedSeal != nil) || (hub.useSig && selectedSig != nil)
        )
    }
    private var placeOverlays: [PlaceOverlayItem] {
        var items: [PlaceOverlayItem] = []
        if hub.useSeal, let s = selectedSeal {
            items.append(PlaceOverlayItem(
                id: "seal:\(s.id)",
                image: s.image,
                placement: hub.sealPlacement,
                isActive: hub.placeFocus == .seal
            ))
        }
        if hub.useSig, let s = selectedSig {
            items.append(PlaceOverlayItem(
                id: "sig:\(s.id)",
                image: s.image,
                placement: hub.sigPlacement,
                isActive: hub.placeFocus == .signature
            ))
        }
        return items
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 14) {
                    Text(hub.pendingName ?? lang.t("stamp.no_doc"))
                        .font(.subheadline)
                        .frame(maxWidth: .infinity)
                        .padding(10)
                        .background(Color(white: 0.95))
                        .clipShape(RoundedRectangle(cornerRadius: 10))

                    markSection(
                        kind: .seal,
                        title: lang.t("stamp.your_seal"),
                        useTitle: lang.t("stamp.use_seal"),
                        uploadTitle: lang.t("stamp.upload_seal"),
                        emptyTitle: lang.t("stamp.empty_seal"),
                        emptyBody: lang.t("stamp.empty_seal_body"),
                        items: seals.seals,
                        useEnabled: $hub.useSeal,
                        selectedId: $hub.selectedSealId,
                        picker: $sealPicker
                    )

                    markSection(
                        kind: .signature,
                        title: lang.t("stamp.your_sig"),
                        useTitle: lang.t("stamp.use_sig"),
                        uploadTitle: lang.t("stamp.upload_sig"),
                        emptyTitle: lang.t("stamp.empty_sig"),
                        emptyBody: lang.t("stamp.empty_sig_body"),
                        items: seals.signatures,
                        useEnabled: $hub.useSig,
                        selectedId: $hub.selectedSigId,
                        picker: $sigPicker
                    )

                    if hub.pdfPageCount > 1 {
                        VStack(alignment: .leading, spacing: 8) {
                            Text(lang.t("stamp.page_target"))
                                .font(.headline)
                            Picker(lang.t("stamp.page_target"), selection: $hub.pageTarget) {
                                Text(lang.t("stamp.page_last")).tag(StampPageTarget.lastPage)
                                Text(lang.t("stamp.page_first")).tag(StampPageTarget.firstPage)
                                Text(lang.t("stamp.page_all")).tag(StampPageTarget.allPages)
                            }
                            .pickerStyle(.segmented)
                            .onChange(of: hub.pageTarget) { _ in
                                hub.preparePlacementPreview()
                            }
                        }
                    }

                    if let page = hub.placePageImage ?? hub.preview, !placeOverlays.isEmpty {
                        Text(lang.t("stamp.drag_hint"))
                            .font(.caption)
                            .foregroundStyle(.secondary)

                        if hub.useSeal && hub.useSig && selectedSeal != nil && selectedSig != nil {
                            Picker(lang.t("stamp.place_which"), selection: $hub.placeFocus) {
                                Text(lang.t("stamp.place_seal")).tag(StampHubEN.PlaceFocus.seal)
                                Text(lang.t("stamp.place_sig")).tag(StampHubEN.PlaceFocus.signature)
                            }
                            .pickerStyle(.segmented)
                        }

                        SealPlaceCanvas(pageImage: page, overlays: placeOverlays) { id, next in
                            if id.hasPrefix("seal:") {
                                hub.sealPlacement = next
                            } else {
                                hub.sigPlacement = next
                            }
                        }

                        HStack {
                            Text(lang.t("stamp.size")).font(.caption).foregroundStyle(.secondary)
                            Slider(
                                value: Binding(
                                    get: {
                                        Double(
                                            hub.placeFocus == .signature
                                            ? hub.sigPlacement.sizeRatio
                                            : hub.sealPlacement.sizeRatio
                                        )
                                    },
                                    set: {
                                        if hub.placeFocus == .signature {
                                            var p = hub.sigPlacement
                                            p.sizeRatio = CGFloat($0)
                                            p.clamp()
                                            hub.sigPlacement = p
                                        } else {
                                            var p = hub.sealPlacement
                                            p.sizeRatio = CGFloat($0)
                                            p.clamp()
                                            hub.sealPlacement = p
                                        }
                                    }
                                ),
                                in: 0.10...0.55
                            )
                            Button(lang.t("stamp.reset")) {
                                if hub.placeFocus == .signature {
                                    hub.sigPlacement = .defaultSignature
                                } else {
                                    hub.sealPlacement = .default
                                }
                            }
                            .font(.caption)
                        }
                        if !pro.isPro {
                            Text(lang.t("stamp.wm_hint"))
                                .font(.caption)
                                .foregroundStyle(.orange)
                            Button(lang.t("stamp.remove_wm"), action: onPaywall)
                                .font(.caption.weight(.semibold))
                        }
                    }

                    if !hub.status.isEmpty {
                        Text(hub.status).font(.subheadline).foregroundStyle(accent)
                    }
                    if !hub.errorText.isEmpty {
                        Text(hub.errorText).font(.subheadline).foregroundStyle(.red)
                    }

                    Button {
                        hub.runStamp(
                            seals: seals.seals,
                            signatures: seals.signatures,
                            isPro: pro.isPro
                        )
                    } label: {
                        Text(hub.busy ? lang.t("stamp.busy") : lang.t("stamp.action"))
                            .font(.headline)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 14)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(Color(red: 0.75, green: 0.12, blue: 0.16))
                    .disabled(hub.busy || !canStamp)

                    if hub.resultURL != nil {
                        Button {
                            hub.presentShare()
                        } label: {
                            Text(lang.t("stamp.share"))
                                .font(.headline)
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, 12)
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(brand)
                    }
                }
                .padding(16)
            }
            .navigationTitle(lang.t("stamp.title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(lang.t("stamp.done")) { dismiss() }
                }
            }
            .onAppear {
                hub.preparePlacementPreview()
                hub.ensureMarkSelection(seals: seals.seals, signatures: seals.signatures)
            }
            .onChange(of: sealPicker) { item in
                importMark(item, kind: .seal, nameKey: "stamp.default_name")
            }
            .onChange(of: sigPicker) { item in
                importMark(item, kind: .signature, nameKey: "stamp.default_sig")
            }
            .sheet(isPresented: $hub.showShare) {
                ShareSheet(items: hub.shareItems)
            }
        }
        .presentationDetents([.large])
    }

    @ViewBuilder
    private func markSection(
        kind: MarkKind,
        title: String,
        useTitle: String,
        uploadTitle: String,
        emptyTitle: String,
        emptyBody: String,
        items: [UserSealStore.Mark],
        useEnabled: Binding<Bool>,
        selectedId: Binding<String?>,
        picker: Binding<PhotosPickerItem?>
    ) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Toggle(isOn: Binding(
                    get: { useEnabled.wrappedValue },
                    set: { newVal in
                        if !newVal {
                            // Must keep at least one kind enabled when the other is usable.
                            let otherOn = (kind == .seal) ? hub.useSig : hub.useSeal
                            let otherHas = (kind == .seal)
                                ? (selectedSig != nil)
                                : (selectedSeal != nil)
                            if otherOn && otherHas {
                                useEnabled.wrappedValue = false
                            } else {
                                hub.errorText = lang.t("err.need_one_mark")
                            }
                        } else if items.isEmpty {
                            hub.errorText = lang.t(kind == .seal ? "stamp.empty_seal" : "stamp.empty_sig")
                        } else {
                            useEnabled.wrappedValue = true
                            hub.errorText = ""
                            if selectedId.wrappedValue == nil {
                                selectedId.wrappedValue = items.first?.id
                            }
                            hub.placeFocus = kind == .seal ? .seal : .signature
                        }
                    }
                )) {
                    Text(useTitle).font(.headline)
                }
                .tint(accent)
                Spacer()
                PhotosPicker(selection: picker, matching: .images) {
                    Label(uploadTitle, systemImage: "plus.circle.fill")
                        .font(.subheadline.weight(.semibold))
                }
            }
            if items.isEmpty {
                VStack(spacing: 6) {
                    Text(emptyTitle).font(.subheadline.weight(.semibold))
                    Text(emptyBody)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .multilineTextAlignment(.center)
                }
                .padding(12)
                .frame(maxWidth: .infinity)
                .background(Color(white: 0.96))
                .clipShape(RoundedRectangle(cornerRadius: 12))
            } else {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 12) {
                        ForEach(items) { s in
                            Button {
                                selectedId.wrappedValue = s.id
                                useEnabled.wrappedValue = true
                                hub.errorText = ""
                                hub.placeFocus = kind == .seal ? .seal : .signature
                            } label: {
                                VStack {
                                    Image(uiImage: s.image)
                                        .resizable()
                                        .scaledToFit()
                                        .frame(width: 72, height: 72)
                                    HStack(spacing: 4) {
                                        Image(systemName: (useEnabled.wrappedValue && selectedId.wrappedValue == s.id)
                                              ? "checkmark.circle.fill" : "circle")
                                            .foregroundStyle(
                                                (useEnabled.wrappedValue && selectedId.wrappedValue == s.id)
                                                ? accent : Color.secondary
                                            )
                                        Text(s.name)
                                            .font(.caption2)
                                            .lineLimit(1)
                                    }
                                }
                                .padding(8)
                                .background(
                                    (useEnabled.wrappedValue && selectedId.wrappedValue == s.id)
                                    ? accent.opacity(0.15) : Color.white
                                )
                                .overlay(
                                    RoundedRectangle(cornerRadius: 10)
                                        .stroke(
                                            (useEnabled.wrappedValue && selectedId.wrappedValue == s.id)
                                            ? accent : Color.clear,
                                            lineWidth: 2
                                        )
                                )
                                .clipShape(RoundedRectangle(cornerRadius: 10))
                                .opacity(useEnabled.wrappedValue ? 1 : 0.45)
                            }
                            .buttonStyle(.plain)
                            .onAppear {
                                if selectedId.wrappedValue == nil { selectedId.wrappedValue = s.id }
                            }
                        }
                    }
                }
            }
        }
    }

    private func importMark(_ item: PhotosPickerItem?, kind: MarkKind, nameKey: String) {
        guard let item else { return }
        Task {
            if let data = try? await item.loadTransferable(type: Data.self),
               let img = UIImage(data: data) {
                await MainActor.run {
                    do {
                        let created = try seals.add(image: img, name: lang.t(nameKey), kind: kind)
                        if kind == .seal {
                            hub.selectedSealId = created.id
                            hub.useSeal = true
                            hub.placeFocus = .seal
                        } else {
                            hub.selectedSigId = created.id
                            hub.useSig = true
                            hub.placeFocus = .signature
                        }
                        hub.errorText = ""
                    } catch {
                        let ns = error as NSError
                        if ns.domain == "StampLocal" && ns.code == 1 { onPaywall() }
                        hub.errorText = error.localizedDescription
                    }
                }
            }
        }
    }
}

// MARK: - Seals / Library / Settings / Paywall

struct SealsENView: View {
    var onPaywall: () -> Void
    @EnvironmentObject var seals: UserSealStore
    @EnvironmentObject var pro: ProStore
    @EnvironmentObject var lang: LanguageStore
    @State private var sealPicker: PhotosPickerItem?
    @State private var sigPicker: PhotosPickerItem?
    @State private var pendingDelete: UserSealStore.Mark?
    @State private var deleteError = ""

    var body: some View {
        NavigationStack {
            List {
                Section {
                    PhotosPicker(selection: $sealPicker, matching: .images) {
                        Label(lang.t("stamp.upload_seal"), systemImage: "plus.circle.fill")
                    }
                    PhotosPicker(selection: $sigPicker, matching: .images) {
                        Label(lang.t("stamp.upload_sig"), systemImage: "signature")
                    }
                    if !pro.isPro {
                        Text(lang.t("seals.quota"))
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        Text(seals.freeDeleteHint)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                }
                Section(lang.tf("seals.saved_seals", seals.seals.count)) {
                    if seals.seals.isEmpty {
                        Text(lang.t("stamp.empty_seal_body")).foregroundStyle(.secondary)
                    }
                    ForEach(seals.seals) { s in
                        markRow(s)
                    }
                }
                Section(lang.tf("seals.saved_sigs", seals.signatures.count)) {
                    if seals.signatures.isEmpty {
                        Text(lang.t("stamp.empty_sig_body")).foregroundStyle(.secondary)
                    }
                    ForEach(seals.signatures) { s in
                        markRow(s)
                    }
                }
                if !deleteError.isEmpty {
                    Section {
                        Text(deleteError).font(.footnote).foregroundStyle(.red)
                        if !pro.isPro {
                            Button(lang.t("settings.upgrade"), action: onPaywall)
                        }
                    }
                }
            }
            .navigationTitle(lang.t("seals.title"))
            .onChange(of: sealPicker) { item in importPick(item, kind: .seal) }
            .onChange(of: sigPicker) { item in importPick(item, kind: .signature) }
            .confirmationDialog(
                lang.t("seals.delete_confirm"),
                isPresented: Binding(
                    get: { pendingDelete != nil },
                    set: { if !$0 { pendingDelete = nil } }
                ),
                titleVisibility: .visible
            ) {
                Button(lang.t("seals.delete"), role: .destructive) {
                    if let m = pendingDelete {
                        do {
                            try seals.delete(m)
                            deleteError = ""
                        } catch {
                            deleteError = error.localizedDescription
                            if (error as NSError).code == 5 { onPaywall() }
                        }
                    }
                    pendingDelete = nil
                }
                Button(lang.t("stamp.done"), role: .cancel) { pendingDelete = nil }
            }
        }
    }

    private func markRow(_ s: UserSealStore.Mark) -> some View {
        HStack(spacing: 12) {
            Image(uiImage: s.image)
                .resizable()
                .scaledToFit()
                .frame(width: 48, height: 48)
                .padding(4)
                .background(Color(white: 0.95))
                .clipShape(RoundedRectangle(cornerRadius: 8))
            VStack(alignment: .leading, spacing: 2) {
                Text(s.name)
                Text(s.kind == .signature ? lang.t("stamp.kind_sig") : lang.t("stamp.kind_seal"))
                    .font(.caption2)
                    .foregroundStyle(.secondary)
            }
            Spacer()
            Button(role: .destructive) {
                pendingDelete = s
            } label: {
                Image(systemName: "trash")
                    .foregroundStyle(.red)
                    .padding(8)
            }
            .buttonStyle(.borderless)
        }
        .contentShape(Rectangle())
        .swipeActions(edge: .trailing, allowsFullSwipe: false) {
            Button(role: .destructive) { pendingDelete = s } label: {
                Label(lang.t("seals.delete"), systemImage: "trash")
            }
        }
        .contextMenu {
            Button(role: .destructive) { pendingDelete = s } label: {
                Label(lang.t("seals.delete"), systemImage: "trash")
            }
        }
    }

    private func importPick(_ item: PhotosPickerItem?, kind: MarkKind) {
        guard let item else { return }
        Task {
            if let data = try? await item.loadTransferable(type: Data.self),
               let img = UIImage(data: data) {
                await MainActor.run {
                    do {
                        _ = try seals.add(
                            image: img,
                            name: lang.t(kind == .signature ? "stamp.default_sig" : "stamp.default_name"),
                            kind: kind
                        )
                        deleteError = ""
                    } catch {
                        let ns = error as NSError
                        if ns.domain == "StampLocal" && ns.code == 1 { onPaywall() }
                        deleteError = error.localizedDescription
                    }
                }
            }
        }
    }
}

struct LibraryENView: View {
    @EnvironmentObject var lang: LanguageStore
    @State private var stamped: [LocalVault.Item] = []
    @State private var originals: [LocalVault.Item] = []
    @State private var segment = 0
    @State private var previewItem: LocalVault.Item?
    @State private var shareItems: [Any] = []
    @State private var showShare = false
    @State private var pendingDelete: LocalVault.Item?

    private var rows: [LocalVault.Item] { segment == 0 ? stamped : originals }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                Picker("", selection: $segment) {
                    Text(lang.t("files.stamped")).tag(0)
                    Text(lang.t("files.originals")).tag(1)
                }
                .pickerStyle(.segmented)
                .padding(.horizontal, 16)
                .padding(.vertical, 10)

                List {
                    if rows.isEmpty {
                        Text(segment == 0 ? lang.t("files.empty") : lang.t("files.empty_orig"))
                            .foregroundStyle(.secondary)
                    }
                    ForEach(rows) { item in
                        HStack(spacing: 10) {
                            Image(systemName: item.url.pathExtension.lowercased() == "pdf"
                                  ? "doc.richtext.fill" : "photo.fill")
                                .foregroundStyle(brand)
                                .frame(width: 28)

                            VStack(alignment: .leading, spacing: 4) {
                                Text(item.name)
                                    .foregroundStyle(.primary)
                                    .lineLimit(2)
                                Text("\(item.sizeText) · \(item.date.formatted(date: .abbreviated, time: .shortened))")
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                            }

                            Spacer(minLength: 8)

                            // Open
                            Button {
                                previewItem = item
                            } label: {
                                Image(systemName: "eye.circle.fill")
                                    .font(.system(size: 28))
                                    .foregroundStyle(brand)
                                    .accessibilityLabel(lang.t("files.open"))
                            }
                            .buttonStyle(.borderless)

                            // Delete
                            Button {
                                pendingDelete = item
                            } label: {
                                Image(systemName: "trash.circle.fill")
                                    .font(.system(size: 28))
                                    .foregroundStyle(Color(red: 0.85, green: 0.2, blue: 0.2))
                                    .accessibilityLabel(lang.t("seals.delete"))
                            }
                            .buttonStyle(.borderless)
                        }
                        .padding(.vertical, 4)
                        .contentShape(Rectangle())
                        .onTapGesture { previewItem = item }
                    }
                }
                .listStyle(.plain)
            }
            .navigationTitle(lang.t("files.title"))
            .onAppear { reload() }
            .sheet(item: $previewItem) { item in
                FilePreviewSheet(url: item.url) {
                    // Deleted from preview — close sheet & refresh list
                    previewItem = nil
                    reload()
                }
            }
            .sheet(isPresented: $showShare) {
                ShareSheet(items: shareItems)
            }
            .confirmationDialog(
                lang.t("files.delete_confirm"),
                isPresented: Binding(
                    get: { pendingDelete != nil },
                    set: { if !$0 { pendingDelete = nil } }
                ),
                titleVisibility: .visible
            ) {
                Button(lang.t("seals.delete"), role: .destructive) {
                    if let item = pendingDelete {
                        try? LocalVault.delete(item)
                        if previewItem?.id == item.id { previewItem = nil }
                        reload()
                    }
                    pendingDelete = nil
                }
                Button(lang.t("stamp.done"), role: .cancel) { pendingDelete = nil }
            }
        }
    }

    private func reload() {
        stamped = LocalVault.listStamped()
        originals = LocalVault.listOriginals()
    }

    private func presentShare(_ url: URL) {
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent(url.lastPathComponent)
        do {
            if FileManager.default.fileExists(atPath: tmp.path) {
                try FileManager.default.removeItem(at: tmp)
            }
            try FileManager.default.copyItem(at: url, to: tmp)
            shareItems = [tmp]
        } catch {
            shareItems = [url]
        }
        showShare = true
    }
}

struct SettingsENView: View {
    var onPaywall: () -> Void
    @EnvironmentObject var pro: ProStore
    @EnvironmentObject var lang: LanguageStore

    var body: some View {
        NavigationStack {
            List {
                Section(lang.t("settings.language")) {
                    Picker(lang.t("settings.language"), selection: $lang.mode) {
                        Text(lang.t("settings.lang_system")).tag("system")
                        ForEach(LanguageStore.catalogs, id: \.code) { item in
                            Text(item.name).tag(item.code)
                        }
                    }
                }
                Section(lang.t("settings.plan")) {
                    HStack {
                        Text(lang.t("settings.status"))
                        Spacer()
                        Text(pro.isPro ? lang.t("settings.pro") : lang.t("settings.free"))
                            .foregroundStyle(pro.isPro ? accent : .secondary)
                    }
                    if !pro.isPro {
                        Button(lang.t("settings.upgrade"), action: onPaywall)
                    }
                    Button(lang.t("settings.restore")) {
                        Task { await pro.restore() }
                    }
                }
                Section(lang.t("settings.privacy")) {
                    Label(lang.t("settings.privacy1"), systemImage: "iphone")
                    Label(lang.t("settings.privacy2"), systemImage: "xmark.icloud")
                    Label(lang.t("settings.privacy3"), systemImage: "lock.iphone")
                    Text(lang.t("settings.backup"))
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
                Section(lang.t("settings.about")) {
                    HStack {
                        Text(lang.t("settings.version"))
                        Spacer()
                        Text(Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "—")
                            .foregroundStyle(.secondary)
                    }
                }
                if !pro.errorText.isEmpty {
                    Section { Text(pro.errorText).foregroundStyle(.red).font(.footnote) }
                }
            }
            .navigationTitle(lang.t("settings.title"))
        }
    }
}

struct PaywallView: View {
    @EnvironmentObject var pro: ProStore
    @EnvironmentObject var lang: LanguageStore
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Text(lang.t("brand.pro"))
                        .font(.largeTitle.bold())
                        .foregroundStyle(brand)
                    Text(lang.t("paywall.subtitle"))
                        .foregroundStyle(.secondary)

                    Text(lang.t("paywall.trial_banner"))
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(accent)
                        .padding(12)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(accent.opacity(0.12))
                        .clipShape(RoundedRectangle(cornerRadius: 12))

                    VStack(alignment: .leading, spacing: 10) {
                        Label(lang.t("paywall.b1"), systemImage: "checkmark.circle.fill")
                        Label(lang.t("paywall.b2"), systemImage: "checkmark.circle.fill")
                        Label(lang.t("paywall.b3"), systemImage: "checkmark.circle.fill")
                        Label(lang.t("paywall.b4"), systemImage: "checkmark.circle.fill")
                    }
                    .foregroundStyle(brand)

                    // Yearly — recommended
                    Button {
                        Task { await pro.purchaseYearly(); if pro.isPro { dismiss() } }
                    } label: {
                        VStack(spacing: 4) {
                            Text(lang.t("paywall.yearly"))
                                .font(.headline)
                            Text(lang.tf("paywall.per_year", pro.yearlyPriceText))
                                .font(.subheadline)
                            Text(lang.t("paywall.yearly_hint"))
                                .font(.caption)
                                .opacity(0.9)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 14)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(accent)
                    .disabled(pro.busy)

                    Button {
                        Task { await pro.purchaseMonthly(); if pro.isPro { dismiss() } }
                    } label: {
                        VStack(spacing: 4) {
                            Text(lang.t("paywall.monthly"))
                                .font(.subheadline.weight(.semibold))
                            Text(lang.tf("paywall.per_month", pro.monthlyPriceText))
                                .font(.caption)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 12)
                    }
                    .buttonStyle(.bordered)
                    .disabled(pro.busy)

                    Button {
                        Task { await pro.purchaseDaily(); if pro.isPro { dismiss() } }
                    } label: {
                        VStack(spacing: 4) {
                            Text(lang.t("paywall.daily"))
                                .font(.subheadline.weight(.semibold))
                            Text(lang.tf("paywall.per_day", pro.dailyPriceText))
                                .font(.caption)
                            Text(lang.t("paywall.daily_hint"))
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 10)
                    }
                    .buttonStyle(.bordered)
                    .disabled(pro.busy)

                    if pro.busy {
                        Text(lang.t("paywall.processing")).font(.footnote).foregroundStyle(.secondary)
                    }

                    Button(lang.t("settings.restore")) {
                        Task { await pro.restore(); if pro.isPro { dismiss() } }
                    }
                    .frame(maxWidth: .infinity)

                    Text(lang.t("paywall.legal"))
                        .font(.caption2)
                        .foregroundStyle(.secondary)

                    if !pro.errorText.isEmpty {
                        Text(pro.errorText).font(.footnote).foregroundStyle(.red)
                    }
                }
                .padding(24)
            }
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(lang.t("paywall.close")) { dismiss() }
                }
            }
        }
    }
}

// MARK: - Hub

@MainActor
final class StampHubEN: ObservableObject {
    enum PlaceFocus: String {
        case seal
        case signature
    }

    @Published var pendingName: String?
    @Published var pendingURL: URL?
    @Published var preview: UIImage?
    @Published var placePageImage: UIImage?
    @Published var sealPlacement: SealPlacement = .default
    @Published var sigPlacement: SealPlacement = .defaultSignature
    @Published var selectedSealId: String?
    @Published var selectedSigId: String?
    @Published var useSeal = true
    /// Signature off by default — user opts in when needed.
    @Published var useSig = false
    @Published var placeFocus: PlaceFocus = .seal
    @Published var pageTarget: StampPageTarget = .lastPage
    @Published var pdfPageCount: Int = 0
    @Published var enhanceMode: ScanEnhance.Mode = .enhance
    @Published var status = ""
    @Published var errorText = ""
    @Published var busy = false
    @Published var resultURL: URL?
    @Published var showStampSheet = false
    @Published var showFileImporter = false
    @Published var fileImporterTypes: [UTType] = [.pdf, .image]
    @Published var showPhotoPicker = false
    @Published var photoItem: PhotosPickerItem?
    @Published var shareItems: [Any] = []
    @Published var showShare = false

    func clearResult() {
        preview = nil
        resultURL = nil
        status = ""
        errorText = ""
        shareItems = []
        showShare = false
    }

    func ensureMarkSelection(seals: [UserSealStore.Mark], signatures: [UserSealStore.Mark]) {
        if selectedSealId == nil { selectedSealId = seals.first?.id }
        if selectedSigId == nil { selectedSigId = signatures.first?.id }
        if seals.isEmpty { useSeal = false }
        if signatures.isEmpty { useSig = false }
        // Prefer enabling whatever exists
        if !useSeal && !useSig {
            if !seals.isEmpty { useSeal = true }
            else if !signatures.isEmpty { useSig = true }
        }
        if useSeal && !useSig { placeFocus = .seal }
        if useSig && !useSeal { placeFocus = .signature }
    }

    func presentShare() {
        guard let url = resultURL, FileManager.default.fileExists(atPath: url.path) else {
            errorText = L10n.t("err.need_doc")
            return
        }
        // Copy to temp so share sheet always has a readable file URL.
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent(url.lastPathComponent)
        do {
            if FileManager.default.fileExists(atPath: tmp.path) {
                try FileManager.default.removeItem(at: tmp)
            }
            try FileManager.default.copyItem(at: url, to: tmp)
            shareItems = [tmp]
            showShare = true
        } catch {
            shareItems = [url]
            showShare = true
        }
    }

    func preparePlacementPreview() {
        if let url = pendingURL {
            pdfPageCount = StampEngine.pdfPageCount(fileURL: url)
            placePageImage = StampEngine.previewPage(fileURL: url, pageTarget: pageTarget) ?? preview
        } else {
            pdfPageCount = 0
            placePageImage = preview
        }
    }

    func ingestFile(_ url: URL) {
        clearResult()
        sealPlacement = .default
        sigPlacement = .defaultSignature
        pageTarget = .lastPage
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
                    let outName = (name as NSString).deletingPathExtension + "_scan.jpg"
                    let out = FileManager.default.temporaryDirectory.appendingPathComponent(outName)
                    try jpg.write(to: out)
                    pendingURL = out
                    pendingName = outName
                    preview = processed
                    placePageImage = processed
                    pdfPageCount = 0
                    status = L10n.tf("status.imported", outName)
                    return
                }
            }
            pendingURL = tmp
            pendingName = name
            pdfPageCount = StampEngine.pdfPageCount(fileURL: tmp)
            placePageImage = StampEngine.previewPage(fileURL: tmp, pageTarget: pageTarget)
            status = L10n.tf("status.imported", name)
        } catch {
            errorText = error.localizedDescription
        }
    }

    func ingestImages(_ images: [UIImage], namePrefix: String) {
        clearResult()
        sealPlacement = .default
        sigPlacement = .defaultSignature
        pageTarget = .lastPage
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
                pdfPageCount = 0
                status = L10n.tf("status.ready", name)
            } catch { errorText = error.localizedDescription }
            return
        }
        guard let pdf = PDFBuilder.pdfData(from: processed) else {
            errorText = L10n.t("err.pdf")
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
            pdfPageCount = processed.count
            placePageImage = StampEngine.previewPage(fileURL: tmp, pageTarget: pageTarget) ?? processed.last
            status = L10n.tf("status.scanned", processed.count)
        } catch { errorText = error.localizedDescription }
    }

    func runStamp(seals: [UserSealStore.Mark], signatures: [UserSealStore.Mark], isPro: Bool) {
        errorText = ""
        status = ""
        var overlays: [StampEngine.Overlay] = []
        if useSeal {
            if let sid = selectedSealId, let mark = seals.first(where: { $0.id == sid }) ?? seals.first {
                var p = sealPlacement
                p.clamp()
                overlays.append(.init(image: mark.image, placement: p, id: mark.id))
            }
        }
        if useSig {
            if let sid = selectedSigId, let mark = signatures.first(where: { $0.id == sid }) ?? signatures.first {
                var p = sigPlacement
                p.clamp()
                overlays.append(.init(image: mark.image, placement: p, id: mark.id))
            }
        }
        guard !overlays.isEmpty else {
            errorText = L10n.t("err.need_one_mark")
            return
        }
        guard let url = pendingURL else {
            errorText = L10n.t("err.need_doc")
            return
        }
        busy = true
        let watermark = !isPro
        let target = pageTarget
        let wmText = L10n.t("wm.line")
        DispatchQueue.global(qos: .userInitiated).async {
            do {
                let result = try StampEngine.stamp(
                    fileURL: url,
                    overlays: overlays,
                    watermark: watermark,
                    watermarkText: wmText,
                    pageTarget: target
                )
                let saved = try LocalVault.saveStamped(data: result.data, filename: result.filename)
                DispatchQueue.main.async {
                    self.busy = false
                    self.resultURL = saved
                    self.preview = result.preview
                    self.placePageImage = result.preview
                    self.status = L10n.t("stamp.saved_ok")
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
