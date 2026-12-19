"""ETF 頁讀首頁 DASH 的今日建議；讀不到要退回定額照扣。"""
import gen_stock_pages as g


def test_read_advice_present():
    html = ('<script>const DASH={"composite": 58.9, "band": "x", "advice": {"action": "定額照扣，有閒錢可以多買一些", '
            '"why": "觸發", "rule": "deep_dd", "mult": 2.0}, "score_history": []};</script>')
    a = g.read_advice(html)
    assert a["mult"] == 2.0 and "多買" in a["action"]


def test_read_advice_missing_defaults():
    assert g.read_advice('<script>const DASH={"composite": 40};</script>') == {"action": "定額照扣", "mult": 1.0}
    assert g.read_advice('"advice": null') == {"action": "定額照扣", "mult": 1.0}
    assert g.read_advice("") == {"action": "定額照扣", "mult": 1.0}


def test_ad_lines_are_cut():
    import fetch_gooaye as f
    raw = "這集聊聊市場<br>現在只要下載 Saily APP，<br>在結帳時輸入優惠代碼 [gooaye]，<br>購買方案即享有 85 折的專屬優惠。"
    assert f.clean(raw) == ["這集聊聊市場"]
