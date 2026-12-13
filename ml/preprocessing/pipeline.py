from pathlib import Path
from typing import Optional
import pandas as pd


def load_public_food_demand_dataset(raw_dir: Path) -> pd.DataFrame:
    """
    Load and standardize the Genpact/Analytics Vidhya Food Demand Forecasting dataset
    (train.csv + meal_info.csv) into a chronological item-level demand table.
    """
    train_path = raw_dir / "food_demand_train.csv"
    meal_path = raw_dir / "meal_info.csv"
    if not train_path.exists():
        raise FileNotFoundError(f"Public dataset not found at {train_path}")

    df = pd.read_csv(train_path)
    if meal_path.exists():
        meals = pd.read_csv(meal_path)
        df = df.merge(meals, on="meal_id", how="left")
    else:
        df["category"] = "Meals"
        df["cuisine"] = "General"

    # Aggregate weekly orders across centers per meal_id + week so each meal_id forms a clean chronological series
    agg = (
        df.groupby(["week", "meal_id"], as_index=False)
        .agg(
            quantity_sold=("num_orders", "sum"),
            selling_price=("checkout_price", "mean"),
            base_price=("base_price", "mean"),
            category=("category", "first"),
        )
        .sort_values(["meal_id", "week"])
        .reset_index(drop=True)
    )

    # Map sequential week index to synthetic calendar dates solely for uniform feature pipeline compatibility
    base_date = pd.Timestamp("2022-01-03")
    agg["business_date"] = base_date + pd.to_timedelta((agg["week"] - 1) * 7, unit="D")
    agg["food_item_id"] = agg["meal_id"].astype(int)
    agg["meal_period"] = agg["category"].fillna("all_day").astype(str).str.lower().map(
        lambda c: "breakfast" if "bever" in c else ("snacks" if "snack" in c or "extra" in c else "lunch")
    )
    agg["cost_per_portion"] = (agg["base_price"] * 0.60).round(2)
    agg["is_stockout"] = False
    agg["is_holiday"] = False
    return agg[
        [
            "business_date",
            "food_item_id",
            "meal_period",
            "quantity_sold",
            "selling_price",
            "cost_per_portion",
            "is_stockout",
            "is_holiday",
        ]
    ]


def prepare_hotel_records_dataframe(records: list[dict], holidays: Optional[list[str]] = None) -> pd.DataFrame:
    """
    Convert MySQL daily_food_records rows into a clean chronological DataFrame.
    """
    if not records:
        return pd.DataFrame(
            columns=[
                "business_date",
                "food_item_id",
                "meal_period",
                "quantity_sold",
                "selling_price",
                "cost_per_portion",
                "is_stockout",
                "is_holiday",
            ]
        )

    df = pd.DataFrame(records)
    df["business_date"] = pd.to_datetime(df["business_date"])
    df["food_item_id"] = df["food_item_id"].astype(int)
    df["meal_period"] = df["meal_period"].astype(str).str.lower()
    df["quantity_sold"] = pd.to_numeric(df["quantity_sold"], errors="coerce").fillna(0.0).clip(lower=0.0)
    df["selling_price"] = pd.to_numeric(df["selling_price"], errors="coerce").fillna(0.0)
    df["cost_per_portion"] = pd.to_numeric(df["cost_per_portion"], errors="coerce").fillna(0.0)
    df["is_stockout"] = df["is_stockout"].astype(bool)

    holiday_set = set(holidays or [])
    df["is_holiday"] = df["business_date"].dt.strftime("%Y-%m-%d").isin(holiday_set)
    df = df.sort_values(["food_item_id", "meal_period", "business_date"]).reset_index(drop=True)
    return df

