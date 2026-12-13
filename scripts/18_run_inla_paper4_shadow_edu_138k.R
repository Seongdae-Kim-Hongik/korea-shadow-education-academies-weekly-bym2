suppressPackageStartupMessages({
  library(INLA)
  library(sf)
  library(spdep)
  library(dplyr)
})

# STRICT CPU CONTROL (Playbook 33 §0.6)
inla.setOption(num.threads = "1:1")
cat("VERIFIED INLA num.threads =", inla.getOption("num.threads"), "\n")

BASE <- Sys.getenv("SNU_CTL_BASE", ".")
P4_OUT <- file.path(BASE, "08_Paper4_ShadowEducation_NEIS_138k_Weekly_BYM2", "01_결과표")
G_PATH <- file.path(BASE, "07_Paper3_229District_LearningEquity_BYM2", "01_결과표", "korea_queen_223.graph")
GPKG <- Sys.getenv("KOREA_SIGUNGU_GPKG", "data/sigungu_229.gpkg")

shp <- st_read(GPKG, quiet = TRUE)
shp$sig_cd <- as.character(shp$sigungu_cd)
nb_all <- poly2nb(shp, queen = TRUE)
shp_conn <- shp[card(nb_all) > 0, ]
id_map <- data.frame(sig_cd = shp_conn$sig_cd, region_id = seq_len(nrow(shp_conn)), stringsAsFactors = FALSE)
g_queen <- inla.read.graph(G_PATH)

pc_bym2 <- list(prec = list(prior = "pc.prec", param = c(0.5, 0.01)),
                phi  = list(prior = "pc",      param = c(0.5, 2/3)))
pc_prec <- list(prec = list(prior = "pc.prec", param = c(0.5, 0.01)))

safe_z <- function(x) {
  x <- ifelse(is.na(x), median(x, na.rm = TRUE), x)
  s <- sd(x, na.rm = TRUE)
  if (is.na(s) || s == 0) return(rep(0, length(x)))
  (x - mean(x, na.rm = TRUE)) / s
}

extract_fe <- function(fit, model_name, measure = "IRR", exp_coef = TRUE) {
  fe <- fit$summary.fixed
  data.frame(
    model = model_name,
    term = rownames(fe),
    measure = measure,
    est = round(if (exp_coef) exp(fe$mean) else fe$mean, 4),
    cri_low = round(if (exp_coef) exp(fe$`0.025quant`) else fe$`0.025quant`, 4),
    cri_high = round(if (exp_coef) exp(fe$`0.975quant`) else fe$`0.975quant`, 4),
    log_mean = round(fe$mean, 4),
    log_sd = round(fe$sd, 4),
    credible = ifelse(fe$`0.025quant` > 0 | fe$`0.975quant` < 0, "YES", "no"),
    stringsAsFactors = FALSE
  )
}

extract_diag <- function(fit, model_name, fam, n_obs) {
  cpo_f <- if (!is.null(fit$cpo$failure)) sum(fit$cpo$failure > 0, na.rm = TRUE) else NA
  phi_m <- NA
  if (!is.null(fit$summary.hyperpar) && any(grepl("Phi", rownames(fit$summary.hyperpar)))) {
    phi_m <- round(fit$summary.hyperpar[grep("Phi", rownames(fit$summary.hyperpar))[1], "mean"], 3)
  }
  data.frame(
    model = model_name, family = fam, n_obs = n_obs,
    dic = round(fit$dic$dic, 1), waic = round(fit$waic$waic, 1),
    cpo_fail = cpo_f, bym2_phi = phi_m, stringsAsFactors = FALSE
  )
}

# ==============================================================================
# M4A & M4B: 223-DISTRICT TUITION PRICE & SHADOW-EDUCATION CAPACITY (BYM2)
# ==============================================================================
d4 <- read.csv(file.path(P4_OUT, "P4_229District_Clean_Master.csv"), stringsAsFactors = FALSE)
d4$sig_cd <- as.character(d4$sig_cd)
d4 <- d4 %>% inner_join(id_map, by = "sig_cd") %>%
  mutate(
    rural = ifelse(ur2 == "Rural", 1, 0),
    z_older = safe_z(elderly_65_pct),
    z_fiscal = safe_z(fiscal_autonomy),
    z_wage = safe_z(wage_res_avg_mkrw),
    z_ba25 = safe_z(adult_ba_plus_pct_2025),
    z_after = safe_z(afterschool_part_pct),
    z_lib = safe_z(lib_loans_pc),
    z_road_nc = safe_z(road_paving_pct),
    cap_int = as.integer(round(ifelse(is.na(neis_cap_sum), 0, neis_cap_sum)))
  )

