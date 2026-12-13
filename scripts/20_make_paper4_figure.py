#!/usr/bin/env python3
"""
Generate 300-DPI 4-panel color publication figure for Paper 4
(138,451 NEIS Private Academies — 229-District Tuition Price GIS, Capacity GIS,
52-Week Cyclic RW2 Seasonality, and School-Age-Offset BYM2 Forest Plot with 3/3 Null Negative Controls).
Visual QC: 2x bold uniform panel letters (A-D, 32pt), zero overlap, prominent North arrows.
"""
import os, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.4,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.2,
    "xtick.labelsize": 9.2,
    "ytick.labelsize": 9.2,
    "legend.fontsize": 8.4,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

BASE = os.environ.get("SNU_CTL_BASE", ".")
P4 = os.path.join(BASE, "08_Paper4_ShadowEducation_NEIS_138k_Weekly_BYM2")
P4_RES = os.path.join(P4, "01_결과표")
P4_FIG = os.path.join(P4, "02_그림")
GPKG = os.environ.get("KOREA_SIGUNGU_GPKG", "data/sigungu_229.gpkg")

shp = gpd.read_file(GPKG)
shp["sig_cd"] = shp["sigungu_cd"].astype(str)
d4 = pd.read_csv(os.path.join(P4_RES, "P4_229District_Clean_Master.csv"))
d4["sig_cd"] = d4["sig_cd"].astype(str)
d4["tuition_10k"] = d4["neis_acad_tuition_med_krw"] / 10000.0
d4.loc[d4["neis_acad_tuition_n"] < 3, "tuition_10k"] = np.nan
m_gdf = shp.merge(d4[["sig_cd", "tuition_10k", "cap_per_1k"]], on="sig_cd", how="left")
bounds = m_gdf.total_bounds

fe4 = pd.read_csv(os.path.join(P4_RES, "Table2_P4_INLA_FixedEffects.csv"))
fe4_sa = pd.read_csv(os.path.join(P4_RES, "TableS1_P4_SchoolAgeOffset_Comparison.csv"))
rw_wk = pd.read_csv(os.path.join(P4_RES, "Table5_P4_INLA_52Week_Cyclic_Seasonality.csv"))

