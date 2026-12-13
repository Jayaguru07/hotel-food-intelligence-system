# System Architecture — Hotel Food Intelligence & Waste Management System

## 1. Overview
The **Hotel Food Intelligence & Waste Management System** is a single-property internal hotel operations platform combining operational food logging, financial & wastage analytics, Excel bulk ingestion/export, and genuine Machine Learning demand forecasting with a financial-risk-aware preparation recommendation engine.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     React 18 + Vite + Tailwind + Recharts               │
│  Protected Routes (Admin / Staff) • Axios JWT Client • Light/Dark Mode  │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ REST / JSON / XLSX / PDF (HTTPS)
┌───────────────────────────────────▼─────────────────────────────────────┐
│                       FastAPI Backend (Python 3.11)                     │
│  JWT Auth & RBAC • Pydantic Schemas • Business Services • Alembic ORM   │
├──────────────────────┬──────────────────────────────────────────────────┤
│  Operational &       │  ML Inference & Training Orchestration           │
│  Analytics Services  │  (ml.preprocessing, ml.features, ml.prediction)  │
└──────────┬───────────┴────────────────────────┬─────────────────────────┘
           │ SQLAlchemy + PyMySQL               │ Joblib Artifacts + Metrics
┌──────────▼───────────┐             ┌──────────▼─────────────────────────┐
│      MySQL 8.0       │             │  ML Workspace (ml/)                │
│  14 Normalized Tables│             │  Public + Hotel Datasets, Models   │
└──────────────────────┘             └────────────────────────────────────┘
```

## 2. Frontend Routes & Role Access
| Route | Page Component | Access |
|---|---|---|
| `/setup` | `InitialAdminSetupPage` | Public only when 0 admin users exist |
| `/login` | `LoginPage` | Public |
| `/` | `DashboardPage` | Admin & Staff (staff sees operational KPIs; sensitive financial profit/margin cards restricted to Admin) |
| `/foods` | `FoodManagementPage` | Admin (full CRUD), Staff (read-only menu lookup) |
| `/records` | `DailyRecordPage` | Admin & Staff (staff can edit own records only if permitted) |
| `/excel-import` | `ExcelImportPage` | Admin & Staff (when `can_import_excel=true`) |
| `/analytics` | `AnalyticsPage` | Admin (full financial & demand analytics) |
| `/wastage` | `WastagePage` | Admin (full wastage cost & reduction insights) |
| `/predictions` | `PredictionsPage` | Admin (demand forecasting & explanations) |
| `/recommendations` | `RecommendationsPage` | Admin (generate, approve, modify, reject) |
| `/reports` | `ReportsPage` | Admin (full reports), Staff (staff data-entry report) |
| `/staff` | `StaffManagementPage` | Admin only |
| `/settings` | `SettingsPage` | Admin only |

## 3. Financial Calculation Definitions
- **Sales Revenue** = `quantity_sold × unit_selling_price`
- **Estimated Preparation Cost** = `quantity_prepared × unit_cost`
- **Estimated Discarded-Food Cost** = `discarded_quantity × unit_cost`
- **Estimated Gross Contribution** = `Sales Revenue − Estimated Preparation Cost`
  - *Note*: Gross contribution excludes fixed overheads (rent, kitchen labor, utilities) and is never labeled as net profit.
- **Wastage Percentage** = `(discarded_quantity / quantity_prepared) × 100` (0.00% if `quantity_prepared == 0`).

## 4. Development Roadmap (10 Phases)
1. **Phase 1**: Architecture, ER schema, API contracts, ML strategy, workspace scaffolding.
2. **Phase 2**: Backend FastAPI + MySQL 8.0 + Alembic migrations + React/Vite/Tailwind setup.
3. **Phase 3**: Authentication (initial admin setup, JWT, Argon2/bcrypt) & RBAC + Staff Management.
4. **Phase 4**: Food & Menu Management, Daily Records with strict quantity/stockout validation, Excel import/export.
5. **Phase 5**: Daily, Monthly, Yearly, Weekend, Wastage, and Financial Analytics services & endpoints.
6. **Phase 6**: Public dataset acquisition & documentation, feature engineering (no leakage), chronological evaluation, Joblib model serialization, FastAPI integration.
7. **Phase 7**: Intelligent Preparation Recommendation Engine with safety buffers, stockout/wastage risk balancing, explainability, and approval workflow.
8. **Phase 8**: Full UI dashboard, Recharts visualizations, Excel & PDF reports.
9. **Phase 9**: Comprehensive pytest, ML, integration, and frontend build/test verification.
10. **Phase 10**: Final documentation, startup & deployment scripts.

## 5. Technical Risks & Mitigations
1. **Cold-Start / Insufficient Hotel Data**: New hotel deployments lack months of local sales history.
   - *Mitigation*: Transparent `cold_start_fallback` and explicitly labeled `ml_bootstrap_reference` modes; automatic transition to `ml_hotel` only when `>= min_days_for_hotel_ml` operational days exist and chronological validation passes.
2. **Censored Demand on Stockouts**: When `quantity_sold == quantity_prepared` and `is_stockout == True`, observed sales understate true demand.
   - *Mitigation*: Explicit `is_stockout` and `stockout_time` fields; feature engineering & recommendation buffer account for stockout frequency rather than treating capped sales as unconstrained demand.
3. **Time-Series Data Leakage**: Random splits or future rolling windows artificially inflate accuracy.
   - *Mitigation*: Strictly chronological train/validation/test splits and causal `.shift(1)` lag/rolling features computed solely from records strictly prior to `target_date`.
4. **Local MySQL Service Privileges on Windows**: `MySQL80` Windows service may require Administrator elevation to start.
   - *Mitigation*: Support standard `DATABASE_URL` in `.env` for `MySQL80` or Docker, plus local user-space `mysqld` initialization for reproducible local verification without bypassing OS security.