# Expected capacity under national per-capita rate
nat_cap_rate <- sum(d4$cap_int, na.rm = TRUE) / sum(d4$pop_total, na.rm = TRUE)
d4$E_cap <- pmax(d4$pop_total * nat_cap_rate, 1)

# M4A: Log Monthly Academic Exam-Prep Tuition Price (KRW) — Gaussian + BYM2 (only districts with >= 3 tuition obs!)
d4a <- d4 %>% filter(!is.na(log_acad_tuition), !is.na(neis_acad_tuition_n), neis_acad_tuition_n >= 3)
cat("=== [M4A] Tuition Price BYM2: n =", nrow(d4a), "districts ===\n")
f_4a <- log_acad_tuition ~ rural + capital_area + z_older + z_fiscal + z_wage + z_ba25 + z_after + z_lib +
  f(region_id, model = "bym2", graph = g_queen, scale.model = TRUE, hyper = pc_bym2)
m4a <- inla(f_4a, family = "gaussian", data = d4a, control.compute = list(dic=TRUE, waic=TRUE, cpo=TRUE), safe = TRUE)
m4a_nc <- inla(update(f_4a, . ~ . + z_road_nc), family = "gaussian", data = d4a, control.compute = list(dic=TRUE, waic=TRUE, cpo=TRUE), safe = TRUE)

# M4B: Shadow Education Total Seat Capacity — NB + BYM2 (offset E_cap)
d4b <- d4 %>% filter(!is.na(E_cap), is.finite(E_cap), E_cap > 0)
cat("=== [M4B] Shadow Capacity BYM2: n =", nrow(d4b), "districts ===\n")
f_4b <- cap_int ~ rural + capital_area + z_older + z_fiscal + z_wage + z_ba25 + z_after + z_lib +
  f(region_id, model = "bym2", graph = g_queen, scale.model = TRUE, hyper = pc_bym2)
m4b <- inla(f_4b, family = "nbinomial", E = E_cap, data = d4b, control.compute = list(dic=TRUE, waic=TRUE, cpo=TRUE), safe = TRUE)
m4b_nc <- inla(update(f_4b, . ~ . + z_road_nc), family = "nbinomial", E = E_cap, data = d4b, control.compute = list(dic=TRUE, waic=TRUE, cpo=TRUE), safe = TRUE)

# ==============================================================================
# M4C: 14-YEAR SPATIOTEMPORAL NEW OPENINGS (2012-2025, 223 x 14 = 3,122 rows)
# ==============================================================================
dy <- read.csv(file.path(P4_OUT, "P4_229District_Year_Openings_2012_2025.csv"), stringsAsFactors = FALSE)
dy$sig_cd <- as.character(dy$sig_cd)
dy <- dy %>% inner_join(id_map, by = "sig_cd") %>%
  filter(!is.na(pop_total), pop_total > 0) %>%
  mutate(
    year_id = as.integer(year - 2011),
    year_iid = year_id,
    st_id = seq_len(n()),
    rural = ifelse(ur2 == "Rural", 1, 0),
    z_older = safe_z(elderly_65_pct),
    z_fiscal = safe_z(fiscal_autonomy),
    z_wage = safe_z(wage_res_avg_mkrw),
    z_ba25 = safe_z(adult_ba_plus_pct_2025),
    z_road_nc = safe_z(road_paving_pct)
  )
nat_open_rate <- sum(dy$new_open_total, na.rm = TRUE) / sum(dy$pop_total, na.rm = TRUE)
dy$E_open <- pmax(dy$pop_total * nat_open_rate, 0.1)
cat("=== [M4C] 14-Year Spatiotemporal Openings (2012-2025): n =", nrow(dy), "district-years ===\n")

f_4c <- new_open_total ~ rural + capital_area + z_older + z_fiscal + z_wage + z_ba25 +
  f(region_id, model = "bym2", graph = g_queen, scale.model = TRUE, hyper = pc_bym2) +
  f(year_id, model = "rw1", scale.model = TRUE, hyper = pc_prec) +
  f(year_iid, model = "iid", hyper = pc_prec)
