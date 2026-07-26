import CoreGraphics
import Foundation

/// 盖章位置（相对整页，左上角为原点，0~1）
struct SealPlacement: Equatable {
    /// 章中心 X（0 左 ~ 1 右）
    var centerX: CGFloat = 0.78
    /// 章中心 Y（0 上 ~ 1 下）
    var centerY: CGFloat = 0.82
    /// 章边长占页面较短边的比例
    var sizeRatio: CGFloat = 0.26

    static let `default` = SealPlacement()
    /// Signature sits left of the seal so both can show together.
    static let defaultSignature = SealPlacement(centerX: 0.52, centerY: 0.82, sizeRatio: 0.22)

    mutating func clamp() {
        sizeRatio = min(0.55, max(0.10, sizeRatio))
        let half = sizeRatio / 2
        // 粗略限制，避免整章出界（正方形近似）
        centerX = min(1 - half, max(half, centerX))
        centerY = min(1 - half, max(half, centerY))
    }

    /// 在给定页面像素尺寸上算出章的 UIKit 矩形（左上原点）
    func rect(in pageSize: CGSize) -> CGRect {
        let side = min(pageSize.width, pageSize.height) * sizeRatio
        let cx = centerX * pageSize.width
        let cy = centerY * pageSize.height
        return CGRect(x: cx - side / 2, y: cy - side / 2, width: side, height: side)
    }
}
