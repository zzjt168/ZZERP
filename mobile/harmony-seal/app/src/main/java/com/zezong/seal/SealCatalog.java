package com.zezong.seal;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;

/** 内置集团章目录——与 iOS SealCatalog / manifest.json 对齐 */
public final class SealCatalog {
    public static final class Item {
        public final String id;
        public final String shortName;
        public final String name;
        public final String kind;
        public final String file;
        public final Bitmap image;

        Item(String id, String shortName, String name, String kind, String file, Bitmap image) {
            this.id = id;
            this.shortName = shortName;
            this.name = name;
            this.kind = kind;
            this.file = file;
            this.image = image;
        }
    }

    private static List<Item> cache;

    public static synchronized List<Item> all(Context ctx) {
        if (cache != null) return cache;
        List<Item> list = new ArrayList<>();
        try (InputStream in = ctx.getAssets().open("seals/manifest.json")) {
            byte[] buf = readAll(in);
            JSONArray arr = new JSONArray(new String(buf, "UTF-8"));
            for (int i = 0; i < arr.length(); i++) {
                JSONObject o = arr.getJSONObject(i);
                String file = o.optString("file", "");
                Bitmap bmp = loadAssetBitmap(ctx, "seals/" + file);
                if (bmp == null) continue;
                list.add(new Item(
                        o.optString("id"),
                        o.optString("short"),
                        o.optString("name"),
                        o.optString("kind"),
                        file,
                        bmp
                ));
            }
        } catch (Exception e) {
            Log.e("SealCatalog", "manifest fail", e);
        }
        if (list.isEmpty()) {
            // 兜底：扫 assets/seals/*.png
            try {
                String[] names = ctx.getAssets().list("seals");
                if (names != null) {
                    for (String n : names) {
                        if (!n.endsWith(".png")) continue;
                        Bitmap bmp = loadAssetBitmap(ctx, "seals/" + n);
                        if (bmp == null) continue;
                        String id = n.replace(".png", "");
                        list.add(new Item(id, id, id, "公章", n, bmp));
                    }
                }
            } catch (Exception ignored) {
            }
        }
        cache = list;
        return list;
    }

    private static Bitmap loadAssetBitmap(Context ctx, String path) {
        try (InputStream in = ctx.getAssets().open(path)) {
            return BitmapFactory.decodeStream(in);
        } catch (Exception e) {
            return null;
        }
    }

    private static byte[] readAll(InputStream in) throws Exception {
        byte[] buf = new byte[8192];
        java.io.ByteArrayOutputStream bos = new java.io.ByteArrayOutputStream();
        int n;
        while ((n = in.read(buf)) > 0) bos.write(buf, 0, n);
        return bos.toByteArray();
    }
}
