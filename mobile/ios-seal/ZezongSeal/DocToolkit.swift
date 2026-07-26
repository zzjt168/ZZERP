import PDFKit
import UIKit
import Vision
import CoreImage
import CoreImage.CIFilterBuiltins

/// On-device document utilities (CamScanner-style toolbox backends).
enum DocToolkit {
    enum ToolkitError: LocalizedError {
        case needDoc
        case failed(String)
        var errorDescription: String? {
            switch self {
            case .needDoc: return "Please scan or import a document first."
            case .failed(let m): return m
            }
        }
    }

    // MARK: - OCR

    static func extractText(from image: UIImage) async throws -> String {
        guard let cg = image.cgImage else { throw ToolkitError.failed("Could not read text.") }
        return try await withCheckedThrowingContinuation { cont in
            let req = VNRecognizeTextRequest { request, error in
                if let error {
                    cont.resume(throwing: error)
                    return
                }
                let texts = (request.results as? [VNRecognizedTextObservation] ?? [])
                    .compactMap { $0.topCandidates(1).first?.string }
                cont.resume(returning: texts.joined(separator: "\n"))
            }
            req.recognitionLevel = .accurate
            req.usesLanguageCorrection = true
            req.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US"]
            let handler = VNImageRequestHandler(cgImage: cg, options: [:])
            do { try handler.perform([req]) } catch { cont.resume(throwing: error) }
        }
    }

