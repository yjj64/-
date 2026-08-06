# Phase 1 回顾与现状总结

> 编写时间：2026-08-06  
> 目的：为 Phase 2 启动提供清晰的当前状态快照，避免信息断层。

---

## 一、Phase 1 完成情况

### ✅ 已完成的 AI 任务

| 任务编号 | 任务 | 产出物 | 状态 |
|---|---|---|---|
| 1.1 | MET 值数据库 | `01_算法引擎/met_database.json` | ✅ 已完成（已核实 ACSM 2011） |
| 1.2 | BMR/TDEE 计算引擎 | `01_算法引擎/calorie_engine.py` | ✅ 已完成（已加文献来源） |
| 1.3 | 心率动态 MET 修正 | 嵌入 `calorie_engine.py` | ✅ 已完成（已标注待验证） |
| 1.4 | 算法验证 | `01_算法引擎/algorithm_validation.py` + 图表 | ✅ 已完成 |
| 1.5 | 系统面板 Web 原型 | `06_手机体验版/system_panel_prototype.html` | ✅ 已完成 |
| 1.7 | 竞品分析 | `03_产品文档/competitor_analysis.md` | ✅ 已完成（已核实公开信息） |
| 1.8 | 用户问卷 | `03_产品文档/user_survey.md` | ✅ 已完成（定价改为开放式） |
| 1.9 | 产品构想文档 | （已合并至 README.md） | ✅ 已完成 |
| 1.10 | 算法流程图 | `03_产品文档/algorithm_flowchart.md` | ✅ 已完成 |
| 1.11 | 数据库 Schema | `03_产品文档/database_schema.md` | ✅ 已完成 |
| 1.12 | 模拟数据生成器 | `01_算法引擎/mock_data_generator.py` | ✅ 已完成 |
| 1.13 | 动作标准度引擎 | `01_算法引擎/form_quality_engine.py` | ✅ 已完成（Phase 2 预备） |
| 1.14 | API 接口规范 | `04_接口与数据/api_spec.yaml` | ✅ 已完成 |
| — | EPOC 计算 | `01_算法引擎/epoc_calculator.py` | ✅ 已完成 |
| — | 趋势分析 | `01_算法引擎/trend_analyzer.py` | ✅ 已完成 |
| — | 运动识别 | `01_算法引擎/motion_detector.py` | ✅ 已完成（Phase 2 预备） |
| — | 运动规划引擎 | `01_算法引擎/exercise_planner.py` | ✅ 已完成 |
| — | 手机体验版（完整） | `06_手机体验版/`（7 个页面 + PWA） | ✅ 已完成 |
| — | 手环对接指南 + 脚本 | `07_手环对接/` | ✅ 已完成 |

### ❌ 尚未完成的 Phase 1 人任务

| 任务编号 | 任务 | 阻塞影响 |
|---|---|---|
| **1.6** | 用户概念测试（找 10-20 人试用） | 阻塞 Phase 2 启动决策 |

### ❌ 尚未完成的 Phase 1 AI 任务

| 任务编号 | 任务 | 说明 |
|---|---|---|
| 2.13 | 单元测试套件 `test_engine.py` | 未创建，Phase 2 启动前建议补齐 |

---

## 二、当前技术架构

```
已交付：
  ✅ Python 算法引擎（离线批处理模式，7 个模块）
  ✅ 前端 PWA 原型（Vanilla JS，6 个功能页面 + 1 个管理后台）
  ✅ OpenAPI 3.0 接口规范
  ✅ BLE 心率读取脚本（Python bleak，电脑端验证用）
  ✅ 模拟数据集（100 用户 + 500 会话）

未交付：
  ❌ 移动端原生 APP（需 Phase 2 开发）
  ❌ 后端 API 服务（需 Phase 2 开发）
  ❌ 数据库实例（需 Phase 2 部署）
  ❌ 真机 BLE 集成（需 Phase 2 开发）
  ❌ 实时数据管道（需 Phase 2 开发）
  ❌ 单元测试套件
  ❌ CI/CD 流水线
```

---

## 三、已知技术债务与限制

### 3.1 算法层面

| 项目 | 当前状态 | 风险等级 | 解决阶段 |
|---|---|---|---|
| MET 基准值 | 9 种运动已采用 ACSM 2011；4 种为估算值 | 🟡 中 | Phase 3 |
| 心率修正系数 (0.5/0.1/2.0) | 占位值，无实验依据 | 🔴 高 | Phase 3 |
| BMR 公式 (Mifflin-St Jeor) | 对中国人群可能高估 | 🟡 中 | Phase 3 |
| 7700 kcal/kg 减脂规则 | 文献认为已过时 | 🟡 中 | Phase 3 |
| EPOC 系数 | 简化模型，未经验证 | 🟡 中 | Phase 3 |
| 动作标准度 50:50 权重 | 无运动科学依据 | 🟡 中 | Phase 3 |
| 趋势分析阈值 | 经验值，未校准 | 🟢 低 | Phase 3 |

