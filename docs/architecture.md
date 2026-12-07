# 聊天室系统架构说明

## 一、总体架构

**分层单体 + 旁路缓存（Cache-Aside）+ 热冷分层存储**

```
浏览器/View层 (login.html / room.html)
        ↓ HTTP
路由层 (routes/auth.py, routes/chat.py)
        ↓ 调用
服务层 (services/realtime.py, persist.py, archive.py)
        ↓              ↓
   Redis 5.0        MySQL 8.0
  (实时状态层)      (权威持久层)
```

- **View 层**：只做渲染和表单提示，不碰数据库。
- **路由层**：处理 HTTP 请求，调用服务层，不直接操作 Redis/MySQL。
- **服务层**：所有数据操作集中在此，Redis 做实时判断，MySQL 做权威落库。
- **启动入口**：`app.py` 注册路由，并启动归档 Worker 与在线清理后台线程。

## 二、为什么不能只用 Redis

1. **唯一性约束**：`UNIQUE(nickname)` 和 `UNIQUE(idempotency_key)` 靠 MySQL 最终裁决，Redis 的 Set 只能做前置原子占位，宕机后无持久保障。
2. **历史翻查**：Redis List 只保留最近 200 条热消息，全量历史必须落 MySQL 才能按游标翻页（`WHERE id < ? ORDER BY id DESC LIMIT 20`）。
3. **内存成本**：全量消息放内存成本过高，热冷分层让 Redis 只存热数据，MySQL 存全量。

## 三、Redis Key 设计

| Key | 类型 | 过期/清理 | 可重建 | 说明 |
|---|---|---|---|---|
| `chat:nicknames` | Set | 不过期 | 是（从 users） | 昵称原子占位，SADD 判唯一 |
| `chat:token:<token>` | String | EX 1800 | 否 | 登录态，Cookie 只存 token |
| `chat:hot:msgs` | List | LTRIM 200 | 是（从 messages） | 最近 200 条热消息 |
| `chat:online` | Set | 心跳 10 分钟 | 否 | 在线成员 |
| `chat:active` | Hash | 10 分钟清理 | 否 | 昵称→活跃时间戳 |
| `chat:dup:<昵称>:<哈希>` | String | EX 120 | 否 | 刷屏判定，SET NX EX |
| `chat:archive:pending` | List | 消费即删 | 否 | 归档队列 |

**可重建**：昵称集合、热消息窗口（从 MySQL 重建，差异为 0）。
**可丢弃**：在线状态、活跃时间、刷屏标记、token（丢失后用户重新登录即可）。
**不可丢**：MySQL 全量数据。

## 四、六条数据流向

### 1. 登录（F1/F2）
```
用户提交昵称
  → SADD chat:nicknames 昵称（原子占位，返回 1 才继续）
  → MySQL INSERT users（UNIQUE 最终裁决，失败回滚 SREM）
  → SETEX chat:token:<token> 1800 昵称
  → Cookie 只写 token
  → SADD chat:online + HSET chat:active
```
删除 token 后访问 `/room` 查不到登录态，跳转登录页。

### 2. 发送消息（F4/F7）
```
POST /api/send
  → 校验内容非空、≤500 字
  → SET chat:dup:<昵称>:<哈希> 1 EX 120 NX（原子判重，失败返回剩余秒数）
  → LPUSH chat:hot:msgs + LTRIM 0 199（热窗口）
  → RPUSH chat:archive:pending（投递归档队列）
  → 立即返回，不等落库
```

### 3. 读热消息（F3）
```
GET /api/hot
  → LRANGE chat:hot:msgs 0 19
  → 为空才回源 MySQL 最近 200 条，回填热窗口
```

### 4. 读历史（F6）
```
GET /api/messages?before=<id>
  → 只走 MySQL：WHERE id < ? ORDER BY id DESC LIMIT 20
  → 游标分页，不重不漏
```

### 5. 在线/登出（F5）
```
进入聊天室 → SADD chat:online + HSET chat:active 昵称 时间戳
心跳（30s）→ 更新 HSET 时间戳
登出 → SREM chat:online + HDEL chat:active + 删除 token
后台线程（60s）→ 清理超过 600 秒未心跳的用户
```

### 6. 故障分支
```
Redis 故障 → 用脚本从 MySQL 重建昵称集合 + 热窗口，对账差异 0
MySQL 故障 → 发送仍可写入 Redis 热窗口和队列，历史翻查降级提示"归档暂不可用"
```

## 五、A1–A4 约束落实

- **A1 分层单体**：View → 路由 → 服务 → 数据层，不得跨层调用。
- **A2 原子操作**：所有"判断 + 写入"用单条 Redis 命令（SADD / SET NX EX / SETEX），web 层不做先读后写。
- **A3 旁路缓存**：读优先 Redis，未命中回源 MySQL 回填；写同时更新 Redis 和投递 MySQL 归档队列。
- **A4 热冷分层**：Redis 只存最近 200 条 + 实时状态，MySQL 存全量消息与账号。

## 六、测试与验收

| 测试脚本 | 验证点 | 预期 |
|---|---|---|
| `test_concurrency.py` | 并发登录 10×10 | 只有 1 次成功 |
| `test_repeat_send.py` | 120 秒内重复内容 | 第二次被拒，返回剩余秒数 |
| `test_capacity.py` | 300 条消息 | 热窗口 ≤ 200，历史可查 |
| `test_rebuild.py` | 清空 Redis 后重建 | 对账差异 0 |
| `benchmark.py` | 1000 条写入 | P95 < 100ms |

## 七、Trae 使用记录

- 全程在 TRAE CN 内完成编码、终端命令、Git 提交与 AI 对话。
- 环境验证、建库建表、服务启动、功能演示均通过 TRAE 内置终端执行并截图。
- 遇到报错（隐藏字符、PATH、连接拒绝）均交给 AI 分析并修复。
