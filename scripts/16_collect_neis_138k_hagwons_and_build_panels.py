#!/usr/bin/env python3
"""
Collect ALL ~138,451 private academies, tutoring centers, and study rooms (학원·교습소·독서실)
across ALL 17 Korean Provincial/Metropolitan Offices of Education via NEIS Open API (acaInsTiInfo),
plus nationwide K-12 schoolInfo (~12,500 schools), and build:
1. Full raw archive: 01_Raw_Data/neis_hagwon_nationwide/NEIS_전국_학원교습소독서실_전수.csv & .parquet
2. 229-District Shadow Education Price, Capacity & Composition Master (16_NEIS_229시군구_사교육_가격_수용능력_분야별_마스터.csv)
3. 229-District x ISO-Week Opening Spatiotemporal Panel 2010-2026 (17_NEIS_229시군구_주차별_사교육_신규개설_2010_2026.csv)
"""
import os, re, json, math, time, urllib.request
import numpy as np
import pandas as pd

BASE = os.environ.get("SNU_CTL_BASE", ".")
RAW_DIR = os.path.join(BASE, "01_Raw_Data", "neis_hagwon_nationwide")
PROC_DIR = os.path.join(BASE, "02_Processed_Datasets")
RES_DIR = os.path.join(BASE, "04_Analysis_Results")
os.makedirs(RAW_DIR, exist_ok=True)

KEY = open(os.path.expanduser("~/.neis_key")).read().strip()

SIDOS = [
    ("B10", "서울"), ("C10", "부산"), ("D10", "대구"), ("E10", "인천"),
    ("F10", "광주"), ("G10", "대전"), ("H10", "울산"), ("I10", "세종"),
    ("J10", "경기"), ("K10", "강원"), ("M10", "충북"), ("N10", "충남"),
    ("P10", "전북"), ("Q10", "전남"), ("R10", "경북"), ("S10", "경남"), ("T10", "제주"),
]

def fetch_json_retry(url, retries=3):
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=25) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if attempt == retries - 1:
                raise
            time.sleep(1.0 * (attempt + 1))

# ------------------------------------------------------------------------------
# 1. COLLECT ALL 17 SIDOS acaInsTiInfo (138,451 records)
# ------------------------------------------------------------------------------
all_rows = []
for code, nm in SIDOS:
    sido_fp = os.path.join(RAW_DIR, f"neis_aca_{code}_{nm}.parquet")
    if os.path.exists(sido_fp) and os.path.getsize(sido_fp) > 1000:
        df_s = pd.read_parquet(sido_fp)
        all_rows.append(df_s)
        print(f"[CACHE] {code} ({nm}): {len(df_s):,} rows", flush=True)
        continue
    url1 = f"https://open.neis.go.kr/hub/acaInsTiInfo?KEY={KEY}&Type=json&pIndex=1&pSize=1000&ATPT_OFCDC_SC_CODE={code}"
    d1 = fetch_json_retry(url1)
    if "acaInsTiInfo" not in d1:
        print(f"[WARN] {code} ({nm}): no data -> {d1}", flush=True)
        continue
    tot = int(d1["acaInsTiInfo"][0]["head"][0]["list_total_count"])
    pages = math.ceil(tot / 1000)
    rows_s = list(d1["acaInsTiInfo"][1]["row"])
    for p in range(2, pages + 1):
        urlp = f"https://open.neis.go.kr/hub/acaInsTiInfo?KEY={KEY}&Type=json&pIndex={p}&pSize=1000&ATPT_OFCDC_SC_CODE={code}"
        dp = fetch_json_retry(urlp)
        if "acaInsTiInfo" in dp and len(dp["acaInsTiInfo"]) > 1:
            rows_s.extend(dp["acaInsTiInfo"][1]["row"])
        time.sleep(0.12)
    df_s = pd.DataFrame(rows_s)
    df_s["sido_short"] = nm
    df_s.to_parquet(sido_fp, index=False)
    all_rows.append(df_s)
    print(f"[DONE] {code} ({nm}): {len(df_s):,}/{tot:,} rows ({pages} pages)", flush=True)

full = pd.concat(all_rows, ignore_index=True)
out_pq = os.path.join(RAW_DIR, "NEIS_전국_학원교습소독서실_전수.parquet")
out_csv = os.path.join(RAW_DIR, "NEIS_전국_학원교습소독서실_전수.csv")
full.to_parquet(out_pq, index=False)
full.to_csv(out_csv, index=False, encoding="utf-8-sig")
print(f"\n=== FULL NEIS HAGWON ARCHIVE SAVED: {len(full):,} rows, {full.shape[1]} cols ===", flush=True)

