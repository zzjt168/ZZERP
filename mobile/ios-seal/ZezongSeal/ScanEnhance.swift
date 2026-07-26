import CoreImage
import CoreImage.CIFilterBuiltins
import UIKit
import Vision

/// 扫描增强：仿扫描全能王的「原图 / 增强 / 黑白扫描件」
enum ScanEnhance {
    enum Mode: String, CaseIterable, Identifiable {
        case original = "原图"
        case enhance = "增强"
        case mono = "扫描件"
        var id: String { rawValue }
    }

    static func apply(_ image: UIImage, mode: Mode) -> UIImage {
        guard mode != .original, let cg = image.cgImage else { return image }
        let ci = CIImage(cgImage: cg)
        let context = CIContext(options: nil)
        let out: CIImage
        switch mode {
        case .original:
            return image
        case .enhance:
            let color = CIFilter.colorControls()
            color.inputImage = ci
            color.contrast = 1.25
            color.saturation = 0.15
            color.brightness = 0.02
            let sharp = CIFilter.sharpenLuminance()
            sharp.inputImage = color.outputImage
            sharp.sharpness = 0.55
            out = sharp.outputImage ?? ci
        case .mono:
            let mono = CIFilter.photoEffectMono()
            mono.inputImage = ci
            let color = CIFilter.colorControls()
            color.inputImage = mono.outputImage
            color.contrast = 1.45
            color.brightness = 0.05
            out = color.outputImage ?? ci
        }
        guard let cgOut = context.createCGImage(out, from: out.extent) else { return image }
        return UIImage(cgImage: cgOut, scale: image.scale, orientation: image.imageOrientation)
    }

    /// 尝试用 Vision 裁出文档区域（失败则原图）
    static func autoCropDocument(_ image: UIImage) -> UIImage {
        guard let cg = image.cgImage else { return image }
        let request = VNDetectRectanglesRequest()
        request.maximumObservations = 1
        request.minimumConfidence = 0.6
        request.minimumAspectRatio = 0.3
        request.maximumAspectRatio = 1.0
        let handler = VNImageRequestHandler(cgImage: cg, options: [:])
        do {
            try handler.perform([request])
            guard let box = request.results?.first else { return image }
            let bb = box.boundingBox
            // Vision 坐标原点在左下；转 UIKit 裁切
            let w = CGFloat(cg.width)
            let h = CGFloat(cg.height)
            let rect = CGRect(
                x: bb.minX * w,
                y: (1 - bb.maxY) * h,
                width: bb.width * w,
                height: bb.height * h
            ).integral
            guard rect.width > 40, rect.height > 40,
                  let cropped = cg.cropping(to: rect) else { return image }
            return UIImage(cgImage: cropped, scale: image.scale, orientation: .up)
        } catch {
            return image
        }
    }
}
