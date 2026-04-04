import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from app.ai_service import analyze_anomaly
from app.config import settings
from app.history import SpeedHistory
from app.rules import evaluate_anomalies
from app.schemas import AIInsight, AnomalyContext, Incident, RoadState
from app.simulator import run_simulator_loop
from app.state_store import read_state

state_path = Path(settings.state_path)
history = SpeedHistory()
_stop_sim: asyncio.Event | None = None
_sim_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управляет жизненным циклом приложения: запускает симулятор трафика при старте и останавливает при завершении."""
    global _stop_sim, _sim_task
    _stop_sim = asyncio.Event()
    _sim_task = asyncio.create_task(
        run_simulator_loop(state_path, history, _stop_sim)
    )
    yield
    if _stop_sim:
        _stop_sim.set()
    if _sim_task:
        await _sim_task


app = FastAPI(title="Almaty Traffic MVP", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    """Проверяет здоровье приложения, возвращает статус OK для мониторинга."""
    return {"status": "ok"}


@app.get("/")
async def root():
    """Возвращает главную HTML-страницу с веб-интерфейсом мониторинга трафика Алматы."""
    return HTMLResponse(
        """
<!doctype html>
<html lang="ru">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Almaty Traffic MVP</title>
    <style>
      :root {
        --bg: #050714;
        --card: rgba(10, 18, 43, 0.96);
        --border-subtle: rgba(255, 255, 255, 0.04);
        --accent: #3fd1b5;
        --accent-soft: rgba(63, 209, 181, 0.18);
        --danger: #ff4d6a;
        --warn: #ffb53c;
        --text-main: #f5f7ff;
        --text-muted: rgba(214, 222, 255, 0.72);
      }

      * { box-sizing: border-box; }
      body {
        margin: 0;
        min-height: 100vh;
        font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        color: var(--text-main);
        background:
          radial-gradient(circle at 10% 0%, rgba(108, 92, 231, 0.40), transparent 55%),
          radial-gradient(circle at 90% 0%, rgba(46, 213, 115, 0.32), transparent 55%),
          linear-gradient(180deg, #050714 0%, #02030a 60%, #000000 100%);
      }
      .page {
        max-width: 1180px;
        margin: 0 auto;
        padding: 16px 14px 40px;
      }
      header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        padding: 14px 18px;
        border-radius: 16px;
        background: linear-gradient(135deg, rgba(22, 34, 81, 0.9), rgba(20, 48, 90, 0.96));
        box-shadow: 0 22px 40px rgba(0, 0, 0, 0.6);
        margin-bottom: 14px;
        border: 1px solid rgba(170, 196, 255, 0.24);
      }
      .logo-block {
        display: flex;
        align-items: center;
        gap: 12px;
      }
      .logo-circle {
        width: 40px;
        height: 40px;
        border-radius: 50%;
        background:
          radial-gradient(circle at 30% 20%, #ffffff 0, rgba(255,255,255,0) 40%),
          linear-gradient(145deg, #3fd1b5, #71e0ff 40%, #f9f871 100%);
        position: relative;
        box-shadow: 0 0 22px rgba(63, 209, 181, 0.9);
      }
      .logo-circle::after {
        content: "";
        position: absolute;
        inset: 30% 22% 16% 22%;
        border-radius: 40% 40% 8px 8px;
        background: rgba(5, 7, 20, 0.9);
      }
      .title-main {
        font-size: 18px;
        font-weight: 650;
      }
      .title-sub {
        font-size: 12px;
        color: var(--text-muted);
      }
      .header-meta {
        text-align: right;
        font-size: 12px;
        color: var(--text-muted);
      }
      .badge-city {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 10px;
        border-radius: 999px;
        background: rgba(0, 0, 0, 0.35);
        border: 1px solid rgba(255, 255, 255, 0.12);
        margin-bottom: 4px;
      }
      .badge-dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--accent);
        box-shadow: 0 0 10px rgba(63, 209, 181, 0.9);
      }

      .layout {
        display: grid;
        grid-template-columns: minmax(0, 2fr) minmax(0, 1.4fr);
        gap: 14px;
      }
      @media (max-width: 900px) {
        .layout {
          grid-template-columns: minmax(0, 1fr);
        }
      }

      .card {
        background: var(--card);
        padding: 12px 14px;
        border-radius: 14px;
        border: 1px solid var(--border-subtle);
        box-shadow: 0 12px 28px rgba(0, 0, 0, 0.55);
        backdrop-filter: blur(16px);
      }
      h1, h2, h3 { margin: 0; }
      .section-title {
        font-size: 14px;
        font-weight: 600;
        margin-bottom: 8px;
        display: flex;
        justify-content: space-between;
        align-items: center;
      }
      .section-title span {
        font-size: 11px;
        color: var(--text-muted);
        font-weight: 400;
      }
      .row {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
      }
      .top-item {
        flex: 1;
        min-width: 180px;
        padding: 10px;
        border-radius: 12px;
        background: radial-gradient(circle at 0 0, rgba(63, 209, 181, 0.18), transparent 55%), #0a142f;
        border: 1px solid rgba(140, 185, 255, 0.18);
      }
      .top-item-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        margin-bottom: 6px;
      }
      .route-dot {
        width: 9px;
        height: 9px;
        border-radius: 50%;
        background: var(--accent);
        box-shadow: 0 0 12px rgba(63, 209, 181, 0.9);
        flex: 0 0 auto;
      }
      .top-item-title {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        font-size: 13px;
        font-weight: 700;
      }
      .top-item-sub {
        font-size: 11px;
        color: var(--text-muted);
      }
      .kv {
        min-width: 180px;
        flex: 1;
        padding: 10px;
        border-radius: 10px;
        background: radial-gradient(circle at 0 0, rgba(63, 209, 181, 0.15), transparent 55%),
                    #0a142f;
        border: 1px solid rgba(140, 185, 255, 0.18);
      }
      .kv-label {
        font-size: 12px;
        color: var(--text-muted);
      }
      .kv-value {
        margin-top: 2px;
        font-size: 13px;
      }
      .bar {
        height: 9px;
        border-radius: 999px;
        background: #1b2341;
        overflow: hidden;
        margin-top: 6px;
      }
      .fill {
        height: 100%;
        width: 0%;
        background: linear-gradient(90deg,#3fd1b5,#f9f871,#ff4d6a);
        box-shadow: 0 0 12px rgba(255, 77, 106, 0.6);
      }

      .muted { color: var(--text-muted); font-size: 12px; }
      .loading { opacity: 0.8; }

      table { width: 100%; border-collapse: collapse; font-size: 12px; }
      th, td { padding: 6px 6px; border-bottom: 1px solid rgba(255,255,255,0.04); text-align: left; }
      th { color: #c8d2ff; font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; }

      .pill {
        display: inline-flex;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 600;
      }
      .pill-high { background: rgba(255, 77, 106, 0.16); color: #ff6f86; }
      .pill-medium { background: rgba(255, 181, 60, 0.16); color: #ffca6e; }
      .pill-low { background: rgba(63, 209, 181, 0.16); color: #62e8c8; }

      .assistant-block b { color: #f8f9ff; }

      .top-map svg { display: block; width: 100%; height: auto; }
      .top-road-label { font-size: 12px; font-weight: 700; fill: rgba(245,247,255,0.92); }
      .top-road-score { font-size: 10px; font-weight: 600; fill: rgba(214,222,255,0.75); }

      .map-card {
        position: relative;
        overflow: hidden;
      }
      .mountains {
        position: absolute;
        inset: auto -40px 0;
        height: 90px;
        background:
          linear-gradient(180deg, rgba(5, 7, 20, 0) 0%, #050714 75%),
          linear-gradient(140deg, #141b3a 0%, #050814 55%, #010108 100%);
        clip-path: polygon(0 70%, 15% 45%, 30% 62%, 47% 40%, 63% 60%, 78% 35%, 92% 52%, 100% 30%, 100% 100%, 0 100%);
        opacity: 0.85;
      }
      .map-grid {
        position: relative;
        margin-top: 8px;
        border-radius: 12px;
        background: radial-gradient(circle at 10% 0%, rgba(63, 209, 181, 0.28), transparent 55%),
                    radial-gradient(circle at 90% 0%, rgba(249, 248, 113, 0.18), transparent 55%),
                    #06091b;
        border: 1px solid rgba(146, 189, 255, 0.3);
        padding: 8px 8px 70px;
      }
      .map-grid::before {
        content: "";
        position: absolute;
        inset: 18px 8px 72px;
        background-image: linear-gradient(rgba(255,255,255,0.07) 1px, transparent 1px),
                          linear-gradient(90deg, rgba(255,255,255,0.07) 1px, transparent 1px);
        background-size: 22px 22px;
        opacity: 0.35;
        pointer-events: none;
      }
      .road-pill {
        position: relative;
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 3px 9px;
        border-radius: 999px;
        font-size: 11px;
        background: rgba(4, 10, 32, 0.7);
        border: 1px solid rgba(163, 201, 255, 0.32);
        box-shadow: 0 0 12px rgba(0, 0, 0, 0.7);
      }
      .road-dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #3fd1b5;
        box-shadow: 0 0 12px rgba(63, 209, 181, 0.9);
      }
      .road-pill.warn .road-dot { background: #ffb53c; box-shadow: 0 0 12px rgba(255, 181, 60, 0.9); }
      .road-pill.danger .road-dot { background: #ff4d6a; box-shadow: 0 0 12px rgba(255, 77, 106, 0.95); }

      .road-pill.voad { position: absolute; left: 16px; top: 18px; }
      .road-pill.afarabi { position: absolute; right: 22px; top: 44px; }
      .road-pill.abay { position: absolute; left: 30px; top: 76px; }
      .road-pill.saina { position: absolute; right: 18px; top: 94px; }

      .hint {
        margin-top: 6px;
        font-size: 11px;
        color: var(--text-muted);
      }
    </style>
  </head>
  <body>
    <div class="page">
      <header>
        <div class="logo-block">
          <div class="logo-circle"></div>
          <div>
            <div class="badge-city">
              <span class="badge-dot"></span>
              <span>Алматы · живой трафик MVP</span>
            </div>
            <div class="title-main">Almaty Traffic Control</div>
            <div class="title-sub">Прототип ассистента для дорожного центра</div>
          </div>
        </div>
        <div class="header-meta">
          <div>Обновление данных ~каждые 5 секунд</div>
          <div class="muted">Источник: имитация данных (демо)</div>
        </div>
      </header>

      <div class="layout">
        <div class="col-left">
          <div class="card">
            <div class="section-title">
              <div>Текущие инциденты</div>
              <span>Rule-based триггеры</span>
            </div>
            <div id="incidents" class="muted">Загрузка...</div>
          </div>

          <div class="card map-card" style="margin-top: 10px;">
            <div class="section-title">
              <div>Карта загрузки Алматы</div>
              <span>Баллы затора 0–10</span>
            </div>
            <div class="map-grid">
              <div class="road-pill voad danger">
                <span class="road-dot"></span>
                <span>ВОАД</span>
              </div>
              <div class="road-pill afarabi warn">
                <span class="road-dot"></span>
                <span>Аль-Фараби</span>
              </div>
              <div class="road-pill abay">
                <span class="road-dot"></span>
                <span>Абая</span>
              </div>
              <div class="road-pill saina warn">
                <span class="road-dot"></span>
                <span>Саина–Райымбек</span>
              </div>
              <div class="row" id="congestion" style="margin-top: 78px;"></div>
            </div>
            <div class="mountains"></div>
            <div class="hint">Сегменты и баллы имитируются, но логика аномалий соответствует реальным правилам.</div>
          </div>
        </div>

        <div class="col-right">
          <div class="card">
            <div class="section-title">
              <div>AI‑Ассистент</div>
              <span>Что · Насколько плохо · Что делать</span>
            </div>
            <div id="assistant" class="assistant-block muted loading">Загрузка...</div>
          </div>

          <div class="card" style="margin-top: 14px;">
            <div class="section-title">
              <div>Карта загруженности</div>
              <span>ТОП улиц по баллам</span>
            </div>
            <div id="top_roads" class="top-map">
              <svg id="topRoadSvg" viewBox="0 0 320 220" xmlns="http://www.w3.org/2000/svg" aria-label="Top roads map">
                <defs>
                  <filter id="glow">
                    <feGaussianBlur stdDeviation="3.5" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                </defs>

                <!-- Basemap -->
                <rect x="10" y="10" width="300" height="200" rx="14" fill="rgba(3,8,25,0.55)" stroke="rgba(146,189,255,0.28)" />
                <g opacity="0.35">
                  <path d="M 30 70 L 290 70" stroke="rgba(255,255,255,0.18)" stroke-width="1"/>
                  <path d="M 30 110 L 290 110" stroke="rgba(255,255,255,0.18)" stroke-width="1"/>
                  <path d="M 60 30 L 60 190" stroke="rgba(255,255,255,0.12)" stroke-width="1"/>
                  <path d="M 160 30 L 160 190" stroke="rgba(255,255,255,0.12)" stroke-width="1"/>
                  <path d="M 260 30 L 260 190" stroke="rgba(255,255,255,0.12)" stroke-width="1"/>
                </g>

                <!-- Roads (colored by JS) -->
                <!-- Мини-схема: избегаем лишних пересечений и делаем направления «читабельными» -->
                <path id="road-voad" d="M 35 175 C 70 140, 125 120, 165 108 C 205 96, 235 82, 290 70" stroke="#3fd1b5" stroke-width="12" stroke-linecap="round" fill="none" opacity="0.55" filter="url(#glow)"/>
                <path id="road-al_farabi" d="M 40 110 L 285 110" stroke="#3fd1b5" stroke-width="12" stroke-linecap="round" fill="none" opacity="0.55" filter="url(#glow)"/>
                <path id="road-abay" d="M 165 30 L 165 190" stroke="#3fd1b5" stroke-width="12" stroke-linecap="round" fill="none" opacity="0.55" filter="url(#glow)"/>
                <path id="road-saina_rayimbek" d="M 55 160 L 285 55" stroke="#3fd1b5" stroke-width="12" stroke-linecap="round" fill="none" opacity="0.55" filter="url(#glow)"/>

                <!-- Labels -->
                <g>
                  <text id="label-voad" x="48" y="160" class="top-road-label" text-anchor="start">ВОАД</text>
                  <text id="score-voad" x="48" y="176" class="top-road-score" text-anchor="start">—/10</text>

                  <text id="label-al_farabi" x="160" y="102" class="top-road-label" text-anchor="middle">Аль‑Фараби</text>
                  <text id="score-al_farabi" x="160" y="118" class="top-road-score" text-anchor="middle">—/10</text>

                  <text id="label-abay" x="182" y="42" class="top-road-label" text-anchor="start">Абая</text>
                  <text id="score-abay" x="182" y="58" class="top-road-score" text-anchor="start">—/10</text>

                  <text id="label-saina_rayimbek" x="220" y="170" class="top-road-label" text-anchor="start">Саина‑Райымбек</text>
                  <text id="score-saina_rayimbek" x="220" y="186" class="top-road-score" text-anchor="start">—/10</text>
                </g>
              </svg>
              <div id="top_roads_status" class="muted" style="margin-top:8px;">Загрузка...</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <script>
      const $ = (id) => document.getElementById(id);

      function priorityColor(p) {
        if (p === "High") return "#ff4d4d";
        if (p === "Medium") return "#ffb020";
        return "#29c36a";
      }

      function renderIncidents(items) {
        if (!items || items.length === 0) {
          $("incidents").innerHTML = '<div class="muted">Инцидентов по правилам сейчас нет. Подождите 5–20 минут (для демо).</div>';
          return;
        }
        const rows = items.map((it) => {
          const c = priorityColor(it.priority);
          return `
            <tr>
              <td><span style="color:${c}; font-weight:700">${it.priority}</span></td>
              <td>${it.title}</td>
              <td class="muted">${it.segment_id}</td>
            </tr>`;
        }).join("");
        $("incidents").innerHTML = `
          <table>
            <thead><tr><th>Приоритет</th><th>Что произошло</th><th>Сегмент</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>`;
      }

      function renderCongestion(state) {
        const mc = state?.map_congestion || {};
        const zones = [
          ["al_farabi", "Аль-Фараби"],
          ["abay", "Абая"],
          ["saina_rayimbek", "Саина–Райымбек"]
        ];
        $("congestion").innerHTML = zones.map(([key, label]) => {
          const v = mc[key] ?? 0;
          const pct = Math.max(0, Math.min(10, v)) * 10; // 0..100
          return `
            <div class="kv">
              <div>${label}: <b>${v}/10</b></div>
              <div class="bar"><div class="fill" style="width:${pct}%;"></div></div>
            </div>`;
        }).join("");
      }

      function priorityColorFromScore(v) {
        if (v >= 8) return { dot: "#ff4d6a", pill: "pill-high" };
        if (v >= 5) return { dot: "#ffb53c", pill: "pill-medium" };
        return { dot: "#3fd1b5", pill: "pill-low" };
      }

      function scoreFromSegment(seg, mapScore) {
        // Если есть баллы из "карты" — используем их.
        if (typeof mapScore === "number") return Math.max(0, Math.min(10, mapScore));
        // Иначе оцениваем по скорости и плотности (для демо/ВОАД).
        const speed = Number(seg?.avg_speed_kmh ?? 0);
        const density = Number(seg?.flow_density ?? 0);
        const speedScore = Math.max(0, Math.min(10, Math.round((50 - speed) / 5)));
        const densityScore = Math.max(0, Math.min(10, Math.round(density * 10)));
        return Math.max(0, Math.min(10, Math.round(speedScore * 0.6 + densityScore * 0.4)));
      }

      function renderTopRoads(state) {
        const st = state || {};
        const mc = st?.map_congestion || {};
        const segs = st?.segments || [];

        const labels = {
          voad: "ВОАД",
          al_farabi: "Аль‑Фараби",
          abay: "Абая",
          saina_rayimbek: "Саина‑Райымбек"
        };

        const scoredById = {};
        segs.forEach(seg => {
          const id = seg?.id;
          const mapScore = mc?.[id];
          const score = scoreFromSegment(seg, mapScore);
          scoredById[id] = score;
        });

        const order = ["voad", "al_farabi", "abay", "saina_rayimbek"];
        const top = order
          .map(id => ({ id, score: scoredById[id] ?? 0 }))
          .sort((a, b) => b.score - a.score);

        const hasAny = top.some(x => Number(x.score) > 0 || scoredById[x.id] !== undefined);
        if (!hasAny) {
          $("top_roads_status").innerHTML = "Нет данных";
          return;
        }

        $("top_roads_status").innerHTML = "Подкрашено по баллам затора (0–10)";

        top.forEach(({ id, score }) => {
          const c = priorityColorFromScore(score);
          const opacity = Math.max(0.25, Math.min(1, 0.25 + score * 0.07));
          const width = Math.max(8, Math.min(20, 10 + score * 0.75));

          const roadEl = document.getElementById(`road-${id}`);
          if (roadEl) {
            roadEl.setAttribute("stroke", c.dot);
            roadEl.setAttribute("opacity", String(opacity));
            roadEl.setAttribute("stroke-width", String(width));
          }

          const scoreEl = document.getElementById(`score-${id}`);
          if (scoreEl) scoreEl.textContent = `${score}/10`;
          const labelEl = document.getElementById(`label-${id}`);
          if (labelEl && labels[id]) labelEl.textContent = labels[id];
        });
      }

      function renderAssistant(ai) {
        if (!ai) {
          $("assistant").innerHTML = '<div class="muted">Нет данных</div>';
          return;
        }
        $("assistant").innerHTML = `
          <div><b>Что:</b> ${ai.what ?? ""}</div>
          <div style="margin-top:8px"><b>Насколько плохо:</b> ${ai.how_bad ?? ""}</div>
          <div style="margin-top:8px"><b>Что делать:</b> ${ai.what_to_do ?? ""}</div>`;
      }

      async function refresh() {
        try {
          const [inc, st, ai] = await Promise.all([
            fetch('/api/incidents').then(r => r.json()),
            fetch('/api/state').then(r => r.json()),
            fetch('/api/assistant').then(r => r.json()),
          ]);
          renderIncidents(inc);
          renderCongestion(st);
          renderTopRoads(st);
          renderAssistant(ai);
        } catch (e) {
          $("incidents").innerHTML = '<div class="muted">Ошибка загрузки. Проверьте, что сервер запущен.</div>';
          $("assistant").innerHTML = '<div class="muted">Ошибка загрузки.</div>';
        }
      }

      refresh();
      setInterval(refresh, 5000);
    </script>
  </body>
</html>
        """.strip()
    )


@app.get("/api/root")
async def api_root():
    """Возвращает информацию о сервисе и доступных API эндпоинтах."""
    return {
        "service": "Almaty Traffic MVP",
        "status": "ok",
        "endpoints": [
            "/health",
            "/docs",
            "/api/state",
            "/api/incidents",
            "/api/assistant",
        ],
    }


@app.get("/api/state", response_model=RoadState)
async def get_state():
    """Возвращает текущее состояние дорожного трафика: сегменты, транспорт, congestion."""
    return read_state(state_path)


@app.get("/api/incidents", response_model=list[Incident])
async def get_incidents():
    """Оценивает аномалии по правилам и возвращает список текущих инцидентов."""
    state = read_state(state_path)
    incidents, _ = evaluate_anomalies(state, history)
    return incidents


@app.post("/api/analyze", response_model=AIInsight)
async def post_analyze(ctx: AnomalyContext):
    """Ручной вызов ИИ-анализа по переданному контексту аномалии (для тестирования)."""
    return await analyze_anomaly(ctx)


@app.get("/api/assistant", response_model=AIInsight)
async def get_assistant(segment_id: str | None = None):
    """
    Возвращает AI-анализ аномалии: что происходит, насколько плохо, что делать.
    Если указан segment_id — анализ по конкретному сегменту, иначе по первой активной аномалии.
    """
    state = read_state(state_path)
    incidents, contexts = evaluate_anomalies(state, history)
    if not contexts:
        return AIInsight(
            what="Активных аномалий по правилам сейчас нет.",
            how_bad="Дорожная обстановка в пределах типичной модели.",
            what_to_do="Продолжайте мониторинг; при появлении инцидентов запросите анализ снова.",
            raw_analysis=None,
        )
    chosen: AnomalyContext | None = None
    if segment_id:
        chosen = next((c for c in contexts if c.segment_id == segment_id), None)
        if not chosen:
            raise HTTPException(404, "Нет аномалии для указанного segment_id")
    else:
        chosen = contexts[0]
    return await analyze_anomaly(chosen)


@app.get("/api/incidents/{incident_id}/ai", response_model=AIInsight)
async def incident_ai(incident_id: str):
    """Возвращает AI-анализ для конкретного инцидента по его ID."""
    state = read_state(state_path)
    _, contexts = evaluate_anomalies(state, history)
    prefix = "anom-"
    if incident_id.startswith(prefix):
        seg = incident_id[len(prefix) :]
        ctx = next((c for c in contexts if c.segment_id == seg), None)
        if ctx:
            return await analyze_anomaly(ctx)
    raise HTTPException(404, "Инцидент не найден или не связан с контекстом ИИ")
