#!/usr/bin/env python3
"""
Build an interactive TradingView Lightweight Charts HTML dashboard for:
1. Google Sheet「TV綠色清單買點」尚未突破標的
2. Google Sheet「IBD買點」近 14 天尚未突破標的
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

SCRATCH_DIR = Path("/Users/allenallen/.gemini/antigravity/brain/25bfe88e-660c-4741-946a-b4d903f7c984/scratch")
OUT_DIR = Path("/Users/allenallen/.gemini/antigravity/scratch/ibd_lightweight_charts")
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_HTML = OUT_DIR / "ibd_unbroken_charts_20261206.html"

IBD_SECTOR_MAP = {
    "EXEL": "生技製藥",
    "FTNT": "網路資安",
    "CVCO": "住宅營建",
    "VIK": "休閒旅遊",
    "LION": "影視娛樂",
    "LIN": "工業氣體／化學",
    "SHW": "建材塗料",
    "BIO": "醫療器材／生技",
}


def parse_float(val: str):
    if not val:
        return None
    s = str(val).replace(",", "").replace("$", "").replace("%", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def load_data():
    green_rows = json.loads((SCRATCH_DIR / "greenlist.json").read_text(encoding="utf-8"))
    ibd_rows = json.loads((SCRATCH_DIR / "ibd_picks.json").read_text(encoding="utf-8"))
    ohlcv = json.loads((SCRATCH_DIR / "ohlcv_yahoo.json").read_text(encoding="utf-8"))

    # 1. Greenlist: 出場狀態 == '未突破'
    green_items = []
    green_syms = set()
    for r in green_rows[6:]:
        r = r + [""] * (18 - len(r))
        status = r[12].strip()
        sym = r[1].strip()
        if not sym or status != "未突破":
            continue
        bp = parse_float(r[4])
        spot = parse_float(r[5])
        sl = parse_float(r[6])
        sl_pct = parse_float(r[7])
        dist_pct = parse_float(r[9])
        if bp is None or sl is None:
            continue
        green_syms.add(sym)
        green_items.append({
            "id": f"green-{sym}",
            "symbol": sym,
            "list": "green",
            "listLabel": "綠色清單",
            "date": r[0].strip(),
            "sector": r[2].strip(),
            "company": "",
            "source": "TV 綠色清單",
            "pattern": r[3].strip(),
            "buyPoint": bp,
            "spot": spot,
            "stopLoss": sl,
            "stopPct": sl_pct if sl_pct is not None else round((sl / bp - 1) * 100, 1),
            "distPct": dist_pct if dist_pct is not None else round((spot / bp - 1) * 100, 2),
            "analysis": r[17].strip(),
        })

    # 2. IBD picks: within 14 days (2026-11-22 ~ 2026-12-06), Buy != '已買入', has numeric BP & SL
    today = datetime(2026, 12, 6)
    cutoff = today - timedelta(days=14)
    cur_src, cur_date = "", ""
    ibd_items = []
    seen_ibd = set()
    no_bp_notes = []

    for r in ibd_rows[1:]:
        r = r + [""] * (14 - len(r))
        if r[1].strip():
            cur_src = r[1].strip()
        if r[2].strip():
            cur_date = r[2].strip()
        sym = r[3].strip()
        if not sym:
            continue
        dt = None
        for fmt in ("%Y/%m/%d", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(cur_date, fmt)
                break
            except ValueError:
                pass
        if not dt or dt < cutoff:
            continue
        if r[12].strip() == "已買入":
            continue
        bp = parse_float(r[6])
        spot = parse_float(r[7])
        sl = parse_float(r[8])
        if bp is None or sl is None:
            if sym not in no_bp_notes:
                no_bp_notes.append(sym)
            continue
        # Deduplicate same symbol + same buyPoint (keep newest date since sheet is newest-first)
        dedup_key = (sym, round(bp, 2))
        if dedup_key in seen_ibd:
            continue
        seen_ibd.add(dedup_key)
        sl_pct = parse_float(r[9])
        dist_pct = parse_float(r[10])
        ibd_items.append({
            "id": f"ibd-{sym}",
            "symbol": sym,
            "list": "ibd",
            "listLabel": "IBD 買點 (近14天)",
            "date": dt.strftime("%Y-%m-%d"),
            "sector": IBD_SECTOR_MAP.get(sym, ""),
            "company": r[4].strip(),
            "source": cur_src,
            "pattern": r[5].strip(),
            "buyPoint": bp,
            "spot": spot,
            "stopLoss": sl,
            "stopPct": sl_pct if sl_pct is not None else round((sl / bp - 1) * 100, 1),
            "distPct": dist_pct if dist_pct is not None else round((spot / bp - 1) * 100, 2),
            "analysis": r[11].strip(),
        })

    ibd_syms = {x["symbol"] for x in ibd_items}
    overlap_syms = green_syms & ibd_syms

    for item in green_items:
        item["inBoth"] = item["symbol"] in overlap_syms
    for item in ibd_items:
        item["inBoth"] = item["symbol"] in overlap_syms

    return green_items, ibd_items, ohlcv, no_bp_notes


def build_html(green_items, ibd_items, ohlcv, no_bp_notes):
    payload = {
        "generatedAt": "2026-12-06",
        "lastMarketDate": "2026-12-04",
        "green": green_items,
        "ibd": ibd_items,
        "ohlcv": ohlcv,
        "noBpNotes": no_bp_notes,
    }
    data_json = json.dumps(payload, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
<title>IBD &amp; 綠色清單（尚未突破）Lightweight Charts 監控看板</title>
<script src="https://unpkg.com/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"></script>
<style>
  :root {{
    --bg: #0b1326;
    --bg-low: #131b2e;
    --card: #171f33;
    --card-high: #222a3d;
    --text: #dae2fd;
    --muted: #9aa7c7;
    --ice: #adc9eb;
    --border: rgba(173, 201, 235, 0.14);
    --green: #22c55e;
    --red: #ef4444;
    --amber: #f59e0b;
    --blue: #38bdf8;
    --pink: #f472b6;
    --purple: #a78bfa;
    --font: "PingFang TC", "Noto Sans TC", "Inter", -apple-system, BlinkMacSystemFont, sans-serif;
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: var(--bg);
    color: var(--text);
    font-family: var(--font);
    min-height: 100vh;
    padding: 20px 24px 48px;
  }}

  .tnum {{ font-variant-numeric: tabular-nums; }}

  /* Top Header */
  .topbar {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-end;
    gap: 16px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 18px;
  }}
  .title-block .kicker {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--blue);
    text-transform: uppercase;
    margin-bottom: 4px;
  }}
  .title-block h1 {{
    font-size: 22px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: var(--text);
  }}
  .title-block .subtitle {{
    font-size: 12px;
    color: var(--muted);
    margin-top: 4px;
  }}

  /* Summary pills */
  .kpi-strip {{
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
  }}
  .kpi-pill {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 8px 14px;
    display: flex;
    flex-direction: column;
    min-width: 112px;
  }}
  .kpi-pill .label {{ font-size: 10px; color: var(--muted); letter-spacing: 0.04em; }}
  .kpi-pill .val {{ font-size: 18px; font-weight: 800; margin-top: 2px; }}
  .kpi-pill .val.green {{ color: var(--green); }}
  .kpi-pill .val.blue {{ color: var(--blue); }}
  .kpi-pill .val.amber {{ color: var(--amber); }}

  /* Controls toolbar */
  .controls {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 18px;
  }}
  .tabs {{
    display: flex;
    gap: 6px;
    background: var(--bg-low);
    padding: 4px;
    border-radius: 10px;
    border: 1px solid var(--border);
  }}
  .tab-btn {{
    background: transparent;
    border: none;
    color: var(--muted);
    font-family: var(--font);
    font-size: 13px;
    font-weight: 600;
    padding: 7px 14px;
    border-radius: 7px;
    cursor: pointer;
    transition: all 0.15s ease;
  }}
  .tab-btn:hover {{ color: var(--text); }}
  .tab-btn.active {{
    background: var(--card-high);
    color: var(--text);
    box-shadow: 0 1px 4px rgba(0,0,0,0.3);
  }}

  .right-controls {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }}
  .ctrl-group {{
    display: flex;
    align-items: center;
    gap: 4px;
    background: var(--bg-low);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 12px;
    color: var(--muted);
  }}
  .ctrl-btn {{
    background: transparent;
    border: none;
    color: var(--muted);
    font-family: var(--font);
    font-size: 12px;
    font-weight: 600;
    padding: 4px 8px;
    border-radius: 5px;
    cursor: pointer;
  }}
  .ctrl-btn:hover {{ color: var(--text); }}
  .ctrl-btn.active {{
    background: var(--card-high);
    color: var(--blue);
  }}
  select.ctrl-select {{
    background: transparent;
    border: none;
    color: var(--text);
    font-family: var(--font);
    font-size: 12px;
    font-weight: 600;
    outline: none;
    cursor: pointer;
  }}
  select.ctrl-select option {{ background: var(--card); color: var(--text); }}

  /* Legend bar */
  .legend-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 16px;
    padding: 8px 14px;
    background: var(--bg-low);
    border: 1px solid var(--border);
    border-radius: 8px;
  }}
  .legend-item {{ display: flex; align-items: center; gap: 6px; }}
  .legend-tip {{ margin-left: auto; }}
  .swatch {{ width: 16px; height: 2px; display: inline-block; }}
  .swatch.bp {{ background: var(--blue); height: 2.5px; }}
  .swatch.sl {{ border-top: 2px dashed var(--pink); background: transparent; }}
  .swatch.ema21 {{ background: var(--purple); }}
  .swatch.sma50 {{ background: var(--amber); }}

  /* Quick jump ticker strip */
  .jump-strip {{
    display: flex;
    gap: 6px;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
    scrollbar-width: none;
    padding: 2px 0 14px;
  }}
  .jump-strip::-webkit-scrollbar {{ display: none; }}
  .jump-chip {{
    flex: 0 0 auto;
    background: var(--bg-low);
    border: 1px solid var(--border);
    color: var(--text);
    font-family: var(--font);
    font-size: 12px;
    font-weight: 700;
    padding: 6px 10px;
    border-radius: 999px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    transition: border-color 0.15s ease, background 0.15s ease;
  }}
  .jump-chip:hover, .jump-chip:active {{
    border-color: var(--blue);
    background: var(--card-high);
  }}
  .jump-chip .j-dist {{
    font-size: 11px;
    font-weight: 600;
    color: var(--muted);
  }}
  .jump-chip .j-dist.near {{ color: var(--amber); }}

  /* Chart Grid */
  .chart-grid {{
    display: grid;
    gap: 16px;
  }}
  .chart-grid.cols-1 {{ grid-template-columns: 1fr; }}
  .chart-grid.cols-2 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .chart-grid.cols-3 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
  @media (max-width: 1100px) {{
    .chart-grid.cols-3 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  }}
  @media (max-width: 780px) {{
    .chart-grid.cols-2, .chart-grid.cols-3 {{ grid-template-columns: 1fr; }}
  }}

  /* Card */
  .chart-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    transition: border-color 0.15s ease;
  }}
  .chart-card:hover {{ border-color: rgba(56, 189, 248, 0.35); }}

  .card-header {{
    padding: 12px 14px 10px;
    border-bottom: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
  }}
  .card-title-row {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 8px;
    min-width: 0;
  }}
  .mobile-only {{ display: none !important; }}
  .sym-line {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .sym-ticker {{
    font-size: 18px;
    font-weight: 800;
    color: var(--text);
    letter-spacing: 0.02em;
  }}
  .sector-tag {{
    font-size: 12px;
    font-weight: 600;
    color: var(--ice);
    background: rgba(173, 201, 235, 0.12);
    border: 1px solid rgba(173, 201, 235, 0.24);
    padding: 2px 8px;
    border-radius: 6px;
  }}
  .badge {{
    font-size: 10px;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 999px;
    letter-spacing: 0.03em;
  }}
  .badge-green {{ background: rgba(34, 197, 94, 0.15); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.3); }}
  .badge-ibd {{ background: rgba(56, 189, 248, 0.15); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.3); }}
  .badge-both {{ background: rgba(245, 158, 11, 0.18); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.35); }}
  .badge-pat {{ background: var(--card-high); color: var(--ice); }}

  .meta-line {{
    font-size: 11px;
    color: var(--muted);
    margin-top: 4px;
  }}

  .price-stats {{
    display: flex;
    gap: 12px;
    align-items: center;
    text-align: right;
    flex-shrink: 0;
  }}
  .stat-col .s-lbl {{ font-size: 10px; color: var(--muted); }}
  .stat-col .s-val {{ font-size: 13px; font-weight: 700; margin-top: 1px; }}
  .s-val.bp {{ color: var(--blue); }}
  .s-val.sl {{ color: var(--pink); }}
  .s-val.near {{ color: var(--amber); }}

  .expand-btn {{
    background: var(--card-high);
    border: 1px solid var(--border);
    color: var(--ice);
    font-size: 11px;
    font-weight: 600;
    padding: 5px 9px;
    border-radius: 6px;
    cursor: pointer;
    margin-left: 4px;
  }}
  .expand-btn:hover {{ background: #2d3752; color: #fff; }}

  /* Chart canvas area */
  .chart-wrap {{
    position: relative;
    width: 100%;
    height: 310px;
    touch-action: pan-y;
  }}
  .cols-1 .chart-wrap {{ height: 420px; }}
  .cols-3 .chart-wrap {{ height: 265px; }}

  .ohlc-overlay {{
    position: absolute;
    top: 8px;
    left: 10px;
    z-index: 5;
    pointer-events: none;
    font-size: 11px;
    color: var(--muted);
    background: rgba(11, 19, 38, 0.72);
    padding: 3px 8px;
    border-radius: 5px;
    backdrop-filter: blur(4px);
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .ohlc-overlay span b {{ color: var(--text); font-weight: 600; }}

  .card-footer {{
    padding: 9px 14px;
    border-top: 1px solid var(--border);
    background: var(--bg-low);
    font-size: 11.5px;
    line-height: 1.45;
    color: var(--muted);
  }}

  /* Modal */
  .modal-backdrop {{
    position: fixed;
    inset: 0;
    background: rgba(5, 10, 22, 0.82);
    backdrop-filter: blur(6px);
    z-index: 1000;
    display: none;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }}
  .modal-backdrop.open {{ display: flex; }}
  .modal-box {{
    width: min(1240px, 96vw);
    background: var(--card);
    border: 1px solid rgba(173, 201, 235, 0.25);
    border-radius: 14px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .modal-chart {{ width: 100%; height: 540px; position: relative; }}
  .close-btn {{
    background: rgba(239, 68, 68, 0.16);
    border: 1px solid rgba(239, 68, 68, 0.35);
    color: #fca5a5;
    font-size: 12px;
    font-weight: 700;
    padding: 5px 12px;
    border-radius: 7px;
    cursor: pointer;
  }}
  .close-btn:hover {{ background: rgba(239, 68, 68, 0.3); color: #fff; }}

  .footnote {{
    margin-top: 22px;
    font-size: 11.5px;
    color: var(--muted);
    line-height: 1.6;
    border-top: 1px solid var(--border);
    padding-top: 12px;
  }}

  /* Mobile Optimization (<= 640px) */
  @media (max-width: 640px) {{
    body {{
      padding: 12px 10px calc(28px + env(safe-area-inset-bottom));
    }}
    .topbar {{
      gap: 12px;
      padding-bottom: 12px;
      margin-bottom: 12px;
    }}
    .title-block .kicker {{ font-size: 10px; }}
    .title-block h1 {{ font-size: 17px; line-height: 1.3; }}
    .title-block .subtitle {{ font-size: 11px; line-height: 1.4; }}

    .kpi-strip {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
      width: 100%;
    }}
    .kpi-pill {{
      min-width: 0;
      padding: 8px 10px;
    }}
    .kpi-pill .val {{ font-size: 16px; }}

    .controls {{
      flex-direction: column;
      align-items: stretch;
      gap: 8px;
      margin-bottom: 10px;
    }}
    .tabs {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      width: 100%;
    }}
    .tab-btn {{
      font-size: 12px;
      padding: 8px 4px;
      text-align: center;
      white-space: nowrap;
    }}
    .right-controls {{
      width: 100%;
      justify-content: space-between;
      gap: 6px;
    }}
    .ctrl-group {{
      padding: 4px 6px;
      font-size: 11px;
    }}
    .ctrl-btn {{
      font-size: 11px;
      padding: 5px 7px;
    }}
    #layoutControls {{ display: none; }}

    .legend-bar {{
      gap: 10px 14px;
      font-size: 11px;
      padding: 7px 10px;
      margin-bottom: 10px;
    }}
    .legend-tip {{ display: none; }}

    .chart-grid {{ gap: 12px; }}

    .card-header {{
      flex-direction: column;
      align-items: stretch;
      padding: 10px 12px;
      gap: 8px;
    }}
    .card-title-row {{ width: 100%; }}
    .desktop-only {{ display: none !important; }}
    .mobile-only {{
      display: inline-flex !important;
      align-items: center;
      flex-shrink: 0;
      padding: 5px 10px;
    }}
    .sym-ticker {{ font-size: 17px; }}
    .sector-tag {{ font-size: 11px; padding: 2px 6px; }}

    .price-stats {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 4px;
      text-align: center;
      background: var(--bg-low);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 4px;
      width: 100%;
    }}
    .stat-col .s-lbl {{ font-size: 10px; }}
    .stat-col .s-val {{ font-size: 12.5px; }}

    .chart-wrap {{ height: 265px !important; }}
    .ohlc-overlay {{
      top: 6px;
      left: 6px;
      right: 54px;
      font-size: 10px;
      gap: 5px;
      padding: 2px 6px;
    }}
    .card-footer {{
      padding: 8px 12px;
      font-size: 11px;
    }}

    /* Fullscreen mobile modal */
    .modal-backdrop {{ padding: 0; }}
    .modal-box {{
      width: 100vw;
      height: 100dvh;
      border-radius: 0;
      border: none;
    }}
    .modal-chart {{
      flex: 1;
      height: auto;
      min-height: 320px;
      touch-action: none;
    }}
  }}
</style>
</head>
<body>

<div class="topbar">
  <div class="title-block">
    <div class="kicker">IBD CAN SLIM · GOOGLE SHEETS WATCHLIST CHARTS</div>
    <h1>綠色清單（尚未突破）＆ IBD 買點近 14 天（尚未突破）</h1>
    <div class="subtitle">資料來源：Google 試算表（TV綠色清單買點 / IBD買點）＋ Yahoo Finance 日 K（最新收盤日 2026-12-04）｜右側固定預留 14 根 K 棒留白</div>
  </div>
  <div class="kpi-strip" id="kpiStrip"></div>
</div>

<div class="controls">
  <div class="tabs" id="listTabs">
    <button class="tab-btn active" data-tab="all">全部未突破</button>
    <button class="tab-btn" data-tab="green">🟢 綠色清單</button>
    <button class="tab-btn" data-tab="ibd">📈 IBD 近14天</button>
  </div>

  <div class="right-controls">
    <div class="ctrl-group">
      <span>排序：</span>
      <select class="ctrl-select" id="sortSelect">
        <option value="dist">最接近買點優先</option>
        <option value="date">最新選股日期優先</option>
        <option value="symbol">股票代碼 A→Z</option>
      </select>
    </div>

    <div class="ctrl-group" id="rangeControls">
      <span>區間：</span>
      <button class="ctrl-btn" data-bars="55">3M</button>
      <button class="ctrl-btn active" data-bars="90">4.5M</button>
      <button class="ctrl-btn" data-bars="140">6.5M</button>
    </div>

    <div class="ctrl-group" id="maControls">
      <button class="ctrl-btn active" id="toggleEma21">21 EMA</button>
      <button class="ctrl-btn active" id="toggleSma50">50 SMA</button>
    </div>

    <div class="ctrl-group" id="layoutControls">
      <span>版面：</span>
      <button class="ctrl-btn" data-cols="1">1欄</button>
      <button class="ctrl-btn active" data-cols="2">2欄</button>
      <button class="ctrl-btn" data-cols="3">3欄</button>
    </div>
  </div>
</div>

<div class="legend-bar">
  <div class="legend-item"><span class="swatch bp"></span> 買點線（Entry Point）</div>
  <div class="legend-item"><span class="swatch sl"></span> 止損線（Stop Loss）</div>
  <div class="legend-item"><span class="swatch ema21"></span> 21 EMA</div>
  <div class="legend-item"><span class="swatch sma50"></span> 50 SMA</div>
  <div class="legend-item legend-tip">💡 拖曳可平移、滾輪可縮放、點擊右上「放大」可全螢幕檢視</div>
</div>

<div class="jump-strip" id="jumpStrip"></div>

<div class="chart-grid cols-2" id="chartGrid"></div>

<div class="footnote" id="footnote"></div>

<!-- Fullscreen Modal -->
<div class="modal-backdrop" id="modalBackdrop">
  <div class="modal-box">
    <div class="card-header" id="modalHeader"></div>
    <div class="modal-chart" id="modalChartWrap">
      <div class="ohlc-overlay tnum" id="modalOhlc"></div>
    </div>
    <div class="card-footer" id="modalFooter"></div>
  </div>
</div>

<script>
const APP_DATA = {data_json};

const IS_MOBILE = window.matchMedia("(max-width: 640px)").matches;
const RIGHT_OFFSET_BARS = IS_MOBILE ? 10 : 14; // 最後一根 K 棒右邊固定留白

const state = {{
  tab: "all",
  sort: "dist",
  visibleBars: IS_MOBILE ? 55 : 90,
  showEma21: true,
  showSma50: true,
  cols: IS_MOBILE ? 1 : 2,
  charts: [],
  modalChart: null,
}};

function buildCombinedList() {{
  if (state.tab === "green") return [...APP_DATA.green];
  if (state.tab === "ibd") return [...APP_DATA.ibd];
  // "all": merge & deduplicate by symbol (keep greenlist entry if overlap, mark inBoth)
  const map = new Map();
  for (const item of APP_DATA.green) {{
    map.set(item.symbol, {{ ...item }});
  }}
  for (const item of APP_DATA.ibd) {{
    if (!map.has(item.symbol)) {{
      map.set(item.symbol, {{ ...item }});
    }}
  }}
  return Array.from(map.values());
}}

function sortItems(items) {{
  const arr = [...items];
  if (state.sort === "dist") {{
    // Closest to buy point (least negative / closest to 0) first
    arr.sort((a, b) => Math.abs(a.distPct) - Math.abs(b.distPct));
  }} else if (state.sort === "date") {{
    arr.sort((a, b) => b.date.localeCompare(a.date) || Math.abs(a.distPct) - Math.abs(b.distPct));
  }} else {{
    arr.sort((a, b) => a.symbol.localeCompare(b.symbol));
  }}
  return arr;
}}

function renderKpis() {{
  const uniqueAll = new Set([...APP_DATA.green.map(x => x.symbol), ...APP_DATA.ibd.map(x => x.symbol)]);
  const nearCount = [...uniqueAll].filter(sym => {{
    const item = APP_DATA.green.find(x => x.symbol === sym) || APP_DATA.ibd.find(x => x.symbol === sym);
    return item && Math.abs(item.distPct) <= 3.0;
  }}).length;

  document.getElementById("kpiStrip").innerHTML = `
    <div class="kpi-pill">
      <span class="label">未突破總計（去重）</span>
      <span class="val tnum">${{uniqueAll.size}} 檔</span>
    </div>
    <div class="kpi-pill">
      <span class="label">綠色清單（未突破）</span>
      <span class="val green tnum">${{APP_DATA.green.length}} 檔</span>
    </div>
    <div class="kpi-pill">
      <span class="label">IBD 近14天（未突破）</span>
      <span class="val blue tnum">${{APP_DATA.ibd.length}} 檔</span>
    </div>
    <div class="kpi-pill">
      <span class="label">距買點 3% 內</span>
      <span class="val amber tnum">${{nearCount}} 檔</span>
    </div>
  `;

  const noBpText = APP_DATA.noBpNotes.length
    ? `註：IBD 買點近 14 天中另有 ${{APP_DATA.noBpNotes.join("、")}} 於試算表未設定數值買點／止損價（屬回測或趨勢線觀察），故未列入買點線圖表。`
    : "";
  document.getElementById("footnote").innerHTML = `
    <div>• <b>重疊標的</b>：<code>VIK</code> 同時位於「TV 綠色清單（未突破）」與「IBD 買點近 14 天（未突破）」，於「全部未突破」分頁自動去重並標註「雙清單」。</div>
    <div>• <b>K 線數據</b>：Yahoo Finance 日 K（2026-12-04 收盤），買點線與止損線皆嚴格對應 Google 試算表之 <code>Entry Point</code> 與 <code>初始止損 / Stop Price</code>，且自動縮放範圍確保買點線與止損線完整顯示。</div>
    ${{noBpText ? `<div>• ${{noBpText}}</div>` : ""}}
  `;
}}

function formatOhlcText(bar, prevClose) {{
  if (!bar) return "";
  const chg = prevClose ? ((bar.close / prevClose - 1) * 100) : 0;
  const chgSign = chg >= 0 ? "+" : "";
  const chgColor = chg >= 0 ? "#22c55e" : "#ef4444";
  const volM = bar.volume >= 1e6 ? (bar.volume / 1e6).toFixed(2) + "M" : (bar.volume / 1e3).toFixed(0) + "K";
  return `
    <span><b>${{bar.time}}</b></span>
    <span>O <b>${{bar.open.toFixed(2)}}</b></span>
    <span>H <b>${{bar.high.toFixed(2)}}</b></span>
    <span>L <b>${{bar.low.toFixed(2)}}</b></span>
    <span>C <b style="color:${{chgColor}}">${{bar.close.toFixed(2)}} (${{chgSign}}${{chg.toFixed(2)}}%)</b></span>
    <span>Vol <b>${{volM}}</b></span>
  `;
}}

function createStockChart(container, overlayEl, item, isModal = false) {{
  const bars = APP_DATA.ohlcv[item.symbol] || [];
  if (!bars.length) {{
    container.innerHTML = `<div style="padding:40px;color:#9aa7c7;text-align:center;">查無 ${{item.symbol}} K 線資料</div>`;
    return null;
  }}

  const chart = LightweightCharts.createChart(container, {{
    width: container.clientWidth,
    height: container.clientHeight,
    layout: {{
      background: {{ type: "solid", color: "#121a2d" }},
      textColor: "#9aa7c7",
      fontFamily: '"Inter", "PingFang TC", sans-serif',
      fontSize: 11,
    }},
    grid: {{
      vertLines: {{ color: "rgba(173, 201, 235, 0.06)" }},
      horzLines: {{ color: "rgba(173, 201, 235, 0.08)" }},
    }},
    crosshair: {{
      mode: LightweightCharts.CrosshairMode.Normal,
      vertLine: {{ color: "rgba(173, 201, 235, 0.35)", width: 1, style: LightweightCharts.LineStyle.Dashed }},
      horzLine: {{ color: "rgba(173, 201, 235, 0.35)", width: 1, style: LightweightCharts.LineStyle.Dashed }},
    }},
    rightPriceScale: {{
      borderColor: "rgba(173, 201, 235, 0.14)",
      scaleMargins: {{ top: 0.10, bottom: 0.22 }},
    }},
    timeScale: {{
      borderColor: "rgba(173, 201, 235, 0.14)",
      rightOffset: RIGHT_OFFSET_BARS,
      barSpacing: isModal ? 9 : 7,
      minBarSpacing: 3,
      timeVisible: false,
      rightBarStaysOnScroll: false,
    }},
    handleScroll: {{ mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false }},
    handleScale: {{ axisPressedMouseMove: true, mouseWheel: true, pinch: true }},
  }});

  // Candlestick series with autoscale including Buy Point & Stop Loss
  const candleSeries = chart.addCandlestickSeries({{
    upColor: "#22c55e",
    downColor: "#ef4444",
    borderUpColor: "#22c55e",
    borderDownColor: "#ef4444",
    wickUpColor: "#22c55e",
    wickDownColor: "#ef4444",
    autoscaleInfoProvider: (original) => {{
      const res = original();
      if (res !== null && res.priceRange) {{
        res.priceRange.minValue = Math.min(res.priceRange.minValue, item.stopLoss * 0.985);
        res.priceRange.maxValue = Math.max(res.priceRange.maxValue, item.buyPoint * 1.015);
      }}
      return res;
    }},
  }});

  candleSeries.setData(bars.map(b => ({{
    time: b.time, open: b.open, high: b.high, low: b.low, close: b.close,
  }})));

  // Volume Histogram
  const volSeries = chart.addHistogramSeries({{
    priceFormat: {{ type: "volume" }},
    priceScaleId: "",
  }});
  volSeries.priceScale().applyOptions({{
    scaleMargins: {{ top: 0.82, bottom: 0 }},
  }});
  volSeries.setData(bars.map(b => ({{
    time: b.time,
    value: b.volume,
    color: b.close >= b.open ? "rgba(34, 197, 94, 0.28)" : "rgba(239, 68, 68, 0.28)",
  }})));

  // 21 EMA
  if (state.showEma21) {{
    const emaSeries = chart.addLineSeries({{
      color: "#a78bfa",
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    }});
    emaSeries.setData(bars.filter(b => b.ema21 !== null).map(b => ({{ time: b.time, value: b.ema21 }})));
  }}

  // 50 SMA
  if (state.showSma50) {{
    const smaSeries = chart.addLineSeries({{
      color: "#f59e0b",
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    }});
    smaSeries.setData(bars.filter(b => b.sma50 !== null).map(b => ({{ time: b.time, value: b.sma50 }})));
  }}

  // Buy Point Price Line (買點線：藍線)
  candleSeries.createPriceLine({{
    price: item.buyPoint,
    color: "#38bdf8",
    lineWidth: 2,
    lineStyle: LightweightCharts.LineStyle.Solid,
    axisLabelVisible: true,
    title: `買點 ${{item.buyPoint.toFixed(2)}}`,
  }});

  // Stop Loss Price Line (止損線：粉紅線)
  candleSeries.createPriceLine({{
    price: item.stopLoss,
    color: "#f472b6",
    lineWidth: 2,
    lineStyle: LightweightCharts.LineStyle.Dashed,
    axisLabelVisible: true,
    title: `止損 ${{item.stopLoss.toFixed(2)}} (${{item.stopPct.toFixed(1)}}%)`,
  }});

  // Set visible range with guaranteed right padding after last bar
  const total = bars.length;
  const barsToShow = isModal ? Math.min(total, 120) : Math.min(total, state.visibleBars);
  chart.timeScale().setVisibleLogicalRange({{
    from: Math.max(0, total - barsToShow),
    to: total - 1 + RIGHT_OFFSET_BARS,
  }});

  // Default OHLC overlay = latest bar
  const barByTime = new Map();
  bars.forEach((b, i) => barByTime.set(b.time, {{ bar: b, prev: i > 0 ? bars[i - 1].close : b.open }}));
  const lastBar = bars[total - 1];
  const prevBarClose = total > 1 ? bars[total - 2].close : lastBar.open;
  overlayEl.innerHTML = formatOhlcText(lastBar, prevBarClose);

  chart.subscribeCrosshairMove((param) => {{
    if (!param || !param.time) {{
      overlayEl.innerHTML = formatOhlcText(lastBar, prevBarClose);
      return;
    }}
    const entry = barByTime.get(param.time);
    if (entry) {{
      overlayEl.innerHTML = formatOhlcText(entry.bar, entry.prev);
    }}
  }});

  const ro = new ResizeObserver(() => {{
    if (container.clientWidth > 0 && container.clientHeight > 0) {{
      chart.applyOptions({{ width: container.clientWidth, height: container.clientHeight }});
    }}
  }});
  ro.observe(container);

  return {{ chart, ro }};
}}

function destroyCharts() {{
  for (const inst of state.charts) {{
    inst.ro.disconnect();
    inst.chart.remove();
  }}
  state.charts = [];
}}

function badgeHtml(item) {{
  let html = "";
  if (item.inBoth) {{
    html += `<span class="badge badge-both">雙清單</span>`;
  }} else if (item.list === "green") {{
    html += `<span class="badge badge-green">綠色清單</span>`;
  }} else {{
    html += `<span class="badge badge-ibd">IBD 14D</span>`;
  }}
  if (item.pattern) {{
    html += `<span class="badge badge-pat">${{item.pattern}}</span>`;
  }}
  return html;
}}

function openModal(item) {{
  const backdrop = document.getElementById("modalBackdrop");
  const header = document.getElementById("modalHeader");
  const wrap = document.getElementById("modalChartWrap");
  const ohlc = document.getElementById("modalOhlc");
  const footer = document.getElementById("modalFooter");

  if (state.modalChart) {{
    state.modalChart.ro.disconnect();
    state.modalChart.chart.remove();
    state.modalChart = null;
  }}

  const metaParts = [item.date];
  if (item.company) metaParts.push(item.company);
  if (item.source) metaParts.push(item.source);

  header.innerHTML = `
    <div class="card-title-row">
      <div>
        <div class="sym-line">
          <span class="sym-ticker" style="font-size:20px;">${{item.symbol}}</span>
          ${{item.sector ? `<span class="sector-tag">${{item.sector}}</span>` : ""}}
          ${{badgeHtml(item)}}
        </div>
        <div class="meta-line">${{metaParts.join(" · ")}}</div>
      </div>
      <button class="close-btn mobile-only" id="modalCloseBtnMobile">關閉</button>
    </div>
    <div class="price-stats tnum">
      <div class="stat-col"><div class="s-lbl">收盤</div><div class="s-val">$${{item.spot.toFixed(2)}}</div></div>
      <div class="stat-col"><div class="s-lbl">買點線</div><div class="s-val bp">$${{item.buyPoint.toFixed(2)}}</div></div>
      <div class="stat-col"><div class="s-lbl">距買點</div><div class="s-val ${{Math.abs(item.distPct) <= 3 ? "near" : ""}}">${{item.distPct.toFixed(2)}}%</div></div>
      <div class="stat-col"><div class="s-lbl">止損線</div><div class="s-val sl">$${{item.stopLoss.toFixed(2)}}</div></div>
      <button class="close-btn desktop-only" id="modalCloseBtn">關閉 ESC</button>
    </div>
  `;
  footer.textContent = item.analysis || "—";

  backdrop.classList.add("open");
  const deskClose = document.getElementById("modalCloseBtn");
  const mobClose = document.getElementById("modalCloseBtnMobile");
  if (deskClose) deskClose.onclick = closeModal;
  if (mobClose) mobClose.onclick = closeModal;

  // Clear old canvas except overlay
  Array.from(wrap.children).forEach(ch => {{ if (ch !== ohlc) ch.remove(); }});
  requestAnimationFrame(() => {{
    state.modalChart = createStockChart(wrap, ohlc, item, true);
  }});
}}

function closeModal() {{
  document.getElementById("modalBackdrop").classList.remove("open");
  if (state.modalChart) {{
    state.modalChart.ro.disconnect();
    state.modalChart.chart.remove();
    state.modalChart = null;
  }}
}}

function renderGrid() {{
  destroyCharts();
  const grid = document.getElementById("chartGrid");
  grid.className = `chart-grid cols-${{state.cols}}`;
  grid.innerHTML = "";

  const items = sortItems(buildCombinedList());

  // Render quick jump strip
  const jumpStrip = document.getElementById("jumpStrip");
  jumpStrip.innerHTML = items.map(item => `
    <button class="jump-chip tnum" data-target="card-${{item.symbol}}">
      <span>${{item.symbol}}</span>
      <span class="j-dist ${{Math.abs(item.distPct) <= 3 ? "near" : ""}}">${{item.distPct.toFixed(1)}}%</span>
    </button>
  `).join("");
  jumpStrip.querySelectorAll(".jump-chip").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const el = document.getElementById(btn.dataset.target);
      if (el) el.scrollIntoView({{ behavior: "smooth", block: "start" }});
    }});
  }});

  for (const item of items) {{
    const card = document.createElement("div");
    card.className = "chart-card";
    card.id = `card-${{item.symbol}}`;

    const metaParts = [item.date];
    if (item.company) metaParts.push(item.company);
    if (item.source && item.list === "ibd") metaParts.push(item.source);

    card.innerHTML = `
      <div class="card-header">
        <div class="card-title-row">
          <div>
            <div class="sym-line">
              <span class="sym-ticker">${{item.symbol}}</span>
              ${{item.sector ? `<span class="sector-tag">${{item.sector}}</span>` : ""}}
              ${{badgeHtml(item)}}
            </div>
            <div class="meta-line">${{metaParts.join(" · ")}}</div>
          </div>
          <button class="expand-btn mobile-only">放大</button>
        </div>
        <div class="price-stats tnum">
          <div class="stat-col">
            <div class="s-lbl">收盤</div>
            <div class="s-val">$${{item.spot.toFixed(2)}}</div>
          </div>
          <div class="stat-col">
            <div class="s-lbl">買點</div>
            <div class="s-val bp">$${{item.buyPoint.toFixed(2)}}</div>
          </div>
          <div class="stat-col">
            <div class="s-lbl">距買點</div>
            <div class="s-val ${{Math.abs(item.distPct) <= 3 ? "near" : ""}}">${{item.distPct.toFixed(2)}}%</div>
          </div>
          <div class="stat-col">
            <div class="s-lbl">止損</div>
            <div class="s-val sl">$${{item.stopLoss.toFixed(2)}}</div>
          </div>
          <button class="expand-btn desktop-only">放大</button>
        </div>
      </div>
      <div class="chart-wrap">
        <div class="ohlc-overlay tnum"></div>
      </div>
      <div class="card-footer">${{item.analysis || "—"}}</div>
    `;

    card.querySelectorAll(".expand-btn").forEach(btn => btn.addEventListener("click", () => openModal(item)));
    grid.appendChild(card);

    const chartWrap = card.querySelector(".chart-wrap");
    const ohlcEl = card.querySelector(".ohlc-overlay");
    const inst = createStockChart(chartWrap, ohlcEl, item, false);
    if (inst) state.charts.push(inst);
  }}
}}

// Event bindings
document.querySelectorAll("#listTabs .tab-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("#listTabs .tab-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.tab = btn.dataset.tab;
    renderGrid();
  }});
}});

document.getElementById("sortSelect").addEventListener("change", (e) => {{
  state.sort = e.target.value;
  renderGrid();
}});

document.querySelectorAll("#rangeControls .ctrl-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("#rangeControls .ctrl-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.visibleBars = Number(btn.dataset.bars);
    renderGrid();
  }});
}});

document.getElementById("toggleEma21").addEventListener("click", (e) => {{
  state.showEma21 = !state.showEma21;
  e.target.classList.toggle("active", state.showEma21);
  renderGrid();
}});

document.getElementById("toggleSma50").addEventListener("click", (e) => {{
  state.showSma50 = !state.showSma50;
  e.target.classList.toggle("active", state.showSma50);
  renderGrid();
}});

document.querySelectorAll("#layoutControls .ctrl-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("#layoutControls .ctrl-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.cols = Number(btn.dataset.cols);
    renderGrid();
  }});
}});

document.getElementById("modalBackdrop").addEventListener("click", (e) => {{
  if (e.target.id === "modalBackdrop") closeModal();
}});
document.addEventListener("keydown", (e) => {{
  if (e.key === "Escape") closeModal();
}});

// Sync initial range button active state for mobile (55 bars) vs desktop (90 bars)
document.querySelectorAll("#rangeControls .ctrl-btn").forEach(btn => {{
  btn.classList.toggle("active", Number(btn.dataset.bars) === state.visibleBars);
}});

renderKpis();
renderGrid();
</script>
</body>
</html>
"""
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"[OK] Generated {OUT_HTML} ({len(html):,} bytes)")
    print(f"     Greenlist unbroken: {len(green_items)} -> {[x['symbol'] for x in green_items]}")
    print(f"     IBD 14d unbroken:   {len(ibd_items)} -> {[x['symbol'] for x in ibd_items]}")
    print(f"     Excluded (no BP):   {no_bp_notes}")


if __name__ == "__main__":
    green, ibd, ohlcv, no_bp = load_data()
    build_html(green, ibd, ohlcv, no_bp)
