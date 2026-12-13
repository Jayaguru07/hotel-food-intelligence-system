# Backend API Documentation (Contracts)

Base URL: `/api` (Swagger/OpenAPI available at `/docs` and `/redoc`).
All protected endpoints require `Authorization: Bearer <jwt_token>`.

## 1. Authentication (`/api/auth`)
- `GET /api/auth/setup-status` — Returns `{ "admin_exists": boolean }` (public).
- `POST /api/auth/register-admin` — Creates initial administrator; returns `403` once an admin exists.
- `POST /api/auth/login` — Authenticates username/email + password; returns JWT access token & user profile.
- `POST /api/auth/logout` — Records logout event in audit log.
- `GET /api/auth/me` — Returns authenticated user profile and role permissions.

## 2. Staff Management (`/api/staff`) — Admin Only
- `GET /api/staff` — Paginated list of staff accounts.
- `POST /api/staff` — Create a new staff user with hashed password & configurable permissions (`can_import_excel`, `can_edit_own_records`).
- `PUT /api/staff/{id}` — Update staff details and permissions.
- `PATCH /api/staff/{id}/status` — Activate or deactivate a staff account.

## 3. Food & Categories (`/api/foods`)
- `GET /api/foods/categories` — List food categories (Admin & Staff).
- `POST /api/foods/categories` — Create food category (Admin only).
- `GET /api/foods` — List food items with filters (`category_id`, `meal_period`, `is_active`, `search`, pagination).
- `POST /api/foods` — Add food item + initial `food_price_history` entry (Admin only).
- `PUT /api/foods/{id}` — Update food item & append `food_price_history` if price/cost changed (Admin only).
- `DELETE /api/foods/{id}` — Soft-delete / deactivate food item (Admin only).
- `GET /api/foods/{id}/history` — Price history and operational record summary (Admin only).

## 4. Daily Operational Records (`/api/records`)
- `POST /api/records` — Create daily record (Admin & Staff) with strict quantity & duplicate validation and automatic `food_wastage_records` sync.
- `GET /api/records` — Paginated/filtered list of records (`date_from`, `date_to`, `food_item_id`, `meal_period`, `flagged_only`; Staff sees own or operational view without profit columns).
- `PUT /api/records/{id}` — Update daily record (Admin: any; Staff: own records only when `can_edit_own_records=true`).
- `GET /api/records/daily` — Records grouped/filtered for a specific `business_date`.
- `GET /api/records/monthly` — Aggregated monthly record summary.
- `GET /api/records/yearly` — Aggregated yearly record summary.

## 5. Excel Import & Export (`/api/import`, `/api/export`)
- `GET /api/import/template` — Download `.xlsx` operational data template with instructions & current menu sheet.
- `POST /api/import/excel?dry_run=true|false` — Parse `.xlsx`, validate headers/types/quantities/duplicates, return row-level validation preview; commit inside a single DB transaction only when `dry_run=false` and `rejected_rows == 0` (or valid rows if configured, rejecting invalid files cleanly).
- `GET /api/import/history` — View past import batches and error summaries.
- `GET /api/import/history/{id}/rejected` — Download rejected rows with error explanation `.xlsx`.
- `GET /api/export/excel` — Export daily, monthly, or yearly operational records to `.xlsx`.

## 6. Analytics (`/api/analytics`)
- `GET /api/analytics/overview` — Dashboard KPI cards (today's prepared, sold, leftover, wastage, revenue/wastage cost for Admin, best/lowest seller, tomorrow forecast & recommendation).
- `GET /api/analytics/daily` — Daily breakdown & trend series.
- `GET /api/analytics/monthly` — Monthly summary + previous-month comparison + profitability trend (Admin for profit).
- `GET /api/analytics/yearly` — Yearly trend + YoY comparison only when prior-year records exist.
- `GET /api/analytics/weekend` — Monday–Friday vs Saturday vs Sunday item-level demand comparison & percentage change.
- `GET /api/analytics/wastage` — Wastage totals, highest/lowest wastage items, wastage cost, trends, and data-backed insights.
- `GET /api/analytics/food-performance` — Top/least-selling items by quantity and contribution.

## 7. Machine Learning (`/api/ml`) — Admin Only (Predictions readable for Dashboard summary)
- `POST /api/ml/train` — Trigger training run (`public_bootstrap` or `hotel_specific`), compare candidate algorithms chronologically vs baseline, promote only if validation criteria pass.
- `GET /api/ml/models` — List registered `model_versions` and training runs.
- `GET /api/ml/model-performance` — Detailed evaluation metrics (MAE, RMSE, WAPE, baseline comparison, feature list).
- `POST /api/ml/predict` — Generate item-level forecasts for tomorrow, next 3 days, next 7 days, or a specific date.
- `GET /api/ml/predictions` — Retrieve stored predictions with intervals, confidence levels, and feature-based explanations.

## 8. Preparation Recommendations (`/api/recommendations`) — Admin Only
- `POST /api/recommendations/generate` — Compute preparation recommendations combining ML forecast, safety buffer (stockout & wastage risk + gross margin trade-off), and approved opening stock.
- `GET /api/recommendations` — List recommendations for target dates.
- `PATCH /api/recommendations/{id}/approve` — Approve or modify quantity (and optionally record actual prepared quantity).
- `PATCH /api/recommendations/{id}/reject` — Reject recommendation with reason.

## 9. Reports, Settings & Audit (`/api/reports`, `/api/settings`)
- `GET /api/reports/export` — Generate Excel (`.xlsx`) or formatted PDF (`.pdf`) for any of the 9 supported report types with filters (`date_from`, `date_to`, `food_item_id`, `category_id`, `meal_period`).
- `GET /api/settings` / `PUT /api/settings` — Read/update hotel settings & holiday calendar (Admin only for update).
- `GET /api/settings/audit-logs` — Paginated audit log viewer (Admin only).

