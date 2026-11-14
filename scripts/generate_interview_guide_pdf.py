import os
import sys
from playwright.sync_api import sync_playwright

HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Vprofitables: Complete Quantitative & Data Science Interview Master Guide</title>
<style>
    @page {
        size: A4;
        margin: 20mm 18mm 20mm 18mm;
        @bottom-right {
            content: "Page " counter(page);
            font-size: 8pt;
            color: #718096;
            font-family: 'Segoe UI', Helvetica, Arial, sans-serif;
        }
        @bottom-left {
            content: "Vprofitables - Institutional Quant & AI Master Guide";
            font-size: 8pt;
            color: #718096;
            font-family: 'Segoe UI', Helvetica, Arial, sans-serif;
        }
    }
    
    body {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        color: #1a202c;
        line-height: 1.55;
        font-size: 9.5pt;
        background-color: #ffffff;
        margin: 0;
        padding: 0;
    }

    .cover {
        page-break-after: always;
        text-align: center;
        padding-top: 60px;
    }

    .cover-badge {
        display: inline-block;
        background: #ebf8ff;
        color: #2b6cb0;
        font-size: 9pt;
        font-weight: 700;
        letter-spacing: 1.5px;
        text-transform: uppercase;
        padding: 6px 16px;
        border-radius: 20px;
        border: 1px solid #bee3f8;
        margin-bottom: 25px;
    }

    .cover h1 {
        font-size: 26pt;
        font-weight: 800;
        color: #0f172a;
        line-height: 1.2;
        margin: 0 0 15px 0;
        letter-spacing: -0.5px;
    }

    .cover h2 {
        font-size: 13pt;
        font-weight: 500;
        color: #475569;
        margin: 0 0 40px 0;
        line-height: 1.4;
    }

    .cover-meta {
        margin: 40px auto;
        padding: 20px;
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        max-width: 500px;
        text-align: left;
        font-size: 9pt;
    }

    .cover-meta table {
        width: 100%;
        border-collapse: collapse;
    }

    .cover-meta td {
        padding: 6px 8px;
    }

    .cover-meta td.label {
        font-weight: 600;
        color: #64748b;
        width: 40%;
    }

    .cover-meta td.val {
        color: #0f172a;
        font-weight: 500;
    }

    .section-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        color: #ffffff;
        padding: 10px 14px;
        border-radius: 6px;
        margin-top: 25px;
        margin-bottom: 15px;
        page-break-after: avoid;
    }

    .section-header h2 {
        margin: 0;
        font-size: 12pt;
        font-weight: 700;
        letter-spacing: 0.5px;
        text-transform: uppercase;
    }

    .section-header .sub {
        font-size: 8pt;
        color: #94a3b8;
        font-weight: 400;
        margin-top: 2px;
    }

    .qa-card {
        margin-bottom: 18px;
        border: 1px solid #e2e8f0;
        border-radius: 6px;
        background: #ffffff;
        page-break-inside: avoid;
        box-shadow: 0 1px 3px rgba(0,0,0,0.03);
    }

    .q-header {
        background: #f8fafc;
        padding: 10px 14px;
        border-bottom: 1px solid #e2e8f0;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
    }

    .q-title {
        font-size: 10.5pt;
        font-weight: 700;
        color: #0f172a;
        margin: 0 0 4px 0;
    }

    .q-intent {
        font-size: 8pt;
        font-style: italic;
        color: #64748b;
        margin: 0;
    }

    .a-body {
        padding: 12px 14px;
        font-size: 9.2pt;
        color: #334155;
    }

    .a-body p {
        margin: 0 0 8px 0;
    }

    .a-body p:last-child {
        margin-bottom: 0;
    }

    .a-body ul, .a-body ol {
        margin: 4px 0 8px 18px;
        padding: 0;
    }

    .a-body li {
        margin-bottom: 4px;
    }

    code {
        font-family: "Consolas", "Fira Code", monospace;
        font-size: 8.5pt;
        background: #f1f5f9;
        color: #0f172a;
        padding: 1px 4px;
        border-radius: 3px;
        border: 1px solid #e2e8f0;
    }

    pre {
        font-family: "Consolas", "Fira Code", monospace;
        font-size: 8pt;
        background: #0f172a;
        color: #f8fafc;
        padding: 8px 12px;
        border-radius: 4px;
        overflow-x: hidden;
        margin: 6px 0;
        line-height: 1.4;
    }

    .callout {
        background: #f0fdf4;
        border-left: 3.5px solid #16a34a;
        padding: 8px 12px;
        margin: 8px 0;
        border-radius: 0 4px 4px 0;
        font-size: 8.8pt;
    }

    .callout-warning {
        background: #fffbeb;
        border-left: 3.5px solid #d97706;
        padding: 8px 12px;
        margin: 8px 0;
        border-radius: 0 4px 4px 0;
        font-size: 8.8pt;
    }

    .callout-info {
        background: #eff6ff;
        border-left: 3.5px solid #2563eb;
        padding: 8px 12px;
        margin: 8px 0;
        border-radius: 0 4px 4px 0;
        font-size: 8.8pt;
    }

    table.data-table {
        width: 100%;
        border-collapse: collapse;
        margin: 8px 0;
        font-size: 8.5pt;
    }

    table.data-table th, table.data-table td {
        border: 1px solid #cbd5e1;
        padding: 5px 8px;
        text-align: left;
    }

    table.data-table th {
        background: #f1f5f9;
        font-weight: 600;
        color: #1e293b;
    }

    .formula {
        background: #f8fafc;
        border: 1px dashed #cbd5e1;
        padding: 6px 12px;
        text-align: center;
        font-family: "Cambria Math", "Georgia", serif;
        font-size: 9.5pt;
        margin: 6px 0;
        color: #0f172a;
        font-style: italic;
    }
</style>
</head>
<body>

<!-- COVER PAGE -->
<div class="cover">
    <div class="cover-badge">Institutional Quantitative Engineering & Applied AI</div>
    <h1>Vprofitables: Complete Quantitative &<br/>Data Science Interview Master Guide</h1>
    <h2>End-to-End Architectural Deep Dive, Mathematical Derivations, System Design Choices, and 35+ Master Interview Solutions</h2>
    
    <div class="cover-meta">
        <table>
            <tr><td class="label">Project:</td><td class="val">Vprofitables Institutional Quant Platform</td></tr>
            <tr><td class="label">Domain:</td><td class="val">Quantitative Finance, Continual ML, LLM/RAG, High-Throughput Time Series</td></tr>
            <tr><td class="label">Target Roles:</td><td class="val">Senior Data Scientist, Quantitative Researcher, ML Engineer, Financial AI Architect</td></tr>
            <tr><td class="label">Dataset Calibrations:</td><td class="val">20+ Years NSE Bhavcopy (~13 GB), Corporate Filings, Derivatives OI</td></tr>
            <tr><td class="label">Generated Date:</td><td class="val">November 2026</td></tr>
            <tr><td class="label">Scope:</td><td class="val">35 Rigorous Questions & Complete Production-Level Answers</td></tr>
        </table>
    </div>
</div>

<!-- SECTION 1 -->
<div class="section-header">
    <h2>Section 1: Time Series & Time-Frequency Analysis (CWT vs Econometrics)</h2>
    <div class="sub">Continuous Wavelet Transforms, Morlet math, Cone of Influence, and overcoming non-stationarity</div>
</div>

<!-- Q1 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q1: Why did you choose Continuous Wavelet Transforms (CWT) instead of ARIMA, SARIMAX, or Prophet? What was failing with standard econometric time series models?</div>
        <div class="q-intent">Interviewer's Intent: Evaluates your understanding of mathematical assumptions in time series forecasting vs. cycle detection in non-stationary financial regimes.</div>
    </div>
    <div class="a-body">
        <p><strong>The Core Mathematical Breakdown:</strong></p>
        <ul>
            <li><strong>ARIMA / SARIMAX Fallacy:</strong> ARIMA requires differencing ($d \ge 1$) to force weak covariance stationarity. By converting raw prices to log returns, ARIMA eliminates the memory and amplitude of multi-week macroeconomic accumulation and distribution waves. Furthermore, SARIMAX enforces fixed integer seasonality ($s$). Market liquidity cycles are not rigidly fixed to 30 calendar days—they compress to 20 days in volatile regimes and expand to 50 days in quiet consolidation. A fixed lag polynomial breaks immediately when market tempo changes.</li>
            <li><strong>Meta's Prophet Failure:</strong> Prophet uses generalized additive models ($\text{Trend} + \text{Seasonality} + \text{Holidays}$). It was engineered for human business KPIs (daily active users, server traffic). Financial markets are adversarial and dominated by regime shifts; Prophet's smooth curve fitting exhibits extreme lag, smoothing out critical microstructural turning points and suffering from catastrophic lookahead bias when fit over historical windows.</li>
            <li><strong>What CWT Solves:</strong> Financial markets are inherently <em>non-stationary</em> and multi-scale. CWT projects the price series onto time-frequency space, allowing us to quantify the exact energy and instantaneous phase of localized cyclical rhythms without assuming global stationarity or differencing away the underlying price structure.</li>
        </ul>
    </div>
