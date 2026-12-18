/**
 * ZZERP 安全凭据存储模块
 * 
 * 用于安全存储和读取登录密码，支持：
 * 1. Mac 钥匙串（安全凭据）
 * 2. 环境变量
 * 3. 本地凭据文件（加密存储）
 */

const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

// 凭据存储路径
const CRED_DIR = path.join(process.env.HOME, '.config', 'zzerp');
const CRED_FILE = path.join(CRED_DIR, 'credentials.json');

// 初始化凭据目录
function initCredDir() {
  if (!fs.existsSync(CRED_DIR)) {
    fs.mkdirSync(CRED_DIR, { recursive: true });
    fs.chmodSync(CRED_DIR, 0o700);
  }
}

// 保存凭据到本地文件（加密存储）
function saveCredentials(password) {
  initCredDir();
  
  // 使用 AES-256-CBC 加密
  const algorithm = 'aes-256-cbc';
  const key = crypto.randomBytes(32);
  const iv = crypto.randomBytes(16);
  
  const cipher = crypto.createCipheriv(algorithm, key, iv);
  let encrypted = cipher.update(password, 'utf8', 'hex');
  encrypted += cipher.final('hex');
  
  const data = {
    key: key.toString('hex'),
    iv: iv.toString('hex'),
    encryptedPassword: encrypted,
  };
  
  fs.writeFileSync(CRED_FILE, JSON.stringify(data), { mode: 0o600 });
  console.log(`✅ 凭据已保存到: ${CRED_FILE}`);
}

// 从本地文件读取凭据
function readCredentials() {
  if (!fs.existsSync(CRED_FILE)) {
    return null;
  }
  
  const data = JSON.parse(fs.readFileSync(CRED_FILE, 'utf8'));
  
  const algorithm = 'aes-256-cbc';
  const key = Buffer.from(data.key, 'hex');
  const iv = Buffer.from(data.iv, 'hex');
  
  const decipher = crypto.createDecipheriv(algorithm, key, iv);
  let decrypted = decipher.update(data.encryptedPassword, 'hex', 'utf8');
  decrypted += decipher.final('utf8');
  
  return decrypted;
}

// 从 Mac 钥匙串读取凭据（macOS）
function readCredentialsFromKeychain() {
  if (process.platform !== 'darwin') {
    return null;
  }
  
  try {
    const { execSync } = require('child_process');
    const output = execSync(`security find-generic-password -s "zzerp" -w`, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] });
    return output.trim();
  } catch (error) {
    return null;
  }
}

// 从环境变量读取凭据
function readCredentialsFromEnv() {
  return process.env.ZZ_LOGIN_PASSWORD;
}

// 获取凭据（优先级：环境变量 > Mac 钥匙串 > 本地文件）
function getCredentials() {
  // 优先从环境变量读取
  const envPassword = readCredentialsFromEnv();
  if (envPassword) {
    return envPassword;
  }
  
  // 其次从 Mac 钥匙串读取
  const keychainPassword = readCredentialsFromKeychain();
  if (keychainPassword) {
    return keychainPassword;
  }
  
  // 最后从本地文件读取
  const filePassword = readCredentials();
  if (filePassword) {
    return filePassword;
  }
  
  return null;
}

// 导出函数
module.exports = {
  saveCredentials,
  readCredentials,
  readCredentialsFromKeychain,
  readCredentialsFromEnv,
  getCredentials,
  CRED_DIR,
  CRED_FILE,
};