def add_north_scale(ax, b, scale_km=100):
    minx, miny, maxx, maxy = b
    w, h = maxx - minx, maxy - miny
    nx, ny0, ny1 = minx + w * 0.94, miny + h * 0.72, miny + h * 0.89
    ax.annotate("", xy=(nx, ny1), xytext=(nx, ny0),
                arrowprops=dict(arrowstyle="-|>,head_width=0.72,head_length=1.05", lw=3.0, color="#111111"), zorder=10)
    ax.text(nx, ny1 + h * 0.025, "N", ha="center", va="bottom", fontsize=17, fontweight="bold", color="#111111", zorder=10)
    sx0, sy0, sm = minx + w * 0.03, miny + h * 0.04, scale_km * 1000.0
    ax.plot([sx0, sx0 + sm], [sy0, sy0], color="#111111", lw=2.8, solid_capstyle="butt", zorder=10)
    ax.plot([sx0, sx0], [sy0 - h*0.014, sy0 + h*0.014], color="#111111", lw=2.0, zorder=10)
    ax.plot([sx0 + sm, sx0 + sm], [sy0 - h*0.014, sy0 + h*0.014], color="#111111", lw=2.0, zorder=10)
    ax.text(sx0 + sm / 2.0, sy0 + h * 0.022, f"{scale_km} km", ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#111111", zorder=10)

fig = plt.figure(figsize=(17.2, 13.8), dpi=300)

# Explicit pixel-clean axes boxes (zero overlap between C and D!)
axA  = fig.add_axes([0.045, 0.515, 0.375, 0.385])
caxA = fig.add_axes([0.425, 0.575, 0.013, 0.255])
axB  = fig.add_axes([0.520, 0.515, 0.375, 0.385])
caxB = fig.add_axes([0.900, 0.575, 0.013, 0.255])
axC  = fig.add_axes([0.068, 0.075, 0.375, 0.340])
axD  = fig.add_axes([0.700, 0.075, 0.275, 0.340])

# Uniform 32pt bold panel letters cleanly at top-left of each panel column
fig.text(0.018, 0.965, "A", fontsize=32, fontweight="bold", ha="left", va="top", color="#111111")
fig.text(0.495, 0.965, "B", fontsize=32, fontweight="bold", ha="left", va="top", color="#111111")
fig.text(0.018, 0.475, "C", fontsize=32, fontweight="bold", ha="left", va="top", color="#111111")
fig.text(0.495, 0.475, "D", fontsize=32, fontweight="bold", ha="left", va="top", color="#111111")

# Panel A: GIS Map — Monthly Academic Exam-Prep Tuition
m_gdf.plot(column="tuition_10k", ax=axA, cmap="YlOrRd", vmin=15, vmax=35, linewidth=0.25, edgecolor="#555555",
           missing_kwds={"color": "#D5D8DC"})
smA = ScalarMappable(norm=Normalize(vmin=15, vmax=35), cmap="YlOrRd"); smA._A = []
cbA = fig.colorbar(smA, cax=caxA); cbA.set_label("Median monthly tuition (10,000 KRW)", fontsize=9.6)
axA.set_axis_off()
add_north_scale(axA, bounds)
axA.set_title("Monthly Academic Tutoring Price (N = 138,451; φ = 0.267)", pad=10, fontsize=11.6)

# Panel B: GIS Map — Shadow Education Seat Capacity per 1,000 Residents
m_gdf.plot(column="cap_per_1k", ax=axB, cmap="PuBuGn", vmin=0, vmax=220, linewidth=0.25, edgecolor="#555555",
           missing_kwds={"color": "#D5D8DC"})
smB = ScalarMappable(norm=Normalize(vmin=0, vmax=220), cmap="PuBuGn"); smB._A = []
cbB = fig.colorbar(smB, cax=caxB); cbB.set_label("Shadow-education seat capacity / 1,000 pop", fontsize=9.6)
axB.set_axis_off()
add_north_scale(axB, bounds)
axB.set_title("Shadow-Education Seat Capacity (229 Districts; φ = 0.752)", pad=10, fontsize=11.6)

# Panel C: 52-Week Cyclic RW2 Seasonality (2015-2025)
axC.axhline(1.0, color="#444444", ls="--", lw=1.1)
axC.axvspan(7.5, 10.5, color="#FADBD8", alpha=0.45, label="Pre-Spring surge (W8–10)")
axC.axvspan(49.5, 52.5, color="#FCF3CF", alpha=0.65, label="Pre-Winter surge (W50–52)")
axC.fill_between(rw_wk["iso_week"], rw_wk["rr_low"], rw_wk["rr_high"], color="#1B4F72", alpha=0.22)
axC.plot(rw_wk["iso_week"], rw_wk["rr_med"], "-", color="#1B4F72", lw=2.5, label="Cyclic RW2 posterior RR (95% CrI)")
axC.scatter(rw_wk["iso_week"], rw_wk["obs_total"] / rw_wk["obs_total"].mean(), s=17, color="#C0392B", alpha=0.75, zorder=5, label="Observed weekly relative index")
axC.annotate("Mid-Autumn trough\n(W40–41: 0.66×)", xy=(41, 0.66), xytext=(24, 0.63),
             fontsize=9.0, fontweight="bold", color="#7F1D1D",
             arrowprops=dict(arrowstyle="->", color="#7F1D1D", lw=1.3))
axC.set_xlim(1, 52)
axC.set_xticks([1, 8, 16, 24, 32, 40, 48, 52])
axC.set_ylim(0.56, 1.72)
axC.set_xlabel("ISO Week of Year (2015–2025; Bimodal LRT P = 0.0129)")
axC.set_ylabel("Weekly Opening Relative Risk (RR)")
axC.set_title("Bimodal Academic-Calendar Seasonality of Openings", pad=10)
axC.grid(axis="y", ls="--", alpha=0.35)
axC.legend(loc="upper center", ncol=2, frameon=True, facecolor="white", framealpha=0.96, edgecolor="#CCCCCC", fontsize=8.2)

# Panel D: R-INLA BYM2 Drivers (Updated School-Age 5-19 Offset + 3/3 Null Negative Controls)
picks = [
    (fe4,    "M4A_TuitionPrice_LogKRW_BYM2",       "z_wage",    "M4A Price: NTS Wage (+1 SD)", "#8E44AD"),
    (fe4,    "M4A_TuitionPrice_LogKRW_BYM2",       "z_ba25",    "M4A Price: Adult BA+ 2025", "#8E44AD"),
    (fe4,    "M4A_NegControl_Road",                "z_road_nc", "M4A Neg. Control: Road paving", "#7F8C8D"),
    (fe4_sa, "M4B_Capacity_SchoolAge5_19_Offset",  "z_ba25",    "M4B Capacity (5–19): Adult BA+", "#1B4F72"),
    (fe4_sa, "M4B_Capacity_SchoolAge5_19_Offset",  "z_after",   "M4B Capacity (5–19): After-School", "#1B4F72"),
    (fe4_sa, "M4B_Capacity_SchoolAge5_19_Offset",  "z_older",   "M4B Capacity (5–19): Elderly 65+ (Null)", "#7F8C8D"),
    (fe4_sa, "M4B_Capacity_SchoolAge_NegCtrl",     "z_road_nc", "M4B Neg. Control: Road paving", "#7F8C8D"),
    (fe4_sa, "M4C_Openings_SchoolAge5_19_Offset",  "z_ba25",    "M4C Openings (5–19): Adult BA+", "#1E8449"),
    (fe4_sa, "M4C_Openings_SchoolAge5_19_Offset",  "z_older",   "M4C Openings (5–19): Elderly 65+", "#1E8449"),
    (fe4_sa, "M4C_Openings_SchoolAge_NegCtrl",     "z_road_nc", "M4C Neg. Control: Road paving", "#7F8C8D"),
]
rows_d = []
for src_df, mod, tk, lbl, col in picks:
    r = src_df[(src_df["model"] == mod) & (src_df["term"] == tk)].iloc[0]
    rows_d.append((lbl, r["est"], r["cri_low"], r["cri_high"], col))
rows_d = rows_d[::-1]

axD.axvline(1.0, color="#333333", ls="--", lw=1.1)
for i, (lbl, est, lo, hi, col) in enumerate(rows_d):
    axD.errorbar(est, i, xerr=[[est - lo], [hi - est]], fmt="o", color=col, ecolor=col, elinewidth=2.1, capsize=3.2, ms=6.0)
axD.set_yticks(range(len(rows_d)))
axD.set_yticklabels([r[0] for r in rows_d], fontsize=8.8)
axD.set_xlim(0.66, 1.50)
axD.set_xlabel("Posterior Ratio or IRR (95% CrI)")
axD.set_title("BYM2 Drivers (Ages 5–19 Offset) & 3/3 Neg. Controls", pad=10)
axD.grid(axis="x", ls="--", alpha=0.35)

out = os.path.join(P4_FIG, "Fig1_P4_NEIS_138k_Tuition_Capacity_Weekly_BYM2.png")
fig.savefig(out, dpi=300)
plt.close(fig)
print("Saved:", out)
