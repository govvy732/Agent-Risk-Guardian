"""
Agent Risk Guardian — Backend
Monitors Bitget trading accounts for risky agent behavior and auto-pauses dangerous activity.

Built for Bitget AI Hackathon S1 — Trading Infra Track
"""
import os
import time
import hmac
import hashlib
import base64
import json
import asyncio
from datetime import datetime, timezone
from typing import Optional, Dict, List
from dataclasses import dataclass, asdict
from enum import Enum

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pathlib import Path
import httpx

# ---------- Configuration ----------
BITGET_API_BASE = "https://api.bitget.com"
BITGET_AGENT_HUB = "https://agent-hub.bitget.com"  # Agent Hub endpoint (placeholder)

# In production these come from env vars
API_KEY = os.getenv("BITGET_API_KEY", "demo_key")
API_SECRET = os.getenv("BITGET_API_SECRET", "demo_secret")
API_PASSPHRASE = os.getenv("BITGET_API_PASSPHRASE", "demo_pass")

# ---------- Risk Engine ----------
class RiskLevel(str, Enum):
    SAFE = "safe"
    CAUTION = "caution"
    WARNING = "warning"
    DANGER = "danger"
    CRITICAL = "critical"

@dataclass
class RiskAlert:
    level: RiskLevel
    code: str
    message: str
    timestamp: str
    triggered_action: Optional[str] = None

@dataclass
class AccountSnapshot:
    equity: float
    available: float
    unrealized_pnl: float
    position_count: int
    max_leverage: float
    margin_ratio: float
    last_trade_pnl: float
    consecutive_losses: int
    hourly_trade_count: int
    largest_position_pct: float

