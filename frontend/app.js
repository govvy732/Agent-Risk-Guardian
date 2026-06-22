// Agent Risk Guardian — Frontend Logic
const API = '';  // Same origin

const RISK_INFO = {
  safe: { icon: '✅', label: 'SAFE', score: 10, color: '#10b981' },
  caution: { icon: '⚠️', label: 'CAUTION', score: 35, color: '#eab308' },
  warning: { icon: '🟧', label: 'WARNING', score: 60, color: '#f97316' },
  danger: { icon: '🛑', label: 'DANGER', score: 85, color: '#ef4444' },
  critical: { icon: '🚨', label: 'CRITICAL', score: 100, color: '#dc2626' },
};

const RULES = [
  { icon: '💥', name: 'Extreme Leverage', desc: 'Catches positions at liquidation-risk leverage levels.', thresholds: 'warning ≥10x · danger ≥20x · critical ≥50x' },
  { icon: '📉', name: 'Margin Ratio', desc: 'Monitors used margin vs account equity.', thresholds: 'warning ≥50% · danger ≥80% · critical ≥95%' },
  { icon: '🎯', name: 'Revenge Trading', desc: 'Detects agents increasing size after consecutive losses.', thresholds: 'caution ≥3 · warning ≥5 · danger ≥7 · critical ≥10 losses' },
  { icon: '⚡', name: 'Overtrading', desc: 'Identifies runaway bots making too many trades per hour.', thresholds: 'warning ≥50 · danger ≥100 · critical ≥200 trades/hr' },
  { icon: '🎲', name: 'Position Concentration', desc: 'Flags when one position becomes too large % of account.', thresholds: 'warning ≥40% · danger ≥70% · critical ≥90%' },
  { icon: '💸', name: 'Daily Drawdown', desc: 'Tracks account equity decline vs start-of-day baseline.', thresholds: 'caution ≥5% · warning ≥10% · danger ≥20% · critical ≥30%' },
];

let autoPlayInterval = null;
let lastEquity = 10000;

const $ = id => document.getElementById(id);

// ---------- Init ----------
window.addEventListener('DOMContentLoaded', async () => {
  renderRules();
  await checkStatus();
  await loadInitial();
});

async function checkStatus() {
  try {
    const r = await fetch(`${API}/api/health`);
    const d = await r.json();
    if (d.status === 'ok') {
      $('status-dot').className = 'status-dot dot-safe';
      $('status-text').textContent = 'ONLINE';
    }
  } catch (e) {
    $('status-dot').className = 'status-dot dot-critical';
    $('status-text').textContent = 'OFFLINE';
  }
}

async function loadInitial() {
  try {
    const r = await fetch(`${API}/api/status`);
    const d = await r.json();
    applyStatus(d);
  } catch (e) { console.error(e); }
}

// ---------- Demo controls ----------
$('btn-demo-next').addEventListener('click', nextScenario);
$('btn-demo-auto').addEventListener('click', toggleAutoPlay);
$('btn-demo-reset').addEventListener('click', resetDemo);

async function nextScenario() {
  try {
    const r = await fetch(`${API}/api/demo/next`, { method: 'POST' });
    const d = await r.json();
    renderResult(d);
  } catch (e) {
    console.error('Demo next failed', e);
  }
}

async function resetDemo() {
  try {
    await fetch(`${API}/api/demo/reset`, { method: 'POST' });
    lastEquity = 10000;
    $('progress-fill').style.width = '0%';
    $('progress-label').textContent = 'Scenario 0 / 9';
    $('alerts-list').innerHTML = '<div class="empty-state">Demo reset. Click "Next Scenario" to begin.</div>';
    setLevel('safe');
    $('equity').textContent = '$10,000.00';
    $('equity-delta').textContent = '+0.00%';
    $('positions').textContent = '0';
    $('positions-delta').textContent = 'across 0 pairs';
    $('margin').textContent = '0%';
    $('leverage').textContent = '0x';
    $('alert-count').textContent = '0 alerts';
    applyStatus({ is_paused: false, pause_reason: null });
  } catch (e) { console.error(e); }
}

function toggleAutoPlay() {
  if (autoPlayInterval) {
    clearInterval(autoPlayInterval);
    autoPlayInterval = null;
    $('btn-demo-auto').textContent = '⏯ Auto-play';
  } else {
    $('btn-demo-auto').textContent = '⏸ Pause';
    autoPlayInterval = setInterval(async () => {
      await nextScenario();
      const fillPct = parseFloat($('progress-fill').style.width) || 0;
      if (fillPct >= 100) {
        clearInterval(autoPlayInterval);
        autoPlayInterval = null;
        $('btn-demo-auto').textContent = '⏯ Auto-play';
      }
    }, 2500);
  }
}

// ---------- Pause / Resume ----------
$('btn-pause').addEventListener('click', pauseAgent);
$('btn-resume').addEventListener('click', () => $('resume-modal').classList.remove('hidden'));
$('btn-cancel-resume').addEventListener('click', () => $('resume-modal').classList.add('hidden'));
$('btn-confirm-resume').addEventListener('click', resumeAgent);

async function pauseAgent() {
  await fetch(`${API}/api/pause`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ reason: 'Manual pause from dashboard' }),
  });
  await loadInitial();
}

async function resumeAgent() {
  const code = $('resume-input').value;
  try {
    const r = await fetch(`${API}/api/resume`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirm_code: code }),
    });
    if (r.ok) {
      $('resume-modal').classList.add('hidden');
      $('resume-input').value = '';
      await loadInitial();
    } else {
      alert('Invalid confirmation code. Type RESUME_AGENT exactly.');
    }
  } catch (e) { console.error(e); }
}

