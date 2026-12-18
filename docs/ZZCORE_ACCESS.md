# ZZCore 访问说明

## 本地访问

ZZCore服务运行在本地8766端口：

```bash
# 健康检查
curl http://localhost:8766/health

# 资源状态
curl http://localhost:8766/api/zzcore/v1/resource

# 模型列表
curl http://localhost:8766/api/zzcore/v1/model
```

## VPS访问

ZZCore服务需要单独部署到VPS，因为当前nginx配置只代理了8765端口（ZZERP主服务）。

### 临时访问方式

通过SSH端口转发访问本地8766端口：

```bash
# 在本地终端执行
ssh -L 8766:localhost:8766 user@vps-new

# 然后在本地访问
curl http://localhost:8766/health
```

### 长期解决方案

需要在nginx配置中添加ZZCore服务的代理：

```nginx
location /api/zzcore/v1/ {
    proxy_pass http://127.0.0.1:8766/api/zzcore/v1/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}

location /zzcore/ {
    proxy_pass http://127.0.0.1:8766/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

## 当前状态

- ✅ ZZCore代码已合并到主分支
- ✅ ZZCore代码已上映到VPS（静态资源和后端服务）
- ✅ ZZCore服务在本地8766端口运行
- ⏭️ ZZCore服务需要单独部署到VPS（需要nginx配置修改）

## 下一步

1. 修改VPS nginx配置，添加ZZCore服务代理
2. 或者将ZZCore服务集成到现有8765服务中
3. 更新上线脚本，自动启动ZZCore服务