# ------------------------------------------------------------------------------
# 2. ALSO COLLECT NEIS schoolInfo (ALL ~12,500 K-12 SCHOOLS)
# ------------------------------------------------------------------------------
sch_fp = os.path.join(RAW_DIR, "NEIS_전국_초중고_학교기본정보_전수.parquet")
if not os.path.exists(sch_fp):
    s_rows = []
    for code, nm in SIDOS:
        u1 = f"https://open.neis.go.kr/hub/schoolInfo?KEY={KEY}&Type=json&pIndex=1&pSize=1000&ATPT_OFCDC_SC_CODE={code}"
        d1 = fetch_json_retry(u1)
        if "schoolInfo" not in d1: continue
        tot = int(d1["schoolInfo"][0]["head"][0]["list_total_count"])
        pages = math.ceil(tot / 1000)
        s_rows.extend(d1["schoolInfo"][1]["row"])
        for p in range(2, pages + 1):
            up = f"https://open.neis.go.kr/hub/schoolInfo?KEY={KEY}&Type=json&pIndex={p}&pSize=1000&ATPT_OFCDC_SC_CODE={code}"
            dp = fetch_json_retry(up)
            if "schoolInfo" in dp and len(dp["schoolInfo"]) > 1:
                s_rows.extend(dp["schoolInfo"][1]["row"])
            time.sleep(0.10)
    sch_df = pd.DataFrame(s_rows)
    sch_df.to_parquet(sch_fp, index=False)
    sch_df.to_csv(sch_fp.replace(".parquet", ".csv"), index=False, encoding="utf-8-sig")
    print(f"[DONE] NEIS schoolInfo saved: {len(sch_df):,} schools", flush=True)

# ------------------------------------------------------------------------------
# 3. PARSE TUITION (KRW), CATEGORIES, AND MAP TO EXACT 229 SIGUNGU!
# ------------------------------------------------------------------------------
sup = pd.read_csv(os.path.join(PROC_DIR, "15_SUPER_MASTER_전국229시군구_교육학습건강행동_2011_2025.csv"))
ref229 = sup[["sig_cd", "sido", "sigungu", "ur2", "ur3", "pop_total"]].drop_duplicates(subset=["sig_cd"]).copy()
ref229["sig_cd"] = ref229["sig_cd"].astype(str)
# Use 2024 population for per-capita rates
pop24 = sup[sup["year"] == 2024][["sig_cd", "pop_total"]].copy()
pop24["sig_cd"] = pop24["sig_cd"].astype(str)
ref229 = ref229.drop(columns=["pop_total"]).merge(pop24, on="sig_cd", how="left")

key_to_cd = {(r["sido"], r["sigungu"]): r["sig_cd"] for _, r in ref229.iterrows()}
nm_cnt = ref229["sigungu"].value_counts()
uniq_to_cd = {r["sigungu"]: r["sig_cd"] for _, r in ref229.iterrows() if nm_cnt[r["sigungu"]] == 1}

def map_to_229(sido_s, zone, addr):
    z = str(zone or "").strip()
    a = str(addr or "").strip()
    if sido_s == "세종":
        return key_to_cd.get(("세종", "세종시")) or key_to_cd.get(("세종", "세종특별자치시"))
    cands = []
    if z:
        cands.append(z)
        if " " in z:
            cands.append(z.split()[0])
            cands.append(z.split()[-1])
    # Extract 2nd token from road address (e.g. "경기도 수원시 영통구 ..." -> "수원시")
    toks = a.split()
    if len(toks) >= 2:
        cands.append(toks[1])
    if len(toks) >= 3:
        cands.append(toks[2])
    # Special historical/merged names
    for c in list(cands):
        if c == "군위군":
            for s_try in ["대구", "경북"]:
                if (s_try, "군위군") in key_to_cd:
                    return key_to_cd[(s_try, "군위군")]
        if c.startswith("마산") or c.startswith("진해"):
            cands.append("창원시")
        if c.startswith("청원"):
            cands.append("청주시")
    for c in cands:
        if (sido_s, c) in key_to_cd:
            return key_to_cd[(sido_s, c)]
    for c in cands:
        if c in uniq_to_cd:
            return uniq_to_cd[c]
    return None

