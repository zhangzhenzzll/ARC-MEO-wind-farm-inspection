# Power-model validation: DJI Matrice 100 (Rodrigues et al., Sci. Data 2021)

flights: 198, samples: 189335

## airspeed from ground

```
{
 "flights": 198,
 "model_MAPE_pct": 5.730213725026162,
 "model_error_mean_pct": 0.5703241105498937,
 "model_error_sd_pct": 7.984594235607926,
 "model_error_p95_abs_pct": 18.146474809756064,
 "baseline_MAPE_pct": 9.15483430913125,
 "power_R2_model": 0.22981558038160357,
 "power_R2_baseline": -0.012395746106669239,
 "coefficients_c0_c1_c2_c3_c4": [
  6.696566798413715,
  58.787188745667194,
  0.0,
  1.1441316951296716,
  0.0
 ],
 "implied_efficiency_eta": 0.8740252579810437,
 "implied_descent_recovery": 0.0
}
```

## airspeed from anemometer

```
{
 "flights": 198,
 "model_MAPE_pct": 5.730213725026058,
 "model_error_mean_pct": 0.5703241105502376,
 "model_error_sd_pct": 7.984594235607881,
 "model_error_p95_abs_pct": 18.146474809757045,
 "baseline_MAPE_pct": 9.15483430913125,
 "power_R2_model": 0.22981558038160543,
 "power_R2_baseline": -0.012395746106669239,
 "coefficients_c0_c1_c2_c3_c4": [
  6.696566798413487,
  58.78718874566766,
  0.0,
  1.1441316951296223,
  0.0
 ],
 "implied_efficiency_eta": 0.8740252579810813,
 "implied_descent_recovery": 0.0
}
```
