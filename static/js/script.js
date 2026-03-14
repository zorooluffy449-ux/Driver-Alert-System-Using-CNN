let fatigueChart;
let startTime = Date.now();
let lastHistoryCount = 0;

// 1. Initialize Chart.js
function initChart() {
    const ctx = document.getElementById('fatigueChart');
    if (!ctx) return;

    fatigueChart = new Chart(ctx.getContext('2d'), {
        type: 'line',
        data: {
            labels: Array(20).fill(''),
            datasets: [{
                label: 'Fatigue Lvl',
                data: Array(20).fill(0),
                borderColor: '#58a6ff',
                backgroundColor: 'rgba(88, 166, 255, 0.1)',
                borderWidth: 3,
                tension: 0.4,
                pointRadius: 0,
                fill: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: { min: 0, max: 30, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { display: false } },
                x: { grid: { display: false } }
            },
            plugins: { legend: { display: false } }
        }
    });
}

function updateUptime() {
    const diff = Math.floor((Date.now() - startTime) / 1000);
    const h = String(Math.floor(diff / 3600)).padStart(2, '0');
    const m = String(Math.floor((diff % 3600) / 60)).padStart(2, '0');
    const s = String(diff % 60).padStart(2, '0');
    document.getElementById('uptime').innerText = `${h}:${m}:${s}`;
}

async function updateDashboard() {
    try {
        const response = await fetch('/status');
        if (!response.ok) return;
        const data = await response.json();

        // 1. Update Core Drowsiness Stats
        document.getElementById('fatigue-score').innerText = data.score;
        const fill = document.getElementById('score-fill');
        const percentage = Math.min(100, (data.score / 25) * 100);
        if (fill) fill.style.width = percentage + '%';

        // 2. Multi-Level Badge Update
        const badge = document.getElementById('fatigue-lvl-badge');
        if (badge) {
            badge.innerText = data.status.toLowerCase();
            badge.className = `level-badge lv${data.level}`;
        }

        // 3. Analytics & Performance
        const perfEl = document.getElementById('driver-perf');
        if (perfEl) {
            perfEl.innerText = data.driver_score + '%';
            if (data.driver_score < 70) perfEl.className = 'badge red';
            else if (data.driver_score < 90) perfEl.className = 'badge orange';
            else perfEl.className = 'badge green';
        }

        const focusStatusEl = document.getElementById('focus-status');
        if (focusStatusEl) {
            focusStatusEl.innerText = data.focus;
            focusStatusEl.className = (data.focus === "FOCUSED") ? "blue-text text-glow" : "red-text blink";
        }

        const alertCountEl = document.getElementById('alert-count');
        if (alertCountEl) alertCountEl.innerText = data.alert_count;

        // 🆘 Update Emergency UI
        if (data.emergency_name) {
            document.getElementById('display-contact-name').innerText = data.emergency_name;
            document.getElementById('display-contact-email').innerText = data.emergency_contact;
        }

        if (data.last_email_time) {
            document.getElementById('last-alert-container').style.display = 'block';
            document.getElementById('last-alert-time').innerText = data.last_email_time;
            document.getElementById('last-alert-reason').innerText = data.last_email_reason;

            const statusBadge = document.getElementById('mail-status-badge');
            if (statusBadge) {
                statusBadge.innerText = data.last_email_status;
                statusBadge.className = `badge ${data.last_email_status === 'SENT' ? 'green' : data.last_email_status === 'FAILED' ? 'red' : 'blue'}`;
            }
        }

        // 4. Sync Night Mode button with server state
        if (typeof data.night_mode !== 'undefined') {
            updateNightModeBtn(data.night_mode);
        }

        // 5. Update Chart if exists
        if (fatigueChart) {
            fatigueChart.data.datasets[0].data.push(data.score);
            fatigueChart.data.datasets[0].data.shift();
            fatigueChart.update('none');
        }

        // 5. Incident Logs & Snapshots
        const historyList = document.getElementById('event-history');
        const rack = document.getElementById('snapshot-rack');

        if (data.history.length > 0) {
            // Filter normal behavior logs
            const behaviorLogs = data.history.filter(h => !h.event.includes("EMAIL"));
            historyList.innerHTML = behaviorLogs.map(item => `
                <div class="event-item">
                    <span class="time">${item.time}</span>
                    <span class="label">${item.event}</span>
                </div>
            `).join('') || '<p class="empty-msg">Awaiting events...</p>';

            // Filter Email specific logs for the Terminal
            const emailLogsList = document.getElementById('email-diagnostic-logs');
            const emailEvents = data.history.filter(h => h.event.includes("EMAIL"));
            if (emailLogsList) {
                emailLogsList.innerHTML = emailEvents.map(item => `
                    <div class="event-item terminal-row">
                        <span class="time">[${item.time}]</span>
                        <span class="label">${item.event}</span>
                    </div>
                `).join('') || '<p class="empty-msg">Awaiting first email event...</p>';
            }

            if (data.history.length > lastHistoryCount) {
                rack.innerHTML = data.history.filter(h => h.snap).map(h => `
                    <div class="snap-item">
                        <img src="/static/snapshots/${h.snap}" alt="Evidence">
                        <span>${h.time}</span>
                    </div>
                 `).join('');
                lastHistoryCount = data.history.length;
            }
        }

    } catch (e) { console.error("Update Error:", e); }
}

// 🆘 Emergency System & Modal Controllers
const testEmailBtn = document.getElementById('test-email-btn');
const testReport = document.getElementById('test-report');
const emergencyModal = document.getElementById('emergency-modal');
const openModalBtn = document.getElementById('open-emergency-btn');
const closeModalBtn = document.getElementById('close-modal-btn');
const saveContactBtn = document.getElementById('save-contact-btn');

// Open/Close
if (openModalBtn) openModalBtn.onclick = () => {
    emergencyModal.style.display = 'flex';
    document.getElementById('input-contact-name').value = document.getElementById('display-contact-name').innerText;
    document.getElementById('input-contact-email').value = document.getElementById('display-contact-email').innerText;
};
if (closeModalBtn) closeModalBtn.onclick = () => emergencyModal.style.display = 'none';

// Save Contact
if (saveContactBtn) {
    saveContactBtn.onclick = async () => {
        const name = document.getElementById('input-contact-name').value;
        const email = document.getElementById('input-contact-email').value;

        saveContactBtn.innerText = "Saving...";
        await fetch('/update_contact', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, email })
        });

        saveContactBtn.innerText = "Save Changes";
        emergencyModal.style.display = 'none';
        updateDashboard();
    };
}

