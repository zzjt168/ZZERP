package com.zezong.seal;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.widget.Button;
import android.widget.EditText;
import android.widget.TextView;

/**
 * 简单本机登录门槛，降低安装包外泄后被外人直接使用的风险。
 * 账号内置：admin / zz123456（仅公司销售使用）。
 */
public class LoginActivity extends Activity {
    static final String PREFS = "zezong_seal_auth";
    static final String KEY_OK = "logged_in";

    // 公司内置账号（不做联网校验；防的是随手乱用，不是专业破解）
    private static final String USER = "admin";
    private static final String PASS = "zz123456";

    public static boolean isLoggedIn(Activity a) {
        return a.getSharedPreferences(PREFS, MODE_PRIVATE).getBoolean(KEY_OK, false);
    }

    public static void logout(Activity a) {
        a.getSharedPreferences(PREFS, MODE_PRIVATE).edit().putBoolean(KEY_OK, false).apply();
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (isLoggedIn(this)) {
            goMain();
            return;
        }
        setContentView(R.layout.activity_login);
        EditText user = findViewById(R.id.user);
        EditText pass = findViewById(R.id.password);
        TextView err = findViewById(R.id.err);
        Button btn = findViewById(R.id.btnLogin);
        btn.setOnClickListener(v -> {
            String u = user.getText() == null ? "" : user.getText().toString().trim();
            String p = pass.getText() == null ? "" : pass.getText().toString();
            if (USER.equals(u) && PASS.equals(p)) {
                getSharedPreferences(PREFS, MODE_PRIVATE).edit().putBoolean(KEY_OK, true).apply();
                goMain();
            } else {
                err.setText("账号或密码不对，请找公司管理员");
            }
        });
    }

    private void goMain() {
        startActivity(new Intent(this, MainActivity.class));
        finish();
    }
}
