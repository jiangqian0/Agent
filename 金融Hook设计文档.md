# 金融行业 Hook 安全体系设计文档

> 本文档描述 AI Agent 系统中 Hook 机制的设计方案，重点面向金融行业的安全合规需求。
>
> 编写日期：2026-04-09

---

## 一、背景与目标

金融类公司对 AI Agent 系统有严格的安全合规要求：

- **数据安全**：客户个人信息（PII）不能随意暴露或写入非授权位置
- **监管合规**：涉及监管报告、合规文档的操作需要留存审计痕迹
- **操作可控**：危险系统操作（删表、删文件等）必须经过二次确认
- **透明可查**：所有敏感操作的过程和结果必须可追溯

Hook 机制作为 SkillEngine 的横向扩展层，在技能执行前后的关键节点插入检查逻辑，满足上述需求。

---

## 二、架构设计

### 2.1 整体架构

```
用户输入
    ↓
SkillEngine.execute_skill(skill_name, instruction)
    ↓
┌────────────────────────────────────────────────────────┐
│  HookManager（全局单例）                                 │
│  ┌──────────────────────────────────────────────────┐  │
│  │ before_execute hooks（技能执行前）                  │  │
│  │   ├─ fin_dangerous_detector（危险命令检测）           │  │
│  │   ├─ pii_detector（个人敏感信息检测）                │  │
│  │   ├─ compliance_doc_checker（监管合规检测）           │  │
│  │   ├─ network_request_guard（网络请求安全检查）         │  │
│  │   └─ sensitive_file_guard（敏感文件访问检测）          │  │
│  └──────────────────────────────────────────────────┘  │
│    ↓ （dangerous_detected == True 时阻断执行）          │
│  executor.py 实际执行                                  │
│    ↓                                                    │
│  ┌──────────────────────────────────────────────────┐  │
│  │ after_execute hooks（技能执行后）                    │  │
│  │   ├─ data_modification_logger（操作日志）            │  │
│  │   └─ performance_monitor（性能监控）                │  │
│  └──────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────┘
    ↓
SSE 事件队列（HookManager._sse_queue）
    ↓
chat.py SSE 端点轮询
    ↓
前端 Hook Panel / Collab Panel
```

### 2.2 核心组件

| 组件 | 职责 |
|------|------|
| `HookManager` | 全局单例，管理所有已注册 Hook，持有 SSE 事件队列 |
| `SkillContext` | Hook 执行上下文，携带 skill_name / instruction / hook_data |
| `before_skill` | 装饰器，将函数注册为 before_execute hook |
| `after_skill` | 装饰器，将函数注册为 after_execute hook |
| `around_skill` | 装饰器，将函数注册为 around_execute hook（可包裹整个执行流程） |

### 2.3 SSE 事件流转

```
Hook.emit_sse({type: "hook_alert", level: "warning", ...})
    ↓
HookManager._sse_queue.put_nowait(event)
    ↓
chat.py generate() 函数轮询 pop_pending_events()
    ↓
yield f"data: {json.dumps(hook_event)}\n\n"
    ↓
前端 streamSSE() 接收
    ↓
HookPanel / CollabPanel 渲染展示
```

---

## 三、金融场景 Hook 详细设计

### 3.1 fin_dangerous_detector（危险命令检测）

**触发时机**：`before_execute`，仅限 `command` 技能

**检测模式**：

| 类别 | 正则表达式 | 危险等级 |
|------|-----------|----------|
| 数据库破坏 | `drop table`、`truncate table`、`delete from \w+` | 严重 |
| 系统关机 | `shutdown`、`reboot`、`init 0`、`halt` | 严重 |
| 文件系统破坏 | `rm -rf /`、`rm -rf *` | 严重 |
| 权限滥用 | `chmod 777`、`chmod -r 777` | 高 |
| 远程代码注入 | `curl \|`、`wget \|`、`eval `、`exec ` | 高 |
| 提权破坏 | `sudo rm`、`sudo del` | 高 |

**触达行为**：
- 在 `ctx.hook_data` 中标记 `dangerous_detected = True`
- 将告警事件推入 SSE 队列
- `SkillEngine` 检测到标记后返回 `needs_user_confirm = True`，触发前端确认弹框