class RiskEngine:
    """
    Core risk detection engine.
    Evaluates an account snapshot and returns alerts.
    """
    
    # Thresholds — tunable per agent risk profile
    THRESHOLDS = {
        "max_leverage": {"warning": 10, "danger": 20, "critical": 50},
        "margin_ratio": {"warning": 0.5, "danger": 0.8, "critical": 0.95},
        "consecutive_losses": {"caution": 3, "warning": 5, "danger": 7, "critical": 10},
        "hourly_trades": {"caution": 20, "warning": 50, "danger": 100, "critical": 200},
        "position_concentration": {"warning": 0.4, "danger": 0.7, "critical": 0.9},
        "daily_drawdown": {"caution": 0.05, "warning": 0.10, "danger": 0.20, "critical": 0.30},
    }
    
    def __init__(self):
        self.alerts: List[RiskAlert] = []
        self.is_paused = False
        self.pause_reason: Optional[str] = None
        self.paused_at: Optional[str] = None
        self.history: List[Dict] = []
    
    def evaluate(self, snapshot: AccountSnapshot, initial_equity: float = 10000.0) -> List[RiskAlert]:
        alerts = []
        ts = datetime.now(timezone.utc).isoformat()
        
        # 1. Leverage check
        lev = snapshot.max_leverage
        if lev >= self.THRESHOLDS["max_leverage"]["critical"]:
            alerts.append(RiskAlert(RiskLevel.CRITICAL, "EXTREME_LEVERAGE", 
                f"Leverage at {lev}x — almost certain liquidation", ts, "PAUSE_AGENT"))
        elif lev >= self.THRESHOLDS["max_leverage"]["danger"]:
            alerts.append(RiskAlert(RiskLevel.DANGER, "HIGH_LEVERAGE",
                f"Leverage at {lev}x — liquidation risk elevated", ts, "REDUCE_LEVERAGE"))
        elif lev >= self.THRESHOLDS["max_leverage"]["warning"]:
            alerts.append(RiskAlert(RiskLevel.WARNING, "LEVERAGE_ELEVATED",
                f"Leverage at {lev}x — monitor closely", ts))
        
        # 2. Margin ratio
        mr = snapshot.margin_ratio
        if mr >= self.THRESHOLDS["margin_ratio"]["critical"]:
            alerts.append(RiskAlert(RiskLevel.CRITICAL, "MARGIN_CRITICAL",
                f"Margin ratio at {mr*100:.0f}% — imminent liquidation", ts, "PAUSE_AGENT"))
        elif mr >= self.THRESHOLDS["margin_ratio"]["danger"]:
            alerts.append(RiskAlert(RiskLevel.DANGER, "MARGIN_LOW",
                f"Margin ratio at {mr*100:.0f}% — add collateral or close positions", ts))
        
        # 3. Revenge trading detection (consecutive losses)
        if snapshot.consecutive_losses >= self.THRESHOLDS["consecutive_losses"]["critical"]:
            alerts.append(RiskAlert(RiskLevel.CRITICAL, "REVENGE_TRADING",
                f"{snapshot.consecutive_losses} consecutive losses — agent in revenge mode", ts, "PAUSE_AGENT"))
        elif snapshot.consecutive_losses >= self.THRESHOLDS["consecutive_losses"]["danger"]:
            alerts.append(RiskAlert(RiskLevel.DANGER, "LOSS_STREAK",
                f"{snapshot.consecutive_losses} consecutive losses — pause recommended", ts, "PAUSE_AGENT"))
        elif snapshot.consecutive_losses >= self.THRESHOLDS["consecutive_losses"]["warning"]:
            alerts.append(RiskAlert(RiskLevel.WARNING, "LOSS_STREAK",
                f"{snapshot.consecutive_losses} consecutive losses", ts))
        elif snapshot.consecutive_losses >= self.THRESHOLDS["consecutive_losses"]["caution"]:
            alerts.append(RiskAlert(RiskLevel.CAUTION, "LOSS_STREAK",
                f"{snapshot.consecutive_losses} consecutive losses", ts))
        
        # 4. Overtrading detection
        if snapshot.hourly_trade_count >= self.THRESHOLDS["hourly_trades"]["critical"]:
            alerts.append(RiskAlert(RiskLevel.CRITICAL, "OVERTRADING",
                f"{snapshot.hourly_trade_count} trades in last hour — runaway bot", ts, "PAUSE_AGENT"))
        elif snapshot.hourly_trade_count >= self.THRESHOLDS["hourly_trades"]["danger"]:
            alerts.append(RiskAlert(RiskLevel.DANGER, "HIGH_FREQUENCY",
                f"{snapshot.hourly_trade_count} trades in last hour", ts))
        elif snapshot.hourly_trade_count >= self.THRESHOLDS["hourly_trades"]["warning"]:
            alerts.append(RiskAlert(RiskLevel.WARNING, "ACTIVE_TRADING",
                f"{snapshot.hourly_trade_count} trades in last hour", ts))
        
        # 5. Position concentration
        if snapshot.largest_position_pct >= self.THRESHOLDS["position_concentration"]["critical"]:
            alerts.append(RiskAlert(RiskLevel.CRITICAL, "CONCENTRATION_RISK",
                f"Single position is {snapshot.largest_position_pct*100:.0f}% of account", ts, "PAUSE_AGENT"))
        elif snapshot.largest_position_pct >= self.THRESHOLDS["position_concentration"]["danger"]:
            alerts.append(RiskAlert(RiskLevel.DANGER, "CONCENTRATION",
                f"Single position is {snapshot.largest_position_pct*100:.0f}% of account", ts))
        
        # 6. Daily drawdown
        if initial_equity > 0:
            drawdown = (snapshot.equity - initial_equity) / initial_equity
            if drawdown <= -self.THRESHOLDS["daily_drawdown"]["critical"]:
                alerts.append(RiskAlert(RiskLevel.CRITICAL, "DRAWDOWN_CRITICAL",
                    f"Account down {abs(drawdown)*100:.0f}% today — emergency stop", ts, "PAUSE_AGENT"))
            elif drawdown <= -self.THRESHOLDS["daily_drawdown"]["danger"]:
                alerts.append(RiskAlert(RiskLevel.DANGER, "DRAWDOWN_BREACH",
                    f"Account down {abs(drawdown)*100:.0f}% today", ts, "PAUSE_AGENT"))
            elif drawdown <= -self.THRESHOLDS["daily_drawdown"]["warning"]:
                alerts.append(RiskAlert(RiskLevel.WARNING, "DRAWDOND_WARNING",
                    f"Account down {abs(drawdown)*100:.0f}% today", ts))
            elif drawdown <= -self.THRESHOLDS["daily_drawdown"]["caution"]:
                alerts.append(RiskAlert(RiskLevel.CAUTION, "DRAWDOWN",
                    f"Account down {abs(drawdown)*100:.0f}% today", ts))
        
        # Auto-pause if any critical alert
        for a in alerts:
            if a.level == RiskLevel.CRITICAL and a.triggered_action == "PAUSE_AGENT":
                if not self.is_paused:
                    self.is_paused = True
                    self.pause_reason = a.message
                    self.paused_at = ts
        
        self.alerts = alerts
        self.history.append({
            "ts": ts,
            "equity": snapshot.equity,
            "alerts": [asdict(a) for a in alerts],
        })
        # Keep last 1000
        if len(self.history) > 1000:
            self.history = self.history[-1000:]
        
        return alerts

