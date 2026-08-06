# ⚡ Motion System Panel — 运动系统面板

> *Make Every Drop of Sweat Visible · 让每一次汗水都清晰可见*

[![Phase](https://img.shields.io/badge/Phase-1%20MVP-blue)](.)
[![License](https://img.shields.io/badge/License-MIT-green)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-3.8+-blue)](.)
[![PWA](https://img.shields.io/badge/PWA-Ready-orange)](.)

A fitness companion app that brings the "System Panel" concept from web novels into reality. Real-time heart rate drives a dynamic calorie engine, displayed through a gamified RPG-style interface — levels, attributes, badges, and progress bars.

**中文项目** | Full documentation in Chinese · English speakers: read on for the quick overview.

---

## 🎮 What Is This?

Remember those web novels where the protagonist has a floating "system panel" showing their stats? This is that — but for your real workouts.

| Real-time Panel | Achievement System | Trend Dashboard |
|---|---|---|
| Heart-rate-driven MET calibration | 6 attributes (STR/STA/AGI/...) | Weekly/monthly reports |
| Live calorie & intensity display | 12 unlockable badges | Sport distribution charts |
| Multi-exercise session tracking | XP-based leveling system | Goal completion tracking |

## 🚀 Quick Start (30 seconds)

```bash
cd 产品开发/06_手机体验版
pip install -r ../01_算法引擎/requirements.txt   # numpy, matplotlib
python start_server.py
```

Open the printed URL on your phone (same WiFi) → add to home screen → it works like a native app.

**No wristband needed** for the prototype — heart rate is simulated for demo purposes.

## 📁 Project Structure

```
├── 产品开发/
│   ├── 01_算法引擎/          # Python algorithm engine (8 modules)
│   │   ├── calorie_engine.py         # ★ Core: BMR/TDEE/real-time calorie
│   │   ├── met_database.json         # MET values (ACSM 2011 sourced)
│   │   ├── exercise_planner.py       # Auto workout planner
│   │   ├── epoc_calculator.py        # Afterburn effect model
│   │   └── ...
│   ├── 03_产品文档/          # Product design docs
│   ├── 04_接口与数据/        # OpenAPI 3.0 spec
│   ├── 06_手机体验版/        # ★ PWA mobile app (7 pages)
│   │   ├── system_panel_prototype.html  # Core training panel
│   │   ├── achievement_panel.html       # RPG stats & badges
│   │   └── ...
│   ├── 07_手环对接/          # BLE wristband integration
│   ├── README.md             # Full documentation (Chinese)
│   └── AI幻觉与未验证声明审计.md  # AI hallucination audit report
└── 产品准备/                 # Original product concepts (.docx)
```

## 🧠 Technical Highlights

- **Heart-rate-driven MET**: dynamically adjusts calorie estimates based on real-time HR deviation from expected zones
- **Equivalent exercise conversion**: "Your pushups = 12 min of jogging"
- **EPOC visualization**: shows post-exercise afterburn effect
- **Full PWA**: offline-capable, installable on iOS/Android home screen

> ⚠️ **Phase 1 Honesty Note**: All algorithm coefficients (MET values, HR correction params, EPOC model) are based on published literature (ACSM 2011, etc.) but have **not yet been calibrated** with real-world exercise experiments. See the [audit report](./产品开发/AI幻觉与未验证声明审计.md) for details.

## 🗺️ Roadmap

| Phase | Goal | Status |
|---|---|---|
| Phase 1 | Concept validation & MVP prototype | ✅ Complete |
| Phase 2 | Native app + wristband + backend | ⏳ Pending |
| Phase 3 | User experiments & parameter calibration | ⏳ Pending |
| Phase 4 | Public launch & iteration | ⏳ Pending |

## 📄 License

MIT — see [LICENSE](./LICENSE).

---

> 🤖 This project's Phase 1 code and documentation were AI-assisted. The next bottleneck is human tasks: user testing and tech stack decisions. Full details: [中文文档](./产品开发/README.md) · [Phase 1 Retrospective](./产品开发/PHASE1_回顾与现状.md)
