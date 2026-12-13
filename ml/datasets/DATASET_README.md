# Public Datasets Acquired & Inspected

## 1. Genpact / Analytics Vidhya — Food Demand Forecasting Dataset
- **Source URL**: `https://raw.githubusercontent.com/vinay-jaju/Food-Demand-Forecasting/master/train.csv` (with `meal_info.csv` and `fulfilment_center_info.csv`)
- **Original Challenge**: Analytics Vidhya / Genpact Machine Learning Hackathon (publicly mirrored on Kaggle & GitHub)
- **Files Downloaded**:
  - `ml/datasets/raw/food_demand_train.csv` (18,733,819 bytes; ~456,548 rows across 145 weeks, 51 meal IDs, 77 fulfillment centers)
  - `ml/datasets/raw/meal_info.csv` (meal categories & cuisines)
  - `ml/datasets/raw/fulfilment_center_info.csv` (center metadata)
- **Columns**: `id`, `week`, `center_id`, `meal_id`, `checkout_price`, `base_price`, `emailer_for_promotion`, `homepage_featured`, `num_orders` (target).
- **How It Supports the Prediction Task**:
  - Provides genuine multi-period meal demand time series across distinct food items and categories, enabling validation of causal lag/rolling feature engineering and chronological model comparison (Baseline vs Linear vs Random Forest vs Gradient Boosting vs XGBoost).
  - **Limitation**: Weekly multi-center meal delivery orders differ in scale and cadence from a single physical hotel kitchen. Therefore, models trained on this dataset are explicitly labeled `public_bootstrap` / `ml_bootstrap_reference` and are never presented as hotel-specific demand.

## 2. UCI Machine Learning Repository — Daily Demand Forecasting Orders
- **Source URL**: `https://archive.ics.uci.edu/ml/machine-learning-databases/00409/Daily_Demand_Forecasting_Orders.csv`
- **Dataset Page**: `https://archive.ics.uci.edu/dataset/409/daily+demand+forecasting+orders`
- **License**: CC BY 4.0 (UCI Machine Learning Repository)
- **Files Downloaded**: `ml/datasets/raw/uci_daily_demand.csv` (61 lines: header + 60 daily observations, semicolon-delimited).
- **Columns**: `Week of the month`, `Day of the week`, `Non-urgent order`, `Urgent order`, `Order type A/B/C`, `Fiscal sector orders`, `Traffic controller sector`, `Banking orders (1..3)`, `Target (Total orders)`.
- **How It Supports the Task**: Useful reference for daily weekday demand patterns (`Day of the week` effect), though it lacks item-level food identifiers.

