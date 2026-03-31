document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("control-form");
    const searchBtn = document.getElementById("search-btn");
    const loader = document.getElementById("main-loader");
    const errorMsg = document.getElementById("error-message");
    
    // Toggles
    const showSmaCheckbox = document.getElementById("show_sma");
    const showRsiCheckbox = document.getElementById("show_rsi");

    let currentStockData = null;
    let currentTicker = "AAPL";

    // Plotly layout config
    const layoutConfig = {
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)',
        font: { color: '#94a3b8', family: 'Inter, sans-serif' },
        margin: { t: 30, l: 40, r: 20, b: 40 },
        xaxis: { gridcolor: 'rgba(255,255,255,0.05)', rangeslider: { visible: false } },
        yaxis: { gridcolor: 'rgba(255,255,255,0.05)' }
    };

    form.addEventListener("submit", (e) => {
        e.preventDefault();
        loadDashboard();
    });

    document.querySelectorAll('.ticker-chip').forEach(chip => {
        chip.addEventListener('click', () => {
            document.getElementById("ticker").value = chip.dataset.ticker;
            loadDashboard();
        });
    });

    showSmaCheckbox.addEventListener("change", renderChart);
    showRsiCheckbox.addEventListener("change", renderChart);

    async function loadDashboard() {
        const ticker = document.getElementById("ticker").value.trim().toUpperCase();
        const forceRefresh = document.getElementById("force_refresh").checked;
        
        if (!ticker) return;
        
        currentTicker = ticker;
        document.getElementById("display-ticker").textContent = ticker;
        document.getElementById("log-ticker").textContent = ticker;
        
        setLoading(true);
        errorMsg.style.display = "none";
        
        try {
            // Parallel fetches
            const [dataRes, predRes, logsRes] = await Promise.all([
                fetch(`/api/data?ticker=${ticker}&force_api=${forceRefresh}`),
                fetch(`/api/predict?ticker=${ticker}&force_api=${forceRefresh}`),
                fetch(`/api/logs?ticker=${ticker}`)
            ]);
            
            if (!dataRes.ok) {
                const err = await dataRes.json();
                throw new Error(err.error || `Failed to fetch data for ${ticker}`);
            }
            
            const dataJson = await dataRes.json();
            currentStockData = dataJson.data;
            
            updateMetrics(dataJson.metrics);
            renderChart();
            
            if (predRes.ok) {
                const predJson = await predRes.json();
                updatePredictions(predJson);
            } else {
                showPredictionError();
            }
            
            if (logsRes.ok) {
                const logsJson = await logsRes.json();
                updateLogs(logsJson.logs);
            }
            
        } catch (err) {
            console.error(err);
            errorMsg.textContent = err.message;
            errorMsg.style.display = "block";
        } finally {
            setLoading(false);
        }
    }

    function setLoading(isLoading) {
        loader.style.display = isLoading ? "inline-block" : "none";
        searchBtn.disabled = isLoading;
        searchBtn.textContent = isLoading ? "Analyzing..." : "Analyze Ticker";
        searchBtn.style.opacity = isLoading ? "0.7" : "1";
    }

    function updateMetrics(metrics) {
        document.getElementById("val-price").textContent = `$${metrics.current_price.toFixed(2)}`;
        
        const subPrice = document.getElementById("sub-price");
        const changeStr = metrics.price_change >= 0 ? `+${metrics.price_change.toFixed(2)}` : `${metrics.price_change.toFixed(2)}`;
        const pctStr = metrics.pct_change >= 0 ? `+${metrics.pct_change.toFixed(2)}%` : `${metrics.pct_change.toFixed(2)}%`;
        subPrice.textContent = `${changeStr} (${pctStr})`;
        subPrice.className = `metric-sub ${metrics.price_change >= 0 ? 'text-green' : 'text-red'}`;
        
        document.getElementById("val-vol").textContent = metrics.volume.toLocaleString();
        
        const smaVal = metrics.sma_50;
        document.getElementById("val-sma").textContent = smaVal !== null ? `$${smaVal.toFixed(2)}` : "N/A";
    }

    function renderChart() {
        if (!currentStockData || currentStockData.length === 0) return;

        const showSma = showSmaCheckbox.checked;
        const showRsi = showRsiCheckbox.checked;

        const dates = currentStockData.map(d => d.Date.split(' ')[0]);
        const opens = currentStockData.map(d => d.Open);
        const highs = currentStockData.map(d => d.High);
        const lows = currentStockData.map(d => d.Low);
        const closes = currentStockData.map(d => d.Close);
        const smas = currentStockData.map(d => d.SMA_50);
        const rsis = currentStockData.map(d => d.RSI);

        const traces = [];

        // Candlestick
        traces.push({
            x: dates, close: closes, high: highs, low: lows, open: opens,
            type: 'candlestick', name: 'Price',
            increasing: { line: { color: '#22c55e' } },
            decreasing: { line: { color: '#ef4444' } }
        });

        // SMA
        if (showSma) {
            traces.push({
                x: dates, y: smas,
                type: 'scatter', mode: 'lines', name: '50-Day SMA',
                line: { color: '#f59e0b', width: 2 }
            });
        }

        // Layout handling for Subplots (RSI)
        let layout = { ...layoutConfig };
        
        if (showRsi) {
            traces.push({
                x: dates, y: rsis,
                type: 'scatter', mode: 'lines', name: 'RSI',
                line: { color: '#a855f7', width: 2 },
                yaxis: 'y2'
            });
            
            // Add Overbought/Oversold lines
            traces.push({ x: [dates[0], dates[dates.length-1]], y: [70, 70], type: 'scatter', mode: 'lines', line: { dash: 'dash', color: 'rgba(239,68,68,0.5)' }, showlegend: false, yaxis: 'y2' });
            traces.push({ x: [dates[0], dates[dates.length-1]], y: [30, 30], type: 'scatter', mode: 'lines', line: { dash: 'dash', color: 'rgba(34,197,94,0.5)' }, showlegend: false, yaxis: 'y2' });

            layout.yaxis = { domain: [0.3, 1], gridcolor: 'rgba(255,255,255,0.05)' };
            layout.yaxis2 = { domain: [0, 0.2], gridcolor: 'rgba(255,255,255,0.05)', range: [0, 100], title: 'RSI' };
            layout.height = 600;
        } else {
            layout.yaxis = { gridcolor: 'rgba(255,255,255,0.05)' };
            layout.height = 500;
        }

        Plotly.react('chart-container', traces, layout, {responsive: true});
    }

    function updatePredictions(predData) {
        const predBox = document.getElementById("ai-prediction-box");
        const predText = document.getElementById("pred-text");
        
        if (predData.prediction === "UP") {
            predBox.className = "prediction-box prediction-up";
            predText.innerHTML = "UP <span style='font-size:1.2rem'>📈</span>";
        } else {
            predBox.className = "prediction-box prediction-down";
            predText.innerHTML = "DOWN <span style='font-size:1.2rem'>📉</span>";
        }

        const confPct = (predData.confidence * 100).toFixed(1);
        document.getElementById("conf-bar").style.width = `${confPct}%`;
        document.getElementById("conf-text").innerHTML = `The model is <strong>${confPct}%</strong> confident in this forecast.`;

        document.getElementById("text-explanation").innerHTML = predData.explanation;
        document.getElementById("text-feature").innerHTML = predData.feature_explanation;

        // Render Feature Chart
        const impObj = predData.importances;
        const features = Object.keys(impObj);
        const vals = Object.values(impObj);
        
        const fTraces = [{
            type: 'bar',
            x: vals,
            y: features,
            orientation: 'h',
            marker: {
                color: ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728'].slice(0, features.length)
            }
        }];
        
        const fLayout = {
            ...layoutConfig,
            margin: { t: 20, l: 120, r: 20, b: 40 },
            yaxis: { autorange: 'reversed' },
            height: 300
        };
        
        Plotly.react('feature-chart', fTraces, fLayout, {responsive: true});
    }

    function showPredictionError() {
        document.getElementById("ai-prediction-box").className = "prediction-box";
        document.getElementById("pred-text").textContent = "Not enough data";
        document.getElementById("conf-bar").style.width = "0%";
        document.getElementById("conf-text").textContent = "Wait a few days for ML to run.";
        document.getElementById("text-explanation").textContent = "N/A";
        document.getElementById("text-feature").textContent = "N/A";
        document.getElementById("feature-chart").innerHTML = "";
    }

    function updateLogs(logs) {
        const tbody = document.getElementById("log-tbody");
        tbody.innerHTML = "";
        
        if (!logs || logs.length === 0) {
            tbody.innerHTML = "<tr><td colspan='3'>No prior predictions logged.</td></tr>";
            return;
        }

        logs.forEach(log => {
            const tr = document.createElement("tr");
            
            const badgeClass = log.Prediction === "UP" ? "badge-up" : "badge-down";
            
            tr.innerHTML = `
                <td>${log.Prediction_Date}</td>
                <td><span class="badge ${badgeClass}">${log.Prediction}</span></td>
                <td>${log.Confidence}%</td>
            `;
            tbody.appendChild(tr);
        });
    }

    // Initial Load
    loadDashboard();
});
