# ZZCoder 编程中心使用指南

> 2026-12-14 起页面改为**原生工作台**（会话 / 节点 / 任务 / 终端 / OpenChamber 五个页签），
> 不再只嵌 OpenChamber iframe。后端默认 `127.0.0.1:8770`，反代步骤见 `docs/ZZCODER_DEPLOY.md`。

## 快速开始

### 1. 访问编程中心

打开 ZZERP，点击底部导航栏的 **coder** Tab：

```
https://cn.zzjt.net:8443/web/smart/code
```

### 2. 打开终端

在编程中心页面，你会看到底部的终端区域：

```
$ _
```

输入命令按 `Enter` 执行。

### 3. 常用命令

#### Git 操作
```bash
# 查看状态
git status

# 提交代码
git commit -m "描述"

# 推送到远程
git push origin main
```

#### Node.js 项目
```bash
# 安装依赖
npm install

# 构建项目
npm run build

# 开发模式
npm run dev
```

#### 文件操作
```bash
# 列出文件
ls -la

# 查看文件
cat filename.js

# 编辑文件（如果安装了 vim）
vim filename.js
```

### 4. 终端快捷键

| 按键 | 功能 |
|------|------|
| `Enter` | 执行命令 |
| `↑` | 上一条命令 |
| `↓` | 下一条命令 |
| `Ctrl+C` | 中止当前命令 |

## 功能说明

### iframe 错误处理

如果打开编程中心时显示"连接失败"，说明 OpenChamber 未运行或配置错误。

**解决步骤：**

1. 检查本机是否运行 OpenChamber：
   ```bash
   # 检查进程
   ps aux | grep openchamber
   
   # 检查端口
   lsof -i :3000
   ```

2. 如果没运行，启动 OpenChamber：
   ```bash
   cd ~/AI_Workspace/zezong-zhiguan/web
   npm run dev
   ```

3. 检查地址配置是否正确：
   - 默认地址: `/code/` (由服务器反代到本机)
   - 本地地址: `http://localhost:3000`

4. 点击"重试"按钮或"恢复默认地址"

### 终端使用

终端支持所有 Unix/Linux 命令：

```bash
# 查看当前目录
pwd

# 创建文件
touch newfile.js

# 创建目录
mkdir myfolder

# 复制文件
cp file1.js file2.js

# 移动文件
mv oldname.js newname.js

# 删除文件
rm file.js

# 删除目录
rm -rf folder

# 查看文件内容
cat filename.js
head -n 10 filename.js
tail -n 10 filename.js
```

### 常见问题

#### Q: 终端没有输出？
A: 检查命令是否正确，查看命令是否存在错误提示。

#### Q: Git 命令失败？
A: 确保已配置 Git 用户名和邮箱：
```bash
git config --global user.name "Your Name"
git config --global user.email "your.email@example.com"
```

#### Q: 命令找不到？
A: 确保命令已安装，或使用完整路径。

## 技术细节

### 架构

```
ZZERP (VPS) 
   ↓ iframe
OpenChamber (Mac :3000)
   ↓
OpenCode (本地编码 Agent)
   ↓
oMLX (本地推理)
   ↓
Qwen3-Coder (模型)
```

### 文件结构

```
web/
├── src/
│   ├── views/
│   │   └── ProgrammingCenter.vue  # 编程中心主页面
│   └── components/
│       └── Terminal.vue           # 终端组件
├── dist/
│   └── assets/
│       ├── index-xxxx.js          # 主包
│       ├── ProgrammingCenter-xxxx.js  # 编程中心包
│       └── Terminal-xxxx.js       # 终端包
```

### API 接口

编程中心不直接暴露 API，所有操作通过 OpenChamber 代理。

## 下一步

查看 [开发日志](ZZCODER_DEVELOPMENT_LOG.md) 了解 upcoming features。
