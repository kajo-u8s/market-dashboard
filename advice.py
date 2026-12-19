# -*- coding: utf-8 -*-
r"""今天該怎麼做：預設「定額照扣」，只有通過回測的規則才偏離。

第一性原理：讀者要做的決定只有一個——這個月投多少。回測（2020–2026）顯示
「照分數加減碼」在 0050 與 SPY 都輸給無腦定額，所以預設答案就是定額照扣。
偏離規則事先寫死、不調參；strategy_backtest 每天重跑評估，寫進
data/advice_backtest.json，只有在兩個資產、前後兩半段都不輸定額時才採用。
"""
from __future__ import annotations

import json
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

Key = Tuple[int, int]

RULES: Dict[str, str] = {
    "deep_dd": "加權距一年高點跌逾 20%",
    "hot_score": "溫度計 ≥ 70",
}
DEEP_DD = -0.20
HOT_SCORE = 70.0
EXTRA_MULT = 2.0

DEFAULT_WHY = "沒有通過回測的訊號叫你改變做法——長期來看，固定定期定額最難被打敗。"


def triggered(rule: str, dd: Optional[float], score: Optional[float]) -> bool:
    if rule == "deep_dd":
        return dd is not None and dd <= DEEP_DD
    if rule == "hot_score":
        return score is not None and score >= HOT_SCORE
    return False


def dd_by_month(closes: List[Tuple[object, float]], keys: Iterable[Key]) -> Dict[Key, float]:
    """每月第一個交易日的「收盤 / 前 252 個收盤最高 − 1」；歷史不足 252 筆的月份略過。"""
    want = set(keys)
    out: Dict[Key, float] = {}
    px: List[float] = []
    for d, p in closes:
        if p is None:
            continue
        px.append(float(p))
        k = (d.year, d.month)
        if k in want and k not in out and len(px) >= 252:
            out[k] = px[-1] / max(px[-252:]) - 1.0
    return out


def evaluate_rule(keys: List[Key], price_map: Dict, trig: Set[Key], simulate: Callable) -> Dict:
    """規則（觸發月投 EXTRA_MULT 倍）vs 無腦定額；全期與前後兩半各比一次 IRR。"""
    def mult(k):
        return EXTRA_MULT if k in trig else 1.0

    def pair(ks):
        if len(ks) < 6:
            return None, None
        return simulate(ks, price_map, mult)["irr"], simulate(ks, price_map, lambda k: 1.0)["irr"]

    half = len(keys) // 2
    irr_rule, irr_dca = pair(keys)
    h1_rule, h1_dca = pair(keys[:half])
    h2_rule, h2_dca = pair(keys[half:])
    return {"irr_rule": irr_rule, "irr_dca": irr_dca, "h1_rule": h1_rule, "h1_dca": h1_dca,
            "h2_rule": h2_rule, "h2_dca": h2_dca, "n_trigger": sum(1 for k in keys if k in trig)}


def adopt(per_asset: Dict[str, Dict]) -> bool:
    """每個資產、全期與前後兩半都不輸定額，且至少觸發過一次，才採用。"""
    if not per_asset:
        return False
    for ev in per_asset.values():
        for a, b in (("irr_rule", "irr_dca"), ("h1_rule", "h1_dca"), ("h2_rule", "h2_dca")):
            if ev.get(a) is None or ev.get(b) is None or ev[a] < ev[b]:
                return False
    return any(ev.get("n_trigger", 0) > 0 for ev in per_asset.values())


def _keep(ic1: Optional[float], ic2: Optional[float]) -> bool:
    return not (ic1 is not None and ic2 is not None and ic1 < 0 and ic2 < 0)


def pillar_verdicts(pillar_hist: Dict[Key, Dict], twii_map: Dict, horizon: int = 6) -> Dict[str, Dict]:
    """各支柱月度分數 vs 加權未來 horizon 個月報酬的 Spearman IC，切前後兩半。"""
    from strategy_backtest import _spearman

    keys = [k for k in sorted(pillar_hist) if k in twii_map]
    idx = {k: i for i, k in enumerate(keys)}
    fwd = {}
    for k in keys:
        j = idx[k] + horizon
        if j < len(keys):
            k2 = keys[j]
            if (k2[0] * 12 + k2[1]) - (k[0] * 12 + k[1]) == horizon:
                fwd[k] = twii_map[k2][2] / twii_map[k][2] - 1.0
    fk = [k for k in keys if k in fwd]
    half = len(fk) // 2
    pillars = sorted({p for v in pillar_hist.values() for p in v if p != "composite"})
    out: Dict[str, Dict] = {}
    for p in pillars:
        ics = []
        for part in (fk[:half], fk[half:]):
            pairs = [(pillar_hist[k][p], fwd[k]) for k in part if p in pillar_hist[k]]
            ics.append(_spearman([a for a, _ in pairs], [b for _, b in pairs]) if len(pairs) >= 6 else None)
        if p == "chips":
            out[p] = {"ic1": ics[0], "ic2": ics[1], "keep": True, "verified": False}
        else:
            out[p] = {"ic1": ics[0], "ic2": ics[1], "keep": _keep(*ics), "verified": True}
    return out


def today_advice(dd: Optional[float], score: Optional[float], adopted: List[str]) -> Dict:
    for rule in adopted:
        if rule in RULES and triggered(rule, dd, score):
            return {"action": "定額照扣，有閒錢可以多買一些",
                    "why": ("觸發「%s」。過去 7 年這個規則在 0050 與 SPY 都小贏無腦定額，但只出現過少數幾次、證據不厚："
                            "只用閒錢，別借錢、別動生活費。" % RULES[rule]),
                    "rule": rule, "mult": EXTRA_MULT}
    return {"action": "定額照扣", "why": DEFAULT_WHY, "rule": None, "mult": 1.0}


def load_adopted(path: str) -> List[str]:
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return [k for k, v in (d.get("rules") or {}).items() if v.get("adopted")]
    except Exception:                                    # noqa: BLE001 — 缺檔/壞檔 → 不偏離
        return []


def for_today(yh: Dict, score: Optional[float], path: str) -> Dict:
    import analytics as A
    tw = A.clean(((yh or {}).get("twii") or {}).get("close") or [])
    dd = (tw[-1] / max(tw[-252:]) - 1.0) if len(tw) >= 252 else None
    return today_advice(dd, score, load_adopted(path))