// ---------- Render ----------
function renderResult(d) {
  applyStatus({ is_paused: d.is_paused, pause_reason: d.pause_reason });
  
  // Equity + delta
  const equity = d.snapshot.equity;
  const delta = ((equity - 10000) / 10000) * 100;
  $('equity').textContent = `$${equity.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
  const deltaEl = $('equity-delta');
  deltaEl.textContent = `${delta >= 0 ? '+' : ''}${delta.toFixed(2)}%`;
  deltaEl.style.color = delta >= 0 ? 'var(--safe)' : 'var(--danger)';
  
  // Positions
  $('positions').textContent = d.snapshot.position_count;
  $('positions-delta').textContent = `across ${Math.max(1, Math.floor(d.snapshot.position_count / 2))} pairs`;
  
  // Margin
  const mrPct = (d.snapshot.margin_ratio * 100).toFixed(0);
  $('margin').textContent = `${mrPct}%`;
  $('margin-delta').textContent = d.snapshot.margin_ratio > 0.8 ? 'critical' : d.snapshot.margin_ratio > 0.5 ? 'elevated' : 'healthy';
  $('margin-delta').style.color = d.snapshot.margin_ratio > 0.8 ? 'var(--danger)' : d.snapshot.margin_ratio > 0.5 ? 'var(--warning)' : 'var(--text-secondary)';
  
  // Leverage
  $('leverage').textContent = `${d.snapshot.max_leverage}x`;
  $('leverage-delta').textContent = d.snapshot.max_leverage > 20 ? 'extreme' : d.snapshot.max_leverage > 10 ? 'elevated' : d.snapshot.max_leverage > 5 ? 'moderate' : 'conservative';
  $('leverage-delta').style.color = d.snapshot.max_leverage > 20 ? 'var(--danger)' : d.snapshot.max_leverage > 10 ? 'var(--warning)' : 'var(--text-secondary)';
  
  // Risk level
  const level = d.highest_risk || 'safe';
  setLevel(level);
  
  // Alerts
  const list = $('alerts-list');
  if (d.alerts.length === 0) {
    list.innerHTML = '<div class="empty-state">No alerts. Agent is operating within safe parameters.</div>';
  } else {
    list.innerHTML = d.alerts.map(a => {
      const info = RISK_INFO[a.level];
      return `
        <div class="alert ${a.level}">
          <div class="alert-icon">${info.icon}</div>
          <div class="alert-body">
            <div class="alert-code">${a.code} · ${a.level.toUpperCase()}</div>
            <div class="alert-message">${a.message}</div>
            <div class="alert-time">${new Date(a.timestamp).toLocaleTimeString()}${a.triggered_action ? ' · action: ' + a.triggered_action : ''}</div>
          </div>
        </div>
      `;
    }).join('');
  }
  $('alert-count').textContent = `${d.alerts.length} alert${d.alerts.length === 1 ? '' : 's'}`;
  
  // Progress
  const idx = d.scenario_index || 0;
  const total = 9;
  $('progress-fill').style.width = `${(idx / total) * 100}%`;
  $('progress-label').textContent = `Scenario ${idx} / ${total}`;
}

function setLevel(level) {
  const info = RISK_INFO[level] || RISK_INFO.safe;
  $('risk-level').textContent = info.label;
  $('risk-level').className = `risk-level level-${level}`;
  $('risk-score').textContent = `${info.score} / 100`;
  
  // Animate meter
  const fillPath = $('meter-fill');
  const totalLength = 251;  // Approximate arc length
  fillPath.setAttribute('stroke-dasharray', `${(info.score / 100) * totalLength} ${totalLength}`);
  fillPath.setAttribute('stroke', info.color);
  
  // Status badge
  $('status-dot').className = `status-dot dot-${level}`;
  $('status-text').textContent = info.label;
}

function applyStatus(d) {
  const killState = $('kill-state');
  const killIcon = killState.querySelector('.kill-icon');
  const killMsg = killState.querySelector('.kill-message');
  const killSub = killState.querySelector('.kill-submessage');
  const btnPause = $('btn-pause');
  const btnResume = $('btn-resume');
  const stateBadge = $('agent-state');
  
  if (d.is_paused) {
    killState.classList.add('paused');
    killIcon.textContent = '🛑';
    killMsg.textContent = 'AGENT PAUSED';
    killSub.textContent = d.pause_reason || 'Trading halted by Risk Guardian';
    btnPause.classList.add('hidden');
    btnResume.classList.remove('hidden');
    stateBadge.textContent = 'PAUSED';
    stateBadge.style.background = 'rgba(220,38,38,0.15)';
    stateBadge.style.color = 'var(--critical)';
    stateBadge.style.borderColor = 'var(--critical)';
  } else {
    killState.classList.remove('paused');
    killIcon.textContent = '✅';
    killMsg.textContent = 'Agent is currently ACTIVE';
    killSub.textContent = 'All safety checks passing';
    btnPause.classList.remove('hidden');
    btnResume.classList.add('hidden');
    stateBadge.textContent = 'RUNNING';
    stateBadge.style.background = '';
    stateBadge.style.color = '';
    stateBadge.style.borderColor = '';
  }
}

function renderRules() {
  const grid = $('rules-grid');
  grid.innerHTML = RULES.map(r => `
    <div class="rule">
      <div class="rule-name">${r.icon} ${r.name}</div>
      <div class="rule-desc">${r.desc}</div>
      <div class="rule-thresholds">${r.thresholds}</div>
    </div>
  `).join('');
}
