# Database Schema & ER Diagram

The database uses **MySQL 8.0** with InnoDB tables, strict foreign keys, `DECIMAL(10,2)` / `DECIMAL(12,2)` for currency and quantities, consistent UTC timestamps, and Alembic migrations.

## Entity-Relationship Diagram

```mermaid
erDiagram
    roles ||--o{ users : assigns
    users ||--o{ food_price_history : records
    users ||--o{ daily_food_records : enters
    users ||--o{ excel_import_history : uploads
    users ||--o{ audit_logs : performs
    food_categories ||--o{ food_items : groups
    food_items ||--o{ food_price_history : tracks
    food_items ||--o{ daily_food_records : measures
    food_items ||--o{ prediction_records : forecasts
    food_items ||--o{ recommendation_records : recommends
    daily_food_records ||--o| food_wastage_records : details
    excel_import_history ||--o{ daily_food_records : imports
    model_versions ||--o{ prediction_records : generates
    model_training_runs ||--o| model_versions : promotes
    prediction_records ||--o| recommendation_records : informs
```

## Table Specifications

1. **roles**: `id` (PK), `name` (`admin` | `staff`, unique), `description`, `created_at`.
2. **users**: `id` (PK), `role_id` (FK), `username` (unique), `email` (unique), `full_name`, `password_hash`, `is_active`, `can_import_excel`, `can_edit_own_records`, `last_login_at`, `created_at`, `updated_at`.
3. **food_categories**: `id` (PK), `name` (unique), `description`, `is_active`, `created_at`.
4. **food_items**: `id` (PK), `category_id` (FK), `name`, `sku_code` (unique), `meal_period` (`breakfast`, `lunch`, `dinner`, `snacks`, `all_day`), `serving_unit` (`portions`, `kg`, `litres`), `selling_price` (`DECIMAL(10,2)`), `cost_per_portion` (`DECIMAL(10,2)`), `is_active`, `deleted_at`, `created_at`, `updated_at`. Unique `(name, meal_period)`.
5. **food_price_history**: `id` (PK), `food_item_id` (FK), `selling_price`, `cost_per_portion`, `effective_from`, `changed_by` (FK), `created_at`.
6. **daily_food_records**: `id` (PK), `business_date`, `food_item_id` (FK), `meal_period`, `quantity_prepared`, `quantity_sold`, `edible_leftover`, `discarded_quantity`, `usable_opening_stock`, `is_stockout`, `stockout_time`, `unit_selling_price`, `unit_cost`, `is_flagged_inconsistent`, `inconsistency_note`, `notes`, `entered_by` (FK), `updated_by` (FK), `import_id` (FK), `created_at`, `updated_at`. Unique `(business_date, food_item_id, meal_period)`.
7. **food_wastage_records**: `id` (PK), `daily_record_id` (FK, unique), `business_date`, `food_item_id` (FK), `meal_period`, `discarded_quantity`, `edible_leftover`, `unit_cost`, `estimated_wastage_cost`, `wastage_percentage`, `wastage_reason`, `recorded_by` (FK), `created_at`, `updated_at`.
8. **excel_import_history**: `id` (PK), `filename`, `uploaded_by` (FK), `total_rows`, `valid_rows`, `rejected_rows`, `status`, `error_summary_json`, `created_at`.
9. **model_versions**: `id` (PK), `model_name`, `version` (unique), `data_source_type`, `training_dataset`, `training_rows`, `mae`, `rmse`, `wape`, `baseline_mae`, `feature_list_json`, `metrics_json`, `artifact_path`, `is_active`, `trained_by` (FK), `trained_at`.
10. **model_training_runs**: `id` (PK), `triggered_by` (FK), `data_source_type`, `status`, `candidate_models_json`, `promoted_model_version_id` (FK), `notes`, `started_at`, `completed_at`.
11. **prediction_records**: `id` (PK), `target_date`, `food_item_id` (FK), `meal_period`, `model_version_id` (FK), `prediction_mode`, `predicted_demand`, `prediction_lower`, `prediction_upper`, `historical_avg`, `comparable_weekday_avg`, `confidence_level`, `explanation`, `features_snapshot_json`, `created_by` (FK), `created_at`. Unique `(target_date, food_item_id, meal_period)`.
12. **recommendation_records**: `id` (PK), `target_date`, `food_item_id` (FK), `meal_period`, `prediction_id` (FK), `predicted_demand`, `safety_buffer`, `usable_opening_stock`, `recommended_quantity`, `approved_quantity`, `actual_prepared_quantity`, `status`, `explanation`, `factors_json`, `reviewed_by` (FK), `reviewed_at`, `created_at`, `updated_at`. Unique `(target_date, food_item_id, meal_period)`.
13. **audit_logs**: `id` (PK), `user_id` (FK), `action`, `entity_type`, `entity_id`, `details_json`, `ip_address`, `created_at`.
14. **hotel_settings**: `id` (PK), `hotel_name`, `currency_symbol`, `currency_code`, `default_safety_buffer_pct`, `stockout_risk_weight`, `wastage_penalty_weight`, `allow_leftover_reuse`, `min_days_for_hotel_ml`, `holidays_json`, `updated_by` (FK), `updated_at`.

