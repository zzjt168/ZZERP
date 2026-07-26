package com.zezong.seal;

/** 盖章位置（相对整页，左上角为原点，0~1）——与 iOS SealPlacement 对齐 */
public final class SealPlacement {
    public float centerX = 0.78f;
    public float centerY = 0.82f;
    /** 章边长占页面较短边的比例 */
    public float sizeRatio = 0.26f;

    public SealPlacement() {}

    public SealPlacement(float cx, float cy, float ratio) {
        centerX = cx;
        centerY = cy;
        sizeRatio = ratio;
        clamp();
    }

    public static SealPlacement defaults() {
        return new SealPlacement();
    }

    public SealPlacement copy() {
        return new SealPlacement(centerX, centerY, sizeRatio);
    }

    public void clamp() {
        sizeRatio = Math.min(0.55f, Math.max(0.10f, sizeRatio));
        float half = sizeRatio / 2f;
        centerX = Math.min(1f - half, Math.max(half, centerX));
        centerY = Math.min(1f - half, Math.max(half, centerY));
    }

    public android.graphics.RectF rectIn(float pageW, float pageH) {
        float side = Math.min(pageW, pageH) * sizeRatio;
        float cx = centerX * pageW;
        float cy = centerY * pageH;
        return new android.graphics.RectF(cx - side / 2f, cy - side / 2f, cx + side / 2f, cy + side / 2f);
    }
}
