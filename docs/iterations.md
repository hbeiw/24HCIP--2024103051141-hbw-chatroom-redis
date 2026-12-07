# 三迭代交付说明

本项目按要求分 **3 个迭代版本** 交付，每个版本对应一个 Git Tag，可在 GitHub 的 Tags / Releases 中查看，也可通过 `git checkout <tag>` 切换到对应版本。

---

## 迭代一（v1.0.0）：工程基础与数据层

**目标**：搭建分层工程骨架，完成 MySQL 建表与连接配置。

**包含提交**：
- `init: 项目骨架与依赖清单`
- `feat(sql): MySQL建表脚本`
- `feat(config): 配置常量与数据库连接池`

**交付内容**：
- `sql/init.sql`：users / messages / audit_log 三张表
- `src/config.py`：集中配置（TTL、页大小、连接参数）
- `src/db.py`：dbutils MySQL 连接池 + Redis 客户端
- `.gitignore`、`requirements.txt`

**验收**：三张表建成；连接池与 Redis 客户端可正常初始化。

---

## 迭代二（v2.0.0）：核心聊天功能

**目标**：实现登录、热消息、刷屏判定、在线状态等 Redis 原子操作与视图层。

**包含提交**：
- `feat(realtime): Redis原子操作封装`
- `feat(auth): 登录令牌与原子占位`
- `feat(chat): 热消息窗口与刷屏判定`

**交付内容**：
- `src/services/realtime.py`：SADD 昵称占位、SETEX token、SET NX EX 判重、LPUSH+LTRIM 热窗口、在线集合与心跳
- `src/routes/auth.py` / `chat.py`：登录、退出、首屏热消息、历史分页、发送、心跳
- `src/templates/`：登录页与聊天室页面（小鸡黄主题）
- `src/app.py`：Flask 入口，注册路由与后台线程

**验收**：登录 30 分钟 token；发送 120 秒刷屏判定；热窗口 ≤ 200；在线用户 10 分钟心跳清理。

---

## 迭代三（v3.0.0）：归档、测试与文档（最终版）

**目标**：补齐异步归档、历史查询、全量测试与架构文档，形成完整可答辩版本。

**包含提交**：
- `feat(archive): 归档Worker与历史分页`
- `test: 并发刷屏容量与重建测试`
- `docs: 架构说明文档`
- `docs: 三迭代交付说明`（本文件）

**交付内容**：
- `src/services/archive.py`：后台 Worker 消费归档队列，幂等落库失败重试 3 次
- `src/services/persist.py`：UNIQUE 裁决、游标分页、幂等归档
- `tests/`：并发登录、刷屏判定、容量、重建、性能基准 5 个脚本
- `docs/architecture.md`：六条数据流向、A1-A4 约束、可重建/可丢弃清单

**验收（实测结果）**：
| 测试 | 结果 |
|---|---|
| 并发登录 100 次抢同一昵称 | 成功 1 次，失败 99 次 ✅ |
| 刷屏判定同内容连发 | 第 2 次拒绝，剩余 120 秒 ✅ |
| 容量控制造 300 条 | 热窗口 = 200，MySQL 历史可查 ✅ |
| 501 字消息 | 拒绝 ✅ |

---

## 版本切换方法

```bash
git tag -l                 # 查看所有迭代版本
git checkout v1.0.0        # 切到迭代一
git checkout v2.0.0        # 切到迭代二
git checkout master        # 回到最终版（迭代三）
```