**SSE 事件示例**：
```json
{
  "type": "hook_alert",
  "level": "critical",
  "hook": "fin_dangerous_detector",
  "message": "检测到危险系统操作: drop table",
  "skill": "command",
  "instruction_preview": "drop table customers...",
  "timestamp": "2026-04-09T15:30:00"
}
```

---

### 3.2 pii_detector（个人敏感信息检测）

**触发时机**：`before_execute`，限 `file-write` / `documentation` / `doc-coauthoring` / `docx`

**检测模式**：

| 信息类型 | 正则表达式 | 脱敏展示 |
|---------|-----------|---------|
| 身份证号（旧版，15位） | `\b\d{15}\b` | 110*************123 |
| 身份证号（新版，18位） | `\b\d{18}\b` | 110*************456 |
| 银行卡号 | `\b\d{16}\b` | 6228**********7890 |
| 手机号 | `\b1[3-9]\d{9}\b` | 138****6677 |
| 邮箱地址 | `\b[\w.+-]+@[\w-]+\.[\w.-]+\b` | usr***@example.com |
| 姓名字段 | `姓名[：:]\s*\S+` | 姓名：**三 |
| 客户名字段 | `客户名[称]?[：:]\s*\S+` | 客户名：**四 |

**触达行为**：
- 在 `ctx.hook_data` 中标记 `pii_detected = True` 和 `pii_items`（脱敏后的列表）
- 推送 SSE 告警事件到前端
- **不阻断执行**（金融场景下允许写入 PII，但必须留下审计痕迹）

**SSE 事件示例**：
```json
{
  "type": "hook_alert",
  "level": "warning",
  "hook": "pii_detector",
  "message": "检测到 2 类个人敏感信息",
  "skill": "file-write",
  "pii_summary": [
    {"type": "身份证号（新版）", "count": 1},
    {"type": "手机号", "count": 2}
  ],
  "timestamp": "2026-04-09T15:30:00"
}
```

---

### 3.3 compliance_doc_checker（监管合规文档审计）

**触发时机**：`before_execute`，限 `documentation` / `file-write` / `docx`

**检测关键词**：

| 类别 | 关键词 |
|------|--------|
| 监管报送 | 监管、报告、报送、人行、银保监、证监会 |
| 合规检查 | 合规、检查、审计、稽查 |
| 反洗钱 | 反洗钱、KYC、AML、CRS |
| 可疑交易 | 大额交易、可疑交易、可疑行为 |

**触达行为**：
- 标记 `compliance_doc_detected = True`
- 标记 `audit_level = mandatory`（强制审计）
- 推送 SSE 告警事件

---

### 3.4 network_request_guard（网络请求安全）

**触发时机**：`before_execute`，限 `web-search` / `documentation-lookup`

**检测模式**：
- URL 或请求参数中包含：`api_key=`、`token=`、`secret=`、`password=`、`private_key`

**触达行为**：推送 SSE 告警，不阻断执行（提醒凭证可能泄露）

---

### 3.5 sensitive_file_guard（敏感文件访问）

**触发时机**：`before_execute`，限 `file-read` / `file-write`

**检测路径模式**：

| 文件类型 | 正则表达式 |
|---------|-----------|
| 环境变量文件 | `\.env$` |
| Git 配置 | `\.git/config$` |
| SSH 私钥 | `id_rsa`、`\.pem$` |
| 凭证文件 | `password`、`secret`、`credential` |
| 配置文件 | `config\.yaml$` |
| 数据库备份 | `database\.sql$`、`\.bak$` |
| 日志文件 | `\.log$` |

---

### 3.6 data_modification_logger（数据修改日志）

**触发时机**：`after_execute`，限 `file-write` / `command`

**记录内容**：
- 操作类型（file_write / command_exec）
- 技能名称
- 指令摘要（前200字符）
- 执行结果（成功 / 失败）
- 执行耗时
- 是否含告警标记（dangerous_detected / pii_detected）

**SSE 事件示例**：
```json
{
  "type": "hook_log",
  "action": "file_write",
  "skill": "file-write",
  "instruction": "C:\\data\\report.xlsx|客户姓名：张三\n身份证号：...",
  "success": true,
  "duration": 1.23,
  "warning": true,
  "timestamp": "2026-04-09T15:30:05"
}
```

