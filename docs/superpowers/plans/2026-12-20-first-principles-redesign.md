# 第一性原理改版 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 首頁第一眼告訴陌生讀者「今天怎麼做」（預設定額照扣，只有通過回測的規則才偏離），分數降級成描述性溫度計，網址修好。

**Architecture:** 新增 `advice.py`（純函式：規則判定、規則回測評估、支柱 IC 判決、今日建議）。`strategy_backtest.py` 每天跑完把評估寫進 `data/advice_backtest.json`；`main.py` 讀它算今日建議，內嵌到首頁 DASH JSON。`dashboard.render` 只留建議／溫度計／成績／入口卡，其餘移到新 `details.html`。網站 repo 的 ETF 頁改讀 DASH 的 `advice`。

**Tech Stack:** Python 3（引擎，Windows，`py -X utf8`），pytest，靜態 HTML + GitHub Pages；網站 repo 同為 Python 腳本 + GitHub Actions。

**Spec:** `docs/superpowers/specs/2026-12-20-first-principles-redesign-design.md`

## Global Constraints

- 決策規則事先寫死、不調參：跌深加碼＝加權距一年高點 ≤ −0.20 當月投 2 倍；溫度計加碼＝分數 ≥ 70 當月投 2 倍；其餘月份 1 倍。
- 規則採用條件：0050.TW 與 SPY 兩個資產上，規則 IRR ≥ 無腦定額 IRR，且前半、後半段各自也 ≥。任一不過 → 不採用。
- 支柱判決：未來 6 個月 IC 前後兩半都 < 0 → 權重歸零；`chips` 不判決、標「未經長期驗證」。
- 首頁不得出現「加碼」「減碼」「倍數」字樣，除非某規則被採用且當天觸發。
- `ACTION_BANDS` 門檻與區名、`LOW_BAND_VARIANTS` 區名不變（網站 bands.json / 盤前分數依賴）；只改動作文字。
- DASH JSON 保留 `composite`、`band`、`band_reason`、`score_history`、`indicators` 欄位，新增 `advice`。
- 帳號：`kajo-u8s`；網址 `https://kajo-u8s.github.io/market-dashboard/`。
- 不 commit `data/`、`.claude/`、`output/`、`desktop.ini`、`run_daily.ps1`。
- 網站 `scripts/patch_site.py` 必須冪等（跑兩次第二次印「無需變更」）。

## Review Focus

- `data/advice_backtest.json` 不存在或壞掉（第一次跑、回測失敗）→ 今日建議退回「定額照扣」、不報錯。Task 3 測試。
- 加權歷史不足 252 天或 dd 算不出 → 跌深規則視為未觸發。Task 1 測試。
- 回測期間某規則從未觸發 → 規則 IRR 等於定額、判定為「不採用」（沒證據就不偏離）。Task 1 測試。
- 舊版首頁被網站 patch_site.py 改寫的錨點（HOWTO_BOX 插入點、圖例、`<div class="mult">`）在新版首頁消失 → patch 仍冪等、不報錯。Task 6 驗證步驟。
- 首頁 `advice` 缺欄位（舊 index.html）時，網站 ETF 頁讀不到 → 顯示「定額照扣」、倍數 1。Task 6 測試。

---

### Task 1: advice.py 純函式

**Files:**
- Create: `advice.py`
- Test: `tests/test_advice.py`（引擎首個測試目錄；加空 `tests/__init__.py` 不需要，pytest rootdir 即專案根）