    static func extractText(fromFile url: URL) async throws -> String {
        let ext = url.pathExtension.lowercased()
        if ext == "pdf" {
            guard let doc = PDFDocument(url: url), doc.pageCount > 0 else { throw ToolkitError.needDoc }
            var parts: [String] = []
            let limit = min(doc.pageCount, 20)
            for i in 0..<limit {
                guard let page = doc.page(at: i) else { continue }
                if let s = page.string, !s.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                    parts.append(s)
                    continue
                }
                let bounds = page.bounds(for: .mediaBox)
                let img = UIGraphicsImageRenderer(size: bounds.size).image { ctx in
                    UIColor.white.setFill()
                    ctx.fill(CGRect(origin: .zero, size: bounds.size))
                    ctx.cgContext.translateBy(x: 0, y: bounds.height)
                    ctx.cgContext.scaleBy(x: 1, y: -1)
                    page.draw(with: .mediaBox, to: ctx.cgContext)
                }
                parts.append(try await extractText(from: img))
            }
            let joined = parts.joined(separator: "\n\n")
            if joined.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                throw ToolkitError.failed("No text found.")
            }
            return joined
        }
        guard let img = UIImage(contentsOfFile: url.path) ?? {
            (try? Data(contentsOf: url)).flatMap(UIImage.init(data:))
        }() else { throw ToolkitError.needDoc }
        let text = try await extractText(from: img)
        if text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            throw ToolkitError.failed("No text found.")
        }
        return text
    }

    // MARK: - PDF → images / long image

    static func pdfPagesAsImages(url: URL, maxPages: Int = 40) throws -> [UIImage] {
        guard let doc = PDFDocument(url: url), doc.pageCount > 0 else { throw ToolkitError.needDoc }
        var out: [UIImage] = []
        let n = min(doc.pageCount, maxPages)
        for i in 0..<n {
            guard let page = doc.page(at: i) else { continue }
            let bounds = page.bounds(for: .mediaBox)
            let scale: CGFloat = 2
            let size = CGSize(width: bounds.width * scale, height: bounds.height * scale)
            let img = UIGraphicsImageRenderer(size: size).image { ctx in
                UIColor.white.setFill()
                ctx.fill(CGRect(origin: .zero, size: size))
                ctx.cgContext.saveGState()
                ctx.cgContext.translateBy(x: 0, y: size.height)
                ctx.cgContext.scaleBy(x: scale, y: -scale)
                page.draw(with: .mediaBox, to: ctx.cgContext)
                ctx.cgContext.restoreGState()
            }
            out.append(img)
        }
        if out.isEmpty { throw ToolkitError.failed("Conversion failed.") }
        return out
    }

    static func savePagesAsImages(_ images: [UIImage], namePrefix: String) throws -> [URL] {
        var urls: [URL] = []
        for (i, img) in images.enumerated() {
            guard let data = img.jpegData(compressionQuality: 0.88) else { continue }
            let name = "\(namePrefix)_p\(i + 1).jpg"
            let u = try LocalVault.saveStamped(data: data, filename: name)
            urls.append(u)
        }
        if urls.isEmpty { throw ToolkitError.failed("Conversion failed.") }
        return urls
    }

    static func makeLongImage(_ images: [UIImage]) throws -> UIImage {
        guard !images.isEmpty else { throw ToolkitError.needDoc }
        let width = images.map(\.size.width).max() ?? images[0].size.width
        let heights = images.map { img -> CGFloat in
            let s = width / max(img.size.width, 1)
            return img.size.height * s
        }
        let totalH = heights.reduce(0, +)
        let size = CGSize(width: width, height: totalH)
        let out = UIGraphicsImageRenderer(size: size).image { _ in
            var y: CGFloat = 0
            for (i, img) in images.enumerated() {
                let h = heights[i]
                img.draw(in: CGRect(x: 0, y: y, width: width, height: h))
                y += h
            }
        }
        return out
    }

    // MARK: - Compress / HD

    static func compressFile(url: URL) throws -> URL {
        let ext = url.pathExtension.lowercased()
        if ["png", "jpg", "jpeg", "heic"].contains(ext) {
            guard let img = UIImage(contentsOfFile: url.path) ?? {
                (try? Data(contentsOf: url)).flatMap(UIImage.init(data:))
            }() else { throw ToolkitError.needDoc }
            let resized = resize(img, maxSide: 1600)
            guard let data = resized.jpegData(compressionQuality: 0.55) else {
                throw ToolkitError.failed("Compress failed.")
            }
            let name = (url.deletingPathExtension().lastPathComponent) + "_compact.jpg"
            return try LocalVault.saveStamped(data: data, filename: name)
        }
        let pages = try pdfPagesAsImages(url: url, maxPages: 30).map { resize($0, maxSide: 1200) }
        guard let pdf = PDFBuilder.pdfData(from: pages) else {
            throw ToolkitError.failed("Compress failed.")
        }
        let name = (url.deletingPathExtension().lastPathComponent) + "_compact.pdf"
        return try LocalVault.saveStamped(data: pdf, filename: name)
    }

    static func enhanceHD(url: URL) throws -> URL {
        guard let img = loadFirstImage(url: url) else { throw ToolkitError.needDoc }
        let hd = ScanEnhance.apply(img, mode: .enhance)
        guard let data = hd.jpegData(compressionQuality: 0.92) else {
            throw ToolkitError.failed("Enhance failed.")
        }
        let name = (url.deletingPathExtension().lastPathComponent) + "_hd.jpg"
        return try LocalVault.saveStamped(data: data, filename: name)
    }

    static func mergePDFs(_ urls: [URL]) throws -> URL {
        let out = PDFDocument()
        for u in urls {
            guard let doc = PDFDocument(url: u) else { continue }
            for i in 0..<doc.pageCount {
                guard let page = doc.page(at: i) else { continue }
                out.insert(page, at: out.pageCount)
            }
        }
        guard out.pageCount > 0, let data = out.dataRepresentation() else {
            throw ToolkitError.failed("Merge failed.")
        }
        let name = "merged_\(Int(Date().timeIntervalSince1970)).pdf"
        return try LocalVault.saveStamped(data: data, filename: name)
    }

    static func extractFirstPages(url: URL, count: Int = 1) throws -> URL {
        guard let src = PDFDocument(url: url), src.pageCount > 0 else { throw ToolkitError.needDoc }
        let out = PDFDocument()
        let n = min(count, src.pageCount)
        for i in 0..<n {
            if let p = src.page(at: i) { out.insert(p, at: out.pageCount) }
        }
        guard let data = out.dataRepresentation() else { throw ToolkitError.failed("Extract failed.") }
        let name = (url.deletingPathExtension().lastPathComponent) + "_extract.pdf"
        return try LocalVault.saveStamped(data: data, filename: name)
    }

    /// Whiten red/orange seal ink (消除印记).
    static func removeRedMarks(url: URL) throws -> URL {
        let pages: [UIImage]
        let ext = url.pathExtension.lowercased()
        if ext == "pdf" {
            pages = try pdfPagesAsImages(url: url, maxPages: 30)
        } else if let img = loadFirstImage(url: url) {
            pages = [img]
        } else {
            throw ToolkitError.needDoc
        }
        let cleaned = pages.map { bleachRedInk($0) }
        if ext == "pdf", let pdf = PDFBuilder.pdfData(from: cleaned) {
            let name = url.deletingPathExtension().lastPathComponent + "_nomark.pdf"
            return try LocalVault.saveStamped(data: pdf, filename: name)
        }
        guard let data = cleaned[0].jpegData(compressionQuality: 0.9) else {
            throw ToolkitError.failed("Remove marks failed.")
        }
        let name = url.deletingPathExtension().lastPathComponent + "_nomark.jpg"
        return try LocalVault.saveStamped(data: data, filename: name)
    }

    /// Soft stain / noise clean (AI 擦除 lite — paper cleanup).
    static func smartClean(url: URL) throws -> URL {
        guard let img = loadFirstImage(url: url) else { throw ToolkitError.needDoc }
        let cleaned = paperClean(img)
        let ext = url.pathExtension.lowercased()
        if ext == "pdf" {
            let pages = try pdfPagesAsImages(url: url, maxPages: 20).map { paperClean($0) }
            guard let pdf = PDFBuilder.pdfData(from: pages) else { throw ToolkitError.failed("Clean failed.") }
            let name = url.deletingPathExtension().lastPathComponent + "_clean.pdf"
            return try LocalVault.saveStamped(data: pdf, filename: name)
        }
        guard let data = cleaned.jpegData(compressionQuality: 0.9) else {
            throw ToolkitError.failed("Clean failed.")
        }
        let name = url.deletingPathExtension().lastPathComponent + "_clean.jpg"
        return try LocalVault.saveStamped(data: data, filename: name)
    }

    static func encryptPDF(url: URL, password: String) throws -> URL {
        let pass = password.trimmingCharacters(in: .whitespacesAndNewlines)
        guard pass.count >= 4 else { throw ToolkitError.failed("Password too short.") }
        let workURL: URL
        if url.pathExtension.lowercased() == "pdf" {
            workURL = url
        } else if let img = loadFirstImage(url: url), let pdf = PDFBuilder.pdfData(from: [img]) {
            let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("enc_src.pdf")
            try pdf.write(to: tmp)
            workURL = tmp
        } else {
            throw ToolkitError.needDoc
        }
        guard let doc = PDFDocument(url: workURL) else { throw ToolkitError.needDoc }
        let dest = LocalVault.stampedDir.appendingPathComponent(
            url.deletingPathExtension().lastPathComponent + "_locked.pdf"
        )
        let opts: [PDFDocumentWriteOption: Any] = [
            .userPasswordOption: pass,
            .ownerPasswordOption: pass
        ]
        guard doc.write(to: dest, withOptions: opts) else {
            throw ToolkitError.failed("Encrypt failed.")
        }
        return dest
    }

    static func exportRTF(fromFile url: URL) async throws -> URL {
        let text = try await extractText(fromFile: url)
        let escaped = text
            .replacingOccurrences(of: "\\", with: "\\\\")
            .replacingOccurrences(of: "{", with: "\\{")
            .replacingOccurrences(of: "}", with: "\\}")
            .replacingOccurrences(of: "\n", with: "\\par\n")
        let rtf = """
        {\\rtf1\\ansi\\deff0
        {\\fonttbl{\\f0 Helvetica;}}
        \\f0\\fs24
        \(escaped)
        }
        """
        let name = url.deletingPathExtension().lastPathComponent + ".rtf"
        return try LocalVault.saveStamped(data: Data(rtf.utf8), filename: name)
    }

    static func exportCSV(fromFile url: URL) async throws -> URL {
        let text = try await extractText(fromFile: url)
        let lines = text.components(separatedBy: .newlines)
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }
        var csv = "line,content\n"
        for (i, line) in lines.enumerated() {
            let cell = "\"" + line.replacingOccurrences(of: "\"", with: "\"\"") + "\""
            csv += "\(i + 1),\(cell)\n"
        }
        let name = url.deletingPathExtension().lastPathComponent + ".csv"
        return try LocalVault.saveStamped(data: Data(csv.utf8), filename: name)
    }

    /// Slide-style PDF (openable in PPT apps as PDF).
    static func exportSlidesPDF(url: URL) throws -> URL {
        let source: URL
        if url.pathExtension.lowercased() == "pdf" {
            source = url
        } else {
            guard let img = loadFirstImage(url: url),
                  let data = PDFBuilder.pdfData(from: [img]) else {
                throw ToolkitError.needDoc
            }
            let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("slide_src.pdf")
            try data.write(to: tmp)
            source = tmp
        }
        let pages = try pdfPagesAsImages(url: source, maxPages: 30)
        var slideImgs: [UIImage] = []
        for (i, page) in pages.enumerated() {
            let slideSize = CGSize(width: 1280, height: 720)
            let rendered = UIGraphicsImageRenderer(size: slideSize).image { ctx in
                UIColor.white.setFill()
                ctx.fill(CGRect(origin: .zero, size: slideSize))
                let maxW = slideSize.width * 0.88
                let maxH = slideSize.height * 0.82
                let s = min(maxW / page.size.width, maxH / page.size.height)
                let w = page.size.width * s
                let h = page.size.height * s
                let rect = CGRect(
                    x: (slideSize.width - w) / 2,
                    y: (slideSize.height - h) / 2 - 10,
                    width: w,
                    height: h
                )
                page.draw(in: rect)
                let label = "\(i + 1) / \(pages.count)" as NSString
                label.draw(at: CGPoint(x: 24, y: slideSize.height - 36), withAttributes: [
                    .font: UIFont.systemFont(ofSize: 16, weight: .medium),
                    .foregroundColor: UIColor.darkGray
                ])
            }
            slideImgs.append(rendered)
        }
        guard let pdf = PDFBuilder.pdfData(from: slideImgs) else { throw ToolkitError.failed("PPT export failed.") }
        let name = url.deletingPathExtension().lastPathComponent + "_slides.pdf"
        return try LocalVault.saveStamped(data: pdf, filename: name)
    }

    static func reorderPDF(url: URL, order: [Int]) throws -> URL {
        guard let src = PDFDocument(url: url), src.pageCount > 0 else { throw ToolkitError.needDoc }
        let out = PDFDocument()
        for idx in order {
            guard idx >= 0, idx < src.pageCount, let page = src.page(at: idx) else { continue }
            out.insert(page, at: out.pageCount)
        }
        guard out.pageCount > 0, let data = out.dataRepresentation() else {
            throw ToolkitError.failed("Reorder failed.")
        }
        let name = url.deletingPathExtension().lastPathComponent + "_sorted.pdf"
        return try LocalVault.saveStamped(data: data, filename: name)
    }

    static func makeQRCodeImage(from string: String, side: CGFloat = 512) -> UIImage? {
        let data = Data(string.utf8)
        guard let filter = CIFilter(name: "CIQRCodeGenerator") else { return nil }
        filter.setValue(data, forKey: "inputMessage")
        filter.setValue("M", forKey: "inputCorrectionLevel")
        guard let output = filter.outputImage else { return nil }
        let scale = side / output.extent.width
        let scaled = output.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
        let ctx = CIContext()
        guard let cg = ctx.createCGImage(scaled, from: scaled.extent) else { return nil }
        return UIImage(cgImage: cg)
    }

    // MARK: - Pixel helpers

    private static func bleachRedInk(_ image: UIImage) -> UIImage {
        guard let cg = image.cgImage else { return image }
        let w = cg.width, h = cg.height
        var data = Data(count: w * h * 4)
        let ok = data.withUnsafeMutableBytes { raw -> Bool in
            guard let buf = raw.baseAddress,
                  let ctx = CGContext(
                    data: buf, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                    space: CGColorSpaceCreateDeviceRGB(),
                    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
                  ) else { return false }
            ctx.draw(cg, in: CGRect(x: 0, y: 0, width: w, height: h))
            let p = buf.assumingMemoryBound(to: UInt8.self)
            for i in 0..<(w * h) {
                let o = i * 4
                let r = Int(p[o]), g = Int(p[o + 1]), b = Int(p[o + 2])
                // Red/orange seal: R dominates G/B
                let redDom = r - max(g, b)
                if redDom > 28 && r > 90 {
                    let t = min(1, Double(redDom - 28) / 90)
                    let paper = 245
                    p[o] = UInt8(Double(r) * (1 - t) + Double(paper) * t)
                    p[o + 1] = UInt8(Double(g) * (1 - t) + Double(paper) * t)
                    p[o + 2] = UInt8(Double(b) * (1 - t) + Double(paper) * t)
                }
            }
            return true
        }
        guard ok,
              let provider = CGDataProvider(data: data as CFData),
              let out = CGImage(
                width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: w * 4,
                space: CGColorSpaceCreateDeviceRGB(),
                bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedLast.rawValue),
                provider: provider, decode: nil, shouldInterpolate: true, intent: .defaultIntent
              ) else { return image }
        return UIImage(cgImage: out, scale: image.scale, orientation: .up)
    }

    private static func paperClean(_ image: UIImage) -> UIImage {
        // Contrast + mild denoise via CI
        guard let cg = image.cgImage else { return image }
        let ci = CIImage(cgImage: cg)
        let color = CIFilter(name: "CIColorControls")!
        color.setValue(ci, forKey: kCIInputImageKey)
        color.setValue(1.2, forKey: kCIInputContrastKey)
        color.setValue(0.02, forKey: kCIInputBrightnessKey)
        color.setValue(0.2, forKey: kCIInputSaturationKey)
        let noise = CIFilter(name: "CINoiseReduction")!
        noise.setValue(color.outputImage, forKey: kCIInputImageKey)
        noise.setValue(0.02, forKey: "inputNoiseLevel")
        noise.setValue(0.4, forKey: "inputSharpness")
        let ctx = CIContext()
        guard let out = noise.outputImage,
              let cgOut = ctx.createCGImage(out, from: out.extent) else {
            return ScanEnhance.apply(image, mode: .enhance)
        }
        return UIImage(cgImage: cgOut, scale: image.scale, orientation: .up)
    }

    // MARK: - Helpers

    static func loadFirstImage(url: URL) -> UIImage? {
        let ext = url.pathExtension.lowercased()
        if ext == "pdf" {
            return try? pdfPagesAsImages(url: url, maxPages: 1).first
        }
        if let img = UIImage(contentsOfFile: url.path) { return img }
        return (try? Data(contentsOf: url)).flatMap(UIImage.init(data:))
    }

    static func resize(_ image: UIImage, maxSide: CGFloat) -> UIImage {
        let long = max(image.size.width, image.size.height)
        guard long > maxSide else { return image }
        let s = maxSide / long
        let size = CGSize(width: image.size.width * s, height: image.size.height * s)
        return UIGraphicsImageRenderer(size: size).image { _ in
            image.draw(in: CGRect(origin: .zero, size: size))
        }
    }
}