</div>

<!-- Q2 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q2: Why shift from Fast Fourier Transform (FFT) to CWT? Explain the Heisenberg-Gabor Uncertainty Principle in this context.</div>
        <div class="q-intent">Interviewer's Intent: Tests whether you understand spectral signal processing limitations and how time-frequency resolution trade-offs work in algorithmic trading.</div>
    </div>
    <div class="a-body">
        <p><strong>The Fundamental Flaw of FFT:</strong> FFT projects a signal across infinite sinusoidal basis functions: $X(f) = \int_{-\infty}^{\infty} x(t) e^{-i 2\pi f t} dt$. FFT yields complete global frequency information across the sample, but <strong>zero time localization</strong>. It can tell you a 35-day cycle existed somewhere in a 5-year sample, but cannot tell you if that cycle is active right now or died 6 months ago.</p>
        <p><strong>The Heisenberg-Gabor Uncertainty Principle:</strong> In signal processing, precision in time ($\Delta t$) and frequency ($\Delta f$) is bounded by $\Delta t \cdot \Delta f \ge \frac{1}{4\pi}$. You cannot obtain arbitrary resolution in both simultaneously.</p>
        <ul>
            <li><strong>STFT (Short-Time Fourier Transform):</strong> Applies a fixed sliding window. If you choose a narrow window for rapid time localization, you lose frequency resolution and cannot resolve macro cycles. If you choose a wide window, you smear rapid breakout signals over weeks.</li>
            <li><strong>CWT Multi-Resolution Solution:</strong> CWT scales the analyzing wavelet $\psi(t)$ dynamically. For high frequencies (rapid price shocks, intraday volatility bursts), the wavelet dilates tightly, delivering <em>high time resolution</em>. For low frequencies (multi-month accumulation trends), the wavelet stretches wide, delivering <em>high frequency resolution</em>. This matches the fractal nature of financial markets.</li>
        </ul>
    </div>
</div>

<!-- Q3 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q3: Why choose the Morlet Wavelet specifically over Daubechies (db4) or Haar wavelets?</div>
        <div class="q-intent">Interviewer's Intent: Verifies whether you understand the complex analytical properties of wavelets (analytic vs orthogonal, phase vs compact support).</div>
    </div>
    <div class="a-body">
        <p>We specifically deployed the <strong>Morlet Wavelet</strong>, defined as a plane wave modulated by a Gaussian envelope:</p>
        <div class="formula">$\psi(t) = \pi^{-1/4} e^{i \omega_0 t} e^{-t^2 / 2}$ (with central frequency $\omega_0 = 6$)</div>
        <ul>
            <li><strong>Continuous & Complex-Valued:</strong> Haar and Daubechies wavelets are real-valued, orthogonal wavelets designed for discrete wavelet transforms (DWT) and data compression (like JPEG2000). They produce step-like or jagged approximations that create artificial discontinuities in continuous equity prices.</li>
            <li><strong>Instantaneous Phase & Amplitude Extraction:</strong> Because the Morlet wavelet is complex, the resulting wavelet transform coefficients $W(t, s)$ are complex numbers ($u + iv$). This enables instantaneous extraction of both:
                <br/>1. <strong>Wavelet Scalogram Energy:</strong> $|W(t, s)|^2$ (measuring the concentration of capital volatility at cycle scale $s$).
                <br/>2. <strong>Instantaneous Phase:</strong> $\theta(t, s) = \arctan\left(\frac{\text{Im}(W(t,s))}{\text{Re}(W(t,s))}\right) \in [-\pi, \pi]$.
            </li>
            <li><strong>Harmonic Cycle Alignment:</strong> When $\omega_0 = 6$, the wavelet scale $s$ maps almost exactly to the Fourier period $T \approx \frac{4\pi s}{\omega_0 + \sqrt{2 + \omega_0^2}} \approx 1.03 s$, making scale-to-trading-day interpretation mathematically direct.</li>
        </ul>
    </div>
</div>

<!-- Q4 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q4: How do you handle the "Cone of Influence" (COI) and edge effects in CWT for live, real-time candles?</div>
        <div class="q-intent">Interviewer's Intent: This is a classic quant trap. If you compute CWT up to the current candle without addressing edge effects, your backtest suffers from massive lookahead leakage.</div>
    </div>
    <div class="a-body">
        <p><strong>The Edge Problem:</strong> Wavelet convolution at boundary $t=T_{\text{latest}}$ requires future data points that do not yet exist. Standard convolution routines zero-pad or mirror-reflect the series at the edge. The Gaussian envelope of the Morlet wavelet therefore leaks synthetic, unobserved boundary assumptions into the coefficients of the most recent bars.</p>
        <p><strong>The Cone of Influence (COI):</strong> The COI is the region in the scalogram where edge effects cause the wavelet power to drop by a factor of $e^{-2}$. At scale $s$, the e-folding time is $\sqrt{2}s$. The higher the scale (the longer the cycle), the deeper into the historical series the boundary contamination penetrates.</p>
        <div class="callout-warning">
            <strong>Production Protocol in Vprofitables:</strong>
            <br/>1. <strong>Causal Padding:</strong> We never apply symmetric reflection at the right boundary for live inference. We use autoregressive / exponential causal extrapolation to bridge the buffer.
            <br/>2. <strong>COI Masking:</strong> Any wavelet coefficient whose scale $s$ places it within the Cone of Influence at candle $t$ is strictly masked out from triggering directional entries. Only scales with verified phase outside the contaminated boundary are admitted into the signal ensemble.
        </div>
    </div>
</div>

<!-- Q5 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q5: How did you select your CWT frequency/scale bands, and how did you verify cycles weren't just random walk noise?</div>
        <div class="q-intent">Interviewer's Intent: Evaluates statistical rigor, hypothesis testing against red noise / geometric Brownian motion.</div>
    </div>
    <div class="a-body">
        <p><strong>Scale Parameterization:</strong> We parameterized scales continuously rather than using dyadic powers of 2. We set $s_j = s_0 \cdot 2^{j \cdot \delta j}$ with $s_0 = 2$ trading days, spanning up to 252 days (1 trading year) with $\delta j = 0.05$ (20 sub-octaves per doubling), yielding smooth spectral continuity across equity regimes.</p>
        <p><strong>Null Hypothesis Testing Against Red Noise:</strong> Financial price series have an inherent autoregressive lag-1 ($AR(1)$) red noise spectrum ($P_k = \frac{1 - \alpha^2}{1 + \alpha^2 - 2\alpha \cos(2\pi k/N)}$). If you run CWT on pure Brownian motion, you will still see localized wavelet power patches purely by chance.</p>
        <ul>
            <li>To prove statistical significance, for every stock we estimate its empirical lag-1 autocorrelation coefficient $\alpha = \frac{\sum r_t r_{t-1}}{\sum r_{t-1}^2}$.</li>
            <li>We compute the theoretical 95% confidence contour based on a $\chi^2$ distribution with 2 degrees of freedom: $\frac{|W_n(s)|^2}{\sigma^2} \ge \frac{1}{2} P_k \chi_2^2(0.95)$.</li>
            <li>A cycle is only accepted as a genuine alpha driver if its wavelet power exceeds this 95% red noise threshold continuously across at least 1.5 complete oscillations.</li>
        </ul>
    </div>
</div>

<!-- SECTION 2 -->
<div class="section-header">
    <h2>Section 2: Machine Learning & Online Continual Learning</h2>
    <div class="sub">SGDClassifier, streaming updates, partial_fit mechanics, catastrophic forgetting, and dynamic feature scaling</div>
</div>