# Map unique (sido_short, ADMST_ZONE_NM, first2tokens of FA_RDNMA)
full["addr_prefix"] = full["FA_RDNMA"].fillna("").astype(str).apply(lambda s: " ".join(s.split()[:3]))
umap = full[["sido_short", "ADMST_ZONE_NM", "addr_prefix"]].drop_duplicates().copy()
umap["sig_cd"] = [map_to_229(r["sido_short"], r["ADMST_ZONE_NM"], r["addr_prefix"]) for _, r in umap.iterrows()]
full = full.merge(umap, on=["sido_short", "ADMST_ZONE_NM", "addr_prefix"], how="left")
print(f"Mapped to 229 sig_cd: {full['sig_cd'].notna().sum():,}/{len(full):,} ({100*full['sig_cd'].notna().mean():.2f}%), unique districts={full['sig_cd'].nunique()}/229")

# Parse monthly tuition KRW from PSNBY_THCC_CNTNT (e.g. "문법 영어:268000, 리딩:268000")
# Filter plausible monthly tuition (30,000 <= fee <= 3,000,000 KRW) to avoid hourly/zero/typo artifacts
def parse_median_tuition(s):
    if pd.isna(s) or not str(s).strip():
        return np.nan
    nums = [int(x) for x in re.findall(r":\s*(\d{4,8})", str(s))]
    valid = [x for x in nums if 30000 <= x <= 3000000]
    return float(np.median(valid)) if valid else np.nan

full["tuition_med_krw"] = full["PSNBY_THCC_CNTNT"].apply(parse_median_tuition)
full["tofor_num"] = pd.to_numeric(full["TOFOR_SMTOT"], errors="coerce")
full["cap_num"] = pd.to_numeric(full["DTM_RCPTN_ABLTY_NMPR_SMTOT"], errors="coerce")

# Classify major shadow-education realms cleanly
def classify_realm(r_nm, c_nm, nm):
    s = f"{r_nm or ''} {c_nm or ''} {nm or ''}"
    if "독서실" in s or "스터디카페" in s:
        return "StudyRoom_Dokseosil"
    if "입시" in str(r_nm) or "보습" in str(r_nm) or "보습" in str(c_nm):
        return "Academic_ExamPrep"
    if "국제화" in str(r_nm) or "외국어" in s or "영어" in s:
        return "ForeignLang_English"
    if "예능" in str(r_nm) or "기예" in str(r_nm) or "음악" in s or "미술" in s or "피아노" in s or "무용" in s:
        return "Arts_Music_Sports"
    if "직업" in str(r_nm) or "컴퓨터" in s or "코딩" in s or "정보" in s:
        return "Vocational_Coding_IT"
    return "Other"

full["realm_cat"] = [classify_realm(a, b, c) for a, b, c in zip(full["REALM_SC_NM"], full["LE_CRSE_NM"], full["ACA_NM"])]
print("\n=== NATIONWIDE 138K SHADOW EDUCATION BREAKDOWN BY CATEGORY ===")
cat_sum = full.groupby("realm_cat").agg(
    n_inst=("ACA_ASNUM", "count"),
    n_with_tuition=("tuition_med_krw", "count"),
    tuition_med_krw=("tuition_med_krw", "median"),
    tuition_p75_krw=("tuition_med_krw", lambda x: np.nanpercentile(x.dropna(), 75) if x.notna().any() else np.nan),
    total_capacity=("cap_num", "sum"),
).sort_values("n_inst", ascending=False)
print(cat_sum.to_string())

# Build 229-District Shadow Education Price, Capacity & Composition Master!
m_ok = full.dropna(subset=["sig_cd"]).copy()
d_tot = m_ok.groupby("sig_cd", as_index=False).agg(
    neis_total_inst=("ACA_ASNUM", "count"),
    neis_hagwon_n=("ACA_INSTI_SC_NM", lambda s: (s == "학원").sum()),
    neis_gyoseupso_n=("ACA_INSTI_SC_NM", lambda s: (s == "교습소").sum()),
    neis_open_n=("REG_STTUS_NM", lambda s: (s == "개원").sum()),
    neis_capacity_sum=("cap_num", "sum"),
    neis_tofor_sum=("tofor_num", "sum"),
    neis_tuition_med_krw=("tuition_med_krw", "median"),
    neis_tuition_mean_krw=("tuition_med_krw", "mean"),
    neis_tuition_p90_krw=("tuition_med_krw", lambda x: np.nanpercentile(x.dropna(), 90) if x.notna().sum() >= 5 else np.nan),
    neis_tuition_n=("tuition_med_krw", "count"),
)
# Academic exam-prep tuition specifically!
acad_t = m_ok[m_ok["realm_cat"] == "Academic_ExamPrep"].groupby("sig_cd", as_index=False).agg(
    neis_acad_tuition_med_krw=("tuition_med_krw", "median"),
    neis_acad_tuition_mean_krw=("tuition_med_krw", "mean"),
)
# Category counts per district
cat_piv = m_ok.pivot_table(index="sig_cd", columns="realm_cat", values="ACA_ASNUM", aggfunc="count", fill_value=0).reset_index()
cat_piv.columns = ["sig_cd"] + [f"neis_cat_{c}" for c in cat_piv.columns[1:]]

