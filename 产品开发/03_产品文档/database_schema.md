# 数据库 Schema 设计

> 文档版本：v1.0  
> 对应产品：运动系统面板 Phase 1 MVP  
> 用途：为后端开发提供数据结构参考，所有数值精度与索引策略可按实际技术栈调整。

## 一、设计原则

1. **用户隐私优先**：健康类敏感字段（体重、心率等）加密存储。
2. **可扩展**：成就、运动库、属性成长等采用键值或 JSON 字段，便于后续迭代。
3. **时序数据独立**：心率、加速度等高频采样数据单独建表/集合，避免拖慢主业务表。

## 二、表结构

### 2.1 users（用户表）

| 字段名 | 类型 | 说明 |
|---|---|---|
| `id` | UUID / BIGINT | 主键 |
| `phone` | VARCHAR | 手机号，唯一索引 |
| `email` | VARCHAR | 邮箱，可选 |
| `nickname` | VARCHAR | 昵称 |
| `avatar_url` | VARCHAR | 头像 URL |
| `gender` | TINYINT | 性别：0 女，1 男 |
| `birth_date` | DATE | 出生日期 |
| `height_cm` | DECIMAL(5,1) | 身高（cm） |
| `weight_kg` | DECIMAL(5,2) | 当前体重（kg），加密 |
| `body_fat_pct` | DECIMAL(4,2) | 体脂率，可选，加密 |
| `resting_hr` | INT | 静息心率 |
| `activity_level` | VARCHAR | 活动水平 |
| `created_at` | TIMESTAMP | 注册时间 |
| `updated_at` | TIMESTAMP | 更新时间 |

### 2.2 user_goals（用户目标表）

| 字段名 | 类型 | 说明 |
|---|---|---|
| `id` | UUID / BIGINT | 主键 |
| `user_id` | UUID | 外键 |
| `goal_type` | VARCHAR | 减脂/增肌/维持 |
| `target_value` | DECIMAL(8,2) | 目标值（kg 或天数） |
| `period_days` | INT | 目标周期天数 |
| `daily_surplus` | INT | 增肌期每日盈余 |
| `total_target_kcal` | DECIMAL(10,2) | 目标总消耗 |
| `daily_target_kcal` | DECIMAL(10,2) | 每日目标消耗 |
| `start_date` | DATE | 开始日期 |
| `end_date` | DATE | 结束日期 |
| `status` | TINYINT | 0 进行中，1 已完成，2 已放弃 |

### 2.3 exercise_sessions（运动会话表）

| 字段名 | 类型 | 说明 |
|---|---|---|
| `id` | UUID / BIGINT | 主键 |
| `user_id` | UUID | 外键 |
| `exercise_key` | VARCHAR | 关联 met_database 中的运动 key |
| `started_at` | TIMESTAMP | 开始时间 |
| `ended_at` | TIMESTAMP | 结束时间 |
| `duration_seconds` | INT | 总时长（秒） |
| `total_kcal` | DECIMAL(8,2) | 本次总消耗 |
| `avg_hr` | INT | 平均心率 |
| `max_hr` | INT | 最大心率 |
| `min_hr` | INT | 最小心率 |
| `intensity_level` | VARCHAR | 低/中/高/极高 |
| `form_score` | INT | 动作标准度 0–100 |
| `met_base` | DECIMAL(4,2) | 运动时 MET 基准值 |
| `met_avg` | DECIMAL(4,2) | 平均调整后 MET |
| `source_device` | VARCHAR | 手环品牌/型号 |
| `synced_at` | TIMESTAMP | 同步时间 |

### 2.4 hr_samples（心率样本表）

| 字段名 | 类型 | 说明 |
|---|---|---|
| `id` | BIGINT | 主键 |
| `session_id` | UUID | 外键 |
| `recorded_at` | TIMESTAMP | 采样时间 |
| `hr` | INT | 心率值 |
| `hr_pct` | DECIMAL(4,3) | 占最大心率百分比 |
| `hr_zone` | VARCHAR | 心率区间 |
| `kcal_min` | DECIMAL(6,2) | 该分钟估算消耗 |

### 2.5 accel_samples（加速度样本表）

| 字段名 | 类型 | 说明 |
|---|---|---|
| `id` | BIGINT | 主键 |
| `session_id` | UUID | 外键 |
| `recorded_at` | TIMESTAMP | 采样时间 |
| `x` | DECIMAL(8,4) | X 轴加速度 |
| `y` | DECIMAL(8,4) | Y 轴加速度 |
| `z` | DECIMAL(8,4) | Z 轴加速度 |
| `magnitude` | DECIMAL(8,4) | 合加速度 |

### 2.6 user_achievements（成就表）

| 字段名 | 类型 | 说明 |
|---|---|---|
| `id` | UUID | 主键 |
| `user_id` | UUID | 外键 |
| `achievement_key` | VARCHAR | 成就唯一标识 |
| `name` | VARCHAR | 成就名称 |
| `unlocked_at` | TIMESTAMP | 解锁时间 |
| `progress` | INT | 当前进度 |
| `target_progress` | INT | 解锁所需进度 |

### 2.7 user_attributes（属性成长表）

| 字段名 | 类型 | 说明 |
|---|---|---|
| `id` | UUID | 主键 |
| `user_id` | UUID | 外键 |
| `attr_type` | VARCHAR | 力量/耐力/敏捷 |
| `current_value` | DECIMAL(6,2) | 当前数值 |
| `total_gained` | DECIMAL(8,2) | 累计增长 |
| `updated_at` | TIMESTAMP | 更新时间 |

### 2.8 daily_summaries（每日汇总表）

| 字段名 | 类型 | 说明 |
|---|---|---|
| `id` | UUID | 主键 |
| `user_id` | UUID | 外键 |
| `date` | DATE | 日期 |
| `total_kcal` | DECIMAL(8,2) | 当日累计消耗 |
| `target_kcal` | DECIMAL(8,2) | 当日目标 |
| `completion_pct` | DECIMAL(5,2) | 完成百分比 |
| `session_count` | INT | 训练次数 |
| `total_duration_min` | INT | 总训练时长 |

## 三、关键索引建议

- `users.phone`：唯一索引
- `user_goals.user_id`：普通索引
- `exercise_sessions.user_id` + `exercise_sessions.started_at`：复合索引
- `hr_samples.session_id` + `hr_samples.recorded_at`：复合索引
- `daily_summaries.user_id` + `daily_summaries.date`：唯一索引

## 四、备注

- 心率/加速度样本属于高频时序数据，若规模扩大可考虑迁移至专用时序数据库（如 InfluxDB / TDengine）。
- 所有 [待验证] 算法参数（MET 值、修正系数等）建议额外存入 `algorithm_params` 配置表，便于 A/B 实验与灰度校准。