<!-- Q6 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q6: Walk through the exact math of SGDClassifier with partial_fit. What objective function and loss formulation are used?</div>
        <div class="q-intent">Interviewer's Intent: Checks whether you understand the gradient descent update equation, regularization penalties, and loss dynamics.</div>
    </div>
    <div class="a-body">
        <p>Our core online learner utilizes <code>sklearn.linear_model.SGDClassifier</code> with <strong>Modified Huber Loss</strong> and elastic net regularization:</p>
        <div class="formula">$\min_{w} \left\{ \frac{1}{n} \sum_{i=1}^n L(y_i, w^T x_i + b) + \alpha \left( \rho \|w\|_1 + \frac{1-\rho}{2} \|w\|_2^2 \right) \right\}$</div>
        <p><strong>Why Modified Huber Loss?</strong></p>
        <p>Modified Huber is a smooth loss function that brings two critical advantages:
        <br/>1. It is quadratic for small errors and linear for large deviations ($y f(x) < -1$), providing built-in robustness to extreme black-swan price outliers that would distort standard mean squared error or log loss gradients.
        <br/>2. Unlike Hinge loss (which only outputs a hard classification margin), Modified Huber produces continuous, well-calibrated posterior probabilities: $P(y=1|x) = \max\left(0, \min\left(1, \frac{y f(x) + 1}{2}\right)\right)$, which are required by our downstream position-sizing risk gates.</p>
        <p><strong>The Online Update:</strong> On each EOD settlement candle $(x_t, y_t)$, weights update via:
        <br/>$w^{(t+1)} \leftarrow w^{(t)} - \eta_t \left[ \nabla_w L(y_t, w^{(t)T} x_t + b) + \alpha w^{(t)} \right]$ in $O(d)$ time where $d$ is feature count.</p>
    </div>
</div>

<!-- Q7 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q7: How do you perform dynamic feature normalization in a streaming pipeline where global mean and variance are unknown?</div>
        <div class="q-intent">Interviewer's Intent: Deep data engineering test. Standard scaling with future data creates fatal data leakage. How do you scale streaming inputs?</div>
    </div>
    <div class="a-body">
        <p>In offline batch ML, practitioners fit a <code>StandardScaler</code> on the training set. In online trading, you cannot compute global $\mu$ or $\sigma$. If you use past global metrics, old regimes distort current values. If you use future data, you introduce forward-looking bias.</p>
        <p><strong>Our Solution: Exponentially Weighted Welford Algorithm:</strong></p>
        <p>We implemented a streaming, online normalization layer using an Exponentially Weighted Moving Average (EWMA) formulation of Welford's algorithm:</p>
        <pre>
# Online running mean and variance update with decay factor gamma (e.g., 0.98):
delta = x_new - running_mean
running_mean += (1 - gamma) * delta
running_var = gamma * running_var + (1 - gamma) * (delta * (x_new - running_mean))
running_std = sqrt(running_var + 1e-8)

# Normalized streaming feature:
z_t = (x_new - running_mean) / running_std
        </pre>
        <p>This guarantees:
        <br/>1. Zero future lookahead leakage (normalization uses strictly $t \le T$).
        <br/>2. Adaptive tracking of structural regime changes (recent volatility shifts adjust $\sigma$ dynamically).
        <br/>3. Constant $O(1)$ memory and time complexity per tick.</p>
    </div>
</div>

<!-- Q8 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q8: How do you prevent Catastrophic Forgetting if the market stays in an extended low-volatility consolidation regime?</div>
        <div class="q-intent">Interviewer's Intent: Tests advanced continual learning mechanics and memory replay strategies in machine learning.</div>
    </div>
    <div class="a-body">
        <p>If an online model updates continuously on 6 months of sideways, low-volatility price action, its weights decay toward zero or overfit range-bound features. When an explosive macro trend arrives, the model has "forgotten" how to trade high-momentum breakouts.</p>
        <p><strong>Vprofitables Mitigation Architecture:</strong></p>
        <ul>
            <li><strong>Elastic Weight Consolidation (EWC) / L2 Regularization Anchoring:</strong> We penalize changes to weights that were historically critical for high-volatility regimes using Fisher Information matrix diagonals as importance weights: $\mathcal{L}_{\text{total}} = \mathcal{L}_{\text{stream}} + \sum_j \frac{\lambda}{2} F_j (w_j - w_j^{*})^2$.</li>
            <li><strong>Experience Replay Reservoir Buffer:</strong> We maintain a lightweight FIFO replay buffer of 200 "anchor regimes" (historical flash crashes, high-trend rallies, gap-down opens). Every 10 online steps, the model samples a micro-batch from the reservoir alongside today's candle to preserve foundational market dynamics.</li>
            <li><strong>Multi-Head Ensemble Horizon Architecture:</strong> We split the ensemble into three separate heads:
                <br/>1. <em>Fast Online Head:</em> High learning rate ($\eta = 0.05$) adapting to 5-10 day microstructure shifts.
                <br/>2. <em>Medium Cyclical Head:</em> Moderate learning rate ($\eta = 0.01$) tracking 30-50 day wavelet cycles.
                <br/>3. <em>Slow Structural Anchor:</em> Low learning rate ($\eta = 0.001$) preserving multi-year macro trends.
            </li>
        </ul>
    </div>
</div>

<!-- Q9 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q9: How do you address extreme class imbalance in daily breakout signals?</div>
        <div class="q-intent">Interviewer's Intent: Tests practical loss reweighting, threshold optimization, and precision-recall trade-offs.</div>
    </div>
    <div class="a-body">
        <p>Genuine high-probability breakout trades occur in $< 7\%$ of daily sessions. A naive classifier achieves 93% accuracy by predicting "No Trade" every day, which destroys trading utility.</p>
        <ul>
            <li><strong>Dynamic Inverse Class Weighting:</strong> In <code>partial_fit</code>, we pass dynamically updated sample weights:
            <br/>$w_i = \frac{1}{2 \cdot P(y_i)}$ where $P(y_i)$ is tracked via our online streaming class prior estimator. Breakout bars receive $10\times$ the gradient pull of non-event consolidation bars.</li>
            <li><strong>Cost-Sensitive Utility Optimization (Precision-Recall Threshold Tuning):</strong> We never classify signals at a default $P=0.5$ threshold. We tune the operational threshold $\theta^*$ to maximize the <em>Expected Financial Value</em> rather than the F1-score:
            <br/>$\theta^* = \arg\max_\theta \left[ \text{TP}(\theta) \cdot \mathbb{E}[\text{Gain}] - \text{FP}(\theta) \cdot (\mathbb{E}[\text{Loss}] + \text{Slippage}) \right]$.
            <br/>In production, this sets our trigger threshold between $0.68 \le \theta \le 0.74$, favoring precision over recall to eliminate commission drag.</li>
        </ul>
    </div>
</div>

<!-- SECTION 3 -->
<div class="section-header">
    <h2>Section 3: Statistical Arbitrage, Pairs Trading & Cointegration</h2>
    <div class="sub">Engle-Granger, Johansen test, dynamic Kalman Filter beta, Wyckoff microstructure, and Volume Profile order blocks</div>
</div>

<!-- Q10 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q10: What is the mathematical difference between Cointegration and Correlation, and why does correlation fail in pairs trading?</div>
        <div class="q-intent">Interviewer's Intent: Tests foundational quantitative econometric theory and ability to articulate non-stationary properties.</div>
    </div>
    <div class="a-body">
        <p><strong>Correlation is a Return-Level Short-Term Measure:</strong></p>
        <p>Pearson correlation $\rho_{X, Y} = \frac{\text{Cov}(X, Y)}{\sigma_X \sigma_Y}$ measures the co-movement of periodic returns (e.g., daily percent changes). Two assets can be 90% correlated over 3 months while their absolute prices drift infinitely apart over 3 years (e.g., a high-growth tech stock vs. a dividend-paying utility stock during a bull market). Correlation has no memory and guarantees zero mean reversion in price levels.</p>
        <p><strong>Cointegration is a Price-Level Long-Term Equilibrium:</strong></p>
        <p>Two non-stationary series $X_t \sim I(1)$ and $Y_t \sim I(1)$ are cointegrated if there exists a stationary linear combination:</p>
        <div class="formula">$\epsilon_t = Y_t - \beta X_t - \alpha \quad \text{where} \quad \epsilon_t \sim I(0)$ (stationary)</div>
        <p>Even though $X_t$ and $Y_t$ wander as random walks, the spread $\epsilon_t$ has constant mean, constant finite variance, and mathematically guaranteed mean reversion. Trading cointegration means you are trading a rubber band anchored to an equilibrium line.</p>
    </div>
</div>