**Interfaces:**
- Produces:
  - `RULES: dict[str, str]` = `{"deep_dd": "加權距一年高點跌逾 20%", "hot_score": "溫度計 ≥ 70"}`
  - `triggered(rule: str, dd: float | None, score: float | None) -> bool`
  - `dd_by_month(closes: list[tuple[datetime.date, float]], keys: list[tuple[int,int]]) -> dict[tuple[int,int], float]`：每月第一個交易日的 `px/max(前252個收盤)-1`；不足 252 筆的月份不放入。
  - `evaluate_rule(keys, price_map, trig: set[tuple[int,int]], simulate) -> dict`：回傳 `{"irr_rule","irr_dca","h1_rule","h1_dca","h2_rule","h2_dca","n_trigger"}`（IRR 為小數，可為 None）；`simulate` 為 `strategy_backtest.simulate`，觸發月倍數 2.0、其餘 1.0；halves 以 `keys[:len//2]`、`keys[len//2:]` 各自重跑。
  - `adopt(per_asset: dict[str, dict]) -> bool`：所有資產三組比較都 `rule >= dca`（None 視為不過）且至少一個資產 `n_trigger > 0`。
  - `pillar_verdicts(pillar_hist: dict, twii_map: dict, horizon: int = 6) -> dict[str, dict]`：每支柱 `{"ic1","ic2","keep","verified"}`；`chips` → `keep=True, verified=False`；其餘 `keep = not (ic1 < 0 and ic2 < 0)`（None 視為 ≥0）。IC 用 `strategy_backtest._spearman`。
  - `today_advice(dd: float | None, score: float | None, adopted: list[str]) -> dict`：`{"action", "why", "rule", "mult"}`。未觸發：`action="定額照扣"`、`mult=1.0`、`rule=None`、`why="沒有通過回測的訊號叫你改變做法——長期來看，固定定期定額最難被打敗。"`。觸發：`action="定額照扣，有閒錢可以多買一些"`、`mult=2.0`、`rule=<名>`、`why="觸發「%s」：過去 7 年這個規則在 0050 與 SPY 都沒輸給無腦定額。" % RULES[rule]`。
  - `load_adopted(path: str) -> list[str]`：讀 JSON `rules[*].adopted`；檔案缺或壞 → `[]`。

- [ ] **Step 1: Write the failing tests** — `test_triggered_deep_dd`（dd −0.21 → True，−0.19 → False，None → False）、`test_triggered_hot_score`（70 → True，69.9 → False）、`test_dd_by_month_needs_252`（251 筆 → `{}`；260 筆最後一個月有值且 = 收盤/前 252 最高 −1）、`test_evaluate_rule_never_triggers_equals_dca`（`trig=set()` → `irr_rule == irr_dca`）、`test_adopt_requires_all`（一資產 h2 輸 → False；全贏但 n_trigger 皆 0 → False）、`test_pillar_verdict_both_negative_drops`（構造 ic 兩半皆負的 fear → keep False；chips → verified False keep True）、`test_today_advice_default`（`adopted=[]`、dd −0.3 → action "定額照扣"、mult 1.0）、`test_today_advice_triggered`（`adopted=["deep_dd"]`、dd −0.25 → mult 2.0、rule "deep_dd"）、`test_load_adopted_missing_file`（不存在路徑 → `[]`）。
- [ ] **Step 2: Run** `py -X utf8 -m pytest tests/test_advice.py -v` → FAIL（module not found）。
- [ ] **Step 3: Implement** `advice.py` per Interfaces。
- [ ] **Step 4: Run** 同上 → PASS。
- [ ] **Step 5: Commit** `git add advice.py tests/test_advice.py` → `新增 advice.py：預設定額、證據才偏離`。

### Task 2: 回測產出 advice_backtest.json，並依結果套用

**Files:**
- Modify: `strategy_backtest.py`（`run()` 內，模擬之後、render 之前）
- Modify: `config.py`（`PILLAR_WEIGHTS`、`ACTION_BANDS` 動作文字、`LOW_BAND_VARIANTS` 動作文字、新增 `ADVICE_BACKTEST = os.path.join(DATA_DIR, "advice_backtest.json")`）
- Modify: `scoring.py`（新增 `rebuild_raw_history`，只在有支柱歸零時用）

**Interfaces:**
- Consumes: Task 1 全部。
- Produces: `data/advice_backtest.json` = `{"period": "YYYY-MM ~ YYYY-MM", "rules": {name: {"label", "adopted", "assets": {sym: evaluate_rule結果}}}, "pillars": pillar_verdicts結果}`；`scoring.rebuild_raw_history(weights: dict) -> int`（用 `history_pillars.csv` 以新權重重算 `history_score.csv` 的 raw，回傳改寫列數；缺支柱的日子以現有支柱權重正規化，與 `aggregate` 相同）。

