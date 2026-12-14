(function () {
    if (typeof Chart === "undefined") return;

    const prefersReducedMotion =
        typeof window.matchMedia === "function" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function isDarkTheme() {
        return document.documentElement.getAttribute("data-theme") === "dark";
    }

    function currentTickColor() {
        return isDarkTheme() ? "#9aa7b4" : "#52606d";
    }

    function currentGridColor() {
        return isDarkTheme() ? "rgba(148, 163, 184, 0.12)" : "rgba(104, 117, 130, 0.14)";
    }

    function currentSurfaceBorder() {
        return isDarkTheme() ? "#1a2026" : "#ffffff";
    }

    const PALETTE = {
        levels: ["#DF526A", "#DE8146", "#C99D3D", "#4AA88F", "#243F61", "#64748B"],
        reasons: ["#203B64", "#5546E8", "#4AA88F", "#DE8146", "#DF526A", "#64748B"],
        reasonsSoft: [
            "rgba(32, 59, 100, 0.62)",
            "rgba(85, 70, 232, 0.62)",
            "rgba(74, 168, 143, 0.62)",
            "rgba(222, 129, 70, 0.62)",
            "rgba(223, 82, 106, 0.62)",
            "rgba(100, 116, 139, 0.62)"
        ],
        status: ["#64748B", "#C99D3D", "#5546E8", "#203B64"],
        ok: "#4AA88F",
        warn: "#C99D3D",
        crit: "#DF526A",
        teal: "#4AA88F",
        steel: "#203B64",
        slate: "#243F61"
    };

    Chart.defaults.font.family = '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
    Chart.defaults.font.size = 11.5;
    Chart.defaults.color = currentTickColor();
    Chart.defaults.animation = prefersReducedMotion
        ? false
        : {
            duration: 620,
            easing: "easeOutCubic",
            delay(ctx) {
                if (ctx.type === "data" && ctx.mode === "default") {
                    return ctx.dataIndex * 45;
                }
                return 0;
            }
        };

    Chart.defaults.plugins.tooltip.backgroundColor = "rgba(22, 31, 38, 0.95)";
    Chart.defaults.plugins.tooltip.titleColor = "#f1f5f8";
    Chart.defaults.plugins.tooltip.bodyColor = "#d5dde5";
    Chart.defaults.plugins.tooltip.borderColor = "rgba(180, 194, 206, 0.22)";
    Chart.defaults.plugins.tooltip.borderWidth = 1;
    Chart.defaults.plugins.tooltip.padding = 11;
    Chart.defaults.plugins.tooltip.cornerRadius = 7;
    Chart.defaults.plugins.tooltip.usePointStyle = true;
    Chart.defaults.plugins.tooltip.titleFont = { size: 12, weight: "700" };
    Chart.defaults.plugins.tooltip.bodyFont = { size: 11.5, weight: "500" };

    Chart.defaults.plugins.legend.labels.usePointStyle = true;
    Chart.defaults.plugins.legend.labels.pointStyle = "rectRounded";
    Chart.defaults.plugins.legend.labels.boxWidth = 10;
    Chart.defaults.plugins.legend.labels.boxHeight = 10;
    Chart.defaults.plugins.legend.labels.padding = 13;

    const doughnutCenterTextPlugin = {
        id: "centerText",
        afterDraw(chart) {
            if (chart.config.type !== "doughnut") return;
            const cfg = chart.options && chart.options.plugins && chart.options.plugins.centerText;
            if (!cfg || cfg.value === undefined || cfg.value === null) return;

            const meta = chart.getDatasetMeta(0);
            if (!meta || !meta.data || !meta.data.length) return;

            const firstArc = meta.data[0];
            const x = firstArc.x;
            const y = firstArc.y;
            const ctx = chart.ctx;

            ctx.save();
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";

            ctx.fillStyle = cfg.valueColor || (isDarkTheme() ? "#e6eaee" : "#182026");
            ctx.font = '800 21px "JetBrains Mono", Inter, monospace';
            ctx.fillText(String(cfg.value), x, cfg.label ? y - 7 : y);

            if (cfg.label) {
                ctx.fillStyle = cfg.labelColor || currentTickColor();
                ctx.font = "600 10.5px Inter, system-ui, sans-serif";
                ctx.fillText(String(cfg.label).toUpperCase(), x, y + 13);
            }
            ctx.restore();
        }
    };

    const barValueLabelsPlugin = {
        id: "barValueLabels",
        afterDatasetsDraw(chart) {
            if (chart.config.type !== "bar") return;
            const cfg = chart.options && chart.options.plugins && chart.options.plugins.barValueLabels;
            if (!cfg || cfg.enabled === false) return;

            const isHorizontal = chart.options.indexAxis === "y";
            const suffix = cfg.suffix || "";
            const ctx = chart.ctx;

            ctx.save();
            ctx.font = '700 10.5px "JetBrains Mono", Inter, sans-serif';
            const labelColor = cfg.color || (isDarkTheme() ? "#cbd5df" : "#3e4c59");

            chart.data.datasets.forEach((dataset, dsIdx) => {
                const meta = chart.getDatasetMeta(dsIdx);
                if (meta.hidden) return;

                meta.data.forEach((bar, idx) => {
                    const rawVal = dataset.data[idx];
                    if (rawVal === null || rawVal === undefined) return;
                    const text = `${rawVal}${suffix}`;

                    if (isHorizontal) {
                        const maxX = chart.chartArea.right - 30;
                        if (bar.x + 6 > maxX) {
                            ctx.fillStyle = "#ffffff";
                            ctx.textAlign = "right";
                            ctx.textBaseline = "middle";
                            ctx.fillText(text, bar.x - 6, bar.y);
                        } else {
                            ctx.fillStyle = labelColor;
                            ctx.textAlign = "left";
                            ctx.textBaseline = "middle";
                            ctx.fillText(text, bar.x + 6, bar.y);
                        }
                    } else {
                        ctx.fillStyle = labelColor;
                        ctx.textAlign = "center";
                        ctx.textBaseline = "bottom";
                        const ty = Math.max(chart.chartArea.top + 11, bar.y - 4);
                        ctx.fillText(text, bar.x, ty);
                    }
                });
            });
            ctx.restore();
        }
    };

    const thresholdLinePlugin = {
        id: "thresholdLine",
        afterDatasetsDraw(chart) {
            const cfg = chart.options && chart.options.plugins && chart.options.plugins.thresholdLine;
            if (!cfg || cfg.value === undefined || !chart.scales) return;

            const isHorizontal = chart.options.indexAxis === "y";
            const scale = isHorizontal ? chart.scales.x : chart.scales.y;
            if (!scale) return;

            const px = scale.getPixelForValue(cfg.value);
            const area = chart.chartArea;
            if (!area) return;

            const ctx = chart.ctx;
            ctx.save();
            ctx.strokeStyle = cfg.color || PALETTE.crit;
            ctx.lineWidth = 1.5;
            ctx.setLineDash([5, 4]);
            ctx.beginPath();
            if (isHorizontal) {
                if (px < area.left || px > area.right) { ctx.restore(); return; }
                ctx.moveTo(px, area.top);
                ctx.lineTo(px, area.bottom);
            } else {
                if (px < area.top || px > area.bottom) { ctx.restore(); return; }
                ctx.moveTo(area.left, px);
                ctx.lineTo(area.right, px);
            }
            ctx.stroke();

            if (cfg.label) {
                ctx.setLineDash([]);
                ctx.font = "700 10px Inter, system-ui, sans-serif";
                ctx.fillStyle = cfg.color || PALETTE.crit;
                if (isHorizontal) {
                    ctx.textAlign = "right";
                    ctx.fillText(cfg.label, px - 4, area.top + 11);
                } else {
                    ctx.textAlign = "right";
                    ctx.fillText(cfg.label, area.right - 4, px - 4);
                }
            }
            ctx.restore();
        }
    };

    const hoverCrosshairPlugin = {
        id: "hoverCrosshair",
        afterDatasetsDraw(chart) {
            if (chart.config.type !== "line" && chart.config.type !== "bar") return;
            const active = chart.tooltip && chart.tooltip._active;
            if (!active || !active.length || !chart.chartArea) return;

            const el = active[0].element;
            if (!el) return;
            const area = chart.chartArea;
            const isHorizontal = chart.options && chart.options.indexAxis === "y";
            const ctx = chart.ctx;

            ctx.save();
            ctx.strokeStyle = isDarkTheme() ? "rgba(184, 198, 212, 0.22)" : "rgba(31, 78, 84, 0.18)";
            ctx.lineWidth = 1;
            ctx.setLineDash([3, 3]);
            ctx.beginPath();
            if (isHorizontal) {
                ctx.moveTo(area.left, el.y);
                ctx.lineTo(area.right, el.y);
            } else {
                ctx.moveTo(el.x, area.top);
                ctx.lineTo(el.x, area.bottom);
            }
            ctx.stroke();
            ctx.restore();
        }
    };

    Chart.register(doughnutCenterTextPlugin, barValueLabelsPlugin, thresholdLinePlugin, hoverCrosshairPlugin);

    function verticalGradient(context, topColor, bottomColor) {
        const chart = context.chart;
        const chartArea = chart.chartArea;
        if (!chartArea) return topColor;
        const g = chart.ctx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom);
        g.addColorStop(0, topColor);
        g.addColorStop(1, bottomColor);
        return g;
    }

    window.addEventListener("sitre-theme-changed", function () {
        const tick = currentTickColor();
        const grid = currentGridColor();
        const border = currentSurfaceBorder();
        Chart.defaults.color = tick;

        Object.values(Chart.instances || {}).forEach(ch => {
            if (!ch || !ch.options) return;
            if (ch.options.scales) {
                Object.values(ch.options.scales).forEach(sc => {
                    if (sc.ticks) sc.ticks.color = tick;
                    if (sc.grid && sc.grid.display !== false) sc.grid.color = grid;
                    if (sc.angleLines) sc.angleLines.color = grid;
                    if (sc.pointLabels) sc.pointLabels.color = tick;
                });
            }
            if (ch.options.plugins && ch.options.plugins.legend && ch.options.plugins.legend.labels) {
                ch.options.plugins.legend.labels.color = tick;
            }
            if (ch.config.type === "doughnut" || ch.config.type === "polarArea") {
                (ch.data.datasets || []).forEach(ds => { ds.borderColor = border; });
            }
            ch.update("none");
        });
    });

    window.SitreCharts = {
        PALETTE: PALETTE,
        get tickColor() { return currentTickColor(); },
        get gridColor() { return currentGridColor(); },
        get surfaceBorder() { return currentSurfaceBorder(); },
        verticalGradient: verticalGradient
    };
})();