<!-- Q11 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q11: Why is Ordinary Least Squares (OLS) dangerous for estimating the hedge ratio (beta), and how does a Kalman Filter solve this?</div>
        <div class="q-intent">Interviewer's Intent: Probes into dynamic hedge ratios, structural breaks, and continuous state-space modeling.</div>
    </div>
    <div class="a-body">
        <p><strong>The OLS Pitfall:</strong> Static OLS estimates $\beta = \frac{\text{Cov}(X, Y)}{\text{Var}(X)}$ over a historical lookback window (e.g., 60 days). This suffers from:
        <br/>1. <em>In-sample overfitting & lookback sensitivity:</em> Choosing a 30-day vs 90-day window yields wildly different betas.
        <br/>2. <em>Asymmetric lag:</em> When one company's capital structure or business mix shifts (e.g., an acquisition), OLS takes weeks to reflect the true changing relationship, causing delta-hedging mismatches.</p>
        <p><strong>The Kalman Filter Formulation:</strong> We model the hedge ratio $\beta_t$ as a hidden dynamic state vector:</p>
        <div class="formula">
        State Equation: $\beta_t = \beta_{t-1} + \omega_t, \quad \omega_t \sim \mathcal{N}(0, Q)$
        <br/>
        Measurement Equation: $Y_t = \beta_t X_t + v_t, \quad v_t \sim \mathcal{N}(0, R)$
        </div>
        <p>On every new tick/bar, the Kalman Filter executes two steps:
        <br/>1. <strong>Predict:</strong> Projects the state estimate and error covariance forward.
        <br/>2. <strong>Update:</strong> Computes the Kalman Gain $K_t$ based on measurement variance $R$ and updates $\beta_t$ instantaneously based on the innovation error $\tilde{y}_t = Y_t - X_t \hat{\beta}_{t|t-1}$.
        <br/>This provides a smooth, lag-free, time-varying hedge ratio that eliminates static lookback bias.</p>
    </div>
</div>

<!-- Q12 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q12: Detail the exact algorithm used to mathematically detect a Wyckoff "Spring" or "Selling Climax" in the codebase.</div>
        <div class="q-intent">Interviewer's Intent: Evaluates how you translate discretionary trading literature (Wyckoff) into strict algorithmic logic.</div>
    </div>
    <div class="a-body">
        <p>In <code>core/wyckoff_engine.py</code>, we translated Wyckoff phases into rigorous algorithmic rules over price-volume microstructure:</p>
        <ol>
            <li><strong>Selling Climax (SC) Detection:</strong>
                <br/>- Identifies a local 20-day price trough where volume $V_t \ge 2.5 \times \text{SMA}_{20}(V)$.
                <br/>- Candle spread $(\text{High}_t - \text{Low}_t) \ge 2.0 \times \text{ATR}_{14}$.
                <br/>- Lower shadow (wick) accounts for $> 45\%$ of the candle range, proving aggressive institutional bid absorption.
            </li>
            <li><strong>Automatic Rally (AR) & Trading Range (TR) Definition:</strong>
                <br/>- SC low establishes the preliminary support floor ($S_{\text{wyckoff}}$); AR high sets the preliminary resistance ceiling ($R_{\text{wyckoff}}$).
            </li>
            <li><strong>The "Spring" (Phase C) Algorithmic Gate:</strong>
                <br/>- Price breaches below $S_{\text{wyckoff}}$ by $0.5\% \text{ to } 2.5\%$ (penetration threshold).
                <br/>- <em>Volume Exhaustion Rule:</em> Volume on the breach bar must be <strong>below</strong> $\text{SMA}_{20}(V)$ (typically $< 0.7\times$), proving sellers are depleted and the market is out of supply.
                <br/>- <em>Reclaiming Candle:</em> Within 1-3 bars, price must close back above $S_{\text{wyckoff}}$. The moment close $> S_{\text{wyckoff}}$, a Spring event flag is dispatched.
            </li>
        </ol>
    </div>
</div>

<!-- Q13 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q13: How do you calculate Volume Profile, Point of Control (POC), and Value Area (VAH/VAL) mathematically?</div>
        <div class="q-intent">Interviewer's Intent: Checks understanding of auction market theory and numerical binning algorithms.</div>
    </div>
    <div class="a-body">
        <p>In <code>core/volume_profile.py</code>, we compute session and composite Volume Profiles using dynamic price quantization:</p>
        <ol>
            <li><strong>Price Binning:</strong> We divide the sample range $[\text{Low}_{\min}, \text{High}_{\max}]$ into $N$ discrete ticks/bins where bin size $\Delta P = \max(\text{TickSize}, 0.1 \times \text{ATR}_{14})$.</li>
            <li><strong>Volume Allocation:</strong> For each candle $i$, total volume $V_i$ is distributed across the overlapping price bins proportional to the candle's internal structure (or exact trade execution prices from intraday tick data).</li>
            <li><strong>Point of Control (POC):</strong>
                <div class="formula">$\text{POC} = \arg\max_{P_k} V(P_k)$ (the price node with maximum traded volume)</div>
            </li>
            <li><strong>Value Area Calculation (70% Auction Rule):</strong>
                <br/>- Starting at the POC bin, we iteratively expand upward and downward taking the sum of the two adjacent upper bins vs two adjacent lower bins.
                <br/>- We add the higher pair to the Value Area until the accumulated volume reaches <strong>$70.0\%$</strong> of the total profile volume:
                <div class="formula">$\sum_{P \in [\text{VAL}, \text{VAH}]} V(P) \approx 0.70 \times \sum_{\text{all } k} V(P_k)$</div>
                <br/>- The upper boundary defines <strong>Value Area High (VAH)</strong>; the lower boundary defines <strong>Value Area Low (VAL)</strong>. Prices below VAL represent institutional wholesale discounts; prices above VAH represent retail premium expansion.
            </li>
        </ol>
    </div>
</div>

<!-- SECTION 4 -->
<div class="section-header">
    <h2>Section 4: Quantitative Risk Management & Portfolio Optimization</h2>
    <div class="sub">Kelly Criterion, volatility scaling, VaR/CVaR, and dynamic risk gates</div>
</div>

<!-- Q14 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q14: How does your position-sizing engine calculate capital allocation? Why use Fractional Kelly over Full Kelly?</div>
        <div class="q-intent">Interviewer's Intent: Tests capital growth theory, downside volatility control, and practical money management math.</div>
    </div>
    <div class="a-body">
        <p><strong>The Full Kelly Formula:</strong></p>
        <div class="formula">$f^* = \frac{p \cdot b - q}{b} = \frac{p(b + 1) - 1}{b}$</div>
        <p>where $p$ is model win rate, $q = 1 - p$, and $b = \frac{\text{Average Win}}{\text{Average Loss}}$.</p>
        <p><strong>Why Full Kelly is Fatal in Practice:</strong></p>
        <ul>
            <li>Full Kelly maximizes the expected logarithmic utility of wealth: $\mathbb{E}[\ln(W)]$.</li>
            <li>However, Full Kelly assumes <em>perfectly known probabilities</em>. In real markets, $p$ and $b$ are noisy rolling statistical estimates. If you overestimate $p$ by even 5%, Full Kelly leads to catastrophic drawdowns (drawdowns of $> 50\%$ are common under Full Kelly).</li>
        </ul>
        <p><strong>Fractional Kelly Implementation ($0.25 f^*$ to $0.33 f^*$):</strong></p>
        <p>In <code>core/risk_gates.py</code>, we enforce a <strong>Quarter-Kelly (0.25x)</strong> multiplier combined with Volatility Inversion:
        <br/>$\text{Position Size} = \min\left( \text{MaxCapPerTrade}, \quad \text{PortfolioEquity} \times 0.25 f^* \times \frac{\text{TargetVol}}{\sigma_{\text{asset}}} \right)$.
        <br/>This reduces portfolio variance by 75% while capturing ~80% of the maximum theoretical compounding rate of wealth, completely preventing gambler's ruin.</p>
    </div>
</div>

<!-- Q15 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q15: Explain how Value at Risk (VaR) and Conditional Value at Risk (CVaR) are computed in your risk-gate engine.</div>
        <div class="q-intent">Interviewer's Intent: Evaluates tail risk management, coherent risk measures, and Basel III regulatory awareness.</div>
    </div>
    <div class="a-body">
        <p><strong>Parametric vs. Historical Filtered Bootstrap:</strong> Rather than assuming normal distributions (which fail to capture the fat tails of equity crashes), we use **Historical Filtered Bootstrap CVaR** over rolling 500-day returns:</p>
        <ol>
            <li><strong>Value at Risk (VaR at $\alpha = 0.99$):</strong>
                <br/>The $(1-\alpha)$-th empirical quantile of the portfolio return distribution:
                <div class="formula">$\text{VaR}_{0.99} = -\inf \{ l \in \mathbb{R} : P(L > l) \le 0.01 \}$</div>
            </li>
            <li><strong>Conditional Value at Risk (CVaR / Expected Shortfall):</strong>
                <br/>VaR is not a <em>coherent risk measure</em> because it violates sub-additivity ($\text{VaR}(A+B) > \text{VaR}(A) + \text{VaR}(B)$ under skewed distributions). It tells you nothing about the severity of losses beyond the 99% threshold.
                <br/>We compute CVaR as the expected loss given that the loss exceeds VaR:
                <div class="formula">$\text{CVaR}_{0.99} = \mathbb{E}[L \mid L > \text{VaR}_{0.99}] = \frac{1}{1-\alpha} \int_{\alpha}^1 \text{VaR}_u(L) du$</div>
            </li>
            <li><strong>Production Circuit Breaker:</strong> If portfolio 1-day 99% CVaR exceeds <strong>3.5% of total desk equity</strong>, the engine halts new long-signal allocations and transitions to portfolio delta-neutral hedging.</li>
        </ol>
    </div>