// 🧪 Test Email Connection
if (testEmailBtn) {
    testEmailBtn.onclick = async () => {
        testEmailBtn.disabled = true;
        testEmailBtn.innerText = "⚡ Testing...";
        try {
            const res = await fetch('/test_email');
            const data = await res.json();
            testReport.innerText = data.message;
            testReport.style.color = data.status === 'success' ? '#58a6ff' : '#ff7b72';
        } catch (e) {
            testReport.innerText = "❌ Connection Failed";
        }
        setTimeout(() => {
            testEmailBtn.disabled = false;
            testEmailBtn.innerText = "🧪 Test Connection";
            testReport.innerText = "";
        }, 5000);
    };
}

// 🌙 Night Mode Toggle
async function toggleNightMode() {
    const btn = document.getElementById('night-mode-btn');
    if (btn) btn.disabled = true; // Prevent double-clicks
    try {
        const res = await fetch('/toggle_night_mode', { method: 'POST' });
        const data = await res.json();
        updateNightModeBtn(data.night_mode);
    } catch (e) { console.error('Night mode toggle failed:', e); }
    if (btn) btn.disabled = false;
}

function updateNightModeBtn(isOn) {
    const btn = document.getElementById('night-mode-btn');
    if (!btn) return;
    btn.innerText = isOn ? 'ON' : 'OFF';
    btn.className = isOn ? 'toggle-btn active' : 'toggle-btn inactive';
}

// 🛡️ System is now in Auto-Safety mode (Test mode removed)

initChart();
setInterval(updateDashboard, 500);
setInterval(updateUptime, 1000);
updateDashboard();
