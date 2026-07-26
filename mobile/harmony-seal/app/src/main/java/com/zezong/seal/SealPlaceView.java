package com.zezong.seal;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.util.AttributeSet;
import android.view.MotionEvent;
import android.view.ScaleGestureDetector;
import android.view.View;

/** 合同预览上自由拖动、双指缩放印章——对齐 iOS SealPlaceCanvas */
public class SealPlaceView extends View {
    private Bitmap pageBitmap;
    private Bitmap sealBitmap;
    private SealPlacement placement = SealPlacement.defaults();

    private final RectF fitted = new RectF();
    private final Paint pagePaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final Paint sealPaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final Paint handlePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint handleStroke = new Paint(Paint.ANTI_ALIAS_FLAG);

    private ScaleGestureDetector scaleDetector;
    private Mode mode = Mode.NONE;
    private SealPlacement gestureStart;
    private float downX, downY;

    private enum Mode { NONE, DRAG, RESIZE }

    public interface Listener {
        void onPlacementChanged(SealPlacement p);
    }

    private Listener listener;

    public SealPlaceView(Context context) {
        super(context);
        init(context);
    }

    public SealPlaceView(Context context, AttributeSet attrs) {
        super(context, attrs);
        init(context);
    }

    private void init(Context ctx) {
        handlePaint.setColor(Color.WHITE);
        handlePaint.setStyle(Paint.Style.FILL);
        handleStroke.setColor(Color.rgb(30, 59, 138));
        handleStroke.setStyle(Paint.Style.STROKE);
        handleStroke.setStrokeWidth(dp(2));
        scaleDetector = new ScaleGestureDetector(ctx, new ScaleGestureDetector.SimpleOnScaleGestureListener() {
            float base;

            @Override
            public boolean onScaleBegin(ScaleGestureDetector detector) {
                mode = Mode.NONE;
                base = placement.sizeRatio;
                return true;
            }

            @Override
            public boolean onScale(ScaleGestureDetector detector) {
                placement.sizeRatio = base * detector.getScaleFactor();
                placement.clamp();
                notifyChange();
                invalidate();
                return true;
            }
        });
    }

    public void setListener(Listener l) {
        listener = l;
    }

    public void setPageBitmap(Bitmap bmp) {
        pageBitmap = bmp;
        requestLayout();
        invalidate();
    }

    public void setSealBitmap(Bitmap bmp) {
        sealBitmap = bmp;
        invalidate();
    }

    public void setPlacement(SealPlacement p) {
        placement = p == null ? SealPlacement.defaults() : p.copy();
        placement.clamp();
        invalidate();
    }

    public SealPlacement getPlacement() {
        return placement.copy();
    }

    private void notifyChange() {
        if (listener != null) listener.onPlacementChanged(placement.copy());
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        int w = MeasureSpec.getSize(widthMeasureSpec);
        int maxH = (int) (w * 1.35f);
        if (pageBitmap != null && pageBitmap.getWidth() > 0) {
            float aspect = pageBitmap.getHeight() / (float) pageBitmap.getWidth();
            int h = Math.round(w * aspect);
            h = Math.min(Math.max(h, (int) (w * 0.55f)), maxH);
            setMeasuredDimension(w, h);
        } else {
            setMeasuredDimension(w, Math.min(maxH, (int) (w * 1.2f)));
        }
    }

    private void computeFitted() {
        fitted.setEmpty();
        if (pageBitmap == null) return;
        float cw = getWidth();
        float ch = getHeight();
        float iw = pageBitmap.getWidth();
        float ih = pageBitmap.getHeight();
        float scale = Math.min(cw / iw, ch / ih);
        float dw = iw * scale;
        float dh = ih * scale;
        float left = (cw - dw) / 2f;
        float top = (ch - dh) / 2f;
        fitted.set(left, top, left + dw, top + dh);
    }

    private RectF sealRect() {
        float side = Math.min(fitted.width(), fitted.height()) * placement.sizeRatio;
        float cx = fitted.left + placement.centerX * fitted.width();
        float cy = fitted.top + placement.centerY * fitted.height();
        return new RectF(cx - side / 2f, cy - side / 2f, cx + side / 2f, cy + side / 2f);
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        canvas.drawColor(Color.rgb(235, 235, 235));
        computeFitted();
        if (pageBitmap != null && !fitted.isEmpty()) {
            canvas.drawBitmap(pageBitmap, null, fitted, pagePaint);
        }
        if (sealBitmap != null && !fitted.isEmpty()) {
            RectF sr = sealRect();
            canvas.drawBitmap(sealBitmap, null, sr, sealPaint);
            float r = dp(11);
            canvas.drawCircle(sr.right, sr.bottom, r, handlePaint);
            canvas.drawCircle(sr.right, sr.bottom, r, handleStroke);
        }
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        scaleDetector.onTouchEvent(event);
        if (scaleDetector.isInProgress()) return true;
        if (pageBitmap == null || sealBitmap == null) return true;
        computeFitted();
        if (fitted.isEmpty()) return true;

        switch (event.getActionMasked()) {
            case MotionEvent.ACTION_DOWN: {
                downX = event.getX();
                downY = event.getY();
                gestureStart = placement.copy();
                RectF sr = sealRect();
                float dx = downX - sr.right;
                float dy = downY - sr.bottom;
                float touchR = dp(28);
                if (dx * dx + dy * dy <= touchR * touchR) {
                    mode = Mode.RESIZE;
                } else {
                    mode = Mode.DRAG;
                    if (!nearSeal(downX, downY, sr)) {
                        placement.centerX = (downX - fitted.left) / fitted.width();
                        placement.centerY = (downY - fitted.top) / fitted.height();
                        placement.clamp();
                        gestureStart = placement.copy();
                        notifyChange();
                        invalidate();
                    }
                }
                getParent().requestDisallowInterceptTouchEvent(true);
                return true;
            }
            case MotionEvent.ACTION_MOVE: {
                float x = event.getX();
                float y = event.getY();
                if (mode == Mode.RESIZE && gestureStart != null) {
                    float shortSide = Math.min(fitted.width(), fitted.height());
                    float delta = ((x - downX) + (y - downY)) / 2f;
                    placement.sizeRatio = gestureStart.sizeRatio + delta / shortSide;
                    placement.clamp();
                    notifyChange();
                    invalidate();
                } else if (mode == Mode.DRAG && gestureStart != null) {
                    placement.centerX = gestureStart.centerX + (x - downX) / fitted.width();
                    placement.centerY = gestureStart.centerY + (y - downY) / fitted.height();
                    placement.clamp();
                    notifyChange();
                    invalidate();
                }
                return true;
            }
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                mode = Mode.NONE;
                gestureStart = null;
                getParent().requestDisallowInterceptTouchEvent(false);
                return true;
            default:
                return true;
        }
    }

    private boolean nearSeal(float x, float y, RectF sr) {
        RectF grow = new RectF(sr);
        grow.inset(-dp(24), -dp(24));
        return grow.contains(x, y);
    }

    private float dp(float v) {
        return v * getResources().getDisplayMetrics().density;
    }
}
