# korea-shadow-education-academies-weekly-bym2

Analysis code: Spatiotemporal Bayesian and 52-week seasonality analysis of 138,451 private academies across 229 South Korean districts

## Overview
This repository provides the **analysis and visualization code only** for reproducing the statistical models, sensitivity analyses, and figures.

- **Author**: Seongdae Kim (Assistant Research Professor, SNU College, Seoul National University)
- **Contact**: kimsd@snu.ac.kr
- **License**: MIT
- **Zenodo Archive DOI**: [10.5281/zenodo.25156628](https://doi.org/10.5281/zenodo.25156628) (all versions)

## Data Policy (Code Only)
In accordance with reproducibility and data-redistribution best practices, **no raw data, merged panels, result tables, or manuscript text** are included in this repository. All underlying administrative statistics are publicly obtainable from official South Korean government portals:
- School Information Disclosure (SchoolInfo, `schoolinfo.go.kr`)
- Korean Statistical Information Service (KOSIS, `kosis.kr`)
- NEIS Open Education Data Portal (`open.neis.go.kr`)
- National Tax Service Statistical Yearbook (`tasis.nts.go.kr`)

## Environment Setup
Set the following environment variables before running the scripts:
```bash
export SNU_CTL_BASE="/path/to/local/project_root"
export KOREA_SIGUNGU_GPKG="/path/to/korea_sigungu_229.gpkg"
export OPEN_API_KEY="your_official_open_api_key"
```

## Scripts Included
- `scripts/16_collect_neis_138k_hagwons_and_build_panels.py`
- `scripts/17_prepare_paper4_neis_clean_and_weekly.py`
- `scripts/18_run_inla_paper4_shadow_edu_138k.R`
- `scripts/20_make_paper4_figure.py`
- `scripts/23_run_inla_benchmark_upgrade_P1_P4.R`
- `scripts/24_audit_data_quality_all4.py`
- `scripts/25_make_exceedance_maps_P3_P4.py`
- `scripts/33_run_playbook17_33_highway_sens_P1_P4.R`
- `scripts/34_prepare_full_weekyear_and_reading_room_seats.py`

## Version 1.1.0
- Openings dated in ISO week 53 are excluded from the weekly profile.
- School-age denominator results are written as the main yearly series.
- Figure scripts updated.

## Version 1.2.0
- Script 34 builds week-by-year counts from all records and reading-room seats.
- The period-shift test uses all records; a capacity model without reading-room seats is added.

