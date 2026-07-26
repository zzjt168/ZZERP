package com.zezong.seal;

import android.Manifest;
import android.app.Activity;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;

import androidx.core.content.FileProvider;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * 泽众盖章扫描工具（安卓/华为）
 * 对齐苹果版：内置章、拖动摆章、双指缩放、仅存本机。
 */
public class MainActivity extends Activity {
    private static final int REQ_CAMERA = 2001;
    private static final int REQ_ALBUM = 2002;
    private static final int REQ_FILE = 2003;
    private static final int REQ_PERM = 3001;

    private List<SealCatalog.Item> seals = new ArrayList<>();
    private int sealIndex = 0;
    private File pendingFile;
    private Bitmap pagePreview;
    private SealPlacement placement = SealPlacement.defaults();
    private File resultFile;
    private Uri cameraOutputUri;
    private boolean updatingBar;

    private TextView fileName;
    private TextView sealName;
    private TextView sealMeta;
    private TextView status;
    private ImageView sealPreview;
    private SealPlaceView placeView;
    private SeekBar sizeBar;
    private Button btnShare;
    private Button btnStamp;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (!LoginActivity.isLoggedIn(this)) {
            startActivity(new Intent(this, LoginActivity.class));
            finish();
            return;
        }
        setContentView(R.layout.activity_main);

        fileName = findViewById(R.id.fileName);
        sealName = findViewById(R.id.sealName);
        sealMeta = findViewById(R.id.sealMeta);
        status = findViewById(R.id.status);
        sealPreview = findViewById(R.id.sealPreview);
        placeView = findViewById(R.id.placeView);
        sizeBar = findViewById(R.id.sizeBar);
        btnShare = findViewById(R.id.btnShare);
        btnStamp = findViewById(R.id.btnStamp);

        seals = SealCatalog.all(this);
        refreshSealUi();

        placeView.setListener(p -> {
            placement = p;
            syncSizeBar();
        });