- [ ] **Step 1:** 在 `run()` 中：用 `sig["twii"]` 建 `(date, close)` 序列 → `advice.dd_by_month`；每規則算觸發集合（hot_score 用 `pillar_hist[k]["composite"]`）→ 對 0050/SPY `evaluate_rule` → `adopt` → `pillar_verdicts(pillar_hist, monthly_map(sig["twii"]))` → 寫 `cfg.ADVICE_BACKTEST`（utf-8, ensure_ascii=False）。整段 try/except，失敗只 log。`print_summary` 後加印每規則 adopted 與兩資產 IRR。
- [ ] **Step 2: Run** `$env:ST_NO_SELFUPDATE=1; py -X utf8 -c "import config; config.PUBLISH_ENABLED=False; import strategy_backtest as s; s.run()"`，預期印出兩規則結果、`data/advice_backtest.json` 存在。把兩規則與各支柱 ic1/ic2/keep 記下（最後回報給使用者）。
- [ ] **Step 3:** 依 JSON：`keep=False` 的支柱在 `config.PILLAR_WEIGHTS` 設 0 並註明「2026-12-20 IC 兩半皆負」。若有任何歸零 → 寫 `test_rebuild_raw_history`（tests/test_scoring.py：兩天兩支柱的暫存 csv，歸零一支柱後 raw = 另一支柱分數）→ 實作 → 跑一次 `scoring.rebuild_raw_history(config.PILLAR_WEIGHTS)`（先備份 `data/history_score.csv` 成 `.bak`）。沒有歸零就略過本步驟。
- [ ] **Step 4:** 動作文字換成描述性（逐字）：
  - 遍地黃金區：`恐慌、估值、趨勢多項數據同時站在買方，歷史上少見。`
  - 機會偏多區：`多數數據偏向買方。`
  - 中性區：`數據沒有明顯方向。`
  - 偏熱謹慎區：`市場偏擠，追高的風險變大。`
  - 過熱危險區：`市場過熱，樂觀情緒已經很滿。`
  - 恐慌觀望區：`市場在怕、大盤在跌，數據還沒站穩。`
  - 恐慌亂流區：`恐慌還在擴散、法人在賣。`
  - 偏弱謹慎區：`沒恐慌也沒瘋，就是買盤變少了。`
  - 轉弱警戒區：`趨勢和籌碼一起轉弱，沒人想買。`
  倍數數值不動（網站 bands.json 比對）。
- [ ] **Step 5: Run** `py -X utf8 -m pytest tests -v` → PASS。
- [ ] **Step 6: Commit** `strategy_backtest.py config.py scoring.py tests/`（不含 data/）→ `回測加入建議規則評估與支柱 IC 判決；區名動作改描述性`。

### Task 3: main.py 算今日建議並內嵌

**Files:**
- Modify: `main.py`（`relabel_low_band` 之後）、`dashboard.py`（DASH dict）
- Test: `tests/test_advice.py` 追加

**Interfaces:**
- Consumes: `advice.today_advice`、`advice.load_adopted`、`cfg.ADVICE_BACKTEST`。
- Produces: `result["advice"]: dict`（today_advice 格式）；`raw_latest.json` 加 `"advice"`；DASH 加 `"advice": result.get("advice")`。

- [ ] **Step 1: Test** `test_advice_for_result_without_backtest`：新函式 `advice.for_today(yh: dict, score: float, path: str) -> dict`，path 不存在 → action "定額照扣"；`yh={"twii": {"close": [100]*300 + [70]}}`、path 指向 adopted `["deep_dd"]` 的暫存 JSON → mult 2.0。
- [ ] **Step 2:** 跑 → FAIL；實作 `for_today`（dd 同 `scoring.low_band_reason` 算法：`analytics.clean` 後 `tw[-1]/max(tw[-252:])-1`，不足 252 → None）；跑 → PASS。
- [ ] **Step 3:** main.py 設 `result["advice"] = advice.for_today(yh, result["composite"], cfg.ADVICE_BACKTEST)` 並 log；raw_latest、DASH 加欄位。
- [ ] **Step 4: Commit** `main.py dashboard.py advice.py tests/test_advice.py` → `每日建議內嵌首頁 DASH`。

### Task 4: 首頁改版 + details.html

