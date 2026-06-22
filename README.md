# 🛡️ Agent Risk Guardian

> Real-time risk monitoring + auto-pause for AI trading agents.
> Built for **Bitget AI Hackathon S1** — Trading Infrastructure Track.

[![Live Demo](https://img.shields.io/badge/Live_Demo-mhfu5upoe8fb.space.minimax.io-00d4ff?style=for-the-badge)](https://mhfu5upoe8fb.space.minimax.io)
[![Track](https://img.shields.io/badge/Track-Trading_Infra-7c3aed?style=for-the-badge)](#)
[![Bitget](https://img.shields.io/badge/Bitget-AI_Hackathon_S1-f97316?style=for-the-badge)](#)

## 🎯 The Problem

AI trading agents are powerful but reckless. They:
- Increase position size after losses (**revenge trading**)
- Over-trade when volatile (**runaway bots**)
- Use excessive leverage and blow up accounts
- Have no built-in safety mechanism

**Every agent needs a guardian.**

## 💡 The Solution

Agent Risk Guardian is a real-time safety layer that watches any Bitget trading agent and **auto-pauses it** before it destroys the account. It plugs into Agent Hub's 58 trading APIs and evaluates 6 distinct risk dimensions on every snapshot.

### ⚡ Six Risk Detectors

| Detector | Catches |
|---|---|
| 💥 **Extreme Leverage** | Positions at liquidation risk (≥50x) |
| 📉 **Margin Ratio** | Used margin approaching 100% |
| 🎯 **Revenge Trading** | Consecutive losses triggering size-up behavior |
| ⚡ **Overtrading** | Runaway bots making 100+ trades/hour |
| 🎲 **Position Concentration** | Single position >90% of account |
| 💸 **Daily Drawdown** | Account equity decline vs day-start baseline |

### 🛑 Kill Switch

When any detector hits CRITICAL, the agent is **automatically paused** with a clear reason. Manual override is also available with a typed confirmation code (`RESUME_AGENT`) to prevent accidents.

## 🚀 Live Demo

**🔗 [https://mhfu5upoe8fb.space.minimax.io](https://mhfu5upoe8fb.space.minimax.io)**

Click **Auto-play** to watch a full day of agent trading in 30 seconds:
1. Calm morning → no alerts ✅
2. Trend following → still safe ✅
3. Loss streak starts → yellow warnings ⚠️
4. Revenge trading detected → orange alerts 🟧
5. **Agent goes critical → AUTO-PAUSED** 🛑
6. Manual review → recovery ✅

## 🏗 Architecture

```
┌──────────────────┐    snapshots     ┌──────────────────┐
│  Bitget Agent    │ ───────────────► │  Risk Guardian   │
│  (any strategy)  │                  │                  │
│                  │ ◄─────────────── │  • 6 detectors   │
└──────────────────┘  pause signal    │  • Auto-pause    │
                                      │  • Alert stream  │
                                      └──────────────────┘
                                               │
                                               ▼
                                      ┌──────────────────┐
                                      │  Live Dashboard  │
                                      │  • Risk meter    │
                                      │  • Kill switch   │
                                      │  • Alert feed    │
                                      └──────────────────┘
```

## 🧰 Tech Stack

- **Backend:** Python 3.11 + FastAPI + Uvicorn
- **Frontend:** Vanilla HTML/CSS/JS (zero dependencies for max portability)
- **Risk Engine:** Pure Python, 6 independent detectors with tiered thresholds
- **Deployment:** Single-binary deployment to any cloud platform

## 📂 Project Structure

```
agent-risk-guardian/
├── backend/
│   ├── main.py              # FastAPI app + Risk Engine + Demo scenarios
│   └── requirements.txt
├── frontend/
│   ├── index.html           # Dashboard UI
│   ├── styles.css           # Design system
│   └── app.js               # Frontend logic
└── README.md
```

## 🚦 Running Locally

```bash
cd backend
pip install -r requirements.txt
python3 main.py
# → Open http://localhost:8000
```

## 🛣 Roadmap

- [ ] Live Bitget Agent Hub integration (currently demo mode)
- [ ] WebSocket push for real-time alerts
- [ ] Telegram/Discord notification on auto-pause
- [ ] Per-agent risk profile customization
- [ ] Historical risk analytics dashboard
- [ ] Multi-account support

## 🏆 Hackathon Submission

- **Track:** Trading Infrastructure
- **Demo:** https://mhfu5upoe8fb.space.minimax.io
- **Submission Period:** June 16 – June 25, 2026 (UTC+8)
- **Built by:** govvy732 (Bitget UID: 1023623976)

## 📜 License

MIT — built for the Bitget community, free to use and extend.

---

**Built with ❤️ for safer AI trading. Every agent deserves a guardian.**
