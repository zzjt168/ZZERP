# ZZMarketing Development

> 创建日期：2026-12-17  \n> 版本：v0.1  \n> 状态：开发中

## 一、开发环境

```bash
cd zezong/marketing
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

## 二、服务启动

```bash
# 启动 ZZMarketing 服务
python3 app.py

# 访问 API 文档
open http://localhost:8766/docs
```

## 三、测试

```bash
# 运行测试
pytest tests/

# 生成测试报告
pytest --cov=.
```

## 四、部署

```bash
# 本地部署
python3 app.py

# Docker 部署
docker build -t zzmkt .
docker run -p 8766:8766 zzmkt
```
