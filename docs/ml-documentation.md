# Machine Learning Strategy & Pipeline Documentation

## 1. Objectives
Predict daily item-level food demand (`effective_demand`) for upcoming dates (tomorrow, 3-day, 7-day, or custom date) using genuine trained regression models, while transparently handling cold-start scenarios and censored stockout demand.

## 2. Dataset Acquisition & Bootstrapping Strategy
1. **Public Dataset Acquisition**:
   - During Phase 6, we acquire and inspect a real public food demand / restaurant sales dataset (e.g., Kaggle/GitHub Food Demand Forecasting or Restaurant Sales Time Series CSV), document its exact URL, license, column schema, row count, and limitations in `ml/datasets/DATASET_README.md`.
   - Public data is used strictly to validate the pipeline and provide an explicitly labeled `ml_bootstrap_reference` baseline when a hotel has zero or minimal history. It is never represented as the hotel's actual demand.
2. **Hotel-Specific Training Pipeline**:
   - Extracts historical records from MySQL `daily_food_records` joined with `food_items` and `hotel_settings` (holidays).
   - Flags `is_stockout == True` observations so downstream safety buffers know observed sales were right-censored.
   - Controlled exclusively by Administrator via `POST /api/ml/train`.

## 3. Feature Engineering (Zero Future Leakage)
All lag and rolling features are computed strictly causally using observations with `business_date < target_date`:
- **Calendar features**: `day_of_week` (0–6), `is_weekend`, `is_saturday`, `is_sunday`, `day_of_month`, `month`, `week_of_year`, `is_holiday` (from configured hotel holiday calendar).
- **Item metadata**: `food_item_id`, `category_id`, `meal_period`, `selling_price`, `cost_per_portion`.
- **Causal historical demand features**:
  - `lag_1d_sold`: previous-day quantity sold
  - `lag_7d_sold`: same-weekday previous-week quantity sold
  - `rolling_7d_mean`: mean of last 7 observed days strictly before `target_date`
  - `rolling_14d_mean`: mean of last 14 observed days strictly before `target_date`
  - `rolling_30d_mean`: mean of last 30 observed days strictly before `target_date`
  - `rolling_7d_std`: recent volatility for uncertainty intervals
  - `item_historical_mean`: expanding mean strictly prior to `target_date`
  - `stockout_rate_14d`: fraction of prior 14 days with `is_stockout == True`

## 4. Chronological Evaluation & Model Selection
- **Split**: Strict chronological split (e.g., earliest 70% train, next 15% validation, final 15% test). Random shuffling is prohibited.
- **Candidate Models**:
  1. `SeasonalBaseline` (comparable weekday rolling mean)
  2. `LinearRegression`
  3. `RandomForestRegressor`
  4. `GradientBoostingRegressor`
  5. `XGBoostRegressor`
- **Metrics**:
  - **MAE** (Mean Absolute Error)
  - **RMSE** (Root Mean Squared Error)
  - **WAPE** (Weighted Absolute Percentage Error = `sum(|y - y_hat|) / max(sum(y), 1e-6)`) — scale-aware and safe when individual items have zero-sales days.
- **Promotion Rule**: A newly trained hotel model is saved via `joblib` and promoted to active only if it beats or matches the baseline/previous active model on chronological holdout WAPE/MAE without severe degradation.

## 5. Cold-Start & Confidence Classification
- `< 7` historical days for an item: `cold_start_fallback` (confidence: `Insufficient Data` or `Low`), displays explicit warning.
- `7–13` historical days: `Low` confidence weighted historical weekday baseline.
- `>= 14` days (configurable `min_days_for_hotel_ml`) with active hotel ML model: `ml_hotel` mode with `Medium` or `High` confidence determined by sample coverage (`>= 30` days and low rolling CV -> `High`) and empirical prediction intervals derived from validation residual quantiles (`[pred - q80, pred + q80]`, clipped at `>= 0`).

