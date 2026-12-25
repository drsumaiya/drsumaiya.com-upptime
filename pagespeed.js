/**
 * PageSpeed Insights & Core Web Vitals Dashboard
 * Version 1.1.0 - Dynamically mounted before footer
 */
(function () {
  const SITES = [
    {
      name: "DrSumaiya.com",
      slug: "dr-sumaiya-com",
      url: "https://drsumaiya.com/"
    },
    {
      name: "IQS",
      slug: "iqs",
      url: "https://iqs.org.in/"
    },
    {
      name: "IQS - Hifz Focus",
      slug: "iqs-hifz",
      url: "https://hifz.iqs.org.in/"
    },
    {
      name: "Crecomy",
      slug: "crecomy",
      url: "https://crecomy.com/"
    },
    {
      name: "DrSumaiya - App",
      slug: "drsumaiya-app",
      url: "https://app.drsumaiya.com/"
    }
  ];

  let currentSiteIndex = 0;
  let currentStrategy = "mobile"; // 'mobile' | 'desktop'
  let currentMetric = "performance"; // 'performance' | 'fcp' | 'lcp' | 'cls'
  const siteData = {};
  const siteHistory = {};
  let sentinelData = null;
  let popularityData = null;
  let currentPopularitySiteIndex = 0;
  let uxHealthData = null;
  let uxAnomaliesData = null;

  const METRIC_CONFIG = {
    performance: {
      name: "Performance Score",
      unit: "/ 100",
      yMax: 100,
      yMin: 0,
      formatVal: v => Math.round(v),
      getScoreClass: v => (v >= 90 ? "score-good" : v >= 50 ? "score-average" : "score-poor")
    },
    fcp: {
      name: "First Contentful Paint (FCP)",
      unit: "s",
      formatVal: v => (v !== null ? v.toFixed(1) + " s" : "N/A"),
      getScoreClass: v => (v <= 1.8 ? "score-good" : v <= 3.0 ? "score-average" : "score-poor")
    },
    lcp: {
      name: "Largest Contentful Paint (LCP)",
      unit: "s",
      formatVal: v => (v !== null ? v.toFixed(1) + " s" : "N/A"),
      getScoreClass: v => (v <= 2.5 ? "score-good" : v <= 4.0 ? "score-average" : "score-poor")
    },
    cls: {
      name: "Cumulative Layout Shift (CLS)",
      unit: "",
      formatVal: v => (v !== null ? v.toFixed(3) : "N/A"),
      getScoreClass: v => (v <= 0.1 ? "score-good" : v <= 0.25 ? "score-average" : "score-poor")
    }
  };

  function getScoreClass(score) {
    if (score >= 90) return "score-good";
    if (score >= 50) return "score-average";
    return "score-poor";
  }

  function getCircleOffset(score) {
    const radius = 40;
    const circumference = 2 * Math.PI * radius;
    const validScore = Math.max(0, Math.min(100, score || 0));
    return circumference - (validScore / 100) * circumference;
  }

  function parseMetricNumber(strategyObj, metricKey) {
    if (!strategyObj) return null;
    if (metricKey === "performance") {
      const p = strategyObj.performance;
      return typeof p === "number" && p > 0 ? p : null;
    }
    const vitals = strategyObj.coreWebVitals || {};
    if (metricKey === "fcp") {
      const val = vitals.firstContentfulPaint;
      if (!val || val === "N/A") return null;
      if (typeof val === "string" && val.includes("ms")) {
        return parseFloat(val.replace(/,/g, "")) / 1000;
      }
      return parseFloat(val) || null;
    }
    if (metricKey === "lcp") {
      const val = vitals.largestContentfulPaint;
      if (!val || val === "N/A") return null;
      if (typeof val === "string" && val.includes("ms")) {
        return parseFloat(val.replace(/,/g, "")) / 1000;
      }
      return parseFloat(val) || null;
    }
    if (metricKey === "cls") {
      const val = vitals.cumulativeLayoutShift;
      if (!val || val === "N/A") return null;
      const parsed = parseFloat(val);
      return !isNaN(parsed) ? parsed : null;
    }
    return null;
  }

  async function fetchSiteData(site) {
    const rawUrl = `https://raw.githubusercontent.com/drsumaiya/drsumaiya.com-upptime/master/pagespeed/${site.slug}/latest.json`;
    try {
      const res = await fetch(rawUrl, { cache: "no-store" });
      if (!res.ok) throw new Error("Fetch failed");
      const data = await res.json();
      siteData[site.slug] = data;
    } catch (e) {
      console.warn(`Could not fetch live PageSpeed data for ${site.name}:`, e);
      siteData[site.slug] = {
        name: site.name,
        url: site.url,
        timestamp: new Date().toISOString(),
        mobile: {
          performance: 0,
          accessibility: 0,
          bestPractices: 0,
          seo: 0,
          coreWebVitals: {
            firstContentfulPaint: "Pending audit",
            largestContentfulPaint: "Pending audit",
            totalBlockingTime: "Pending audit",
            cumulativeLayoutShift: "Pending audit",
            speedIndex: "Pending audit"
          }
        },
        desktop: {
          performance: 0,
          accessibility: 0,
          bestPractices: 0,
          seo: 0,
          coreWebVitals: {
            firstContentfulPaint: "Pending audit",
            largestContentfulPaint: "Pending audit",
            totalBlockingTime: "Pending audit",
            cumulativeLayoutShift: "Pending audit",
            speedIndex: "Pending audit"
          }
        }
      };
    }
  }

  async function fetchSiteHistory(site) {
    const rawUrl = `https://raw.githubusercontent.com/drsumaiya/drsumaiya.com-upptime/master/pagespeed/history/${site.slug}.jsonl`;
    try {
      const res = await fetch(rawUrl, { cache: "no-store" });
      if (!res.ok) throw new Error("Fetch history failed");
      const text = await res.text();
      const lines = text.trim().split("\n").filter(Boolean);
      const records = [];
      for (const line of lines) {
        try {
          const item = JSON.parse(line);
          const mPerf = item.mobile?.performance ?? 0;
          const dPerf = item.desktop?.performance ?? 0;
          // Keep records that are not total failures
          if (mPerf > 0 || dPerf > 0) {
            records.push(item);
          }
        } catch (err) {}
      }
      siteHistory[site.slug] = records;
    } catch (e) {
      console.warn(`Could not fetch history for ${site.name}:`, e);
      siteHistory[site.slug] = [];
    }
  }

  async function fetchSentinelData() {
    const rawUrl = "https://raw.githubusercontent.com/drsumaiya/drsumaiya.com-upptime/master/links/latest.json";
    try {
      const res = await fetch(rawUrl, { cache: "no-store" });
      if (!res.ok) throw new Error("Fetch failed");
      sentinelData = await res.json();
    } catch (e) {
      console.warn("Could not fetch Broken Link Sentinel data:", e);
      sentinelData = null;
    }
  }

  async function fetchPopularityData() {
    const rawUrl = "https://raw.githubusercontent.com/drsumaiya/drsumaiya.com-upptime/master/popularity/latest.json";
    try {
      const res = await fetch(rawUrl, { cache: "no-store" });
      if (!res.ok) throw new Error("Fetch failed");
      popularityData = await res.json();
    } catch (e) {
      console.warn("Could not fetch page views popularity data:", e);
      popularityData = null;
    }
  }

  async function fetchUxHealthData() {
    const base = "https://raw.githubusercontent.com/drsumaiya/drsumaiya.com-upptime/master/clarity";
    try {
      const [latestRes, anomaliesRes] = await Promise.all([
        fetch(`${base}/latest.json`, { cache: "no-store" }),
        fetch(`${base}/anomalies.json`, { cache: "no-store" })
      ]);
      uxHealthData = latestRes.ok ? await latestRes.json() : null;
      uxAnomaliesData = anomaliesRes.ok ? await anomaliesRes.json() : null;
    } catch (e) {
      console.warn("Could not fetch Clarity UX health data:", e);
      uxHealthData = null;
      uxAnomaliesData = null;
    }
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderGauge(label, score) {
    const radius = 40;
    const circumference = (2 * Math.PI * radius).toFixed(1);
    const offset = getCircleOffset(score).toFixed(1);
    const scoreClass = getScoreClass(score);

    return `
      <div class="psi-gauge-card">
        <div class="psi-gauge-svg-wrapper">
          <svg class="psi-gauge-svg" viewBox="0 0 100 100">
            <circle class="psi-gauge-bg" cx="50" cy="50" r="${radius}"></circle>
            <circle class="psi-gauge-meter ${scoreClass}" cx="50" cy="50" r="${radius}"
              stroke-dasharray="${circumference}" stroke-dashoffset="${offset}"></circle>
          </svg>
          <span class="psi-gauge-score ${scoreClass}">${score || 0}</span>
        </div>
        <div class="psi-gauge-label">${label}</div>
      </div>
    `;
  }

  function generateSmoothPath(points) {
    if (points.length === 0) return "";
    if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;
    if (points.length === 2) return `M ${points[0].x} ${points[0].y} L ${points[1].x} ${points[1].y}`;

    let d = `M ${points[0].x.toFixed(1)} ${points[0].y.toFixed(1)}`;
    for (let i = 0; i < points.length - 1; i++) {
      const p0 = points[Math.max(i - 1, 0)];
      const p1 = points[i];
      const p2 = points[i + 1];
      const p3 = points[Math.min(i + 2, points.length - 1)];

      const cp1x = p1.x + (p2.x - p0.x) / 6;
      const cp1y = p1.y + (p2.y - p0.y) / 6;
      const cp2x = p2.x - (p3.x - p1.x) / 6;
      const cp2y = p2.y - (p3.y - p1.y) / 6;

      d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
    }
    return d;
  }

  function renderTrendChart(slug, strategy, metricKey) {
    const rawHistory = siteHistory[slug] || [];
    const cfg = METRIC_CONFIG[metricKey] || METRIC_CONFIG.performance;

    // Filter points for active strategy & metric
    const dataPoints = [];
    rawHistory.forEach(item => {
      const stratObj = item[strategy];
      const val = parseMetricNumber(stratObj, metricKey);
      if (val !== null) {
        dataPoints.push({
          date: new Date(item.timestamp),
          value: val,
          raw: stratObj,
          item: item
        });
      }
    });

    // Also include latest.json point if not already in history
    const latestSite = siteData[slug];
    if (latestSite && latestSite[strategy]) {
      const latestVal = parseMetricNumber(latestSite[strategy], metricKey);
      if (latestVal !== null) {
        const latestDate = new Date(latestSite.timestamp);
        const exists = dataPoints.some(
          p => Math.abs(p.date.getTime() - latestDate.getTime()) < 60000
        );
        if (!exists) {
          dataPoints.push({
            date: latestDate,
            value: latestVal,
            raw: latestSite[strategy],
            item: latestSite
          });
        }
      }
    }

    // Sort chronologically
    dataPoints.sort((a, b) => a.date - b.date);

    if (dataPoints.length === 0) {
      return `
        <div class="psi-chart-empty">
          <div class="psi-chart-empty-icon">📈</div>
          <div class="psi-chart-empty-title">Accumulating Daily Trend Data</div>
          <div class="psi-chart-empty-desc">
            Automated Lighthouse audits run daily at 06:00 UTC. Historical tracking curves will appear after scheduled audits run.
          </div>
        </div>
      `;
    }

    // Compute stats
    const values = dataPoints.map(p => p.value);
    const currentVal = values[values.length - 1];
    const minVal = Math.min(...values);
    const maxVal = Math.max(...values);
    const avgVal = values.reduce((sum, v) => sum + v, 0) / values.length;

    let trendDiff = 0;
    let trendIcon = "▬";
    let trendClass = "trend-flat";
    if (values.length >= 2) {
      trendDiff = currentVal - values[0];
      if (metricKey === "performance") {
        if (trendDiff > 0) {
          trendIcon = "▲ +" + Math.round(trendDiff);
          trendClass = "trend-up";
        } else if (trendDiff < 0) {
          trendIcon = "▼ " + Math.round(trendDiff);
          trendClass = "trend-down";
        } else {
          trendIcon = "▬ Steady";
        }
      } else {
        // For LCP/CLS, lower is better!
        if (trendDiff < 0) {
          trendIcon = "▲ " + trendDiff.toFixed(2) + " (faster)";
          trendClass = "trend-up";
        } else if (trendDiff > 0) {
          trendIcon = "▼ +" + trendDiff.toFixed(2) + " (slower)";
          trendClass = "trend-down";
        } else {
          trendIcon = "▬ Steady";
        }
      }
    }

    // SVG Chart Geometry
    const svgWidth = 740;
    const svgHeight = 220;
    const pad = { top: 25, right: 30, bottom: 40, left: 45 };
    const chartW = svgWidth - pad.left - pad.right;
    const chartH = svgHeight - pad.top - pad.bottom;

    let yMin = cfg.yMin !== undefined ? cfg.yMin : 0;
    let yMax = cfg.yMax !== undefined ? cfg.yMax : Math.max(1, maxVal * 1.25);
    if (yMax <= yMin) yMax = yMin + 10;

    const points = dataPoints.map((p, idx) => {
      const x =
        dataPoints.length === 1
          ? pad.left + chartW / 2
          : pad.left + (idx / (dataPoints.length - 1)) * chartW;
      const normalizedY = Math.max(0, Math.min(1, (p.value - yMin) / (yMax - yMin)));
      const y = pad.top + chartH - normalizedY * chartH;
      return { x, y, ...p };
    });

    const linePath = generateSmoothPath(points);
    const areaPath =
      points.length > 1
        ? `${linePath} L ${points[points.length - 1].x} ${pad.top + chartH} L ${points[0].x} ${pad.top + chartH} Z`
        : "";

    // Grid ticks (4 steps)
    const ticks = [];
    const numTicks = 4;
    for (let i = 0; i <= numTicks; i++) {
      const val = yMin + (i / numTicks) * (yMax - yMin);
      const y = pad.top + chartH - (i / numTicks) * chartH;
      ticks.push({ y, val });
    }

    return `
      <div class="psi-chart-stats">
        <div class="psi-stat-pill">
          <span class="psi-stat-label">Current:</span>
          <strong class="psi-stat-val ${cfg.getScoreClass(currentVal)}">${cfg.formatVal(currentVal)}</strong>
        </div>
        <div class="psi-stat-pill">
          <span class="psi-stat-label">Average:</span>
          <strong class="psi-stat-val">${cfg.formatVal(avgVal)}</strong>
        </div>
        <div class="psi-stat-pill">
          <span class="psi-stat-label">Best:</span>
          <strong class="psi-stat-val ${cfg.getScoreClass(metricKey === 'performance' ? maxVal : minVal)}">${cfg.formatVal(metricKey === 'performance' ? maxVal : minVal)}</strong>
        </div>
        <div class="psi-stat-pill">
          <span class="psi-stat-label">Trend:</span>
          <strong class="psi-stat-val ${trendClass}">${trendIcon}</strong>
        </div>
      </div>

      <div class="psi-chart-svg-wrapper">
        <svg class="psi-trend-svg" viewBox="0 0 ${svgWidth} ${svgHeight}" preserveAspectRatio="none">
          <defs>
            <linearGradient id="psiChartGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="var(--psi-accent)" stop-opacity="0.35"/>
              <stop offset="100%" stop-color="var(--psi-accent)" stop-opacity="0.01"/>
            </linearGradient>
          </defs>

          <!-- Grid lines & Y-axis labels -->
          ${ticks.map(t => `
            <line class="psi-chart-grid" x1="${pad.left}" y1="${t.y}" x2="${pad.left + chartW}" y2="${t.y}"></line>
            <text class="psi-chart-axis-label" x="${pad.left - 8}" y="${t.y + 4}" text-anchor="end">
              ${metricKey === "performance" ? Math.round(t.val) : t.val.toFixed(1)}
            </text>
          `).join("")}

          <!-- Underfill Area -->
          ${areaPath ? `<path class="psi-chart-area" d="${areaPath}" fill="url(#psiChartGrad)"></path>` : ""}

          <!-- Main Curve -->
          <path class="psi-chart-line" d="${linePath}"></path>

          <!-- Interactive Points -->
          ${points.map((p, idx) => `
            <g class="psi-chart-point-group"
               data-point-date="${p.date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}"
               data-point-time="${p.date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}"
               data-point-val="${cfg.formatVal(p.value)}"
               data-point-perf="${p.raw.performance || 'N/A'}"
               data-point-lcp="${p.raw.coreWebVitals?.largestContentfulPaint || 'N/A'}"
               data-point-fcp="${p.raw.coreWebVitals?.firstContentfulPaint || 'N/A'}"
               data-point-cls="${p.raw.coreWebVitals?.cumulativeLayoutShift || 'N/A'}">
              <circle class="psi-chart-dot-ring" cx="${p.x}" cy="${p.y}" r="8"></circle>
              <circle class="psi-chart-dot" cx="${p.x}" cy="${p.y}" r="4.5"></circle>
            </g>
          `).join("")}

          <!-- X-Axis Dates -->
          ${points.map((p, idx) => {
            // Show every point if <= 6 points, otherwise step
            const step = Math.ceil(points.length / 6);
            if (idx % step !== 0 && idx !== points.length - 1) return "";
            const dateStr = p.date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
            return `
              <text class="psi-chart-date-label" x="${p.x}" y="${pad.top + chartH + 20}" text-anchor="middle">
                ${dateStr}
              </text>
            `;
          }).join("")}
        </svg>

        <!-- Floating Interactive Tooltip -->
        <div id="psi-chart-tooltip" class="psi-chart-tooltip" style="display: none;"></div>
      </div>
    `;
  }

  function renderDashboard() {
    const container = ensureContainer();
    if (!container) return;

    const currentSite = SITES[currentSiteIndex];
    const data = siteData[currentSite.slug] || {};
    const strategyData = data[currentStrategy] || {
      performance: 0,
      accessibility: 0,
      bestPractices: 0,
      seo: 0,
      coreWebVitals: {}
    };

    const vitals = strategyData.coreWebVitals || {};
    const dateFormatted = data.timestamp ? new Date(data.timestamp).toLocaleString() : "Recently";
    const livePsiUrl = `https://pagespeed.web.dev/analysis?url=${encodeURIComponent(currentSite.url)}`;

    container.innerHTML = `
      <section id="pagespeed-section" class="psi-dashboard-wrapper">
        <div class="psi-header">
          <h2 class="psi-title">
            <span>⚡</span> PageSpeed Insights & Web Vitals
          </h2>
          <p class="psi-subtitle">
            Automated Google Lighthouse and Core Web Vitals performance benchmarks
          </p>
        </div>

        <div class="psi-controls">
          <div class="psi-tabs" role="tablist">
            ${SITES.map((site, idx) => `
              <button class="psi-tab-btn ${idx === currentSiteIndex ? 'active' : ''}" data-site-idx="${idx}">
                ${site.name}
              </button>
            `).join('')}
          </div>

          <div class="psi-strategy-toggle">
            <button class="psi-tab-btn ${currentStrategy === 'mobile' ? 'active' : ''}" data-strategy="mobile">
              📱 Mobile
            </button>
            <button class="psi-tab-btn ${currentStrategy === 'desktop' ? 'active' : ''}" data-strategy="desktop">
              🖥️ Desktop
            </button>
          </div>
        </div>

        <div class="psi-meta-bar">
          <span>🕒 Last Audited: <strong>${dateFormatted}</strong></span>
          <a href="${livePsiUrl}" target="_blank" rel="noopener noreferrer" class="psi-live-link">
            Run Live on PageSpeed.web.dev ↗
          </a>
        </div>

        <div class="psi-scores-grid">
          ${renderGauge("Performance", strategyData.performance)}
          ${renderGauge("Accessibility", strategyData.accessibility)}
          ${renderGauge("Best Practices", strategyData.bestPractices)}
          ${renderGauge("SEO", strategyData.seo)}
        </div>

        <!-- Historical Performance Trend Section -->
        <div class="psi-history-section">
          <div class="psi-history-header">
            <div>
              <h3 class="psi-history-title">📈 Performance Trend & Trajectory</h3>
              <p class="psi-history-subtitle">Historical daily Lighthouse and Core Web Vitals progression</p>
            </div>

            <!-- Metric Selector Tabs -->
            <div class="psi-metric-tabs">
              <button class="psi-metric-btn ${currentMetric === 'performance' ? 'active' : ''}" data-metric="performance">
                ⚡ Score
              </button>
              <button class="psi-metric-btn ${currentMetric === 'lcp' ? 'active' : ''}" data-metric="lcp">
                ⏱️ LCP
              </button>
              <button class="psi-metric-btn ${currentMetric === 'cls' ? 'active' : ''}" data-metric="cls">
                📐 CLS
              </button>
              <button class="psi-metric-btn ${currentMetric === 'fcp' ? 'active' : ''}" data-metric="fcp">
                🎨 FCP
              </button>
            </div>
          </div>

          <div class="psi-chart-container">
            ${renderTrendChart(currentSite.slug, currentStrategy, currentMetric)}
          </div>
        </div>

        <div class="psi-vitals-section">
          <div class="psi-vitals-header">
            <h3 class="psi-vitals-title">Core Web Vitals & Metrics</h3>
            <div class="psi-legend">
              <div class="psi-legend-item"><span class="psi-legend-dot dot-good"></span> 90-100 (Good)</div>
              <div class="psi-legend-item"><span class="psi-legend-dot dot-average"></span> 50-89 (Average)</div>
              <div class="psi-legend-item"><span class="psi-legend-dot dot-poor"></span> 0-49 (Poor)</div>
            </div>
          </div>

          <div class="psi-vitals-grid">
            <div class="psi-vital-card">
              <div class="psi-vital-metric">First Contentful Paint</div>
              <div class="psi-vital-value">${vitals.firstContentfulPaint || 'N/A'}</div>
              <div class="psi-vital-desc">Time until the first text or image is painted</div>
            </div>
            <div class="psi-vital-card">
              <div class="psi-vital-metric">Largest Contentful Paint</div>
              <div class="psi-vital-value">${vitals.largestContentfulPaint || 'N/A'}</div>
              <div class="psi-vital-desc">Time when the main content has likely loaded</div>
            </div>
            <div class="psi-vital-card">
              <div class="psi-vital-metric">Total Blocking Time</div>
              <div class="psi-vital-value">${vitals.totalBlockingTime || 'N/A'}</div>
              <div class="psi-vital-desc">Sum of periods blocking user input</div>
            </div>
            <div class="psi-vital-card">
              <div class="psi-vital-metric">Cumulative Layout Shift</div>
              <div class="psi-vital-value">${vitals.cumulativeLayoutShift || 'N/A'}</div>
              <div class="psi-vital-desc">Visual stability of page elements</div>
            </div>
            <div class="psi-vital-card">
              <div class="psi-vital-metric">Speed Index</div>
              <div class="psi-vital-value">${vitals.speedIndex || 'N/A'}</div>
              <div class="psi-vital-desc">How quickly contents are visually populated</div>
            </div>
          </div>
        </div>
      </section>
    `;

    // Event Listeners: Site Tabs
    container.querySelectorAll('[data-site-idx]').forEach(btn => {
      btn.addEventListener('click', () => {
        currentSiteIndex = parseInt(btn.getAttribute('data-site-idx'), 10);
        renderDashboard();
      });
    });

    // Event Listeners: Device Strategy Switcher
    container.querySelectorAll('[data-strategy]').forEach(btn => {
      btn.addEventListener('click', () => {
        currentStrategy = btn.getAttribute('data-strategy');
        renderDashboard();
      });
    });

    // Event Listeners: Metric Switcher
    container.querySelectorAll('[data-metric]').forEach(btn => {
      btn.addEventListener('click', () => {
        currentMetric = btn.getAttribute('data-metric');
        renderDashboard();
      });
    });

    // Event Listeners: Chart Point Hover Tooltips
    const tooltip = document.getElementById("psi-chart-tooltip");
    const chartWrapper = container.querySelector(".psi-chart-svg-wrapper");

    if (tooltip && chartWrapper) {
      container.querySelectorAll('.psi-chart-point-group').forEach(grp => {
        grp.addEventListener('mouseenter', e => {
          const date = grp.getAttribute('data-point-date');
          const time = grp.getAttribute('data-point-time');
          const val = grp.getAttribute('data-point-val');
          const perf = grp.getAttribute('data-point-perf');
          const lcp = grp.getAttribute('data-point-lcp');
          const fcp = grp.getAttribute('data-point-fcp');
          const cls = grp.getAttribute('data-point-cls');

          tooltip.innerHTML = `
            <div class="psi-tip-date">${date} (${time})</div>
            <div class="psi-tip-main">${METRIC_CONFIG[currentMetric].name}: <strong>${val}</strong></div>
            <div class="psi-tip-row"><span>Performance:</span> <strong>${perf}</strong></div>
            <div class="psi-tip-row"><span>LCP:</span> <strong>${lcp}</strong></div>
            <div class="psi-tip-row"><span>FCP:</span> <strong>${fcp}</strong></div>
            <div class="psi-tip-row"><span>CLS:</span> <strong>${cls}</strong></div>
          `;
          tooltip.style.display = 'block';
        });

        grp.addEventListener('mousemove', e => {
          const rect = chartWrapper.getBoundingClientRect();
          let x = e.clientX - rect.left;
          let y = e.clientY - rect.top - 120;
          if (x > rect.width - 160) x = rect.width - 160;
          if (x < 10) x = 10;
          if (y < 10) y = 10;

          tooltip.style.left = `${x}px`;
          tooltip.style.top = `${y}px`;
        });

        grp.addEventListener('mouseleave', () => {
          tooltip.style.display = 'none';
        });
      });
    }
  }

  function ensureContainer() {
    let container = document.getElementById("pagespeed-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "pagespeed-container";
      container.className = "container";
      const footer = document.querySelector("footer");
      if (footer && footer.parentNode) {
        footer.parentNode.insertBefore(container, footer);
      } else {
        const target = document.querySelector("main") || document.body;
        target.appendChild(container);
      }
    }
    return container;
  }

  function ensureSentinelContainer() {
    let container = document.getElementById("broken-links-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "broken-links-container";
      container.className = "container";
      const psiContainer = document.getElementById("pagespeed-container");
      if (psiContainer && psiContainer.nextSibling) {
        psiContainer.parentNode.insertBefore(container, psiContainer.nextSibling);
      } else {
        const footer = document.querySelector("footer");
        if (footer && footer.parentNode) {
          footer.parentNode.insertBefore(container, footer);
        } else {
          const target = document.querySelector("main") || document.body;
          target.appendChild(container);
        }
      }
    }
    return container;
  }

  function renderSentinelDashboard() {
    const container = ensureSentinelContainer();
    if (!sentinelData) {
      container.innerHTML = "";
      return;
    }

    const isClean = sentinelData.overall_clean;
    const totalChecked = (sentinelData.total_checked || 0).toLocaleString();
    const totalBroken = sentinelData.total_broken || 0;
    const timeHuman = sentinelData.timestamp_human || "Recently";

    const statusPill = isClean
      ? '<span class="sentinel-status-pill sentinel-pill-clean">✅ All Links Healthy (0 Dead)</span>'
      : `<span class="sentinel-status-pill sentinel-pill-fault">🚨 ${totalBroken} Dead Link(s) Detected</span>`;

    let siteCards = "";
    const allBroken = [];
    (sentinelData.results || []).forEach(site => {
      const failed = site.failed || 0;
      const checked = (site.total_checked || 0).toLocaleString();
      const badge = failed === 0
        ? '<span style="color: #0cce6b; font-weight: 700;">✅ 0 Faults</span>'
        : `<span style="color: #ff4e42; font-weight: 700;">🚨 ${failed} Broken</span>`;

      siteCards += `
        <div class="sentinel-site-card">
          <div class="sentinel-site-name">
            <a href="${site.url}" target="_blank" rel="noopener" style="text-decoration:none; color:inherit;">${site.site}</a>
            ${badge}
          </div>
          <div class="sentinel-site-meta">${checked} hyperlinks audited</div>
        </div>
      `;

      (site.broken_links || []).forEach(b => {
        allBroken.push({ site: site.site, ...b });
      });
    });

    let trackingLog = "";
    if (allBroken.length > 0) {
      let rows = allBroken.map(item => `
        <tr>
          <td><strong>${item.site}</strong></td>
          <td><a href="${item.source}" target="_blank" rel="noopener">${item.source}</a></td>
          <td><code>${item.url}</code></td>
          <td><span class="sentinel-tag-status tag-404">${item.status || 404}</span></td>
          <td>${item.error || 'Not Found'}</td>
        </tr>
      `).join("");

      trackingLog = `
        <div class="sentinel-table-wrapper">
          <table class="sentinel-table">
            <thead>
              <tr>
                <th>Property</th>
                <th>Source Page</th>
                <th>Broken Destination</th>
                <th>Status</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              ${rows}
            </tbody>
          </table>
        </div>
      `;
    } else {
      trackingLog = `
        <div class="sentinel-clean-banner">
          <span style="font-size: 20px;">🛡️</span>
          <div>
            <strong>Zero Broken Links Detected:</strong> All internal navigation, redirects, and outbound hyperlinks resolved successfully across ${totalChecked} checked endpoints.
          </div>
        </div>
      `;
    }

    container.innerHTML = `
      <section id="broken-links-section" class="sentinel-section">
        <div class="sentinel-card">
          <div class="sentinel-header">
            <div>
              <h2 class="sentinel-title">🛡️ Broken Link & 404 Sentinel</h2>
              <div class="sentinel-subtitle">Weekly deep-crawl and stress-test of internal navigation and external outbound hyperlinks • Audited ${timeHuman}</div>
            </div>
            ${statusPill}
          </div>
          <div class="sentinel-grid">
            ${siteCards}
          </div>
          ${trackingLog}
        </div>
      </section>
    `;
  }

  function ensurePopularityContainer() {
    let container = document.getElementById("popularity-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "popularity-container";
      container.className = "container";
      const sentinelContainer = document.getElementById("broken-links-container");
      if (sentinelContainer && sentinelContainer.nextSibling) {
        sentinelContainer.parentNode.insertBefore(container, sentinelContainer.nextSibling);
      } else {
        const psiContainer = document.getElementById("pagespeed-container");
        if (psiContainer && psiContainer.nextSibling) {
          psiContainer.parentNode.insertBefore(container, psiContainer.nextSibling);
        } else {
          const footer = document.querySelector("footer");
          if (footer && footer.parentNode) {
            footer.parentNode.insertBefore(container, footer);
          } else {
            const target = document.querySelector("main") || document.body;
            target.appendChild(container);
          }
        }
      }
    }
    return container;
  }

  function renderPopularityDashboard() {
    const container = ensurePopularityContainer();
    if (!popularityData || !popularityData.sites || popularityData.sites.length === 0) {
      container.innerHTML = "";
      return;
    }

    const sites = popularityData.sites;
    if (currentPopularitySiteIndex >= sites.length) {
      currentPopularitySiteIndex = 0;
    }
    const currentSite = sites[currentPopularitySiteIndex];
    const timeHuman = popularityData.timestamp || "Recently";

    const siteTabs = sites.map((s, idx) => `
      <button class="psi-tab-btn ${idx === currentPopularitySiteIndex ? "active" : ""}" data-popularity-site-idx="${idx}">
        ${s.name}
      </button>
    `).join("");

    const posts = currentSite.posts_24h || [];
    let postsTable = "";
    if (posts.length > 0) {
      const rows = posts.slice(0, 10).map((p, idx) => `
        <tr>
          <td style="width: 45px; text-align: center; font-weight: 700;">#${idx + 1}</td>
          <td><a href="${p.url}" target="_blank" rel="noopener" style="color: var(--psi-accent); font-weight: 600; text-decoration: none;">${p.title}</a></td>
          <td style="text-align: right; font-weight: 700;"><span class="popularity-badge-views">${p.views.toLocaleString()}</span></td>
        </tr>
      `).join("");
      postsTable = `
        <div class="sentinel-table-wrapper" style="margin-top: 8px;">
          <table class="sentinel-table">
            <thead>
              <tr>
                <th style="width: 45px; text-align: center;">Rank</th>
                <th>Blog Post Title</th>
                <th style="text-align: right;">24h Views</th>
              </tr>
            </thead>
            <tbody>
              ${rows}
            </tbody>
          </table>
        </div>
      `;
    } else {
      postsTable = `
        <div style="padding: 24px; text-align: center; color: var(--psi-text-muted); font-size: 14px;">
          No blog post views recorded in the last 24h window.
        </div>
      `;
    }

    const pages = currentSite.pages_24h || [];
    let pagesTable = "";
    if (pages.length > 0) {
      const rows = pages.slice(0, 10).map((p, idx) => `
        <tr>
          <td style="width: 45px; text-align: center; font-weight: 700;">#${idx + 1}</td>
          <td><a href="${p.url}" target="_blank" rel="noopener" style="color: inherit; text-decoration: none;">${p.title}</a></td>
          <td style="text-align: right; font-weight: 700;"><span class="popularity-badge-views">${p.views.toLocaleString()}</span></td>
        </tr>
      `).join("");
      pagesTable = `
        <div class="sentinel-table-wrapper" style="margin-top: 8px;">
          <table class="sentinel-table">
            <thead>
              <tr>
                <th style="width: 45px; text-align: center;">Rank</th>
                <th>Page / Form Name</th>
                <th style="text-align: right;">24h Views</th>
              </tr>
            </thead>
            <tbody>
              ${rows}
            </tbody>
          </table>
        </div>
      `;
    } else {
      pagesTable = `
        <div style="padding: 24px; text-align: center; color: var(--psi-text-muted); font-size: 14px;">
          No core page views recorded in the last 24h window.
        </div>
      `;
    }

    const v24 = (currentSite.views_24h || 0).toLocaleString();
    const v7 = (currentSite.views_7d || 0).toLocaleString();

    container.innerHTML = `
      <section id="popularity-section" class="sentinel-section">
        <div class="sentinel-card">
          <div class="sentinel-header" style="flex-wrap: wrap; gap: 16px;">
            <div>
              <h2 class="sentinel-title">📈 Content Popularity & Page Views</h2>
              <div class="sentinel-subtitle">Real-time visitor counts and trending articles • Audited ${timeHuman}</div>
            </div>
            <div class="psi-tabs">
              ${siteTabs}
            </div>
          </div>

          <div class="sentinel-grid" style="grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); margin-bottom: 24px;">
            <div class="sentinel-site-card">
              <div class="sentinel-site-name">
                <span>🔥 Last 24 Hours</span>
                <span style="color: var(--psi-accent); font-weight: 800; font-size: 18px;">${v24} views</span>
              </div>
              <div class="sentinel-site-meta">Daily traffic across all tracked endpoints</div>
            </div>
            <div class="sentinel-site-card">
              <div class="sentinel-site-name">
                <span>📅 Last 7 Days</span>
                <span style="color: #0cce6b; font-weight: 800; font-size: 18px;">${v7} views</span>
              </div>
              <div class="sentinel-site-meta">Weekly rolling visitor volume</div>
            </div>
            <div class="sentinel-site-card">
              <div class="sentinel-site-name">
                <span>🌐 Target Domain</span>
                <span style="font-weight: 700;"><a href="${currentSite.domain}" target="_blank" rel="noopener" style="text-decoration:none; color:inherit;">${currentSite.name}</a></span>
              </div>
              <div class="sentinel-site-meta">WordPress Origin telemetry active</div>
            </div>
          </div>

          <div class="popularity-tables-grid">
            <div class="popularity-column">
              <h3 style="font-size: 15px; font-weight: 700; margin: 0 0 8px 0; color: var(--psi-text); display: flex; align-items: center; gap: 8px;">
                📝 Top Trending Blog Articles
              </h3>
              ${postsTable}
            </div>
            <div class="popularity-column">
              <h3 style="font-size: 15px; font-weight: 700; margin: 0 0 8px 0; color: var(--psi-text); display: flex; align-items: center; gap: 8px;">
                📄 Top Pages & Intake Forms
              </h3>
              ${pagesTable}
            </div>
          </div>
        </div>
      </section>
    `;

    container.querySelectorAll("[data-popularity-site-idx]").forEach(btn => {
      btn.addEventListener("click", () => {
        const idx = parseInt(btn.getAttribute("data-popularity-site-idx"), 10);
        if (!isNaN(idx) && idx !== currentPopularitySiteIndex) {
          currentPopularitySiteIndex = idx;
          renderPopularityDashboard();
        }
      });
    });
  }

  function ensureUxHealthContainer() {
    let container = document.getElementById("ux-health-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "ux-health-container";
      container.className = "container";
      const popContainer = document.getElementById("popularity-container");
      if (popContainer && popContainer.nextSibling) {
        popContainer.parentNode.insertBefore(container, popContainer.nextSibling);
      } else {
        const footer = document.querySelector("footer");
        if (footer && footer.parentNode) {
          footer.parentNode.insertBefore(container, footer);
        } else {
          const target = document.querySelector("main") || document.body;
          target.appendChild(container);
        }
      }
    }
    return container;
  }

  function renderUxHealthDashboard() {
    const container = ensureUxHealthContainer();
    const primary = uxHealthData && (uxHealthData.primary || (uxHealthData.projects && uxHealthData.projects[0]));
    if (!primary) {
      container.innerHTML = "";
      return;
    }

    const totals = primary.totals || {};
    const devices = primary.devices || {};
    const overallStatus = (uxAnomaliesData && uxAnomaliesData.overall_status) || "healthy";
    const baselineDays = uxAnomaliesData && typeof uxAnomaliesData.baseline_days === "number" ? uxAnomaliesData.baseline_days : 0;
    const baselineMode = (uxAnomaliesData && uxAnomaliesData.baseline_mode) || "cold_start_hard_thresholds";
    const correlations = (uxAnomaliesData && uxAnomaliesData.correlations) || [];
    const timeHuman = primary.timestamp || "Recently";

    let statusPill = '<span class="sentinel-status-pill sentinel-pill-clean">✅ Real-User UX Healthy</span>';
    if (overallStatus === "critical") {
      statusPill = `<span class="sentinel-status-pill sentinel-pill-fault">🚨 ${correlations.length} Critical Correlation(s)</span>`;
    } else if (overallStatus === "warning") {
      statusPill = `<span class="sentinel-status-pill ux-pill-warn">⚠️ ${correlations.length || 1} UX/Traffic Warning</span>`;
    }

    const humanSess = (totals.human_sessions || 0).toLocaleString();
    const distinctUsers = (totals.project_distinct_users ?? totals.distinct_users ?? 0).toLocaleString();
    const botSess = (totals.bot_sessions || 0).toLocaleString();
    const botSharePct = ((totals.bot_share || 0) * 100).toFixed(1);
    const scriptErrs = totals.script_errors || 0;
    const deadClicks = totals.dead_clicks || 0;
    const rageClicks = totals.rage_clicks || 0;
    const quickbacks = totals.quickback_clicks || 0;
    const scrollDepth = Number(totals.average_scroll_depth || 0).toFixed(1);
    const activeTime = Number(totals.average_active_time_sec || 0).toFixed(0);

    let corrHtml = "";
    if (correlations.length > 0) {
      corrHtml = correlations.map(c => {
        const cls = c.severity === "high" ? "ux-correlation-high" : "ux-correlation-medium";
        const icon = c.severity === "high" ? "🔴" : "🟡";
        const sigs = (c.signals || []).map(s => `<li>${escapeHtml(s)}</li>`).join("");
        return `
          <div class="ux-correlation-card ${cls}">
            <div style="font-weight: 700; color: var(--psi-text); margin-bottom: 4px;">${icon} ${escapeHtml(c.title)}</div>
            <div style="font-size: 13px; color: var(--psi-text-muted); margin-bottom: 6px;">${escapeHtml(c.likely_root_cause)}</div>
            <ul style="margin: 0; padding-left: 18px; font-size: 12px; color: var(--psi-text-muted);">${sigs}</ul>
          </div>
        `;
      }).join("");
    } else {
      corrHtml = `
        <div class="sentinel-clean-banner" style="margin-bottom: 16px;">
          <span style="font-size: 20px;">✨</span>
          <div>
            <strong>All Clarity UX &amp; Upptime Signals Correlated Cleanly:</strong> Zero silent frontend breakages, mobile regressions, or bot-induced latency spikes detected (${baselineDays}d baseline: <code>${escapeHtml(baselineMode)}</code>).
          </div>
        </div>
      `;
    }

    const deviceRows = ["Mobile", "PC", "Tablet"]
      .filter(k => devices[k])
      .map(k => {
        const d = devices[k];
        return `
          <tr>
            <td><strong>${escapeHtml(k)}</strong></td>
            <td style="text-align: right;">${(d.human_sessions || 0).toLocaleString()}</td>
            <td style="text-align: right;">${(d.bot_sessions || 0).toLocaleString()}</td>
            <td style="text-align: right;">${Number(d.dead_click_pct || 0).toFixed(1)}%</td>
            <td style="text-align: right;">${d.script_errors || 0}</td>
            <td style="text-align: right;">${Number(d.average_scroll_depth || 0).toFixed(1)}%</td>
            <td style="text-align: right;">${d.active_time_sec || 0}s</td>
          </tr>
        `;
      }).join("");

    const hotspotRows = (primary.bot_hotspots || []).slice(0, 5).map(h => `
      <tr>
        <td><a href="${escapeHtml(h.key)}" target="_blank" rel="noopener" style="color: var(--psi-accent); text-decoration: none;">${escapeHtml(h.key.replace(/^https?:\/\/[^/]+/, "") || "/")}</a></td>
        <td style="text-align: right; font-weight: 700;">${(h.bot_sessions || 0).toLocaleString()}</td>
        <td style="text-align: right;">${(h.human_sessions || 0).toLocaleString()}</td>
        <td style="text-align: right;">${((h.bot_share || 0) * 100).toFixed(0)}%</td>
      </tr>
    `).join("");

    const countryRows = (primary.countries || []).slice(0, 6).map(c => `
      <tr>
        <td><strong>${escapeHtml(c.key)}</strong></td>
        <td style="text-align: right;">${(c.human_sessions || 0).toLocaleString()}</td>
        <td style="text-align: right;">${(c.bot_sessions || 0).toLocaleString()}</td>
        <td style="text-align: right;">${((c.bot_share || 0) * 100).toFixed(0)}%</td>
      </tr>
    `).join("");

    const channelRows = (primary.channels_sources || []).slice(0, 6).map(ch => `
      <tr>
        <td><strong>${escapeHtml(ch.key)}</strong></td>
        <td style="text-align: right;">${(ch.human_sessions || 0).toLocaleString()}</td>
        <td style="text-align: right;">${Number(ch.dead_click_pct || 0).toFixed(1)}%</td>
        <td style="text-align: right;">${Number(ch.average_scroll_depth || 0).toFixed(1)}%</td>
      </tr>
    `).join("");

    const browserOsRows = (primary.browser_os || []).slice(0, 6).map(b => `
      <tr>
        <td><strong>${escapeHtml(b.key)}</strong></td>
        <td style="text-align: right;">${(b.human_sessions || 0).toLocaleString()}</td>
        <td style="text-align: right;">${Number(b.dead_click_pct || 0).toFixed(1)}%</td>
        <td style="text-align: right;">${b.script_errors || 0}</td>
      </tr>
    `).join("");

    const extraInsightsHtml = (countryRows || channelRows || browserOsRows) ? `
      <div class="popularity-tables-grid" style="margin-top: 16px;">
        <div class="popularity-column">
          <h3 style="font-size: 15px; font-weight: 700; margin: 0 0 8px 0; color: var(--psi-text);">🌍 Top Countries &amp; Channels</h3>
          <div class="sentinel-table-wrapper" style="margin-top: 8px;">
            <table class="sentinel-table">
              <thead>
                <tr>
                  <th>Country</th>
                  <th style="text-align: right;">Human</th>
                  <th style="text-align: right;">Bots</th>
                  <th style="text-align: right;">Bot %</th>
                </tr>
              </thead>
              <tbody>${countryRows || '<tr><td colspan="4">Pending evening full run</td></tr>'}</tbody>
            </table>
          </div>
          ${channelRows ? `
          <div class="sentinel-table-wrapper" style="margin-top: 12px;">
            <table class="sentinel-table">
              <thead>
                <tr>
                  <th>Channel / Source</th>
                  <th style="text-align: right;">Human</th>
                  <th style="text-align: right;">Dead %</th>
                  <th style="text-align: right;">Scroll</th>
                </tr>
              </thead>
              <tbody>${channelRows}</tbody>
            </table>
          </div>` : ""}
        </div>
        <div class="popularity-column">
          <h3 style="font-size: 15px; font-weight: 700; margin: 0 0 8px 0; color: var(--psi-text);">🌐 Browser × OS Breakdown</h3>
          <div class="sentinel-table-wrapper" style="margin-top: 8px;">
            <table class="sentinel-table">
              <thead>
                <tr>
                  <th>Browser / OS</th>
                  <th style="text-align: right;">Human</th>
                  <th style="text-align: right;">Dead %</th>
                  <th style="text-align: right;">JS Err</th>
                </tr>
              </thead>
              <tbody>${browserOsRows || '<tr><td colspan="4">Pending evening full run</td></tr>'}</tbody>
            </table>
          </div>
        </div>
      </div>
    ` : "";

    container.innerHTML = `
      <section id="ux-health-section" class="sentinel-section">
        <div class="sentinel-card">
          <div class="sentinel-header">
            <div>
              <h2 class="sentinel-title">🔍 Real-User UX &amp; Bot Telemetry (${escapeHtml(primary.project_name || "DrSumaiya.com")})</h2>
              <div class="sentinel-subtitle">Microsoft Clarity real-user friction correlated with Upptime availability &amp; latency • Audited ${escapeHtml(timeHuman)}</div>
            </div>
            ${statusPill}
          </div>

          <div class="sentinel-grid" style="grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));">
            <div class="sentinel-site-card">
              <div class="sentinel-site-name">
                <span>👥 Human Sessions</span>
                <span style="color: var(--psi-accent); font-weight: 800;">${humanSess}</span>
              </div>
              <div class="sentinel-site-meta">${distinctUsers} distinct users (24h)</div>
            </div>
            <div class="sentinel-site-card">
              <div class="sentinel-site-name">
                <span>🤖 Bot Share</span>
                <span style="font-weight: 800;">${botSharePct}%</span>
              </div>
              <div class="sentinel-site-meta">${botSess} bot sessions vs ${humanSess} human</div>
            </div>
            <div class="sentinel-site-card">
              <div class="sentinel-site-name">
                <span>⚠️ UX Friction</span>
                <span style="font-weight: 800; color: ${scriptErrs > 0 ? "#ff4e42" : "#0cce6b"};">${scriptErrs} JS / ${deadClicks} Dead</span>
              </div>
              <div class="sentinel-site-meta">${rageClicks} rage clicks • ${quickbacks} quickbacks</div>
            </div>
            <div class="sentinel-site-card">
              <div class="sentinel-site-name">
                <span>📜 Engagement</span>
                <span style="font-weight: 800;">${scrollDepth}%</span>
              </div>
              <div class="sentinel-site-meta">Avg scroll depth • ${activeTime}s active time</div>
            </div>
          </div>

          ${corrHtml}

          <div class="popularity-tables-grid">
            <div class="popularity-column">
              <h3 style="font-size: 15px; font-weight: 700; margin: 0 0 8px 0; color: var(--psi-text);">📱 Device Isolation</h3>
              <div class="sentinel-table-wrapper" style="margin-top: 8px;">
                <table class="sentinel-table">
                  <thead>
                    <tr>
                      <th>Device</th>
                      <th style="text-align: right;">Human</th>
                      <th style="text-align: right;">Bots</th>
                      <th style="text-align: right;">Dead %</th>
                      <th style="text-align: right;">JS Err</th>
                      <th style="text-align: right;">Scroll</th>
                      <th style="text-align: right;">Active</th>
                    </tr>
                  </thead>
                  <tbody>${deviceRows || '<tr><td colspan="7">No device data</td></tr>'}</tbody>
                </table>
              </div>
            </div>
            <div class="popularity-column">
              <h3 style="font-size: 15px; font-weight: 700; margin: 0 0 8px 0; color: var(--psi-text);">🤖 Top Bot-Hit URLs (24h)</h3>
              <div class="sentinel-table-wrapper" style="margin-top: 8px;">
                <table class="sentinel-table">
                  <thead>
                    <tr>
                      <th>Path</th>
                      <th style="text-align: right;">Bots</th>
                      <th style="text-align: right;">Human</th>
                      <th style="text-align: right;">Bot %</th>
                    </tr>
                  </thead>
                  <tbody>${hotspotRows || '<tr><td colspan="4">No bot hotspots recorded</td></tr>'}</tbody>
                </table>
              </div>
            </div>
          </div>
          ${extraInsightsHtml}
        </div>
      </section>
    `;
  }

  async function init() {
    ensureContainer();
    ensureSentinelContainer();
    ensurePopularityContainer();
    ensureUxHealthContainer();

    // Load latest data, history, sentinel data, popularity data, and Clarity UX data in parallel
    await Promise.all([
      ...SITES.map(fetchSiteData),
      ...SITES.map(fetchSiteHistory),
      fetchSentinelData(),
      fetchPopularityData(),
      fetchUxHealthData()
    ]);

    // Fallback: If siteData[slug] has 0 performance, but siteHistory[slug] has valid audits, use the latest from history!
    SITES.forEach(site => {
      const current = siteData[site.slug];
      const mScore = current?.mobile?.performance || 0;
      const dScore = current?.desktop?.performance || 0;
      if (mScore === 0 && dScore === 0) {
        const hist = siteHistory[site.slug] || [];
        if (hist.length > 0) {
          siteData[site.slug] = hist[hist.length - 1];
        }
      }
    });

    renderDashboard();
    renderSentinelDashboard();
    renderPopularityDashboard();
    renderUxHealthDashboard();

    // Smoothly scroll to hash anchor if present in URL (e.g. #popularity-section)
    function scrollToHash() {
      const hash = window.location.hash;
      if (hash && hash.length > 1) {
        try {
          const target = document.querySelector(hash);
          if (target) {
            target.scrollIntoView({ behavior: "smooth", block: "start" });
          }
        } catch (e) {}
      }
    }

    // Dynamic Sapper cards and graphs can expand page height over initial seconds
    scrollToHash();
    setTimeout(scrollToHash, 400);
    setTimeout(scrollToHash, 1200);

    window.addEventListener("hashchange", scrollToHash);

    // Support in-page anchor clicks for dynamically mounted sections
    document.querySelectorAll('a[href^="#"]').forEach(link => {
      link.addEventListener("click", e => {
        const hash = link.getAttribute("href");
        if (hash && hash.length > 1) {
          const target = document.querySelector(hash);
          if (target) {
            e.preventDefault();
            if (window.location.hash !== hash) {
              history.pushState(null, "", hash);
            }
            target.scrollIntoView({ behavior: "smooth", block: "start" });
          }
        }
      });
    });

    // Re-inject if Svelte/Sapper re-renders layout or changes routes
    if (window.MutationObserver) {
      let debounceTimer;
      const observer = new MutationObserver(() => {
        if (
          !document.getElementById("pagespeed-container") ||
          !document.getElementById("broken-links-container") ||
          !document.getElementById("popularity-container") ||
          !document.getElementById("ux-health-container")
        ) {
          clearTimeout(debounceTimer);
          debounceTimer = setTimeout(() => {
            renderDashboard();
            renderSentinelDashboard();
            renderPopularityDashboard();
            renderUxHealthDashboard();
          }, 100);
        }
      });
      observer.observe(document.body, { childList: true, subtree: true });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