m4c <- inla(f_4c, family = "nbinomial", E = E_open, data = dy, control.compute = list(dic=TRUE, waic=TRUE, cpo=TRUE), safe = TRUE)
m4c_nc <- inla(update(f_4c, . ~ . + z_road_nc), family = "nbinomial", E = E_open, data = dy, control.compute = list(dic=TRUE, waic=TRUE, cpo=TRUE), safe = TRUE)

# ==============================================================================
# M4D: 52-WEEK CYCLIC RW2 SEASONALITY MODEL (2015-2025)
# ==============================================================================
wk <- read.csv(file.path(P4_OUT, "Table1_P4_52Week_Seasonality_2015_2025.csv"), stringsAsFactors = FALSE)
wk$E_wk <- mean(wk$open_total)
cat("=== [M4D] 52-Week Cyclic RW2 Seasonality Model ===\n")
m4d <- inla(open_total ~ 1 + f(iso_week, model = "rw2", cyclic = TRUE, scale.model = TRUE, hyper = pc_prec),
            family = "nbinomial", E = E_wk, data = wk, control.compute = list(dic=TRUE, waic=TRUE, cpo=TRUE), safe = TRUE)

# Save all Paper 4 R-INLA tables
fe_all <- bind_rows(
  extract_fe(m4a,    "M4A_TuitionPrice_LogKRW_BYM2", "Ratio", TRUE),
  extract_fe(m4a_nc, "M4A_NegControl_Road",          "Ratio", TRUE),
  extract_fe(m4b,    "M4B_ShadowCapacity_NB_BYM2",   "IRR",   TRUE),
  extract_fe(m4b_nc, "M4B_NegControl_Road",          "IRR",   TRUE),
  extract_fe(m4c,    "M4C_14Yr_Openings_NB_BYM2_RW1","IRR",   TRUE),
  extract_fe(m4c_nc, "M4C_NegControl_Road",          "IRR",   TRUE)
)
dg_all <- bind_rows(
  extract_diag(m4a,    "M4A_TuitionPrice_LogKRW_BYM2",  "gaussian",  nrow(d4a)),
  extract_diag(m4a_nc, "M4A_NegControl_Road",           "gaussian",  nrow(d4a)),
  extract_diag(m4b,    "M4B_ShadowCapacity_NB_BYM2",    "nbinomial", nrow(d4b)),
  extract_diag(m4b_nc, "M4B_NegControl_Road",           "nbinomial", nrow(d4b)),
  extract_diag(m4c,    "M4C_14Yr_Openings_NB_BYM2_RW1", "nbinomial", nrow(dy)),
  extract_diag(m4c_nc, "M4C_NegControl_Road",           "nbinomial", nrow(dy)),
  extract_diag(m4d,    "M4D_52Week_Cyclic_RW2",         "nbinomial", nrow(wk))
)
rw_yr <- data.frame(
  year = 2012:2025,
  rr_med = round(exp(m4c$summary.random$year_id$`0.5quant`), 3),
  rr_low = round(exp(m4c$summary.random$year_id$`0.025quant`), 3),
  rr_high = round(exp(m4c$summary.random$year_id$`0.975quant`), 3)
)
rw_wk <- data.frame(
  iso_week = 1:52,
  obs_total = wk$open_total,
  rr_med = round(exp(m4d$summary.random$iso_week$`0.5quant`), 3),
  rr_low = round(exp(m4d$summary.random$iso_week$`0.025quant`), 3),
  rr_high = round(exp(m4d$summary.random$iso_week$`0.975quant`), 3)
)

write.csv(fe_all, file.path(P4_OUT, "Table2_P4_INLA_FixedEffects.csv"), row.names = FALSE)
write.csv(dg_all, file.path(P4_OUT, "Table3_P4_INLA_Diagnostics.csv"), row.names = FALSE)
write.csv(rw_yr,  file.path(P4_OUT, "Table4_P4_INLA_RW1_14Yr_OpeningTrajectory.csv"), row.names = FALSE)
write.csv(rw_wk,  file.path(P4_OUT, "Table5_P4_INLA_52Week_Cyclic_Seasonality.csv"), row.names = FALSE)

print(dg_all)
cat("\n=== CREDIBLE FIXED EFFECTS ===\n")
print(fe_all %>% filter(term != "(Intercept)", credible == "YES"))
cat("\n=== NEGATIVE CONTROLS ===\n")
print(fe_all %>% filter(term == "z_road_nc"))
cat("\n=== 14-YEAR RW1 TRAJECTORY (2012-2025) ===\n")
print(rw_yr)
cat("\n=== PAPER 4 R-INLA COMPLETE ===\n")