### 3.2 工程层面

| 项目 | 说明 |
|---|---|
| 引擎为离线批处理模式 | 需改造为支持逐分钟流式输入才能对接实时心率 |
| 前端使用 localStorage | 数据不持久化，刷新/换设备后丢失 |
| 无后端 | 当前为纯前端 + 本地 Python，无法多端同步 |
| 心率数据为模拟 | 前端使用正弦波+噪声合成，非真实心率曲线 |
| 徽章/属性数值为 AI 占位 | 未经过游戏策划或平衡性测试 |

### 3.3 文档层面

| 项目 | 说明 |
|---|---|
| 审计已通过 | 2026-08-06 完成全项目 AI 幻觉审计与修正 |
| 参考文档已标注 | `05_参考文档/` 中的原始路线图和产品构想已加注当前状态 |

---

## 四、Phase 2 启动前提条件

进入 Phase 2 前，以下事项**必须由人完成**：

### 🔴 阻塞项（不做就无法开始 Phase 2）

1. **用户概念测试（人任务 1.6）**
   - 找 10-20 个目标用户试用手机体验版
   - 收集反馈，判断产品方向是否成立
   - 如果反馈负面，需要先调整方向再进入 Phase 2

2. **技术选型决策（人任务 2.1）**
   - 移动端框架：Flutter / React Native / 原生？
   - 后端语言：Python（FastAPI）/ Node.js / Go？
   - 数据库：PostgreSQL / MongoDB？
   - 云服务商：阿里云 / AWS / 其他？

### 🟡 建议完成（降低 Phase 2 风险）

3. **补齐单元测试**：为 `calorie_engine.py` 编写 pytest 测试套件
4. **手环真机验证**：购买 USB 蓝牙适配器（￥15-30），用 `ble_heart_rate_scanner.py` 验证能否读取手环心率
5. **算法预校准**：如有条件，用手环 + 跑步机对照测试心率准确性

---

## 五、文件清单（完整）

```
产品开发/
├── README.md                              # 项目主文档
├── 文件说明.md                             # 详细文件说明
├── PHASE1_回顾与现状.md                    # 本文件
├── AI幻觉与未验证声明审计.md               # 审计报告
│
├── 01_算法引擎/                            # 7 个 Python 模块 + 数据
│   ├── calorie_engine.py                  # ★ 核心引擎
│   ├── met_database.json                  # MET 数据库（9+3 运动）
│   ├── exercise_planner.py                # 自动运动规划（规则引擎）
│   ├── epoc_calculator.py                 # EPOC 后燃计算
│   ├── trend_analyzer.py                  # 长期趋势分析
│   ├── form_quality_engine.py             # 动作标准度（Phase 2）
│   ├── motion_detector.py                 # 运动识别（Phase 2）
│   ├── algorithm_validation.py            # 算法验证
│   ├── mock_data_generator.py             # 模拟数据生成
│   ├── mock_dataset.json                  # 100 用户 + 500 会话
│   └── sample_weekly_plan.json            # 示例周计划
│
├── 03_产品文档/                            # 4 份设计文档
│   ├── algorithm_flowchart.md
│   ├── database_schema.md
│   ├── competitor_analysis.md
│   └── user_survey.md
│
├── 04_接口与数据/
│   └── api_spec.yaml                      # OpenAPI 3.0
│
├── 05_参考文档/                            # 源文档提取
│   ├── _产品构想_1.1_extracted.txt
│   └── _路线图_extracted.txt
│
├── 06_手机体验版/                          # PWA 应用（7 页面）
│   ├── index.html
│   ├── system_panel_prototype.html        # ★ 核心页面
│   ├── history_dashboard.html
│   ├── achievement_panel.html
│   ├── badges.html
│   ├── auth_pages.html
│   ├── admin.html
│   ├── auth.js
│   ├── manifest.json
│   ├── sw.js
│   ├── start_server.py
│   └── README_手机使用指南.md
│
└── 07_手环对接/
    ├── ble_heart_rate_scanner.py
    ├── data_bridge.py
    └── 小米手环连接与数据接入指南.md
```

---

## 六、给接手者的快速指引

如果你是新加入的开发者，按以下顺序阅读：

1. **README.md** — 了解产品是什么、怎么跑起来
2. **本文件** — 了解当前进度和待办事项
3. **AI幻觉与未验证声明审计.md** — 了解哪些数据是真实的、哪些是假设的
4. **文件说明.md** — 了解每个文件的用途
5. **03_产品文档/** — 了解产品设计思路
6. **04_接口与数据/api_spec.yaml** — 了解前后端接口契约
7. 运行 `06_手机体验版/start_server.py` — 亲自体验产品

---

> **下一步**：完成人任务 1.6（用户概念测试）和人任务 2.1（技术选型），即可正式启动 Phase 2。
