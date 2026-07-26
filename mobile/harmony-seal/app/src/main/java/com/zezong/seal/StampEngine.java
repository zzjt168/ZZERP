package com.zezong.seal;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.pdf.PdfDocument;
import android.graphics.pdf.PdfRenderer;
import android.os.ParcelFileDescriptor;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** 本机盖章引擎——与 iOS StampEngine 行为对齐（末页盖章、相对摆位） */
public final class StampEngine {
    public static final class Result {
        public final byte[] data;
        public final String filename;
        public final Bitmap preview;
        public final boolean isPdf;

        Result(byte[] data, String filename, Bitmap preview, boolean isPdf) {
            this.data = data;
            this.filename = filename;
            this.preview = preview;
            this.isPdf = isPdf;
        }
    }

    public static Bitmap previewPage(Context ctx, File file) {
        String name = file.getName().toLowerCase(Locale.US);
        if (name.endsWith(".pdf")) {
            return renderPdfLastPage(file);
        }
        return BitmapFactory.decodeFile(file.getAbsolutePath());
    }

    public static Result stamp(Context ctx, File file, Bitmap seal, String sealId, SealPlacement placement)
            throws Exception {
        SealPlacement place = placement.copy();
        place.clamp();
        String name = file.getName().toLowerCase(Locale.US);
        if (name.endsWith(".pdf")) {
            return stampPdf(file, seal, sealId, place);
        }
        return stampImage(file, seal, sealId, place);
    }

    private static Result stampImage(File file, Bitmap seal, String sealId, SealPlacement place)
            throws Exception {
        Bitmap src = BitmapFactory.decodeFile(file.getAbsolutePath());
        if (src == null) throw new Exception("打不开这张图片");
        Bitmap out = stampOnBitmap(src, seal, place);
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        out.compress(Bitmap.CompressFormat.PNG, 100, bos);
        return new Result(bos.toByteArray(), stampedName(file.getName(), sealId, "png"), out, false);
    }

    private static Result stampPdf(File file, Bitmap seal, String sealId, SealPlacement place)
            throws Exception {
        ParcelFileDescriptor pfd = ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY);
        PdfRenderer renderer = new PdfRenderer(pfd);
        int count = renderer.getPageCount();
        if (count <= 0) {
            renderer.close();
            pfd.close();
            throw new Exception("打不开这份 PDF");
        }

        PdfDocument doc = new PdfDocument();
        Bitmap lastPreview = null;
        try {
            for (int i = 0; i < count; i++) {
                PdfRenderer.Page page = renderer.openPage(i);
                int w = Math.max(1, page.getWidth());
                int h = Math.max(1, page.getHeight());
                // 提分辨率，盖章更清晰
                float scale = Math.min(2.5f, Math.max(1.5f, 1600f / Math.max(w, h)));
                int bw = Math.round(w * scale);
                int bh = Math.round(h * scale);
                Bitmap pageBmp = Bitmap.createBitmap(bw, bh, Bitmap.Config.ARGB_8888);
                pageBmp.eraseColor(Color.WHITE);
                Matrix m = new Matrix();
                m.setScale(scale, scale);
                page.render(pageBmp, null, m, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
                page.close();

                boolean isLast = i == count - 1;
                Bitmap stamped = isLast ? stampOnBitmap(pageBmp, seal, place) : pageBmp;
                if (isLast) lastPreview = stamped;

                PdfDocument.PageInfo info = new PdfDocument.PageInfo.Builder(bw, bh, i + 1).create();
                PdfDocument.Page outPage = doc.startPage(info);
                outPage.getCanvas().drawBitmap(stamped, 0, 0, null);
                doc.finishPage(outPage);

                if (stamped != pageBmp) pageBmp.recycle();
            }
        } finally {
            renderer.close();
            pfd.close();
        }

        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        doc.writeTo(bos);
        doc.close();
        return new Result(bos.toByteArray(), stampedName(file.getName(), sealId, "pdf"), lastPreview, true);
    }

    public static Bitmap stampOnBitmap(Bitmap page, Bitmap seal, SealPlacement place) {
        Bitmap out = page.copy(Bitmap.Config.ARGB_8888, true);
        Canvas c = new Canvas(out);
        RectF rect = place.rectIn(out.getWidth(), out.getHeight());
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        c.drawBitmap(seal, null, rect, paint);
        return out;
    }

    private static Bitmap renderPdfLastPage(File file) {
        try {
            ParcelFileDescriptor pfd = ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY);
            PdfRenderer renderer = new PdfRenderer(pfd);
            int last = renderer.getPageCount() - 1;
            if (last < 0) {
                renderer.close();
                pfd.close();
                return null;
            }
            PdfRenderer.Page page = renderer.openPage(last);
            int w = Math.max(1, page.getWidth());
            int h = Math.max(1, page.getHeight());
            float scale = Math.min(2.5f, Math.max(1.5f, 1600f / Math.max(w, h)));
            Bitmap bmp = Bitmap.createBitmap(Math.round(w * scale), Math.round(h * scale), Bitmap.Config.ARGB_8888);
            bmp.eraseColor(Color.WHITE);
            Matrix m = new Matrix();
            m.setScale(scale, scale);
            page.render(bmp, null, m, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
            page.close();
            renderer.close();
            pfd.close();
            return bmp;
        } catch (Exception e) {
            return null;
        }
    }

    private static String stampedName(String original, String sealId, String ext) {
        String base = original;
        int dot = base.lastIndexOf('.');
        if (dot > 0) base = base.substring(0, dot);
        String ts = new SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(new Date());
        return base + "_盖章_" + sealId + "_" + ts + "." + ext;
    }
}
