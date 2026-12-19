# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import scoring  # noqa: E402


def test_rebuild_raw_history(tmp_path):
    pil = tmp_path / "p.csv"
    sc = tmp_path / "s.csv"
    pil.write_text("2026-07-01,fear,40.0,16\n2026-07-01,trend,80.0,34\n"
                   "2026-07-02,fear,60.0,16\n2026-07-02,trend,10.0,34\n", encoding="utf-8")
    sc.write_text("2026-06-30,55.0\n2026-07-01,67.2\n2026-07-02,26.4\n", encoding="utf-8")
    n = scoring.rebuild_raw_history({"fear": 16, "trend": 0}, str(pil), str(sc))
    assert n == 2
    rows = [l.split(",") for l in sc.read_text(encoding="utf-8").split()]
    # 沒有支柱紀錄的 06-30 被移除（交給 main 的回測補值用新權重重算）
    assert [r[0] for r in rows] == ["2026-07-01", "2026-07-02"]
    assert [float(r[1]) for r in rows] == [40.0, 60.0]
