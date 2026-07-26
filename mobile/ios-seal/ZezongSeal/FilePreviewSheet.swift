import PDFKit
import SwiftUI
import UIKit

/// Full-screen preview for stamped/original PDF & images — pinch / double-tap zoom.
struct FilePreviewSheet: View {
    let url: URL
    /// Called after the file is deleted from disk.
    var onDeleted: (() -> Void)? = nil
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject var lang: LanguageStore
    @State private var shareItems: [Any] = []
    @State private var showShare = false
    @State private var confirmDelete = false

    var body: some View {
        NavigationStack {
            Group {
                let ext = url.pathExtension.lowercased()
                if ext == "pdf" {
                    ZoomablePDFView(url: url)
                } else if let img = UIImage(contentsOfFile: url.path) {
                    ZoomableImageView(image: img)
                } else {
                    VStack(spacing: 12) {
                        Image(systemName: "doc.questionmark")
                            .font(.largeTitle)
                            .foregroundStyle(.secondary)
                        Text(lang.t("files.preview_fail"))
                            .foregroundStyle(.secondary)
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            }
            .background(Color(white: 0.92))
            .ignoresSafeArea(edges: .bottom)
            .navigationTitle(url.lastPathComponent)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(lang.t("stamp.done")) { dismiss() }
                }
                ToolbarItemGroup(placement: .primaryAction) {
                    Button {
                        presentShare()
                    } label: {
                        Image(systemName: "square.and.arrow.up")
                    }
                    Button(role: .destructive) {
                        confirmDelete = true
                    } label: {
                        Image(systemName: "trash")
                            .foregroundStyle(.red)
                    }
                }
            }
            .sheet(isPresented: $showShare) {
                ShareSheet(items: shareItems)
            }
            .confirmationDialog(
                lang.t("files.delete_confirm"),
                isPresented: $confirmDelete,
                titleVisibility: .visible
            ) {
                Button(lang.t("seals.delete"), role: .destructive) {
                    deleteFile()
                }
                Button(lang.t("stamp.done"), role: .cancel) {}
            }
        }
    }

    private func deleteFile() {
        try? FileManager.default.removeItem(at: url)
        onDeleted?()
        dismiss()
    }