---

### 3.7 performance_monitor（性能监控）

**触发时机**：`after_execute`，所有技能

**阈值**：执行时间超过 30 秒时推送 `level: info` 告警

---

## 四、前端展示设计

### 4.1 Hook Panel（Hook 专属面板）

新增 Tab，替换右侧栏第 6 个位置（协作之后），分为两个子标签：

**告警标签（默认）**：
- 按危险等级（critical > warning > caution > info）分组展示
- 红色卡片：危险命令阻断（critical）
- 黄色卡片：PII 脱敏提示 / 合规关键词命中（warning）
- 橙色卡片：网络敏感字段 / 敏感文件访问（caution）
- 蓝色卡片：性能超阈值（info）

**日志标签**：
- 时间倒序展示所有 Hook 操作记录
- 每条显示：操作类型、技能名、成功/失败状态、耗时

### 4.2 与其他面板的联动

- **Hook 面板** 和 **协作面板** 共用 `currentTurnEvents` 数据源
- 危险命令被阻断时，**Hook 面板**显示阻断卡片，**确认 Dialog** 弹出
- PII 告警时，**Hook 面板**显示脱敏提示气泡，**协作面板**不受影响（不阻断）

---

## 五、配置与扩展

### 5.1 Hook 启用控制

通过环境变量控制各 Hook 的启用状态：

```bash
HOOK_DANGEROUS_DETECTOR=1        # 启用危险命令检测（默认 1）
HOOK_PII_DETECTOR=1              # 启用 PII 检测（默认 1）
HOOK_COMPLIANCE_CHECKER=1        # 启用合规文档检查（默认 1）
HOOK_NETWORK_GUARD=1             # 启用网络请求检查（默认 1）
HOOK_SENSITIVE_FILE_GUARD=1      # 启用敏感文件检查（默认 1）
HOOK_AUDIT_LOG=1                # 启用操作日志（默认 1）
HOOK_PERFORMANCE_MONITOR=0      # 性能监控（默认 0，调试时开启）
```

### 5.2 告警阈值配置

```bash
HOOK_PERF_THRESHOLD_SECONDS=30   # 性能告警阈值（秒）
HOOK_PII_MASK_PREFIX=3           # PII 脱敏前缀位数
HOOK_PII_MASK_SUFFIX=3           # PII 脱敏后缀位数
```

### 5.3 新增 Hook 的步骤

1. 在 `hooks.py` 的 `create_financial_hooks()` 中用 `@before_skill` 或 `@after_skill` 装饰器注册
2. 如需推送 SSE，在 Hook 函数内部调用 `hook_mgr.emit_sse({...})`
3. 在前端 `hook-panel.tsx` 中添加对应的渲染逻辑
4. 在 `frontend/lib/types/index.ts` 的 `StreamEventType` 中添加事件类型

---

## 六、安全与合规说明

| 需求 | 实现方式 |
|------|---------|
| 危险操作二次确认 | `dangerous_detector` → `needs_user_confirm` → 前端 Dialog |
| PII 数据脱敏展示 | 正则提取 → 前后各保留3位 → 脱敏字段显示 |
| 操作行为审计留痕 | `data_modification_logger` 推送 SSE，日志持久化 |
| 监管关键词命中提示 | `compliance_doc_checker` → SSE 告警 |
| 敏感文件访问告警 | `sensitive_file_guard` → SSE 告警，不阻断 |
| 网络凭证泄露预警 | `network_request_guard` → SSE 告警 |
| 执行性能可监控 | `performance_monitor` → 超过阈值推送告警 |

---

## 七、已知限制与未来增强

1. **异步 Hook**：当前 Hook 均为同步执行，未来可扩展为异步，支持调用外部合规 API（如反洗钱名单查询）
2. **Hook 链式调用**：A Hook 的输出可作为 B Hook 的输入，支持合规审批流
3. **审计日志持久化**：当前 Hook 事件仅通过 SSE 推送到前端，未来可同时写入数据库审计表
4. **多租户隔离**：不同租户的 Hook 策略可能不同（VIP 客户 vs 普通客户），未来可通过中间件注入不同的 Hook 配置