**Files:**
- Modify: `dashboard.py`（`render` 拆成 `render` 與 `render_details`）、`main.py`（寫 `output/details.html`）、`publish.py`（上傳清單加 `("details.html", "update details")`）
- Test: `tests/test_dashboard.py`

**Interfaces:**
- Consumes: `result["advice"]`、`data/advice_backtest.json`、`data/backtest_summary.json`。
- Produces: `render(...)` 簽名不變；新 `render_details(result, indicators, meta, regime=None, cycle=None, forecast=None) -> str`。

首頁由上而下（沿用現有 CSS class）：
1. `<div class="hero">`：`<div class="sub">今天怎麼做</div>`、`<h2>{advice.action}</h2>`、`<p>{advice.why}</p>`。
2. 溫度計：`#gauge`、區名徽章、`進場溫度 {composite}`、band 動作文字、低分原因行、`#score-hist`；保留「分數＝歷史百分位」那行。刪：支柱歸因行、圖例旁的倍數、消息面微調細節（留一行數字即可）。
3. 「這個建議過去的成績」：表格欄 `做法 / 年化 IRR / 報酬 / 最大回撤`，列：`無腦定額`、每個規則（標「已採用」或「未採用：輸給定額」）。資料取 advice_backtest.json；檔案缺就退回 backtest_summary.json 的「固定定額」列並寫「其他做法回測中」。附 `完整回測 →` 連 backtest.html。刪除原本的 ECharts 兩張大圖（留在 backtest.html）。
4. 入口卡三張：`長線強勢股名單 →`（stocks.html）、`盤後碎念 →`（perspectives.html，附當日第一句）、`全部 22 項指標與支柱 →`（details.html）。
5. 原 footer。
details.html：標題「指標細節」，含原支柱卡、AI 泡沫、景氣時鐘、條件式預期、指標卡（含 sparkline 用的 DASH.indicators），支柱卡權重 0 的顯示「權重 0（回測無預測力）」，chips 顯示「未經長期驗證」。`nav("index")`。

- [ ] **Step 1: Tests**：`test_home_leads_with_advice`（假 result/indicators 呼叫 render，`"今天怎麼做"` 位置 < `"進場溫度"` 位置；含 advice.action）、`test_home_has_no_pillar_cards`（不含 `id="sec-fear"`、不含 `"倍數"`）、`test_home_keeps_dash_keys`（DASH JSON 解析後含 composite/band/band_reason/advice/indicators）、`test_details_has_pillars`（render_details 含 `id="sec-fear"`）。假資料用最小 dict：pillars 一個、indicators 一個含 key/name/category/score/light/value_display/note/series。
- [ ] **Step 2:** 跑 → FAIL；實作；跑 → PASS。
- [ ] **Step 3: Run** 本機整跑 `$env:ST_NO_SELFUPDATE=1; py -X utf8 -c "import config; config.PUBLISH_ENABLED=False; import main; main.run(open_browser=False)"`，再用 preview 開 `output/index.html` 與 `output/details.html` 截圖（手機寬 375 一張），確認首屏就看得到建議。
- [ ] **Step 4: Commit** `dashboard.py main.py publish.py tests/test_dashboard.py` → `首頁只回答今天怎麼做；細節移到 details.html`。

### Task 5: 個股名單定位 + 網址修正（引擎）

**Files:**
- Modify: `stock.py`（`render_stocks_page`）、`config.py`（`GITHUB_USER="kajo-u8s"`、註解）、`threads.py`（`URL` 改由 config 組）、`README.md`、`dashboard.py`（`_OG_BASE` 預設值）
- Test: `tests/test_urls.py`

**Interfaces:**
- Produces: `config.SITE_URL = "https://%s.github.io/%s/" % (GITHUB_USER, GITHUB_REPO)`；`threads.URL = cfg.SITE_URL`。