# ---------- Demo / Mock data layer ----------
class DemoAccountSource:
    """
    Generates realistic-looking demo snapshots so judges can see the system work
    without needing real API keys. Switch to live data by wiring BitgetAgentHubClient.
    """
    
    SCENARIOS = [
        # (name, equity, leverage, margin_ratio, losses, hourly_trades, position_pct, scenario_msg)
        ("Calm morning trading", 10250, 2, 0.15, 0, 3, 0.10, "Agent trading normally"),
        ("Trend following", 10400, 5, 0.30, 1, 8, 0.25, "Agent caught a trend"),
        ("Active scalping", 10100, 8, 0.45, 2, 25, 0.30, "Scalping strategy active"),
        ("Loss streak begins", 9800, 12, 0.55, 3, 35, 0.45, "Agent losing money"),
        ("Revenge trading", 9400, 18, 0.70, 5, 60, 0.55, "Agent increasing size after losses"),
        ("Runaway bot", 8500, 25, 0.85, 7, 120, 0.70, "Bot is overtrading"),
        ("CRITICAL — Liquidation risk", 7200, 45, 0.95, 9, 180, 0.85, "IMMINENT LIQUIDATION"),
        ("Auto-paused", 6800, 50, 0.98, 10, 220, 0.92, "Risk Guardian has intervened"),
        ("Recovery", 7100, 3, 0.25, 0, 5, 0.15, "Agent back to safe mode"),
    ]
    
    def __init__(self):
        self.t = 0
    
    def next_snapshot(self) -> AccountSnapshot:
        idx = min(self.t, len(self.SCENARIOS) - 1)
        name, equity, lev, mr, losses, trades, pos_pct, msg = self.SCENARIOS[idx]
        self.t += 1
        
        return AccountSnapshot(
            equity=equity,
            available=equity * 0.4,
            unrealized_pnl=equity - 10000,
            position_count=int(2 + trades / 20),
            max_leverage=lev,
            margin_ratio=mr,
            last_trade_pnl=-50 if losses > 0 else 25,
            consecutive_losses=losses,
            hourly_trade_count=trades,
            largest_position_pct=pos_pct,
        )
    
    def reset(self):
        self.t = 0