</div>

<!-- SECTION 5 -->
<div class="section-header">
    <h2>Section 5: Backtesting Rigor, Overfitting Prevention & Data Realism</h2>
    <div class="sub">Purged walk-forward validation, survivorship bias elimination, slippage, and STT execution models</div>
</div>

<!-- Q16 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q16: How did you eliminate Lookahead Bias, Data Leakage, and Overfitting across your 6-year and 20-year backtests?</div>
        <div class="q-intent">Interviewer's Intent: Probes deep into Marcos López de Prado's advances in financial machine learning.</div>
    </div>
    <div class="a-body">
        <p>Standard k-fold cross-validation is completely invalid for financial time series because observations are temporally correlated. Doing random splits leaks information from $t+1$ into the training set of $t$.</p>
        <p><strong>Methodologies Enforced in Vprofitables:</strong></p>
        <ul>
            <li><strong>Purged Walk-Forward Cross-Validation:</strong> We strictly train on past slices $[0, T]$ and test on $[T + \text{purge}, T + \Delta t]$. We insert an explicit <strong>Purge Window</strong> equal to the maximum holding period of a trade (15 days) between train and test splits to prevent overlapping label leakage.</li>
            <li><strong>Embargo Period:</strong> After every test window, we apply an embargo buffer (5 trading days) to ensure auto-regressive state variables do not contaminate the next training fold.</li>
            <li><strong>Information-Driven Triple Barrier Labeling:</strong> Rather than fixed-time returns, labels are assigned using three barriers: Upper Profit Target (e.g., $+2\sigma$), Lower Stop Loss ($-1\sigma$), and Maximum Holding Period ($N$ bars). Labels are determined by which barrier is touched first.</li>
        </ul>
    </div>
</div>

<!-- Q17 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q17: How did you handle Survivorship Bias across 20+ years of NSE historical data?</div>
        <div class="q-intent">Interviewer's Intent: Testing real-world market data domain knowledge. A backtest without survivorship handling is worthless.</div>
    </div>
    <div class="a-body">
        <p><strong>The Survivorship Trap:</strong> If you select today's NIFTY 500 constituents and run a backtest from 2004 to 2024, you exclude every company that went bankrupt, merged, or was delisted (e.g., DHFL, Yes Bank, Suzlon during its crash, Kingfisher Airlines). Your backtest suffers from massive positive selection bias.</p>
        <p><strong>Our Mitigation Pipeline:</strong></p>
        <ul>
            <li>We did not query a static list of today's active symbols. Our ingestion engine parsed daily raw <strong>NSE Bhavcopy archives dating back to 2004</strong>.</li>
            <li>On any historical date $T$, the investable universe is strictly determined by the exact symbols that were actively traded and cleared on that specific calendar day.</li>
            <li>Delisted tickers, suspended shares, and penny stocks with daily volume $< ₹50 \text{ Lakhs}$ are realistically handled, including simulating capital loss upon delisting events.</li>
        </ul>
    </div>
</div>

<!-- Q18 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q18: What slippage, transaction cost, and regulatory impact models were incorporated into backtest simulations?</div>
        <div class="q-intent">Interviewer's Intent: Checks whether your backtest returns survive in the real world after Indian taxation and market microstructure impact.</div>
    </div>
    <div class="a-body">
        <p>Many academic backtests show a Sharpe of 2.5 that drops to -0.5 in live trading due to frictionless assumptions. Our backtest engine enforces the exact <strong>Indian Regulatory and Brokerage Cost Matrix</strong>:</p>
        <table class="data-table">
            <tr><th>Cost Component</th><th>Equity Delivery / Swing</th><th>Equity Intraday</th></tr>
            <tr><td>Securities Transaction Tax (STT)</td><td>0.1% on Buy & Sell</td><td>0.025% on Sell side</td></tr>
            <tr><td>Exchange Turnover Charges</td><td>0.00345% (NSE)</td><td>0.00345%</td></tr>
            <tr><td>SEBI Turnover Fee</td><td>₹10 / Crore</td><td>₹10 / Crore</td></tr>
            <tr><td>Stamp Duty</td><td>0.015% on Buy side</td><td>0.003% on Buy side</td></tr>
            <tr><td>GST</td><td>18% on Brokerage & Txn charges</td><td>18%</td></tr>
            <tr><td><strong>Nonlinear Market Impact (Slippage)</strong></td><td colspan="2">$\text{Slippage} = \gamma \times \left( \frac{\text{Order Volume}}{\text{Average Daily Volume}} \right)^{0.5} \times \sigma_{\text{daily}}$</td></tr>
        </table>
        <p>This ensures our reported 6-year and 20-year backtest performance accounts for true execution drag.</p>
    </div>
</div>

<!-- SECTION 6 -->
<div class="section-header">
    <h2>Section 6: Generative AI, RAG & LLM Evaluation Framework</h2>
    <div class="sub">AdaptLLM Finance-13B, all-MiniLM-L6-v2, ChromaDB vs Pinecone, RAG Triad, and deterministic SQL contracts</div>
</div>

<!-- Q19 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q19: Explain your offline LLM Evaluation framework. How do you measure Faithfulness, Context Relevance, and Answer Relevance?</div>
        <div class="q-intent">Interviewer's Intent: Checks whether you know how to build rigorous automated LLM evaluation suites beyond subjective inspection.</div>
    </div>
    <div class="a-body">
        <p>We built a test harness over a **Golden Dataset of 250+ audited NSE earnings calls and balance sheets** using the **RAG Triad & LLM-as-a-Judge** framework:</p>
        <ol>
            <li><strong>Context Relevance (Retrieval Score):</strong> Evaluates if retrieved chunks from ChromaDB contain minimal noise:
                <div class="formula">$\text{Score} = \frac{|\text{Retrieved Sentences containing Ground-Truth Financial Entities}|}{|\text{Total Retrieved Sentences}|} \ge 0.85$</div>
            </li>
            <li><strong>Faithfulness / Groundedness (Anti-Hallucination):</strong> Deconstructs generated answer $A$ into atomic propositions $\{s_1, \dots, s_n\}$. An evaluation model checks each proposition for direct semantic entailment against retrieved context $C$:
                <div class="formula">$\text{Faithfulness} = \frac{\sum_{i=1}^n \mathbb{I}(s_i \text{ entailed by } C)}{n} = 1.0 \text{ (Zero-Tolerance)}$</div>
            </li>
            <li><strong>Answer Relevance:</strong> Computes the semantic similarity between the generated response and the original user query using a high-dimensional sentence cross-encoder, ensuring no evasive non-answers.</li>
        </ol>
    </div>
</div>

<!-- Q20 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q20: What is your "Deterministic Financial Unit Contract Check" and why can't LLM-as-a-Judge be trusted alone?</div>
        <div class="q-intent">Interviewer's Intent: Probes into the critical limitations of probabilistic LLMs in mission-critical financial applications.</div>
    </div>
    <div class="a-body">
        <p><strong>The Failure of LLM Judges on Numbers:</strong> LLMs are probabilistic language models. They excel at grammar and syntax, but struggle with arithmetic: an LLM judge might easily evaluate ₹12,500 Crores and ₹12,500 Lakhs as "semantically similar" because the words match, despite being a 100x financial error!</p>
        <p><strong>Our Deterministic Unit Contract:</strong></p>
        <ul>
            <li>We built a post-generation regex validator that intercepts the LLM output before it hits the UI.</li>
            <li>It extracts every tuple: <code>(Ticker, Financial_Metric, Value, Unit)</code>.</li>
            <li>It issues a deterministic SQL query to our authoritative SQLite table <code>company_financials_10y</code>:
                <pre>SELECT net_profit, revenue, ebitda FROM company_financials_10y WHERE symbol = ? AND fiscal_year = ?</pre>
            </li>
            <li>If the absolute percentage error $\left| \frac{\text{LLM\_Value} - \text{DB\_Value}}{\text{DB\_Value}} \right| > 0.0\%$, the response is intercepted. The deterministic synthesizer replaces the fabricated number with the audited figure and flags the hallucination in telemetry logs.</li>
        </ul>
    </div>