- [ ] **Step 1: Test** `test_site_url_single_source`（`threads.URL == config.SITE_URL` 且含 `kajo-u8s`）、`test_no_old_account_in_engine`（掃專案 `*.py`、`README.md`，排除 `attic/`、`tests/`，不得含 `stocktracker-tw`）。
- [ ] **Step 2:** FAIL → 改 → PASS。
- [ ] **Step 3:** stocks 頁置頂區塊標題改 `長線強勢股名單（持有 3–6 個月參考）`；下方一行：讀 `data/rec_summary.json`，`n_sim>0` 時寫 `歷史模擬：持有 6 個月平均 {avg6:+.1f}%，同期 0050 {bench6:+.1f}%（{n_sim} 筆）`（數值單位照檔案現有，實作時確認是小數還是百分比）；再一行 `大多數人買 0050 就夠了，這份名單給想多做功課的人。`
- [ ] **Step 4:** `git remote set-url dash https://github.com/kajo-u8s/market-dashboard.git`；`git fetch dash` 成功。
- [ ] **Step 5: Commit** → `網址改 kajo-u8s 單一來源；個股名單改長線定位並附 0050 對照`。

### Task 6: 網站 repo

**Files（在網站 clone）:**
- Modify: 全 repo `stocktracker-tw.github.io` → `kajo-u8s.github.io`，`stocktracker-tw/market-dashboard` → `kajo-u8s/market-dashboard`（含 sitemap.xml、robots.txt、各 html、md、workflow、scripts）
- Modify: `scripts/gen_stock_pages.py`（ETF 頁）、`scripts/patch_site.py`（`HOWTO_BOX` 文案 / line 48 那句「越適合分批加碼」）
- Test: `tests/test_advice_read.py`

**Interfaces:**
- Produces: `gen_stock_pages.read_advice(html: str) -> dict`：regex 抓 DASH 內 `"advice": {...}` 的 `action` 與 `mult`；抓不到 → `{"action": "定額照扣", "mult": 1.0}`。

- [ ] **Step 1: Tests** `test_read_advice_present`、`test_read_advice_missing_defaults`。
- [ ] **Step 2:** FAIL → 實作 → PASS。ETF 頁：`M` 改用 `read_advice(...)["mult"]`；倍數那行改 `今天的建議：{action}`；「怎麼用？」段改：`定期定額最大的好處是「不用猜時機」。回測顯示，照分數加減碼長期沒有贏過固定定額，所以預設就是每月照扣；只有通過回測的訊號出現時，這裡才會建議多買。`；desc 的「分數高＝環境偏多可多扣、低＝保守」改「每日溫度計與建議」。
- [ ] **Step 3:** patch_site 把「越適合分批加碼」那句改描述性 `綜合分數越高＝數據越站在買方（市場溫度，不是加碼指令）`；拿新首頁跑 `py scripts/patch_site.py` 兩次，第二次印「無需變更」；檢查 HOWTO_BOX 仍插得進新首頁（若錨點不存在，改插在 `今天怎麼做` hero 之後）。
- [ ] **Step 4: Run** 網站 CI 本機版：`py -m py_compile scripts/*.py`、`ruff check --select F,E9,B scripts tests`、`py -m pytest -q`、`py scripts/premarket_score.py --self-test`、`py scripts/post_to_threads.py --dry-run daily`；全過。`git grep stocktracker-tw` 只剩 THREADS/IPAD 文件中「舊名」說明（若有）或 0。
- [ ] **Step 5: Commit + push main**（先 `git pull --rebase`），再 `workflow_dispatch` 跑 CI 確認 success。

### Task 7: 上線與驗證

- [ ] **Step 1:** 引擎 `git pull --rebase dash engine-src` 後 `git push dash master:engine-src`。
- [ ] **Step 2:** 正式跑一次 `py -X utf8 main.py`（會發佈）與 `strategy_backtest.py`（產 advice_backtest.json 並發佈 backtest.html）——順序：先 strategy_backtest，再 main，讓首頁讀得到新 JSON。
- [ ] **Step 3:** curl 線上 `https://kajo-u8s.github.io/market-dashboard/`：首屏含「今天怎麼做」、無「倍數」、canonical 為 kajo-u8s、`details.html` 200、`stocks.html` 含「長線強勢股名單」、`etf/0050.html` 含「今天的建議」、`sitemap.xml` 不含 stocktracker-tw。
- [ ] **Step 4:** 回報使用者：兩規則是否採用（附 IRR）、哪些支柱歸零、線上截圖。
