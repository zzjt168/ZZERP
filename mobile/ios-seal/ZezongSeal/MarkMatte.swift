import CoreGraphics
import UIKit

/// Turn phone photos of seals/signatures into transparent PNGs
/// (remove white / paper / speckled backgrounds so stamps don't block text).
enum MarkMatte {
    /// Soft chroma-key + ink boost + content crop. Safe for red seals and dark signatures.
    static func makeTransparent(_ image: UIImage, kind: MarkKind) -> UIImage {
        guard let prepared = normalizedRGBA(image, maxSide: 1400) else { return image }
        let w = prepared.width
        let h = prepared.height
        let count = w * h
        guard count > 0 else { return image }

        let bg: RGB = prepared.data.withUnsafeBytes { raw in
            let ptr = raw.bindMemory(to: UInt8.self).baseAddress!
            return estimateBackground(ptr: ptr, width: w, height: h)
        }

        var alpha = [UInt8](repeating: 0, count: count)
        prepared.data.withUnsafeBytes { raw in
            let ptr = raw.bindMemory(to: UInt8.self).baseAddress!
            for i in 0..<count {
                let o = i * 4
                let r = Int(ptr[o])
                let g = Int(ptr[o + 1])
                let b = Int(ptr[o + 2])
                let aIn = Int(ptr[o + 3])
                if aIn < 8 {
                    alpha[i] = 0
                    continue
                }
                let score = inkScore(r: r, g: g, b: b, bg: bg, kind: kind)
                let soft: Double
                switch kind {
                case .seal:
                    soft = smoothstep(28, 78, score)
                case .signature:
                    soft = smoothstep(22, 70, score)
                }
                alpha[i] = UInt8(min(255, max(0, Int(soft * Double(aIn)))))
            }
        }

        despeckle(alpha: &alpha, width: w, height: h, minNeighbors: 2)

        var minX = w, minY = h, maxX = 0, maxY = 0
        var any = false
        for y in 0..<h {
            for x in 0..<w {
                let i = y * w + x
                if alpha[i] < 12 { continue }
                any = true
                if x < minX { minX = x }
                if y < minY { minY = y }
                if x > maxX { maxX = x }
                if y > maxY { maxY = y }
            }
        }
        guard any else { return image }

        let pad = max(2, min(w, h) / 80)
        minX = max(0, minX - pad)
        minY = max(0, minY - pad)
        maxX = min(w - 1, maxX + pad)
        maxY = min(h - 1, maxY + pad)
        let cw = maxX - minX + 1
        let ch = maxY - minY + 1

        var outData = Data(count: cw * ch * 4)
        let bgR = Double(bg.r), bgG = Double(bg.g), bgB = Double(bg.b)

        prepared.data.withUnsafeBytes { srcRaw in
            let ptr = srcRaw.bindMemory(to: UInt8.self).baseAddress!
            outData.withUnsafeMutableBytes { dstRaw in
                let out = dstRaw.bindMemory(to: UInt8.self).baseAddress!
                for y in 0..<ch {
                    for x in 0..<cw {
                        let sx = minX + x
                        let sy = minY + y
                        let si = sy * w + sx
                        let so = (y * cw + x) * 4
                        let a = alpha[si]
                        let o = si * 4
                        if a < 8 {
                            out[so] = 0; out[so + 1] = 0; out[so + 2] = 0; out[so + 3] = 0
                            continue
                        }
                        var r = Double(ptr[o])
                        var g = Double(ptr[o + 1])
                        var b = Double(ptr[o + 2])
                        let af = Double(a) / 255.0
                        if af > 0.02 && af < 0.98 {
                            r = min(255, max(0, (r - bgR * (1 - af)) / af))
                            g = min(255, max(0, (g - bgG * (1 - af)) / af))
                            b = min(255, max(0, (b - bgB * (1 - af)) / af))
                        }
                        out[so] = UInt8(r)
                        out[so + 1] = UInt8(g)
                        out[so + 2] = UInt8(b)
                        out[so + 3] = a
                    }
                }
            }
        }

        let colorSpace = CGColorSpaceCreateDeviceRGB()
        guard let provider = CGDataProvider(data: outData as CFData),
              let cg = CGImage(
                width: cw,
                height: ch,
                bitsPerComponent: 8,
                bitsPerPixel: 32,
                bytesPerRow: cw * 4,
                space: colorSpace,
                bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.last.rawValue),
                provider: provider,
                decode: nil,
                shouldInterpolate: true,
                intent: .defaultIntent
              ) else {
            return image
        }
        return UIImage(cgImage: cg, scale: 1, orientation: .up)
    }

    /// True if corners look like opaque paper (needs matte).
    static func needsMatting(_ image: UIImage) -> Bool {
        guard let prepared = normalizedRGBA(image, maxSide: 256) else { return false }
        return prepared.data.withUnsafeBytes { raw -> Bool in
            let ptr = raw.bindMemory(to: UInt8.self).baseAddress!
            let samples = cornerSamples(ptr: ptr, width: prepared.width, height: prepared.height)
            guard !samples.isEmpty else { return false }
            var opaqueLight = 0
            for s in samples {
                let lum = (s.r + s.g + s.b) / 3
                if s.a > 230 && lum > 200 { opaqueLight += 1 }
            }
            return opaqueLight >= max(3, samples.count / 2)
        }
    }

    // MARK: - Internals

    private struct RGB { var r: Int; var g: Int; var b: Int; var a: Int = 255 }

    private static func normalizedRGBA(_ image: UIImage, maxSide: CGFloat) -> (width: Int, height: Int, data: Data)? {
        guard let base = image.cgImage else { return nil }
        var w = CGFloat(base.width)
        var h = CGFloat(base.height)
        let long = max(w, h)
        if long > maxSide {
            let s = maxSide / long
            w = floor(w * s)
            h = floor(h * s)
        }
        let iw = max(1, Int(w))
        let ih = max(1, Int(h))
        var bytes = Data(count: iw * ih * 4)
        let colorSpace = CGColorSpaceCreateDeviceRGB()
        let ok = bytes.withUnsafeMutableBytes { raw -> Bool in
            guard let buf = raw.baseAddress else { return false }
            guard let ctx = CGContext(
                data: buf,
                width: iw,
                height: ih,
                bitsPerComponent: 8,
                bytesPerRow: iw * 4,
                space: colorSpace,
                bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
            ) else { return false }
            ctx.interpolationQuality = .high
            ctx.clear(CGRect(x: 0, y: 0, width: iw, height: ih))
            ctx.draw(base, in: CGRect(x: 0, y: 0, width: iw, height: ih))
            let p = buf.assumingMemoryBound(to: UInt8.self)
            for i in 0..<(iw * ih) {
                let o = i * 4
                let a = Int(p[o + 3])
                if a == 0 || a == 255 { continue }
                p[o] = UInt8(min(255, Int(p[o]) * 255 / a))
                p[o + 1] = UInt8(min(255, Int(p[o + 1]) * 255 / a))
                p[o + 2] = UInt8(min(255, Int(p[o + 2]) * 255 / a))
            }
            return true
        }
        guard ok else { return nil }
        return (iw, ih, bytes)
    }

    private static func estimateBackground(ptr: UnsafePointer<UInt8>, width: Int, height: Int) -> RGB {
        let samples = cornerSamples(ptr: ptr, width: width, height: height)
        guard !samples.isEmpty else { return RGB(r: 245, g: 245, b: 245) }
        let rs = samples.map(\.r).sorted()
        let gs = samples.map(\.g).sorted()
        let bs = samples.map(\.b).sorted()
        let mid = samples.count / 2
        return RGB(r: rs[mid], g: gs[mid], b: bs[mid])
    }

    private static func cornerSamples(ptr: UnsafePointer<UInt8>, width: Int, height: Int) -> [RGB] {
        let step = max(1, min(width, height) / 40)
        var out: [RGB] = []
        let regions: [(Int, Int)] = [
            (0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1),
            (width / 2, 0), (width / 2, height - 1), (0, height / 2), (width - 1, height / 2)
        ]
        for (cx, cy) in regions {
            var rSum = 0, gSum = 0, bSum = 0, aSum = 0, n = 0
            for dy in -step...step {
                for dx in -step...step {
                    let x = min(width - 1, max(0, cx + dx))
                    let y = min(height - 1, max(0, cy + dy))
                    let o = (y * width + x) * 4
                    rSum += Int(ptr[o]); gSum += Int(ptr[o + 1]); bSum += Int(ptr[o + 2]); aSum += Int(ptr[o + 3])
                    n += 1
                }
            }
            if n > 0 {
                out.append(RGB(r: rSum / n, g: gSum / n, b: bSum / n, a: aSum / n))
            }
        }
        return out
    }

    private static func inkScore(r: Int, g: Int, b: Int, bg: RGB, kind: MarkKind) -> Double {
        let dr = Double(r - bg.r)
        let dg = Double(g - bg.g)
        let db = Double(b - bg.b)
        let dist = sqrt(dr * dr + dg * dg + db * db)

        let lum = 0.299 * Double(r) + 0.587 * Double(g) + 0.114 * Double(b)
        let bgLum = 0.299 * Double(bg.r) + 0.587 * Double(bg.g) + 0.114 * Double(bg.b)
        let dark = max(0, bgLum - lum)

        switch kind {
        case .seal:
            let redDom = Double(r) - Double(max(g, b))
            let redBoost = max(0, redDom) * 1.35
            return dist * 0.55 + dark * 0.9 + redBoost
        case .signature:
            let blueDom = Double(b) - Double((r + g) / 2)
            let blueBoost = max(0, blueDom) * 0.45
            return dist * 0.35 + dark * 1.35 + blueBoost
        }
    }

    private static func smoothstep(_ edge0: Double, _ edge1: Double, _ x: Double) -> Double {
        let t = min(1, max(0, (x - edge0) / max(0.001, edge1 - edge0)))
        return t * t * (3 - 2 * t)
    }

    private static func despeckle(alpha: inout [UInt8], width: Int, height: Int, minNeighbors: Int) {
        var next = alpha
        for y in 1..<(height - 1) {
            for x in 1..<(width - 1) {
                let i = y * width + x
                if alpha[i] < 40 { continue }
                var n = 0
                for dy in -1...1 {
                    for dx in -1...1 {
                        if dx == 0 && dy == 0 { continue }
                        if alpha[(y + dy) * width + (x + dx)] > 40 { n += 1 }
                    }
                }
                if n < minNeighbors {
                    next[i] = 0
                }
            }
        }
        alpha = next
    }
}
