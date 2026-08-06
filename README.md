# ⚡ Motion System Panel — 运动系统面板

> *Make Every Drop of Sweat Visible · 让每一次汗水都清晰可见*

[![Phase](https://img.shields.io/badge/Phase-1%20MVP-blue)](.)
[![License](https://img.shields.io/badge/License-MIT-green)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-3.8+-blue)](.)
[![PWA](https://img.shields.io/badge/PWA-Ready-orange)](.)

A fitness companion app that brings the "System Panel" concept from web novels into reality. Real-time heart rate drives a dynamic calorie engine, displayed through a gamified RPG-style interface.

**中文项目** | Full documentation in Chinese · English speakers: read on for the quick overview.

---

## 📱 Screenshots

| Home | Training | Live Session |
|---|---|---|
| ![首页](产品开发/06_手机体验版/演示图片/01-首页导航.jpg) | ![运动选择](产品开发/06_手机体验版/演示图片/02-运动选择.jpg) | ![训练中](产品开发/06_手机体验版/演示图片/03-训练进行中.jpg) |

| Target Progress | Achievements | History Dashboard |
|---|---|---|
| ![目标进度](产品开发/06_手机体验版/演示图片/08-目标进度.jpg) | ![成就系统](产品开发/06_手机体验版/演示图片/04-成就系统.jpg) | ![历史趋势](产品开发/06_手机体验版/演示图片/05-历史趋势.jpg) |

| Badges | Login |
|---|---|
| ![徽章](产品开发/06_手机体验版/演示图片/07-徽章总览.jpg) | ![登录](产品开发/06_手机体验版/演示图片/06-账号登录.jpg) |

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
│   ├── 06_手机体验版/        # ★ PWA mobile app (7 pages + demo images)
│   │   ├── 演示图片/                  # App screenshots
│   │   ├── system_panel_prototype.html  # Core training panel
│   │   ├── achievement_panel.html       # RPG stats & badges
│   │   └── ...
│   ├── 07_手环对接/          # BLE wristband integration
│   └── README.md             # Full documentation (Chinese)
```

## 🧠 Technical Highlights

- **Heart-rate-driven MET**: dynamically adjusts calorie estimates based on real-time HR deviation from expected zones
- **Equivalent exercise conversion**: "Your pushups = 12 min of jogging"
- **EPOC visualization**: shows post-exercise afterburn effect
- **Full PWA**: offline-capable, installable on iOS/Android home screen

> ⚠️ **Phase 1 Honesty Note**: All algorithm coefficients (MET values, HR correction params, EPOC model) are based on published literature (ACSM 2011, etc.) but have **not yet been calibrated** with real-world exercise experiments. See the full documentation for details.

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

> 🤖 This project's Phase 1 code and documentation were AI-assisted. The next bottleneck is human tasks: user testing and tech stack decisions.
