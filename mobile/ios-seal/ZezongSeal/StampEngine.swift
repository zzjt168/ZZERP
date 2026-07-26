import Foundation
import PDFKit
import UIKit
import UniformTypeIdentifiers

enum StampEngine {
    struct Overlay {
        let image: UIImage
        let placement: SealPlacement
        let id: String
    }

    struct Result {
        let data: Data
        let filename: String
        let utType: UTType
        let preview: UIImage?
    }

    static func stamp(
        fileURL: URL,
        overlays: [Overlay],
        watermark: Bool = false,
        watermarkText: String = "Scanned with ContractScan",
        pageTarget: StampPageTarget = .lastPage
    ) throws -> Result {
        guard !overlays.isEmpty else {
            throw err("Select at least one seal or signature.")
        }
        let ext = fileURL.pathExtension.lowercased()
        if ext == "pdf" {
            return try stampPDF(
                fileURL: fileURL, overlays: overlays,
                watermark: watermark, watermarkText: watermarkText, pageTarget: pageTarget
            )
        }
        return try stampImage(
            fileURL: fileURL, overlays: overlays,
            watermark: watermark, watermarkText: watermarkText
        )
    }

    /// Back-compat single-mark entry.
    static func stamp(
        fileURL: URL,
        seal: UIImage,
        sealId: String,
        placement: SealPlacement = .default,
        watermark: Bool = false,
        watermarkText: String = "Scanned with ContractScan",
        pageTarget: StampPageTarget = .lastPage
    ) throws -> Result {
        try stamp(
            fileURL: fileURL,
            overlays: [Overlay(image: seal, placement: placement, id: sealId)],
            watermark: watermark,
            watermarkText: watermarkText,
            pageTarget: pageTarget
        )
    }

    static func pdfPageCount(fileURL: URL) -> Int {
        PDFDocument(url: fileURL)?.pageCount ?? 0
    }

    private static func shouldStamp(pageIndex: Int, pageCount: Int, target: StampPageTarget) -> Bool {
        switch target {
        case .allPages: return true
        case .firstPage: return pageIndex == 0
        case .lastPage: return pageIndex == pageCount - 1
        }
    }

    private static func drawOverlays(_ overlays: [Overlay], in size: CGSize) {
        for o in overlays {
            var p = o.placement
            p.clamp()
            o.image.draw(in: p.rect(in: size))
        }
    }

    private static func stampPDF(
        fileURL: URL,
        overlays: [Overlay],
        watermark: Bool,
        watermarkText: String,
        pageTarget: StampPageTarget
    ) throws -> Result {
        guard let src = PDFDocument(url: fileURL), src.pageCount > 0 else {
            throw err("Could not open this PDF.")
        }
        let out = PDFDocument()
        var preview: UIImage?
        let count = src.pageCount
        let idTag = overlays.map(\.id).joined(separator: "-")
        for i in 0..<count {
            guard let page = src.page(at: i) else { continue }
            let bounds = page.bounds(for: .mediaBox)
            let stampHere = shouldStamp(pageIndex: i, pageCount: count, target: pageTarget)

            let renderer = UIGraphicsImageRenderer(size: bounds.size)
            let pageImage = renderer.image { ctx in
                UIColor.white.setFill()
                ctx.fill(CGRect(origin: .zero, size: bounds.size))
                ctx.cgContext.saveGState()
                ctx.cgContext.translateBy(x: 0, y: bounds.height)
                ctx.cgContext.scaleBy(x: 1, y: -1)
                page.draw(with: .mediaBox, to: ctx.cgContext)
                ctx.cgContext.restoreGState()
                if stampHere {
                    drawOverlays(overlays, in: bounds.size)
                }
                if watermark {
                    drawCamScannerStyleWatermark(in: bounds.size, text: watermarkText)
                }
            }
            if stampHere || (watermark && i == count - 1) {
                preview = pageImage
            }

            let pdfData = NSMutableData()
            UIGraphicsBeginPDFContextToData(pdfData, bounds, nil)
            UIGraphicsBeginPDFPageWithInfo(bounds, nil)
            if let cg = UIGraphicsGetCurrentContext(), let cgImage = pageImage.cgImage {
                cg.saveGState()
                cg.translateBy(x: 0, y: bounds.height)
                cg.scaleBy(x: 1, y: -1)
                cg.draw(cgImage, in: bounds)
                cg.restoreGState()
            }
            UIGraphicsEndPDFContext()

            if let pageDoc = PDFDocument(data: pdfData as Data), let newPage = pageDoc.page(at: 0) {
                out.insert(newPage, at: out.pageCount)
            }
        }
        if preview == nil, let last = src.page(at: count - 1) {
            preview = previewPageImage(page: last)
        }
        guard let data = out.dataRepresentation() else { throw err("Failed to create stamped PDF.") }
        return Result(
            data: data,
            filename: stampedName(original: fileURL.lastPathComponent, sealId: idTag, ext: "pdf"),
            utType: .pdf,
            preview: preview
        )
    }

    private static func previewPageImage(page: PDFPage) -> UIImage {
        let bounds = page.bounds(for: .mediaBox)
        return UIGraphicsImageRenderer(size: bounds.size).image { ctx in
            UIColor.white.setFill()
            ctx.fill(CGRect(origin: .zero, size: bounds.size))
            ctx.cgContext.saveGState()
            ctx.cgContext.translateBy(x: 0, y: bounds.height)
            ctx.cgContext.scaleBy(x: 1, y: -1)
            page.draw(with: .mediaBox, to: ctx.cgContext)
            ctx.cgContext.restoreGState()
        }
    }

