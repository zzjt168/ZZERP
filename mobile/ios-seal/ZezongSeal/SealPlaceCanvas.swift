import SwiftUI

struct PlaceOverlayItem: Identifiable {
    let id: String
    let image: UIImage
    var placement: SealPlacement
    var isActive: Bool
}

/// Contract preview: drag/resize one active mark; other marks stay visible.
struct SealPlaceCanvas: View {
    let pageImage: UIImage
    let overlays: [PlaceOverlayItem]
    var onChangePlacement: (String, SealPlacement) -> Void

    @State private var dragStart: SealPlacement?
    @State private var pinchStartRatio: CGFloat?
    @State private var handleStartRatio: CGFloat?

    var body: some View {
        GeometryReader { geo in
            let fitted = fittedRect(imageSize: pageImage.size, in: geo.size)

            ZStack(alignment: .topLeading) {
                Color(white: 0.92)
                Image(uiImage: pageImage)
                    .resizable()
                    .frame(width: fitted.width, height: fitted.height)
                    .position(x: fitted.midX, y: fitted.midY)

                ForEach(overlays) { item in
                    overlayView(item: item, fitted: fitted)
                }
            }
            .clipShape(RoundedRectangle(cornerRadius: 12))
            .overlay(
                RoundedRectangle(cornerRadius: 12)
                    .stroke(Color.black.opacity(0.08), lineWidth: 1)
            )
        }
        .aspectRatio(pageImage.size.width / max(pageImage.size.height, 1), contentMode: .fit)
        .frame(maxHeight: 440)
    }

    @ViewBuilder
    private func overlayView(item: PlaceOverlayItem, fitted: CGRect) -> some View {
        let sealSide = min(fitted.width, fitted.height) * item.placement.sizeRatio
        let sealX = fitted.minX + item.placement.centerX * fitted.width
        let sealY = fitted.minY + item.placement.centerY * fitted.height

        Image(uiImage: item.image)
            .resizable()
            .frame(width: sealSide, height: sealSide)
            .position(x: sealX, y: sealY)
            .shadow(color: .black.opacity(item.isActive ? 0.2 : 0.08), radius: item.isActive ? 4 : 2, y: 1)
            .opacity(item.isActive ? 1 : 0.72)
            .gesture(
                DragGesture()
                    .onChanged { value in
                        guard item.isActive else { return }
                        if dragStart == nil { dragStart = item.placement }
                        guard let start = dragStart else { return }
                        var next = start
                        next.centerX = start.centerX + value.translation.width / fitted.width
                        next.centerY = start.centerY + value.translation.height / fitted.height
                        next.clamp()
                        onChangePlacement(item.id, next)
                    }
                    .onEnded { _ in dragStart = nil }
            )
            .simultaneousGesture(
                MagnificationGesture()
                    .onChanged { scale in
                        guard item.isActive else { return }
                        if pinchStartRatio == nil { pinchStartRatio = item.placement.sizeRatio }
                        guard let base = pinchStartRatio else { return }
                        var next = item.placement
                        next.sizeRatio = base * scale
                        next.clamp()
                        onChangePlacement(item.id, next)
                    }
                    .onEnded { _ in pinchStartRatio = nil }
            )

        if item.isActive {
            Circle()
                .fill(Color.white)
                .frame(width: 24, height: 24)
                .overlay(Circle().stroke(Color(red: 0.12, green: 0.23, blue: 0.54), lineWidth: 2))
                .position(
                    x: sealX + sealSide / 2,
                    y: sealY + sealSide / 2
                )
                .gesture(
                    DragGesture()
                        .onChanged { value in
                            if handleStartRatio == nil { handleStartRatio = item.placement.sizeRatio }
                            guard let base = handleStartRatio else { return }
                            let shortSide = min(fitted.width, fitted.height)
                            let delta = (value.translation.width + value.translation.height) / 2
                            var next = item.placement
                            next.sizeRatio = base + delta / shortSide
                            next.clamp()
                            onChangePlacement(item.id, next)
                        }
                        .onEnded { _ in handleStartRatio = nil }
                )
        }
    }

    private func fittedRect(imageSize: CGSize, in container: CGSize) -> CGRect {
        let imageAspect = imageSize.width / max(imageSize.height, 1)
        let containerAspect = container.width / max(container.height, 1)
        let size: CGSize
        if imageAspect > containerAspect {
            let w = container.width
            let h = w / imageAspect
            size = CGSize(width: w, height: h)
        } else {
            let h = container.height
            let w = h * imageAspect
            size = CGSize(width: w, height: h)
        }
        return CGRect(
            x: (container.width - size.width) / 2,
            y: (container.height - size.height) / 2,
            width: size.width,
            height: size.height
        )
    }
}