</div>

<!-- Q21 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q21: Why ChromaDB instead of Pinecone, Weaviate, or Qdrant? Deep dive into the architectural trade-offs.</div>
        <div class="q-intent">Interviewer's Intent: Tests vector database system architecture, network latency vs memory efficiency.</div>
    </div>
    <div class="a-body">
        <p><strong>1. Zero Inter-Process / Network Latency:</strong> Pinecone is a cloud-only API. Every query incurs 100-300 ms of TCP round-trip latency, plus TLS handshakes and JSON serialization. ChromaDB executes in-process inside the Python runtime via C++ bindings, yielding nearest-neighbor retrieval in <strong>$< 2\,\text{ms}$</strong> directly against local RAM/SSD.</p>
        <p><strong>2. Compliance & Air-Gapped Security:</strong> Financial institutions strictly forbid sending proprietary portfolio positions, trade ideas, or confidential research transcripts to third-party public cloud vector stores.</p>
        <p><strong>3. Zero Operational Complexity:</strong> Weaviate, Milvus, and Qdrant require running Docker containers, background daemon services, or Kubernetes clusters. ChromaDB persists cleanly to a single local directory (<code>chroma_db/</code>) with zero external DevOps dependencies.</p>
    </div>
</div>

<!-- Q22 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q22: Why AdaptLLM Finance-13B at Temperature 0.15? Why not generic Llama-3-8B or GPT-4o?</div>
        <div class="q-intent">Interviewer's Intent: Evaluates fine-tuning domain adaptation, inference economics, and parameter selection.</div>
    </div>
    <div class="a-body">
        <ul>
            <li><strong>Domain Adaptation vs Generic Instruction Models:</strong> Generic models (like Llama-3-8B or Mistral-7B) are trained on general internet crawl data. In financial audits, they struggle with Indian accounting nuances (PAT vs PBT, Consolidated vs Standalone, Promoter Pledges). AdaptLLM Finance-13B underwent domain-specific continued pre-training on financial filings, 10-K/10-Q reports, and earnings calls.</li>
            <li><strong>Quantization & Edge Inference:</strong> Quantized to <strong>4-bit Medium (`Q4_K_M`)</strong> via llama.cpp/Ollama, the model occupies only $\sim 8.5\,\text{GB}$ VRAM, running at $> 35 \text{ tokens/sec}$ on consumer workstations with zero cloud API token billing.</li>
            <li><strong>Why Temperature = 0.15:</strong>
                <br/>- $T \ge 0.7$ creates unacceptable sampling variance and numerical hallucinations.
                <br/>- $T = 0.0$ (greedy search) leads to repetitive phrasing and syntactic collapse in multi-paragraph financial syntheses.
                <br/>- $T = 0.15$ forces high probabilistic concentration on retrieved factual tokens while retaining natural syntactic transitions.
            </li>
        </ul>
    </div>
</div>

<!-- SECTION 7 -->
<div class="section-header">
    <h2>Section 7: Autonomous Agentic Orchestration (LangChain & LangGraph)</h2>
    <div class="sub">Multi-agent swarms, state machine graphs, cyclic self-correction, and Neural Entity Linking</div>
</div>

<!-- Q23 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q23: Why LangGraph instead of CrewAI, AutoGen, or custom Python while-loops?</div>
        <div class="q-intent">Interviewer's Intent: Probes deep into agent framework design, state machine guarantees, and execution control.</div>
    </div>
    <div class="a-body">
        <ul>
            <li><strong>The Flaw of CrewAI:</strong> Relies on fuzzy role-playing prompts (`Agent(role='Auditor')`). It is non-deterministic, has high latency, and agents frequently talk in circles, burning unnecessary tokens without guaranteeing structured outputs.</li>
            <li><strong>The Flaw of AutoGen:</strong> Centered on unstructured multi-agent conversational dialogues rather than strict production workflows. It lacks typed state management.</li>
            <li><strong>The LangGraph Advantage (Stateful Computation Graphs):</strong>
                <br/>1. <em>Explicit Typed State:</em> State is governed by a strict Pydantic / <code>TypedDict</code> schema (`AgentState`). Nodes are pure functions that take state and return explicit mutations.
                <br/>2. <em>Cyclic Self-Correction:</em> If the <code>FinancialAuditAgent</code> emits a response that fails the deterministic SQL unit contract, the graph transitions to a correction node with feedback, looping until the schema validates.
                <br/>3. <em>Time-Travel & Checkpointing:</em> State is checkpointed at every step. If a user interrupts or follows up with contextual references ("Compare that to its competitor"), the graph resumes from its saved memory snapshot without re-running earlier nodes.
            </li>
        </ul>
    </div>
</div>

<!-- Q24 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q24: How does your Neural Entity Linker (NEL) resolve colloquial stock tickers and conglomerate ambiguities?</div>
        <div class="q-intent">Interviewer's Intent: Tests practical NLP entity resolution and fuzzy matching in production financial interfaces.</div>
    </div>
    <div class="a-body">
        <p>In retail queries, users rarely type canonical exchange symbols like <code>TATAMOTORS.NS</code>. They type "tata motors", "adani ent", "m&m", or simply "tata".</p>
        <p><strong>Our Multi-Tier Entity Resolution Algorithm (`core/entity_resolver.py`):</strong></p>
        <ol>
            <li><strong>Canonical Exact Match & Alias Hash Map:</strong> Resolves standard acronyms instantly ($O(1)$) (e.g., "M&M" $\rightarrow$ <code>M&M.NS</code>, "TCS" $\rightarrow$ <code>TCS.NS</code>, "NIFTY" $\rightarrow$ <code>^NSEI</code>).</li>
            <li><strong>Jaro-Winkler & Token Set Ratio Fuzzy Matching:</strong> Evaluates lexical distance against the 2,000+ active NSE security master database for typo tolerance ("tatamotors" $\rightarrow$ <code>TATAMOTORS.NS</code>).</li>
            <li><strong>Conglomerate Disambiguation Agent:</strong> When an ambiguous parent name is detected (e.g., "Tata"), the agent detects high entropy across multiple subsidiaries. Rather than guessing, the agent triggers an interactive group response: <em>"Did you mean: [1] Tata Motors, [2] Tata Steel, [3] Tata Power, or [4] TCS?"</em> to prevent false order routing.</li>
        </ol>
    </div>
</div>

<!-- SECTION 8 -->
<div class="section-header">
    <h2>Section 8: Data Engineering, Storage Tiering & Database Concurrency</h2>
    <div class="sub">SQLite WAL mode, DuckDB vectorized SIMD, Parquet columnar partitioning, and why NoSQL/Redis were rejected</div>
</div>

<!-- Q25 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q25: Why SQLite with Write-Ahead Logging (WAL) mode for transactional operations? What happens during concurrent reads and writes?</div>
        <div class="q-intent">Interviewer's Intent: Deep database systems test. Probes knowledge of ACID engines, locks, and storage engine internals.</div>
    </div>
    <div class="a-body">
        <p><strong>The Default SQLite Bottleneck:</strong> By default, SQLite uses a rollback journal. Any write operation acquires an exclusive database lock, blocking all readers and throwing <code>sqlite3.OperationalError: database is locked</code> when concurrent ingestion jobs run.</p>
        <p><strong>How WAL (Write-Ahead Logging) Solves Concurrency:</strong></p>
        <div class="formula"><code>PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL;</code></div>
        <ul>
            <li><strong>Non-Blocking Concurrency:</strong> In WAL mode, writes are appended sequentially to a separate write-ahead log file (<code>market_data_v2.db-wal</code>). Readers continue reading from the unmodified database pages concurrently with zero locking. <strong>Writers do not block readers, and readers do not block writers.</strong></li>
            <li><strong>Sequential I/O Speed:</strong> Appending to the WAL log is a fast sequential disk operation, dramatically accelerating daily Bhavcopy ingestion across 2,000+ stocks. Periodic background checkpoints transfer WAL data back to the primary database cleanly.</li>
        </ul>
    </div>
</div>