        sizeBar.setMax(45); // 10%~55% → 0~45
        sizeBar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar seekBar, int progress, boolean fromUser) {
                if (!fromUser || updatingBar) return;
                placement.sizeRatio = 0.10f + progress / 100f;
                placement.clamp();
                placeView.setPlacement(placement);
            }
            @Override public void onStartTrackingTouch(SeekBar seekBar) {}
            @Override public void onStopTrackingTouch(SeekBar seekBar) {}
        });
        syncSizeBar();

        findViewById(R.id.btnCamera).setOnClickListener(v -> openCamera());
        findViewById(R.id.btnAlbum).setOnClickListener(v -> openAlbum());
        findViewById(R.id.btnFile).setOnClickListener(v -> openFile());
        findViewById(R.id.btnPrevSeal).setOnClickListener(v -> stepSeal(-1));
        findViewById(R.id.btnNextSeal).setOnClickListener(v -> stepSeal(1));
        findViewById(R.id.btnReset).setOnClickListener(v -> {
            placement = SealPlacement.defaults();
            placeView.setPlacement(placement);
            syncSizeBar();
        });
        btnStamp.setOnClickListener(v -> runStamp());
        btnShare.setOnClickListener(v -> shareResult());
        findViewById(R.id.btnLogout).setOnClickListener(v -> {
            LoginActivity.logout(this);
            startActivity(new Intent(this, LoginActivity.class));
            finish();
        });

        ensurePermissions();
        handleIncomingShare(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIncomingShare(intent);
    }

    private void ensurePermissions() {
        List<String> need = new ArrayList<>();
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            need.add(Manifest.permission.CAMERA);
        }
        if (Build.VERSION.SDK_INT >= 33) {
            if (checkSelfPermission(Manifest.permission.READ_MEDIA_IMAGES) != PackageManager.PERMISSION_GRANTED) {
                need.add(Manifest.permission.READ_MEDIA_IMAGES);
            }
        } else if (checkSelfPermission(Manifest.permission.READ_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
            need.add(Manifest.permission.READ_EXTERNAL_STORAGE);
        }
        if (!need.isEmpty()) {
            requestPermissions(need.toArray(new String[0]), REQ_PERM);
        }
    }

    private void stepSeal(int d) {
        if (seals.isEmpty()) return;
        int n = seals.size();
        sealIndex = ((sealIndex + d) % n + n) % n;
        refreshSealUi();
    }

    private void refreshSealUi() {
        if (seals.isEmpty()) {
            sealName.setText("无印章");
            sealMeta.setText("请检查安装包内置章");
            return;
        }
        SealCatalog.Item s = seals.get(sealIndex);
        sealPreview.setImageBitmap(s.image);
        sealName.setText(s.shortName);
        sealMeta.setText((sealIndex + 1) + "/" + seals.size() + " · " + s.kind);
        placeView.setSealBitmap(s.image);
    }

    private void syncSizeBar() {
        updatingBar = true;
        int p = Math.round((placement.sizeRatio - 0.10f) * 100f);
        sizeBar.setProgress(Math.max(0, Math.min(45, p)));
        updatingBar = false;
    }

    private void openCamera() {
        try {
            ContentValues values = new ContentValues();
            values.put(MediaStore.Images.Media.DISPLAY_NAME, "zezong_scan_" + stampTime() + ".jpg");
            values.put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg");
            cameraOutputUri = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values);
            Intent intent = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
            intent.putExtra(MediaStore.EXTRA_OUTPUT, cameraOutputUri);
            intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivityForResult(intent, REQ_CAMERA);
        } catch (Exception e) {
            toast("打不开相机：" + e.getMessage());
        }
    }

    private void openAlbum() {
        Intent intent = new Intent(Intent.ACTION_PICK, MediaStore.Images.Media.EXTERNAL_CONTENT_URI);
        intent.setType("image/*");
        startActivityForResult(Intent.createChooser(intent, "系统相册"), REQ_ALBUM);
    }

    private void openFile() {
        Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/*", "application/pdf"});
        startActivityForResult(Intent.createChooser(intent, "导入合同"), REQ_FILE);
    }

    private void handleIncomingShare(Intent intent) {
        if (intent == null) return;
        Uri uri = null;
        if (Intent.ACTION_SEND.equals(intent.getAction()) && intent.getParcelableExtra(Intent.EXTRA_STREAM) != null) {
            uri = intent.getParcelableExtra(Intent.EXTRA_STREAM);
        } else if (Intent.ACTION_VIEW.equals(intent.getAction()) && intent.getData() != null) {
            uri = intent.getData();
        }
        if (uri != null) ingestUri(uri);
    }

    private void ingestUri(Uri uri) {
        if (uri == null) {
            toast("未选到文件");
            return;
        }
        try {
            String name = queryName(uri);
            if (name == null || name.isEmpty()) name = "合同_" + stampTime() + ".bin";
            InputStream in = getContentResolver().openInputStream(uri);
            if (in == null) {
                toast("读不到文件");
                return;
            }
            byte[] data = readAll(in);
            in.close();
            File tmp = new File(getCacheDir(), name);
            try (FileOutputStream fos = new FileOutputStream(tmp)) {
                fos.write(data);
            }
            try {
                LocalVault.saveOriginal(this, data, name);
            } catch (Exception ignored) {
            }
            setPending(tmp, name);
        } catch (Exception e) {
            toast("导入失败：" + e.getMessage());
        }
    }

    private void setPending(File file, String name) {
        pendingFile = file;
        resultFile = null;
        btnShare.setVisibility(View.GONE);
        placement = SealPlacement.defaults();
        fileName.setText(name);
        status.setText("已准备：" + name);
        pagePreview = StampEngine.previewPage(this, file);
        if (pagePreview == null) {
            // 尝试按图片解码
            pagePreview = BitmapFactory.decodeFile(file.getAbsolutePath());
        }
        placeView.setPageBitmap(pagePreview);
        placeView.setPlacement(placement);
        if (!seals.isEmpty()) placeView.setSealBitmap(seals.get(sealIndex).image);
        syncSizeBar();
    }

    private void runStamp() {
        if (seals.isEmpty()) {
            toast("请先选章");
            return;
        }
        if (pendingFile == null || !pendingFile.exists()) {
            toast("请先扫描或导入合同");
            return;
        }
        SealCatalog.Item seal = seals.get(sealIndex);
        SealPlacement place = placeView.getPlacement();
        place.clamp();
        btnStamp.setEnabled(false);
        status.setText("盖章中…");
        new Thread(() -> {
            try {
                StampEngine.Result result = StampEngine.stamp(this, pendingFile, seal.image, seal.id, place);
                File saved = LocalVault.saveStamped(this, result.data, result.filename);
                runOnUiThread(() -> {
                    btnStamp.setEnabled(true);
                    resultFile = saved;
                    pagePreview = result.preview;
                    placeView.setPageBitmap(pagePreview);
                    status.setText("搞定了：" + saved.getName());
                    btnShare.setVisibility(View.VISIBLE);
                    toast("盖章完成，已存本机");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    btnStamp.setEnabled(true);
                    status.setText("失败：" + e.getMessage());
                    toast("盖章失败：" + e.getMessage());
                });
            }
        }).start();
    }

    private void shareResult() {
        if (resultFile == null || !resultFile.exists()) {
            toast("还没有已盖章文件");
            return;
        }
        try {
            Uri uri = FileProvider.getUriForFile(this, getPackageName() + ".fileprovider", resultFile);
            Intent intent = new Intent(Intent.ACTION_SEND);
            intent.setType(resultFile.getName().toLowerCase(Locale.US).endsWith(".pdf")
                    ? "application/pdf" : "image/*");
            intent.putExtra(Intent.EXTRA_STREAM, uri);
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(Intent.createChooser(intent, "分享已盖章文件"));
        } catch (Exception e) {
            toast("分享失败：" + e.getMessage());
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (resultCode != RESULT_OK) return;
        if (requestCode == REQ_CAMERA) {
            ingestUri(cameraOutputUri);
            return;
        }
        if (data != null && data.getData() != null) {
            ingestUri(data.getData());
        }
    }

    private String queryName(Uri uri) {
        String result = null;
        if ("content".equals(uri.getScheme())) {
            try (Cursor c = getContentResolver().query(uri, null, null, null, null)) {
                if (c != null && c.moveToFirst()) {
                    int idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                    if (idx >= 0) result = c.getString(idx);
                }
            } catch (Exception ignored) {
            }
        }
        if (result == null) result = uri.getLastPathSegment();
        return result;
    }

    private static byte[] readAll(InputStream in) throws Exception {
        byte[] buf = new byte[8192];
        java.io.ByteArrayOutputStream bos = new java.io.ByteArrayOutputStream();
        int n;
        long total = 0;
        while ((n = in.read(buf)) > 0) {
            bos.write(buf, 0, n);
            total += n;
            if (total > 40L * 1024 * 1024) throw new Exception("文件太大（限40MB）");
        }
        return bos.toByteArray();
    }

    private static String stampTime() {
        return new SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(new Date());
    }

    private void toast(String m) {
        Toast.makeText(this, m, Toast.LENGTH_SHORT).show();
    }
}
