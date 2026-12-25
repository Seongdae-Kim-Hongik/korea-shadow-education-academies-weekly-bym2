#!/usr/bin/env python3
"""National week-by-year opening counts from all records, and reading-room seats by district."""
import os, pandas as pd
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, "17_prepare_paper4_neis_clean_and_weekly.py"), encoding="utf-8").read()
g = {"__name__": "prep"}
exec(src[:src.index("# 1. Clean 229-District")], g)
m, out = g["m_ok"], os.path.join(g["P4"], "01_결과표")
rr = m[m.REALM_SC_NM.astype(str).str.contains("독서")].groupby("sig_cd")["cap_clean"].sum()
rr.rename("rr_seats").reset_index().to_csv(os.path.join(out, "reading_seats.csv"), index=False)
w = m[(m.estbl_dt >= "2015-01-01") & (m.estbl_dt <= "2025-12-31")]
t = pd.DataFrame(dict(iso_year=w.estbl_dt.dt.year, iso_week=w.estbl_dt.dt.isocalendar().week.astype(int)))
t = t[t.iso_week <= 52]
t.value_counts().rename("cnt").reset_index().sort_values(["iso_year", "iso_week"]).to_csv(os.path.join(out, "weekyear_full.csv"), index=False)
