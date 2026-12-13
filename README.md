
# Hotel Food Intelligence & Waste Management System

An internal single-property hotel operations, food wastage tracking, analytics, and ML-driven food preparation intelligence platform.

## Tech Stack
- **Frontend**: React 18, Vite, Tailwind CSS, Recharts, React Router, Axios
- **Backend**: Python 3.11, FastAPI, SQLAlchemy ORM, Pydantic v2, Alembic, JWT + Argon2
- **Database**: MySQL 8.0 (14 normalized InnoDB tables)
- **Machine Learning**: Pandas, NumPy, Scikit-learn, XGBoost, Matplotlib, Joblib

## Project Structure
- `frontend/` — React SPA (14 pages, role-protected navigation, light/dark mode)
- `backend/` — FastAPI REST API, Alembic migrations, services, pytest suite
- `ml/` — Public datasets, causal feature engineering, chronological training & evaluation, Joblib artifacts
- `docs/` — Architecture, ER schema, API contracts, ML documentation

## Quick Start (Local Development)

### 1. Environment Configuration
Copy `.env.example` to `.env` at the project root and set your MySQL credentials and `JWT_SECRET_KEY`.

### 2. Database Setup & Migrations (MySQL 8.0)
Ensure MySQL 8.0 is running and create the database:
```sql
CREATE DATABASE hotel_food_intelligence CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Run Alembic migrations:
```powershell
cd backend
.\.venv\Scripts\activate
alembic upgrade head
```

### 3. Backend Startup
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
API docs: `http://localhost:8000/docs`

### 4. Frontend Startup
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. On first launch, you will be routed to `/setup` to create the single initial Administrator account.

## Machine Learning Pipeline
- **Public Bootstrap Dataset**: Downloaded and documented in [ml/datasets/DATASET_README.md](ml/datasets/DATASET_README.md) (`food_demand_train.csv` + `meal_info.csv`, plus UCI `Daily_Demand_Forecasting_Orders.csv`).
- **Training**: Triggered by Administrator via `POST /api/ml/train` or UI (`ML Predictions` page) for either `public_bootstrap` or `hotel_specific`.
- **Chronological Validation**: 70% train / 15% validation / 15% test without shuffling; evaluates `SeasonalBaseline`, `LinearRegression`, `RandomForestRegressor`, `GradientBoostingRegressor`, and `XGBoostRegressor` on MAE, RMSE, and WAPE.
- **Cold-Start Safety**: Transparently uses historical baselines with `Low` / `Insufficient Data` labels when `< min_days_for_hotel_ml` records exist.

## Running Tests
```powershell
# Backend & ML tests
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend unit tests & production build
cd frontend
npm test
npm run build
```

## Docker Deployment
```bash
cp .env.example .env
docker compose up --build -d
```


# hotel-food-intelligence-system
Machine Learning-powered Hotel Food Demand Forecasting and Waste Management System using React, FastAPI, MySQL and Python.