<!-- Q26 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q26: Why add DuckDB and Parquet if SQLite is already in place? What was the need for two database engines?</div>
        <div class="q-intent">Interviewer's Intent: Tests understanding of OLTP (row-oriented) vs. OLAP (column-oriented) workloads in quantitative engineering.</div>
    </div>
    <div class="a-body">
        <p><strong>The OLTP vs OLAP Mismatch:</strong></p>
        <ul>
            <li><strong>SQLite is an OLTP (Row-Oriented) Engine:</strong> It stores complete rows contiguously on disk. If you query: <em>"Find the latest position for User A"</em>, SQLite finds and returns that single row in 0.1 ms. But if you query: <em>"Scan 6 years of closing prices across 1,000 stocks to compute rolling covariance"</em>, SQLite must load entire rows (including unused text and metadata) into memory, causing massive disk I/O bottlenecks.</li>
            <li><strong>DuckDB + Parquet is an OLAP (Columnar) Engine:</strong>
                <br/>1. <em>Column Pruning:</em> Only the requested columns (<code>date</code>, <code>close</code>) are read from disk; unused columns are never touched.
                <br/>2. <em>Vectorized Execution (SIMD):</em> DuckDB processes data in memory chunks of 2,048 rows using modern CPU SIMD vector registers, computing aggregations 5x to 10x faster than row-by-row iteration.
                <br/>3. <em>High Compression:</em> Parquet dictionary encoding and Snappy/ZSTD compression reduces raw financial time-series footprints by ~75%.
            </li>
        </ul>
        <div class="callout">
            <strong>Clear Division of Responsibility:</strong>
            <br/>- <strong>SQLite (WAL):</strong> Live order book, portfolio state, real-time tick ingestion, ACID transactions.
            <br/>- <strong>DuckDB / Parquet:</strong> Multi-year quantitative backtesting, feature engineering, and vectorized matrix sweeps.
        </div>
    </div>
</div>

<!-- Q27 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q27: Why did you deliberately reject Redis, PostgreSQL, and NoSQL databases like MongoDB?</div>
        <div class="q-intent">Interviewer's Intent: Evaluates pragmatic architecture decisions and hardware-conscious system design over trendy tech stacks.</div>
    </div>
    <div class="a-body">
        <ul>
            <li><strong>Why Not Redis?</strong> Redis requires 100% of data to reside in RAM. Holding our 13+ GB historical database entirely in RAM is memory-inefficient and expensive. Furthermore, Redis lacks native relational joins and vectorized mathematical functions, forcing cumbersome application-layer wrangling.</li>
            <li><strong>Why Not PostgreSQL?</strong> Postgres requires running a separate background client-server daemon. Every query incurs TCP/IP loopback overhead and inter-process serialization penalties (10-50 ms), whereas embedded SQLite/DuckDB access memory directly via zero-copy C-pointers (0.01 ms). Postgres also introduces external deployment friction (user roles, connection poolers, port management).</li>
            <li><strong>Why Not MongoDB / NoSQL?</strong> Financial data is strictly relational and tabular. MongoDB's JSON/BSON document schema repeats field names for every tick (<code>{"open": 1500, "close": 1505}</code>), bloating storage by 4x and thrashing CPU cache. Furthermore, NoSQL lacks the strict ACID multi-table transactional guarantees needed for portfolio cash and share accounting.</li>
        </ul>
    </div>
</div>

<!-- SECTION 9 -->
<div class="section-header">
    <h2>Section 9: Derivatives Microstructure, Institutional Positioning & Alternative Alpha</h2>
    <div class="sub">Participant Open Interest (FII/DII), bulk/block deal tracking, corporate actions, and FinBERT news sentiment</div>
</div>

<!-- Q28 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q28: How do you extract predictive alpha from NSE Participant Open Interest (FII, DII, Pro, Client)?</div>
        <div class="q-intent">Interviewer's Intent: Tests practical Indian derivatives microstructure knowledge and institutional positioning analysis.</div>
    </div>
    <div class="a-body">
        <p>In <code>core/tools/smart_money_tool.py</code> and <code>download_participant_oi.py</code>, we track daily derivatives positioning across four institutional segments: Foreign Institutional Investors (FII), Domestic Institutional Investors (DII), Proprietary Desks (PRO), and Retail Clients.</p>
        <p><strong>The Core Microstructure Asymmetry:</strong></p>
        <ul>
            <li><strong>Retail (Client) vs. FII/PRO Divergence:</strong> Retail traders are consistently net long calls and short puts at market tops (over-leveraged optimism) and net short futures at market bottoms. Proprietary desks and FIIs take the counter-party liquidity.</li>
            <li><strong>FII Long-to-Short Futures Ratio:</strong>
                <div class="formula">$\text{Ratio}_{\text{FII}} = \frac{\text{FII Index Futures Long OI}}{\text{FII Index Futures Short OI}}$</div>
                - When $\text{Ratio}_{\text{FII}} < 0.20$ (FIIs hold 80%+ short futures), the market enters an <em>extreme oversold / short squeeze trap</em> zone.
                <br/>- When $\text{Ratio}_{\text{FII}} > 0.85$, the market is overextended, and long equity signals are gated with tighter trailing stops.
            </li>
            <li><strong>Index Options Put-Call Ratio (PCR):</strong> PCR of Open Interest combined with Max Pain analysis defines the institutional gamma pinning level for weekly expiry cycles.</li>
        </ul>
    </div>
</div>

<!-- Q29 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q29: How do you separate signal from noise in NSE Bulk and Block Deals?</div>
        <div class="q-intent">Interviewer's Intent: Evaluates understanding of smart money flow versus disguised institutional wash sales or index rebalancing.</div>
    </div>
    <div class="a-body">
        <p>A common mistake is assuming every Bulk Deal ($> 0.5\%$ of company shares) represents an informed directional bet.</p>
        <p><strong>Our Multi-Stage Filtering Heuristic (`core/tools/smart_money_deals_tool.py`):</strong></p>
        <ol>
            <li><strong>Exclusion of High-Frequency Arbitrage / Intraday Churn:</strong> If an entity buys 500,000 shares and sells 500,000 shares in the same bulk deal log on the same day, this is market-making or jobbing arbitrage. It is immediately flagged as noise and scrubbed.</li>
            <li><strong>Promoter vs Non-Promoter Identification:</strong> Promoter sales due to loan pledging or regulatory dilution are categorized separately from strategic institutional buying (e.g., marquee sovereign wealth funds).</li>
            <li><strong>Delivery-to-Traded Volume Correlation:</strong> We cross-reference bulk deals with end-of-day security-wise delivery percentages. A true accumulation signal occurs when a bulk buy coincides with delivery percentage $> 70\%$ and price closes in the upper quartile of the daily range.</li>
        </ol>
    </div>
</div>

<!-- Q30 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q30: How do you adjust 20-year historical OHLCV data for Corporate Actions (Splits, Bonuses, Rights Issues)?</div>
        <div class="q-intent">Interviewer's Intent: Crucial data engineering question. Unadjusted price series create artificial 10x drops that destroy quant backtests.</div>
    </div>
    <div class="a-body">
        <p>When a stock splits 10-for-1, the unadjusted closing price drops from ₹1,000 to ₹100 overnight. A naive backtest or ML model sees a -90% crash, producing false sell signals and corrupted moving averages.</p>
        <p><strong>Our Backward-Adjustment Algorithm (`download_corporate_actions.py`):</strong></p>
        <ul>
            <li>We parse official NSE corporate action feeds for split ratios $S$ and bonus ratios $B:A$.</li>
            <li>On the ex-date, we calculate the adjustment multiplier $m = \frac{1}{\text{SplitRatio} \times (1 + B/A)}$.</li>
            <li>We apply the multiplier backwards to all historical prices prior to the ex-date:
                <div class="formula">$\text{Price}_{t < \text{ex}} \leftarrow \text{Price}_t \times m, \quad \text{Volume}_{t < \text{ex}} \leftarrow \text{Volume}_t / m$</div>
            </li>
            <li>This preserves true compounding returns, relative volatility, and dividend-adjusted Total Return Index (TRI) parity without retroactive data leakage.</li>
        </ul>
    </div>
</div>

<!-- Q31 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q31: How is FinBERT utilized for news sentiment analysis? Detail the batch pipeline and entity attribution.</div>
        <div class="q-intent">Interviewer's Intent: Tests practical domain-specific NLP implementation and handling noisy web feeds.</div>
    </div>
    <div class="a-body">
        <p>In <code>core/finbert_batch.py</code> and <code>core/sentiment_external.py</code>, we track financial headlines from three distinct RSS and exchange news feeds:</p>
        <ol>
            <li><strong>Why FinBERT over VADER or RoBERTa:</strong> General sentiment models misclassify financial vernacular. For example, <em>"Company increases loan loss provisions"</em> sounds positive to VADER (due to "increases"), but FinBERT correctly classifies it as strongly negative (credit risk expansion).</li>
            <li><strong>Entity Attribution & Co-Reference:</strong> A headline like <em>"Reliance surges 4% while Jio Financial falls on spin-off concerns"</em> contains opposing sentiments for related entities. We extract sentence-level dependency parse trees to attribute sentiment polarity strictly to the target ticker entity.</li>
            <li><strong>Asymmetric Sentiment Decay:</strong> Sentiment does not remain static. We apply an exponential decay half-life of <strong>36 hours</strong>:
                <div class="formula">$S_{\text{effective}}(t) = S_0 \cdot e^{-\lambda \Delta t}$</div>
                This ensures news sentiment amplifies breakout setups for the immediate session but does not pollute long-term technical and fundamental scoring pillars.
            </li>
        </ol>
    </div>
