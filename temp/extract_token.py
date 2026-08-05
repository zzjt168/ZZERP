"""从 Chrome 已登录 session 抓取管家婆 token"""
import asyncio, json, sys

async def main():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("需要 playwright: pip install playwright && playwright install chromium")
        return

    async with async_playwright() as p:
        # 使用持久化 context 复用 Chrome 的 cookies
        browser = await p.chromium.launch_persistent_context(
            user_data_dir="/Users/admin/Library/Application Support/Google/Chrome/Default",
            channel="chrome",
            headless=False,
            args=["--remote-debugging-port=0"],
        )
        
        pages = browser.pages
        print(f"已打开页面数: {len(pages)}")
        
        target_page = None
        for page in pages:
            url = page.url
            print(f"  {url[:100]}")
            if "graspishop.com" in url and "business/history" in url:
                target_page = page
                break
        
        if not target_page:
            # 尝试新开页面
            print("未找到已登录页面，尝试新开...")
            target_page = await browser.new_page()
            await target_page.goto("https://web.graspishop.com/", wait_until="domcontentloaded", timeout=15000)
            await asyncio.sleep(3)
        
        url = target_page.url
        print(f"\n当前URL: {url}")
        
        # 提取 localStorage
        try:
            token = await target_page.evaluate("localStorage.getItem('token')")
            esn = await target_page.evaluate("localStorage.getItem('esn')")
            auth = await target_page.evaluate("localStorage.getItem('authorization')")
            login_info = await target_page.evaluate("localStorage.getItem('loginInfo')")
            
            print(f"token: {token[:50] if token else 'null'}...")
            print(f"esn: {esn}")
            print(f"authorization: {auth[:50] if auth else 'null'}...")
            print(f"loginInfo: {login_info[:100] if login_info else 'null'}...")
            
            if token and esn:
                # 保存到 session 文件
                session = {
                    "updated_at": "2026-08-01T15:30:00",
                    "api_base": "https://v9754api.graspishop.com",
                    "token": token,
                    "esn": esn,
                    "source": "playwright_extract"
                }
                path = "/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp_web_session.local.json"
                import os
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as f:
                    json.dump(session, f, ensure_ascii=False, indent=2)
                print(f"\n✅ Token 已保存到 {path}")
        except Exception as e:
            print(f"提取失败: {e}")
        
        # 监听后续 API 请求
        api_calls = []
        async def on_response(response):
            url = response.url
            if "api" in url or "gateway" in url:
                headers = response.request.headers
                auth_h = headers.get("authorization", "")
                api_calls.append({
                    "url": url,
                    "method": response.request.method,
                    "authorization": auth_h[:80] if auth_h else "",
                    "status": response.status,
                })
        
        target_page.on("response", on_response)
        
        # 如果已在经营历程页，刷新触发 API
        if "business/history" in url:
            print("\n刷新经营历程页面触发API...")
            await target_page.reload(wait_until="networkidle")
            await asyncio.sleep(5)
        else:
            # 尝试导航到经营历程
            print("导航到经营历程...")
            await target_page.goto("https://web.graspishop.com/version/20260714_version9.7.54/index.html#/business/history", wait_until="domcontentloaded", timeout=15000)
            await asyncio.sleep(5)
        
        print(f"\n捕获到的API请求: {len(api_calls)}")
        for call in api_calls:
            print(f"  {call['method']} {call['url'][:100]} -> {call['status']}")
            if call['authorization']:
                print(f"    Auth: {call['authorization']}")

        await browser.close()

asyncio.run(main())