dist_master = ref229.merge(d_tot, on="sig_cd", how="left").merge(acad_t, on="sig_cd", how="left").merge(cat_piv, on="sig_cd", how="left")
dist_master["neis_inst_per_1k"] = 1000.0 * dist_master["neis_total_inst"] / dist_master["pop_total"].clip(lower=1)
dist_master["neis_cap_per_1k"] = 1000.0 * dist_master["neis_capacity_sum"] / dist_master["pop_total"].clip(lower=1)
dist_master["neis_acad_share_pct"] = 100.0 * dist_master["neis_cat_Academic_ExamPrep"] / dist_master["neis_total_inst"].clip(lower=1)
dist_master["neis_studyroom_per_10k"] = 10000.0 * dist_master["neis_cat_StudyRoom_Dokseosil"] / dist_master["pop_total"].clip(lower=1)

out_d = os.path.join(PROC_DIR, "16_NEIS_229시군구_사교육_가격_수용능력_분야별_마스터.csv")
dist_master.to_csv(out_d, index=False, encoding="utf-8-sig")
print(f"\n[SAVED 229-DISTRICT NEIS MASTER] {dist_master.shape} -> {out_d}")

print("\n=== TOP 10 MOST EXPENSIVE & MOST AFFORDABLE DISTRICTS (ACADEMIC EXAM-PREP MONTHLY TUITION KRW) ===")
top_e = dist_master.dropna(subset=["neis_acad_tuition_med_krw"]).sort_values("neis_acad_tuition_med_krw", ascending=False)
print("TOP 10 HIGHEST:")
print(top_e[["sido", "sigungu", "ur3", "neis_total_inst", "neis_inst_per_1k", "neis_acad_tuition_med_krw", "neis_tuition_p90_krw"]].head(10).to_string(index=False))
print("\nURBAN-RURAL 3-TIER GRADIENT (MEDIAN ACROSS DISTRICTS):")
print(dist_master.groupby("ur3")[["neis_inst_per_1k", "neis_cap_per_1k", "neis_acad_tuition_med_krw", "neis_tuition_p90_krw", "neis_studyroom_per_10k"]].median().round(1).to_string())

# ------------------------------------------------------------------------------
# 4. BUILD EXACT 229 SIGUNGU x ISO-WEEK OPENING PANEL (2010-2026)!
# ------------------------------------------------------------------------------
m_ok["estbl_dt"] = pd.to_datetime(m_ok["ESTBL_YMD"].astype(str).str.strip(), format="%Y%m%d", errors="coerce")
m_w = m_ok[(m_ok["estbl_dt"] >= "2010-01-01") & (m_ok["estbl_dt"] <= "2026-12-31")].copy()
iso = m_w["estbl_dt"].dt.isocalendar()
m_w["iso_year"] = iso["year"].astype(int)
m_w["iso_week"] = iso["week"].astype(int)

wk_panel = m_w.groupby(["sig_cd", "iso_year", "iso_week"], as_index=False).agg(
    new_open_total=("ACA_ASNUM", "count"),
    new_open_academic=("realm_cat", lambda s: (s == "Academic_ExamPrep").sum()),
    new_open_foreign=("realm_cat", lambda s: (s == "ForeignLang_English").sum()),
    new_open_arts=("realm_cat", lambda s: (s == "Arts_Music_Sports").sum()),
    new_open_studyroom=("realm_cat", lambda s: (s == "StudyRoom_Dokseosil").sum()),
    new_open_coding=("realm_cat", lambda s: (s == "Vocational_Coding_IT").sum()),
    new_capacity_added=("cap_num", "sum"),
)
out_wk = os.path.join(PROC_DIR, "17_NEIS_229시군구_주차별_사교육_신규개설_2010_2026.csv")
wk_panel.to_csv(out_wk, index=False, encoding="utf-8-sig")
print(f"\n[SAVED 229-DISTRICT x ISO-WEEK PANEL (2010-2026)] {wk_panel.shape} -> {out_wk}")
print("Annual nationwide new openings (2015-2026):")
print(wk_panel[wk_panel["iso_year"] >= 2015].groupby("iso_year")[["new_open_total", "new_open_academic", "new_open_studyroom", "new_open_coding"]].sum().to_string())