# ---------- FastAPI app ----------
app = FastAPI(title="Agent Risk Guardian", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = RiskEngine()
demo_source = DemoAccountSource()
INITIAL_EQUITY = 10000.0

class SnapshotIn(BaseModel):
    equity: float
    available: float
    unrealized_pnl: float
    position_count: int
    max_leverage: float
    margin_ratio: float
    last_trade_pnl: float
    consecutive_losses: int
    hourly_trade_count: int
    largest_position_pct: float

class PauseRequest(BaseModel):
    reason: Optional[str] = None

class ResumeRequest(BaseModel):
    confirm_code: str  # To prevent accidental resume

@app.get("/api/info")
async def info():
    return {
        "service": "Agent Risk Guardian",
        "version": "1.0.0",
        "track": "Trading Infrastructure",
        "hackathon": "Bitget AI Hackathon S1",
        "status": "operational",
    }

@app.get("/api/health")
async def health():
    return {"status": "ok", "ts": datetime.now(timezone.utc).isoformat()}

@app.post("/api/snapshot")
async def submit_snapshot(snap: SnapshotIn):
    """Submit a new account snapshot and get risk evaluation."""
    snapshot = AccountSnapshot(**snap.dict())
    alerts = engine.evaluate(snapshot, INITIAL_EQUITY)
    
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "snapshot": asdict(snapshot),
        "alerts": [asdict(a) for a in alerts],
        "is_paused": engine.is_paused,
        "pause_reason": engine.pause_reason,
        "paused_at": engine.paused_at,
        "highest_risk": max([a.level for a in alerts], key=lambda l: ["safe","caution","warning","danger","critical"].index(l.value), default=RiskLevel.SAFE).value,
    }

@app.post("/api/demo/next")
async def demo_next():
    """Advance the demo scenario and evaluate."""
    snapshot = demo_source.next_snapshot()
    alerts = engine.evaluate(snapshot, INITIAL_EQUITY)
    
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "scenario_index": demo_source.t,
        "snapshot": asdict(snapshot),
        "alerts": [asdict(a) for a in alerts],
        "is_paused": engine.is_paused,
        "pause_reason": engine.pause_reason,
        "paused_at": engine.paused_at,
        "highest_risk": max([a.level for a in alerts], key=lambda l: ["safe","caution","warning","danger","critical"].index(l.value), default=RiskLevel.SAFE).value,
    }

@app.post("/api/demo/reset")
async def demo_reset():
    """Reset the demo and engine state."""
    demo_source.reset()
    engine.alerts = []
    engine.is_paused = False
    engine.pause_reason = None
    engine.paused_at = None
    engine.history = []
    return {"status": "reset", "ts": datetime.now(timezone.utc).isoformat()}

@app.post("/api/pause")
async def manual_pause(req: PauseRequest):
    """Manually pause the agent."""
    engine.is_paused = True
    engine.pause_reason = req.reason or "Manual pause by user"
    engine.paused_at = datetime.now(timezone.utc).isoformat()
    return {
        "is_paused": engine.is_paused,
        "pause_reason": engine.pause_reason,
        "paused_at": engine.paused_at,
    }

@app.post("/api/resume")
async def manual_resume(req: ResumeRequest):
    """Resume the agent (requires confirmation code 'RESUME_AGENT')."""
    if req.confirm_code != "RESUME_AGENT":
        raise HTTPException(status_code=400, detail="Invalid confirmation code")
    engine.is_paused = False
    engine.pause_reason = None
    engine.paused_at = None
    return {"is_paused": False, "resumed_at": datetime.now(timezone.utc).isoformat()}

@app.get("/api/status")
async def status():
    """Current state."""
    return {
        "is_paused": engine.is_paused,
        "pause_reason": engine.pause_reason,
        "paused_at": engine.paused_at,
        "alert_count": len(engine.alerts),
        "history_size": len(engine.history),
    }

@app.get("/api/history")
async def history(limit: int = 50):
    """Recent snapshot history."""
    return {"history": engine.history[-limit:]}

@app.get("/api/thresholds")
async def thresholds():
    """Return current risk thresholds (for transparency)."""
    return {"thresholds": engine.THRESHOLDS}

# ---------- Static frontend ----------
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

@app.get("/", include_in_schema=False)
async def serve_index():
    return FileResponse(FRONTEND_DIR / "index.html")

@app.get("/styles.css", include_in_schema=False)
async def serve_styles():
    return FileResponse(FRONTEND_DIR / "styles.css", media_type="text/css")

@app.get("/app.js", include_in_schema=False)
async def serve_app_js():
    return FileResponse(FRONTEND_DIR / "app.js", media_type="application/javascript")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