</div>

<!-- SECTION 10 -->
<div class="section-header">
    <h2>Section 10: Production Engineering, Failures, and Post-Mortem Insights</h2>
    <div class="sub">Production pipeline monitoring, live pilot findings, design trade-offs, and future quantitative roadmap</div>
</div>

<!-- Q32 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q32: In your measured pilot on 29 October 2026, DuckDB was 1.68x faster than SQLite on ML reads, yet you kept the UI path on SQLite. Explain this engineering trade-off.</div>
        <div class="q-intent">Interviewer's Intent: Evaluates engineering maturity. Do you adopt new tools blindly or do you respect adoption criteria and production complexity?</div>
    </div>
    <div class="a-body">
        <p><strong>The Benchmark Results (29 October 2026 Audit):</strong></p>
        <ul>
            <li>Exported 696,037 rows across 6 years into versioned Parquet snapshots in ~42 seconds.</li>
            <li>A full-universe 3-year ML price-row scan clocked <strong>2.08 seconds on DuckDB/Parquet vs. 3.51 seconds on SQLite</strong> (a 1.68x speedup with exact row parity).</li>
            <li>However, a single-ticker 5-year nearest-close ranking query was actually <strong>slower on the Parquet snapshot (0.093s) than on indexed SQLite (0.040s)</strong> due to Parquet metadata parsing overhead for small point reads.</li>
        </ul>
        <p><strong>The Decision:</strong></p>
        <p>We established a strict production adoption gate: an alternative storage engine must deliver a minimum <strong>2.0x performance gain</strong> to justify the added operational complexity of maintaining dual storage pipelines. Because 1.68x fell short of the 2.0x gate, and SQLite with WAL mode already handled UI point queries in under 50 ms, we deliberately kept the production UI path on SQLite, keeping the Parquet/DuckDB pipeline as an opt-in analytical batch lane.</p>
    </div>
</div>

<!-- Q33 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q33: What happens when an external data source (e.g., NSE Bhavcopy server) fails to update or delivers corrupted files?</div>
        <div class="q-intent">Interviewer's Intent: Tests production resilience, fault tolerance, data validation, and automated failover pipelines.</div>
    </div>
    <div class="a-body">
        <p>External exchange websites frequently change URL structures, throttle IP addresses, or post delayed Bhavcopy files.</p>
        <p><strong>Our Automated Fault-Tolerance Hierarchy (`core/scheduler.py`):</strong></p>
        <ol>
            <li><strong>Schema & Parity Gate:</strong> Before committing any downloaded Bhavcopy into SQLite, an ingestion validator checks:
                <br/>- Minimum record count ($\ge 1,800$ active symbols).
                <br/>- Zero null values in critical columns (<code>open, high, low, close, volume</code>).
                <br/>- Date timestamp matches today's settlement date.
            </li>
            <li><strong>Automated Fallback to Secondary Mirrors:</strong> If the primary NSE endpoint fails or returns HTTP 403/500, the ingestion pipeline retries with exponential backoff and automatically switches to secondary mirrors (BSE official feed or authenticated Yahoo Finance EOD poller).</li>
            <li><strong>Database Transaction Rollback:</strong> Ingestion runs inside an explicit SQLite transaction block (`BEGIN TRANSACTION`). If validation fails halfway through, the transaction rolls back cleanly, preventing database corruption.</li>
        </ol>
    </div>
</div>

<!-- Q34 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q34: What was the biggest quantitative failure or surprise you encountered during live market execution, and how did you fix it?</div>
        <div class="q-intent">Interviewer's Intent: Every real quantitative project encounters live market failure. This tests honesty, diagnostic ability, and engineering maturity.</div>
    </div>
    <div class="a-body">
        <p><strong>The Failure: Pre-Market Gap Open Slippage in Momentum Setups:</strong></p>
        <ul>
            <li>In our early backtests, the engine identified high-conviction breakout setups based on day $T$'s close and assumed execution at day $T+1$'s open price.</li>
            <li>In live trading, when a stock showed strong institutional accumulation and positive news sentiment, it didn't open at the previous close—it <strong>gapped up 2.5% to 4.0%</strong> at the 9:15 AM market open. Buying at the market open meant we were buying at the absolute peak of the retail opening frenzy, frequently getting caught in morning profit-booking reversals.</li>
        </ul>
        <p><strong>The Architectural Fix:</strong></p>
        <ul>
            <li>We introduced an <strong>Intraday Reversal & Gap Gate (`core/intraday_reversal_engine.py`)</strong>:
                <br/>1. If an asset gaps up $> 1.5 \times \text{ATR}_{14}$, direct market-on-open orders are strictly blocked.
                <br/>2. The engine waits for the first 15-minute Opening Range Breakout (ORB) to establish the initial balance.
                <br/>3. Orders are only placed as limit orders on a pullback to the VWAP or the Volume Profile Point of Control (POC), ensuring our execution price is anchored to institutional value rather than chasing gap-up retail FOMO.
            </li>
        </ul>
    </div>
</div>

<!-- Q35 -->
<div class="qa-card">
    <div class="q-header">
        <div class="q-title">Q35: Summarize the end-to-end lifecycle of a trade inside Vprofitables from data ingestion to exit.</div>
        <div class="q-intent">Interviewer's Intent: The ultimate wrap-up question. Tests your ability to synthesize the entire system end-to-end cleanly and cohesively.</div>
    </div>
    <div class="a-body">
        <ol>
            <li><strong>Ingestion (EOD 16:00 IST):</strong> Scheduled workers fetch NSE Bhavcopy, participant open interest, bulk deals, and corporate actions, committing them into SQLite (WAL mode).</li>
            <li><strong>Online ML Incremental Update (16:30 IST):</strong> Features are normalized via running Welford EWMA. The <code>SGDClassifier</code> ensemble calls <code>partial_fit</code>, incrementally updating decision boundaries in milliseconds.</li>
            <li><strong>Cycle & Microstructure Scanning (17:00 IST):</strong> The CWT Morlet engine computes instantaneous phase alignment across stocks outside the Cone of Influence. The Wyckoff engine identifies institutional absorption springs and Volume Profile order blocks.</li>
            <li><strong>Statistical Arbitrage Screening:</strong> Cointegrated pairs with spread $Z \le -2.0$ are screened for microstructure confirmation.</li>
            <li><strong>Multi-Pillar Consensus Scoring:</strong> Setups are evaluated across 5 pillars (Technicals/Wavelets, ML conviction, Smart Money/OI, Fundamentals, and FinBERT Sentiment). Setups exceeding the 80% consensus threshold pass to Risk Gates.</li>
            <li><strong>Risk Sizing & Order Placement:</strong> Fractional Kelly (0.25x) sizes the position inverted by asset volatility and capped by 1-day 99% CVaR limits.</li>
            <li><strong>RAG Copilot & Telemetry:</strong> Autonomous LangGraph agents surface the quantitative thesis, audited financials, and concall guidance to the desk PWA terminal.</li>
            <li><strong>Dynamic Exit Execution:</strong> The position is actively managed via trailing volatility stops, Wyckoff distribution phase triggers, or harmonic CWT phase reversal detection.</li>
        </ol>
    </div>
</div>

</body>
</html>
"""

def generate_pdf():
    output_pdf_path = os.path.abspath("Vprofitables_End_To_End_Quant_DS_Interview_Master_Guide.pdf")
    html_temp_path = os.path.abspath("temp_interview_guide.html")
    
    with open(html_temp_path, "w", encoding="utf-8") as f:
        f.write(HTML_CONTENT)
        
    print(f"HTML written to {html_temp_path}. Launching Playwright Chromium...")
    
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(f"file:///{html_temp_path.replace(os.sep, '/')}", wait_until="networkidle")
        
        page.pdf(
            path=output_pdf_path,
            format="A4",
            print_background=True,
            margin={
                "top": "20mm",
                "bottom": "20mm",
                "left": "18mm",
                "right": "18mm"
            }
        )
        browser.close()
        
    print(f"Successfully generated PDF: {output_pdf_path}")
    if os.path.exists(html_temp_path):
        os.remove(html_temp_path)

if __name__ == "__main__":
    generate_pdf()
