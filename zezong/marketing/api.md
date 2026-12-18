# ZZMarketing API

> 创建日期：2026-12-17  \n> 版本：v0.1  \n> 状态：开发中

## 一、API 规范

### 1.1 请求头

```json
{
  "Authorization": "Bearer <ZZERP-JWT>",
  "X-ZZMarketing-Version": "1.0"
}
```

### 1.2 响应格式

```json
{
  "code": 200,
  "message": "success",
  "data": {
    // 具体数据
  }
}
```

## 二、API 路由

### 2.1 商品资料

- `GET /api/marketing/products/:id` - 获取商品详情

### 2.2 内容生成

- `POST /api/marketing/content/generate` - 生成营销内容

### 2.3 发布任务

- `POST /api/marketing/posts/create` - 创建发布任务
- `GET /api/marketing/posts/:id` - 获取发布任务详情
- `PUT /api/marketing/posts/:id` - 更新发布任务
- `DELETE /api/marketing/posts/:id` - 删除发布任务

### 2.4 询盘反馈

- `POST /api/marketing/inquiries/receive` - 接收询盘

### 2.5 成本收益

- `GET /api/marketing/metrics` - 获取营销指标

## 三、实现计划

- [ ] 创建 API 路由
- [ ] 实现商品资料接口
- [ ] 实现内容生成接口
- [ ] 实现发布任务接口
- [ ] 实现询盘反馈接口
- [ ] 实现成本收益接口

## 四、依赖

- fastapi
- uvicorn
- pydantic
