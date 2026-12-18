/**
 * ZZERP AI 自动登录模块
 * 
 * 用于 AI 开发测试账号的自动登录和会话管理。
 * 
 * 登录账号：agent-claude
 * 操作员显示名称：AI·Claude
 * 所属角色：IT部
 * 账户状态：启用
 */

const { chromium } = require('playwright');

// 配置
const CONFIG = {
  loginUrl: 'https://erp.zzjt.net/web/login',
  username: 'agent-claude',
  displayName: 'AI·Claude',
  // 密码通过环境变量 ZZ_LOGIN_PASSWORD 读取
};

// 密码存储
// 1. 本地存储（开发环境）：/Users/kk/.config/zzerp/credentials.json
// 2. Mac 钥匙串：使用安全凭据模块
// 3. 环境变量：ZZ_LOGIN_PASSWORD（生产环境）

async function getLoginPassword() {
  // 优先从环境变量读取
  if (process.env.ZZ_LOGIN_PASSWORD) {
    return process.env.ZZ_LOGIN_PASSWORD;
  }
  
  // 检查本地凭据文件
  const fs = require('fs');
  const path = require('path');
  const credPath = path.join(process.env.HOME, '.config', 'zzerp', 'credentials.json');
  
  if (fs.existsSync(credPath)) {
    const creds = JSON.parse(fs.readFileSync(credPath, 'utf8'));
    return creds.password;
  }
  
  throw new Error('密码未配置，请设置 ZZ_LOGIN_PASSWORD 环境变量或创建 ~/.config/zzerp/credentials.json');
}

// 自动登录函数
async function autoLogin() {
  const password = await getLoginPassword();
  
  const browser = await chromium.launch({
    headless: false, // 开发调试时使用非无头模式
    slowMo: 50, // 操作速度
  });
  
  const context = await browser.newContext({
    storageState: '/Users/kk/.config/zzerp/storage-state.json', // 保存登录状态
  });
  
  const page = await context.newPage();
  
  try {
    // 第一步：打开ZZERP登录页面
    console.log('正在打开 ZZERP 登录页面...');
    await page.goto(CONFIG.loginUrl, { waitUntil: 'networkidle' });
    console.log('✅ 登录页面已打开');
    
    // 第二步：等待操作员下拉菜单加载完成
    console.log('等待操作员下拉菜单加载...');
    await page.waitForSelector('.el-select', { timeout: 5000 });
    console.log('✅ 操作员下拉菜单已加载');
    
    // 第三步：点击操作员下拉菜单
    console.log('点击操作员下拉菜单...');
    await page.click('.el-select__wrapper');
    await page.waitForTimeout(500);
    console.log('✅ 操作员下拉菜单已展开');
    
    // 第四步：在展开的菜单中查找AI·Claude
    console.log('查找 AI·Claude 选项...');
    await page.waitForSelector(`.el-select-dropdown__item:has-text("AI·Claude")`, { timeout: 5000 });
    console.log('✅ 找到 AI·Claude 选项');
    
    // 第五步：点击AI·Claude选项
    console.log('点击 AI·Claude 选项...');
    await page.click(`.el-select-dropdown__item:has-text("AI·Claude")`);
    await page.waitForTimeout(500);
    console.log('✅ 已选择 AI·Claude');
    
    // 第六步：在密码输入框填写密码
    console.log('填写密码...');
    const passwordInput = await page.waitForSelector('input[type="password"]', { timeout: 5000 });
    await passwordInput.fill(password);
    console.log('✅ 密码已填写');
    
    // 第七步：点击登录按钮
    console.log('点击登录按钮...');
    const loginBtn = await page.waitForSelector('button.el-button--primary', { timeout: 5000 });
    await loginBtn.click();
    console.log('✅ 登录按钮已点击');
    
    // 第八步：等待登录请求返回并进入业务页面
    console.log('等待登录完成...');
    await page.waitForURL('**/web/*', { timeout: 10000 });
    await page.waitForSelector('.sidebar', { timeout: 10000 });
    console.log('✅ 登录完成，已进入业务页面');
    
    // 第九步：确认实际登录身份为AI·Claude
    console.log('确认登录身份...');
    const usernameDisplay = await page.textContent('.user-name') || 
                            await page.textContent('.el-dropdown-menu__item--selected');
    
    if (usernameDisplay && usernameDisplay.includes('AI·Claude')) {
      console.log('✅ 登录身份确认为：AI·Claude');
    } else {
      console.log('⚠️ 登录身份未确认，继续检查...');
      // 尝试其他方式确认身份
      const userMenu = await page.$('.user-info');
      if (userMenu) {
        console.log('⚠️ 用户信息区域存在，但无法自动确认身份');
      }
    }
    
    // 第十步：检查登录后的菜单及功能
    console.log('检查菜单及功能...');
    const menuItems = await page.$$('.sidebar-menu-item');
    console.log(`✅ 检测到 ${menuItems.length} 个菜单项`);
    
    // 检查 ZZMarketing
    const hasMarketing = menuItems.some(async (item) => {
      const text = await item.textContent();
      return text.includes('ZZMarketing') || text.includes('商业测试中心');
    });
    
    if (hasMarketing) {
      console.log('✅ ZZMarketing 菜单项已找到');
    } else {
      console.log('⚠️ ZZMarketing 菜单项未找到，检查权限...');
    }
    
    return {
      success: true,
      username: CONFIG.displayName,
      menuCount: menuItems.length,
      hasMarketing: hasMarketing,
      screenshotPath: '/tmp/zzerp-login-success.jpeg',
    };
    
  } catch (error) {
    console.error('❌ 登录失败:', error.message);
    
    // 截图错误页面
    const fs = require('fs');
    const path = require('path');
    const screenshotPath = '/tmp/zzerp-login-error.jpeg';
    
    try {
      await page.screenshot({ path: screenshotPath });
      console.log(`✅ 错误页面已截图: ${screenshotPath}`);
    } catch (e) {
      console.log('⚠️ 截图失败');
    }
    
    return {
      success: false,
      error: error.message,
      screenshotPath: screenshotPath,
    };
  } finally {
    await browser.close();
  }
}

// 导出函数
module.exports = {
  autoLogin,
  CONFIG,
  getLoginPassword,
};