    private func presentShare() {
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

// MARK: - Zoomable image (UIScrollView — pinch + double-tap)

struct ZoomableImageView: UIViewRepresentable {
    let image: UIImage

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeUIView(context: Context) -> UIScrollView {
        let scroll = UIScrollView()
        scroll.delegate = context.coordinator
        scroll.backgroundColor = UIColor(white: 0.92, alpha: 1)
        scroll.showsHorizontalScrollIndicator = false
        scroll.showsVerticalScrollIndicator = false
        scroll.bouncesZoom = true
        scroll.decelerationRate = .fast
        scroll.contentInsetAdjustmentBehavior = .never
        scroll.minimumZoomScale = 1
        scroll.maximumZoomScale = 8

        let iv = UIImageView(image: image)
        iv.contentMode = .scaleAspectFit
        iv.isUserInteractionEnabled = true
        iv.tag = 1001
        scroll.addSubview(iv)

        let doubleTap = UITapGestureRecognizer(
            target: context.coordinator,
            action: #selector(Coordinator.handleDoubleTap(_:))
        )
        doubleTap.numberOfTapsRequired = 2
        scroll.addGestureRecognizer(doubleTap)

        context.coordinator.scrollView = scroll
        context.coordinator.imageView = iv
        return scroll
    }

    func updateUIView(_ scroll: UIScrollView, context: Context) {
        guard let iv = context.coordinator.imageView else { return }
        if iv.image !== image {
            iv.image = image
        }
        // Layout after size is known
        DispatchQueue.main.async {
            context.coordinator.layoutImageIfNeeded()
        }
    }

    final class Coordinator: NSObject, UIScrollViewDelegate {
        weak var scrollView: UIScrollView?
        weak var imageView: UIImageView?
        private var lastBounds: CGSize = .zero

        func viewForZooming(in scrollView: UIScrollView) -> UIView? { imageView }

        func scrollViewDidZoom(_ scrollView: UIScrollView) {
            centerImage()
        }

        @objc func handleDoubleTap(_ gesture: UITapGestureRecognizer) {
            guard let scroll = scrollView else { return }
            if scroll.zoomScale > scroll.minimumZoomScale + 0.05 {
                scroll.setZoomScale(scroll.minimumZoomScale, animated: true)
            } else {
                let point = gesture.location(in: imageView)
                let target: CGFloat = min(4, scroll.maximumZoomScale)
                let size = scroll.bounds.size
                let w = size.width / target
                let h = size.height / target
                let rect = CGRect(x: point.x - w / 2, y: point.y - h / 2, width: w, height: h)
                scroll.zoom(to: rect, animated: true)
            }
        }

        func layoutImageIfNeeded() {
            guard let scroll = scrollView, let iv = imageView, let img = iv.image else { return }
            let bounds = scroll.bounds.size
            guard bounds.width > 1, bounds.height > 1 else { return }
            if abs(bounds.width - lastBounds.width) < 0.5,
               abs(bounds.height - lastBounds.height) < 0.5,
               iv.frame.width > 1 {
                return
            }
            lastBounds = bounds

            scroll.zoomScale = 1
            let imgSize = img.size
            guard imgSize.width > 0, imgSize.height > 0 else { return }

            // Fit image into scroll bounds
            let scale = min(bounds.width / imgSize.width, bounds.height / imgSize.height)
            let w = imgSize.width * scale
            let h = imgSize.height * scale
            iv.frame = CGRect(x: 0, y: 0, width: w, height: h)
            scroll.contentSize = CGSize(width: w, height: h)
            scroll.minimumZoomScale = 1
            scroll.maximumZoomScale = max(8, max(bounds.width / w, bounds.height / h) * 6)
            scroll.zoomScale = 1
            centerImage()
        }

        private func centerImage() {
            guard let scroll = scrollView, let iv = imageView else { return }
            let bounds = scroll.bounds.size
            let offsetX = max((bounds.width - scroll.contentSize.width) * 0.5, 0)
            let offsetY = max((bounds.height - scroll.contentSize.height) * 0.5, 0)
            iv.center = CGPoint(
                x: scroll.contentSize.width * 0.5 + offsetX,
                y: scroll.contentSize.height * 0.5 + offsetY
            )
        }
    }
}

// MARK: - Zoomable PDF

struct ZoomablePDFView: UIViewRepresentable {
    let url: URL

    func makeUIView(context: Context) -> PDFView {
        let v = PDFView()
        v.autoScales = true
        v.displayMode = .singlePageContinuous
        v.displayDirection = .vertical
        v.backgroundColor = UIColor(white: 0.92, alpha: 1)
        v.usePageViewController(false)
        v.document = PDFDocument(url: url)
        // Pinch zoom range — without maxScaleFactor, PDFView often feels “stuck”
        v.minScaleFactor = 0.5
        v.maxScaleFactor = 8.0
        // Allow two-finger zoom even when nested in SwiftUI sheets
        v.isUserInteractionEnabled = true
        return v
    }

    func updateUIView(_ uiView: PDFView, context: Context) {
        if uiView.document?.documentURL != url {
            uiView.document = PDFDocument(url: url)
        }
        DispatchQueue.main.async {
            // Re-apply after layout so fit-scale becomes the floor
            let fit = uiView.scaleFactorForSizeToFit
            if fit > 0 {
                uiView.minScaleFactor = fit * 0.5
                uiView.maxScaleFactor = max(fit * 8, 8)
                if uiView.scaleFactor < uiView.minScaleFactor || abs(uiView.scaleFactor - fit) < 0.01 {
                    uiView.scaleFactor = fit
                }
            }
        }
    }
}
