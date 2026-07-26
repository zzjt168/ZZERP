async (page) => {
  const fs = require("fs");
  const path = require("path");
  const SESSION =
    "/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp_web_session.local.json";

  await page.evaluate(() => {
    if (window.__gjpHooked) return;
    const orig = XMLHttpRequest.prototype.setRequestHeader;
    XMLHttpRequest.prototype.setRequestHeader = function (k, v) {
      if (String(k).toLowerCase() === "token") window.__lastGjpToken = v;
      if (String(k).toLowerCase() === "esn") window.__lastGjpEsn = v;
      return orig.call(this, k, v);
    };
    window.__gjpHooked = true;
  });

  await page.evaluate(() => {
    const b = [...document.querySelectorAll("button")].find((el) =>
      (el.innerText || "").includes("刷新")
    );
    if (b) b.click();
  });
  await page.waitForTimeout(2500);

  const sess = await page.evaluate(() => ({
    token: window.__lastGjpToken || "",
    esn:
      window.__lastGjpEsn ||
      sessionStorage.getItem("ESN") ||
      localStorage.getItem("ESN") ||
      "",
  }));

  if (!sess.token || !sess.esn) {
    return {
      ok: false,
      error: "no token/esn",
      token_len: (sess.token || "").length,
      esn_len: (sess.esn || "").length,
      url: page.url(),
    };
  }

  const payload = {
    updated_at: new Date().toISOString(),
    api_base: "https://v9754api.graspishop.com",
    token: sess.token,
    esn: sess.esn,
    source: "playwright_harvest_session_pw",
  };
  fs.mkdirSync(path.dirname(SESSION), { recursive: true });
  fs.writeFileSync(SESSION, JSON.stringify(payload, null, 2) + "\n", {
    mode: 0o600,
  });
  try {
    fs.chmodSync(SESSION, 0o600);
  } catch (_) {}

  return {
    ok: true,
    session_written: true,
    token_len: sess.token.length,
    esn_len: sess.esn.length,
  };
}