    private static func stampImage(
        fileURL: URL,
        overlays: [Overlay],
        watermark: Bool,
        watermarkText: String
    ) throws -> Result {
        guard let src = UIImage(contentsOfFile: fileURL.path) ?? {
            guard let d = try? Data(contentsOf: fileURL) else { return nil }
            return UIImage(data: d)
        }() else {
            throw err("Could not open this image.")
        }
        let size = src.size
        let format = UIGraphicsImageRendererFormat.default()
        format.scale = max(src.scale, 1)
        format.opaque = false
        let outImg = UIGraphicsImageRenderer(size: size, format: format).image { _ in
            src.draw(in: CGRect(origin: .zero, size: size))
            drawOverlays(overlays, in: size)
            if watermark {
                drawCamScannerStyleWatermark(in: size, text: watermarkText)
            }
        }
        guard let data = outImg.pngData() else { throw err("Failed to create stamped image.") }
        let idTag = overlays.map(\.id).joined(separator: "-")
        return Result(
            data: data,
            filename: stampedName(original: fileURL.lastPathComponent, sealId: idTag, ext: "png"),
            utType: .png,
            preview: outImg
        )
    }

    /// CamScanner-like free watermark:
    /// 1) light diagonal tiled text across the page
    /// 2) bottom-center line (primary brand mark)
    private static func drawCamScannerStyleWatermark(in size: CGSize, text: String) {
        let ns = text as NSString
        let shortSide = min(size.width, size.height)

        let diagFontSize = max(14, shortSide * 0.038)
        let diagAttrs: [NSAttributedString.Key: Any] = [
            .font: UIFont.systemFont(ofSize: diagFontSize, weight: .medium),
            .foregroundColor: UIColor(white: 0.55, alpha: 0.18)
        ]
        let diagSize = ns.size(withAttributes: diagAttrs)
        guard let ctx = UIGraphicsGetCurrentContext() else {
            drawBottomWatermark(in: size, text: ns)
            return
        }
        ctx.saveGState()
        ctx.translateBy(x: size.width / 2, y: size.height / 2)
        ctx.rotate(by: -.pi / 5)
        let stepX = diagSize.width + shortSide * 0.12
        let stepY = diagSize.height + shortSide * 0.14
        let span = max(size.width, size.height) * 1.6
        var y: CGFloat = -span
        var row = 0
        while y < span {
            var x: CGFloat = -span + (row % 2 == 0 ? 0 : stepX * 0.5)
            while x < span {
                ns.draw(at: CGPoint(x: x, y: y), withAttributes: diagAttrs)
                x += stepX
            }
            y += stepY
            row += 1
        }
        ctx.restoreGState()

        drawBottomWatermark(in: size, text: ns)
    }

    private static func drawBottomWatermark(in size: CGSize, text: NSString) {
        let shortSide = min(size.width, size.height)
        let fontSize = max(11, shortSide * 0.032)
        let attrs: [NSAttributedString.Key: Any] = [
            .font: UIFont.systemFont(ofSize: fontSize, weight: .semibold),
            .foregroundColor: UIColor(white: 0.45, alpha: 0.55)
        ]
        let tSize = text.size(withAttributes: attrs)
        let marginBottom = max(10, shortSide * 0.028)
        let origin = CGPoint(
            x: (size.width - tSize.width) / 2,
            y: size.height - tSize.height - marginBottom
        )
        let halo: [NSAttributedString.Key: Any] = [
            .font: attrs[.font] as Any,
            .foregroundColor: UIColor.white.withAlphaComponent(0.35)
        ]
        text.draw(at: CGPoint(x: origin.x + 0.8, y: origin.y + 0.8), withAttributes: halo)
        text.draw(at: origin, withAttributes: attrs)
    }

    static func previewPage(fileURL: URL, pageTarget: StampPageTarget) -> UIImage? {
        let ext = fileURL.pathExtension.lowercased()
        if ext != "pdf" {
            if let img = UIImage(contentsOfFile: fileURL.path) { return img }
            if let d = try? Data(contentsOf: fileURL) { return UIImage(data: d) }
            return nil
        }
        guard let src = PDFDocument(url: fileURL), src.pageCount > 0 else { return nil }
        let idx: Int
        switch pageTarget {
        case .firstPage, .allPages: idx = 0
        case .lastPage: idx = src.pageCount - 1
        }
        guard let page = src.page(at: idx) else { return nil }
        return previewPageImage(page: page)
    }

    private static func stampedName(original: String, sealId: String, ext: String) -> String {
        let base = (original as NSString).deletingPathExtension
        let safeId = String(sealId.prefix(24)).replacingOccurrences(of: "/", with: "-")
        let df = DateFormatter()
        df.dateFormat = "HHmmss"
        return "\(base)_stamped_\(safeId)_\(df.string(from: Date())).\(ext)"
    }

    private static func err(_ msg: String) -> NSError {
        NSError(domain: "Stamp", code: 1, userInfo: [NSLocalizedDescriptionKey: msg])
    }
}
