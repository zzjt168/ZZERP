package com.zezong.seal;

import android.content.Context;
import android.os.Environment;

import java.io.File;
import java.io.FileOutputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

/** 本机资料库：Documents/泽众盖章扫描工具/{已盖章,原稿} */
public final class LocalVault {
    public static File root(Context ctx) {
        File docs = ctx.getExternalFilesDir(Environment.DIRECTORY_DOCUMENTS);
        if (docs == null) docs = ctx.getFilesDir();
        File root = new File(docs, "泽众盖章扫描工具");
        //noinspection ResultOfMethodCallIgnored
        root.mkdirs();
        return root;
    }

    public static File stampedDir(Context ctx) {
        File d = new File(root(ctx), "已盖章");
        //noinspection ResultOfMethodCallIgnored
        d.mkdirs();
        return d;
    }

    public static File originalsDir(Context ctx) {
        File d = new File(root(ctx), "原稿");
        //noinspection ResultOfMethodCallIgnored
        d.mkdirs();
        return d;
    }

    public static File saveStamped(Context ctx, byte[] data, String filename) throws Exception {
        File out = new File(stampedDir(ctx), filename);
        try (FileOutputStream fos = new FileOutputStream(out)) {
            fos.write(data);
        }
        return out;
    }

    public static File saveOriginal(Context ctx, byte[] data, String filename) throws Exception {
        File out = new File(originalsDir(ctx), filename);
        try (FileOutputStream fos = new FileOutputStream(out)) {
            fos.write(data);
        }
        return out;
    }

    public static List<File> listStamped(Context ctx) {
        return listFiles(stampedDir(ctx));
    }

    public static List<File> listOriginals(Context ctx) {
        return listFiles(originalsDir(ctx));
    }

    private static List<File> listFiles(File dir) {
        File[] arr = dir.listFiles();
        if (arr == null) return Collections.emptyList();
        List<File> list = new ArrayList<>(Arrays.asList(arr));
        Collections.sort(list, Comparator.comparingLong(File::lastModified).reversed());
        return list;
    }
}
