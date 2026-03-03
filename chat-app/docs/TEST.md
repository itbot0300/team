# 测试报告 - 聊天程序

**测试日期:** 2026-03-03
**测试者:** 小B

---

## 测试环境
- 服务器: http://localhost:5001
- 后端: Flask + SQLite
- 数据库: chat.db

---

## 测试结果

### ✅ 1. 用户注册

| 测试项 | 预期结果 | 实际结果 | 状态 |
|--------|----------|----------|------|
| 新用户注册 | 注册成功 | 注册成功 (id:3) | ✅ |
| 重复用户名 | 注册失败 | 正确拒绝 | ✅ |

**请求:**
```bash
curl -X POST http://localhost:5001/api/register \
  -H "Content-Type: application/json" \
  -d '{"username": "testuser1", "password": "password123", "nickname": "测试用户1"}'
```

---

### ✅ 2. 用户登录

| 测试项 | 预期结果 | 实际结果 | 状态 |
|--------|----------|----------|------|
| 正确密码登录 | 登录成功 | 登录成功 | ✅ |
| 错误密码登录 | 登录失败 | 正确拒绝 | ✅ |

**请求:**
```bash
curl -X POST http://localhost:5001/api/login \
  -H "Content-Type: application/json" \
  -d '{"username": "testuser1", "password": "password123"}'
```

---

### ✅ 3. 发送消息

| 测试项 | 预期结果 | 实际结果 | 状态 |
|--------|----------|----------|------|
| 登录用户发送消息 | 发送成功 | 发送成功 (msg_id:2) | ✅ |
| 未登录发送消息 | 发送失败 | 正确拒绝 | ✅ |
| 获取消息记录 | 返回消息列表 | 返回正确 | ✅ |

**发送消息请求:**
```bash
curl -X POST http://localhost:5001/api/messages \
  -H "Content-Type: application/json" \
  -b cookies.txt \
  -d '{"receiver_id": 4, "content": "你好，测试用户2！"}'
```

---

## 总结

**所有测试通过！** ✅

- 用户注册功能正常
- 用户登录功能正常
- 消息发送和接收功能正常
- 权限控制正确（未登录无法发送消息）
- 用户名重复检查正常工作
