document.addEventListener("DOMContentLoaded", function () {
    const clockDisplay = document.getElementById("clock-display");
    const statusBadge = document.getElementById("socket-status");
    const queueContainer = document.getElementById("queue-container");
    const alertsContainer = document.getElementById("alerts-container");
    let boardLevelsChart = null;
    let boardStatusChart = null;
    let boardLevelsMode = "bar";
    let boardStatusMode = "doughnut";
    let latestQueueItems = Array.isArray(window.INITIAL_BOARD_QUEUE) ? window.INITIAL_BOARD_QUEUE : [];

    function markCtrlBtn(btn) {
        if (!btn || !btn.parentElement) return;
        btn.parentElement.querySelectorAll(".chart-ctrl-btn").forEach(b => b.classList.remove("is-active"));
        btn.classList.add("is-active");
    }

    window.setBoardLevelsChartMode = function (mode, btn) {
        boardLevelsMode = mode;
        markCtrlBtn(btn);
        if (boardLevelsChart) { boardLevelsChart.destroy(); boardLevelsChart = null; }
        updateBoardCharts(latestQueueItems);
    };

    window.setBoardStatusChartMode = function (mode, btn) {
        boardStatusMode = mode;
        markCtrlBtn(btn);
        if (boardStatusChart) { boardStatusChart.destroy(); boardStatusChart = null; }
        updateBoardCharts(latestQueueItems);
    };

    function updateBoardCharts(items) {
        latestQueueItems = items || [];
        if (typeof Chart === "undefined") return;
        const lvlCounts = [0, 0, 0, 0, 0, 0]; // 1..5 + Sin triaje
        const statusMap = {
            waiting_triage: 0,
            triaged: 0,
            in_care: 0,
            observation: 0
        };
        (items || []).forEach(it => {
            if (it.current_level >= 1 && it.current_level <= 5) {
                lvlCounts[it.current_level - 1] += 1;
            } else {
                lvlCounts[5] += 1;
            }
            if (Object.prototype.hasOwnProperty.call(statusMap, it.status)) {
                statusMap[it.status] += 1;
            }
        });

        const P = (window.SitreCharts && SitreCharts.PALETTE) || {};
        const tickColor = (window.SitreCharts && SitreCharts.tickColor) || "#52606d";
        const gridColor = (window.SitreCharts && SitreCharts.gridColor) || "rgba(104, 117, 130, 0.14)";
        const borderCol = (window.SitreCharts && SitreCharts.surfaceBorder) || "#ffffff";
        const totalActive = (items || []).length;
        const lvlColors = P.levels || ["#9e2a2b", "#b5542c", "#9a7220", "#2d6a4f", "#2c5270", "#687582"];

        const lvlCanvas = document.getElementById("boardLevelsChart");
        if (lvlCanvas) {
            if (boardLevelsChart) {
                boardLevelsChart.data.datasets[0].data = lvlCounts;
                if (boardLevelsChart.options.plugins.centerText) {
                    boardLevelsChart.options.plugins.centerText.value = totalActive;
                }
                boardLevelsChart.update();
            } else {
                const isBar = boardLevelsMode === "bar";
                boardLevelsChart = new Chart(lvlCanvas, {
                    type: boardLevelsMode,
                    data: {
                        labels: ["Nivel 1", "Nivel 2", "Nivel 3", "Nivel 4", "Nivel 5", "Sin Triaje"],
                        datasets: [{
                            label: "Pacientes",
                            data: lvlCounts,
                            backgroundColor: lvlColors,
                            borderWidth: isBar ? 0 : 2,
                            borderColor: borderCol,
                            borderRadius: isBar ? 6 : 4,
                            barPercentage: 0.62,
                            hoverOffset: isBar ? 0 : 7
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        cutout: isBar ? undefined : "64%",
                        layout: isBar ? { padding: { top: 18 } } : {},
                        onClick(evt, elements) {
                            if (!elements || !elements.length || typeof window.filterBoardByLevel !== "function") return;
                            const idx = elements[0].index;
                            const key = idx < 5 ? String(idx + 1) : "waiting";
                            const kpiIds = ["acuity-kpi-l1", "acuity-kpi-l2", "acuity-kpi-l3", "acuity-kpi-l4", "acuity-kpi-l5", "acuity-kpi-wait"];
                            const kpiEl = document.querySelector("." + kpiIds[idx]);
                            window.filterBoardByLevel(key, kpiEl);
                        },
                        scales: isBar ? {
                            x: { ticks: { color: tickColor, font: { size: 10.5, weight: "600" } }, grid: { display: false } },
                            y: { beginAtZero: true, ticks: { color: tickColor, precision: 0 }, grid: { color: gridColor } }
                        } : {},
                        plugins: {
                            centerText: isBar ? false : { value: totalActive, label: "En Cola" },
                            legend: { display: !isBar, position: "bottom", labels: { color: tickColor, font: { size: 10.5, weight: "600" } } },
                            barValueLabels: { enabled: isBar, suffix: "" }
                        }
                    }
                });
            }
        }

        const stCanvas = document.getElementById("boardStatusChart");
        const stValues = [
            statusMap.waiting_triage,
            statusMap.triaged,
            statusMap.in_care,
            statusMap.observation
        ];
        const stColors = P.status || ["#687582", "#9a7220", "#1f4e54", "#435060"];
        if (stCanvas) {
            if (boardStatusChart) {
                boardStatusChart.data.datasets[0].data = stValues;
                if (boardStatusChart.options.plugins.centerText) {
                    boardStatusChart.options.plugins.centerText = { value: totalActive, label: "Activos" };
                }
                boardStatusChart.update();
            } else {
                const isStBar = boardStatusMode === "bar";
                boardStatusChart = new Chart(stCanvas, {
                    type: boardStatusMode,
                    data: {
                        labels: ["Espera Triaje", "Clasificado", "En Atención", "Observación"],
                        datasets: [{
                            label: "Pacientes",
                            data: stValues,
                            backgroundColor: stColors,
                            borderWidth: isStBar ? 0 : 2,
                            borderColor: borderCol,
                            borderRadius: isStBar ? 6 : 4,
                            barPercentage: 0.58,
                            hoverOffset: isStBar ? 0 : 7
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        cutout: isStBar ? undefined : "64%",
                        layout: isStBar ? { padding: { top: 18 } } : {},
                        scales: isStBar ? {
                            x: { ticks: { color: tickColor, font: { size: 10.5, weight: "600" } }, grid: { display: false } },
                            y: { beginAtZero: true, ticks: { color: tickColor, precision: 0 }, grid: { color: gridColor } }
                        } : {},
                        plugins: {
                            centerText: isStBar ? false : { value: totalActive, label: "Activos" },
                            barValueLabels: { enabled: isStBar, suffix: "" },
                            legend: { display: !isStBar, position: "bottom", labels: { color: tickColor, font: { size: 10.5, weight: "600" } } }
                        }
                    }
                });
            }
        }
    }

    function updateAcuityStrip(items) {
        const counts = { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0, wait: 0 };
        (items || []).forEach(it => {
            if (it.current_level >= 1 && it.current_level <= 5) {
                counts[it.current_level] += 1;
            } else {
                counts.wait += 1;
            }
        });
        [1, 2, 3, 4, 5].forEach(lvl => {
            const el = document.getElementById("acuity-count-" + lvl);
            if (el) el.textContent = counts[lvl];
        });
        const waitEl = document.getElementById("acuity-count-wait");
        if (waitEl) waitEl.textContent = counts.wait;
    }

    if (Array.isArray(window.INITIAL_BOARD_QUEUE)) {
        updateBoardCharts(window.INITIAL_BOARD_QUEUE);
        updateAcuityStrip(window.INITIAL_BOARD_QUEUE);
    }

    function updateClock() {
        const now = new Date();
        if (clockDisplay) {
            clockDisplay.textContent = now.toLocaleTimeString("es-BO", { hour12: false });
        }
    }
    setInterval(updateClock, 1000);
    updateClock();

    let socket = null;
    try {
        socket = io({ reconnectionDelay: 1000, reconnectionDelayMax: 5000 });

        socket.on("connect", function () {
            if (statusBadge) {
                statusBadge.textContent = "CONEXION TIEMPO REAL: ACTIVA";
                statusBadge.classList.remove("disconnected");
            }
            socket.emit("join", { room: "emergency_board" });
        });

        socket.on("disconnect", function () {
            if (statusBadge) {
                statusBadge.textContent = "CONEXION: RECONECTANDO...";
                statusBadge.classList.add("disconnected");
            }
        });

        socket.on("case_admitted", function () {
            reloadQueue();
        });

        socket.on("case_triaged", function () {
            reloadQueue();
        });

        socket.on("vital_updated", function () {
            reloadQueue();
        });

        socket.on("new_alert", function (alertData) {
            appendAlert(alertData);
            reloadQueue();
        });

        socket.on("alert_resolved", function (data) {
            const el = document.getElementById("alert-banner-" + data.alert_id);
            if (el) el.remove();
        });

    } catch (e) {
        if (statusBadge) {
            statusBadge.textContent = "MODO SONDEO PERIODICO";
            statusBadge.classList.add("disconnected");
        }
    }

    setInterval(reloadQueue, 10000);

    function reloadQueue() {
        fetch("/board/api/queue", { headers: { "Accept": "application/json" } })
            .then(res => res.json())
            .then(data => {
                if (data.status === "success" && queueContainer) {
                    renderQueue(data.queue);
                }
            })
            .catch(() => {});
    }

    function renderQueue(items) {
        updateBoardCharts(items);
        updateAcuityStrip(items);
        queueContainer.innerHTML = "";
        items.forEach(item => {
            const levelClass = item.current_level ? `card-level-${item.current_level}` : "card-waiting";
            const triageClass = item.current_level ? `triage-level-${item.current_level}` : "triage-level-none";
            const pctRaw = item.target_minutes ? (item.elapsed_minutes / item.target_minutes) * 100 : (item.elapsed_minutes > 0 ? 100 : 0);
            const pctCapped = Math.min(100, Math.max(0, Math.round(pctRaw)));
            const barClass = item.is_wait_exceeded ? "is-exceeded" : (pctCapped >= 75 ? "is-warn" : "");

            const card = document.createElement("div");
            card.className = `patient-card ${levelClass} ${item.is_wait_exceeded ? "is-exceeded-card" : ""}`;
            card.id = `card-${item.id}`;
            card.dataset.level = item.current_level || 0;

            const exceededBadge = item.is_wait_exceeded
                ? `<span class="badge-exceeded">EXCEDIDA</span>`
                : "";

            card.innerHTML = `
                <div class="card-header-line">
                    <span class="card-case-num">${item.case_number}</span>
                    <span class="triage-badge ${triageClass}">
                        <span class="triage-dot" aria-hidden="true"></span>
                        ${item.level_label_es}
                    </span>
                </div>
                <div>
                    <div class="card-patient-name">${item.patient_name}</div>
                    <div class="card-info-row">
                        <span>${item.patient_age} años (${item.patient_gender})</span>
                        <span class="mono-num">Ingreso ${item.arrived_time_str}</span>
                    </div>
                </div>
                <div class="card-routing-chips">
                    <span class="routing-chip">${item.assigned_specialty || 'Urgencias Generales'}</span>
                    <span class="routing-chip">Área: ${item.destination_area_code || '--'}</span>
                </div>
                <div class="wait-progress-wrap">
                    <div class="card-info-row" style="margin-bottom: 4px;">
                        <span class="mono-num" style="font-size: 0.78rem;">Espera: <strong>${item.elapsed_minutes}m</strong> / Obj: ${item.target_minutes}m</span>
                        ${exceededBadge}
                    </div>
                    <div class="wait-progress-bar" aria-hidden="true">
                        <div class="wait-progress-fill ${barClass}" style="width: ${pctCapped}%;"></div>
                    </div>
                </div>
                <div class="card-footer-line">
                    <span class="status-pill status-${item.status}">${item.status_label_es}</span>
                    <a href="/admission/case/${item.id}" class="btn btn-primary" style="font-size: 0.79rem; padding: 5px 12px; min-height: 32px;">Gestionar →</a>
                </div>
            `;
            queueContainer.appendChild(card);
        });
        if (typeof window.applyActiveBoardFilter === "function") {
            window.applyActiveBoardFilter();
        }
    }

    function appendAlert(alert) {
        if (!alertsContainer) return;
        const banner = document.createElement("div");
        banner.className = "alert-banner-item";
        banner.id = `alert-banner-${alert.id}`;
        banner.innerHTML = `
            <div>
                <strong>${alert.severity.toUpperCase()} - ${alert.alert_type_label_es}:</strong>
                ${alert.message_es} (Caso: ${alert.case_number || 'General'})
            </div>
            <button onclick="resolveAlert(${alert.id})" class="btn btn-secondary" style="font-size: 0.8rem; padding: 4px 8px; min-height: 30px;">Reconocer</button>
        `;
        alertsContainer.prepend(banner);
    }

    window.resolveAlert = function (alertId) {
        fetch(`/board/api/acknowledge-alert/${alertId}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" }
        })
        .then(res => res.json())
        .then(data => {
            if (data.status === "success") {
                const el = document.getElementById("alert-banner-" + alertId);
                if (el) el.remove();
            }
        });
    };
});

