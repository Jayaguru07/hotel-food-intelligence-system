from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path
import random
import sys

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.models.food import FoodCategory, FoodItem, FoodPriceHistory
from app.models.record import DailyFoodRecord, FoodWastageRecord
from app.models.system import HotelSettings
from app.models.user import Role, User
from app.services import ml_service, recommendation_service
from app.services.auth_service import ensure_seed_metadata
from app.services.record_service import compute_wastage_metrics


DEMO_MENU = [
    # (name, category_name, meal_period, unit, sell_price, cost, weekday_mean, weekend_mean, waste_bias, stockout_prob)
    ("Idly", "Breakfast", "breakfast", "portions", Decimal("45.00"), Decimal("14.00"), 105, 165, 0.04, 0.08),
    ("Masala Dosa", "Breakfast", "breakfast", "portions", Decimal("85.00"), Decimal("26.00"), 82, 138, 0.03, 0.22),
    ("Ven Pongal", "Breakfast", "breakfast", "portions", Decimal("65.00"), Decimal("20.00"), 48, 82, 0.06, 0.05),
    ("Poori", "Snacks", "snacks", "portions", Decimal("70.00"), Decimal("24.00"), 58, 72, 0.16, 0.02),
    ("South Indian Meals", "Lunch", "lunch", "portions", Decimal("160.00"), Decimal("58.00"), 95, 145, 0.05, 0.10),
    ("Chicken Biryani", "Lunch", "lunch", "portions", Decimal("240.00"), Decimal("92.00"), 78, 140, 0.02, 0.28),
    ("Chapati", "Dinner", "dinner", "portions", Decimal("55.00"), Decimal("17.00"), 88, 118, 0.05, 0.05),
    ("Parotta", "Dinner", "dinner", "portions", Decimal("65.00"), Decimal("21.00"), 74, 126, 0.04, 0.15),
    ("Filter Coffee", "Beverages", "all_day", "portions", Decimal("40.00"), Decimal("11.00"), 140, 195, 0.02, 0.04),
    ("Masala Tea", "Beverages", "all_day", "portions", Decimal("30.00"), Decimal("8.00"), 125, 170, 0.03, 0.03),
]


def main():
    rng = random.Random(20261213)
    db = SessionLocal()
    try:
        ensure_seed_metadata(db)

        admin_user = (
            db.query(User)
            .join(Role, User.role_id == Role.id)
            .filter(Role.name == "admin")
            .order_by(User.id.asc())
            .first()
        )
        if not admin_user:
            raise RuntimeError("No administrator user found. Complete /setup first.")

        # Ensure 2 demo staff users exist
        staff_role = db.query(Role).filter(Role.name == "staff").one()
        staff_users = []
        for uname, email, fname, can_excel in [
            ("ravi_kitchen", "ravi.kitchen@grandhorizon.com", "Ravi Kumar (Kitchen Lead)", True),
            ("anita_service", "anita.service@grandhorizon.com", "Anita Sharma (Dining Staff)", False),
        ]:
            u = db.query(User).filter(User.username == uname).first()
            if not u:
                u = User(
                    role_id=staff_role.id,
                    username=uname,
                    email=email,
                    full_name=fname,
                    password_hash=hash_password("StaffPass123!"),
                    is_active=True,
                    can_import_excel=can_excel,
                    can_edit_own_records=True,
                )
                db.add(u)
                db.flush()
            staff_users.append(u)

        # Configure sample verified holiday calendar if empty
        settings_row = db.query(HotelSettings).first()
        if settings_row and not settings_row.holidays_json:
            settings_row.holidays_json = ["2026-10-02", "2026-10-20", "2026-11-08", "2026-12-25"]

        cats = {c.name: c for c in db.query(FoodCategory).all()}
        today = date.today()
        start_date = today - timedelta(days=89)

        created_foods = []
        for name, cat_name, meal_period, unit, price, cost, wd_mean, we_mean, waste_bias, so_prob in DEMO_MENU:
            cat = cats.get(cat_name) or next(iter(cats.values()))
            item = db.query(FoodItem).filter(FoodItem.name == name, FoodItem.meal_period == meal_period).first()
            if not item:
                item = FoodItem(
                    category_id=cat.id,
                    name=name,
                    meal_period=meal_period,
                    serving_unit=unit,
                    selling_price=price,
                    cost_per_portion=cost,
                    is_active=True,
                )
                db.add(item)
                db.flush()
                db.add(
                    FoodPriceHistory(
                        food_item_id=item.id,
                        selling_price=price,
                        cost_per_portion=cost,
                        effective_from=start_date,
                        changed_by=admin_user.id,
                    )
                )
            created_foods.append((item, wd_mean, we_mean, waste_bias, so_prob))

        db.commit()

        # Populate 90 days of synthetic operational records up to today
        existing_keys = {
            (r[0], r[1], r[2])
            for r in db.query(DailyFoodRecord.business_date, DailyFoodRecord.food_item_id, DailyFoodRecord.meal_period).all()
        }

        inserted_count = 0
        for day_offset in range(90):
            d = start_date + timedelta(days=day_offset)
            is_we = d.weekday() >= 5
            is_hol = d.isoformat() in (settings_row.holidays_json or [])
            seasonal_mult = 1.0 + 0.08 * (1 if d.month == 12 else 0) + (0.12 if is_hol else 0.0)

            for idx, (item, wd_mean, we_mean, waste_bias, so_prob) in enumerate(created_foods):
                key = (d, item.id, item.meal_period)
                if key in existing_keys:
                    continue

                base_demand = (we_mean if is_we else wd_mean) * seasonal_mult
                true_demand = max(5, int(round(rng.gauss(base_demand, base_demand * 0.10))))

                # Simulate stockout on popular items or realistic slight overproduction
                is_stockout = rng.random() < (so_prob * (1.4 if is_we else 0.7))
                if is_stockout:
                    prepared = max(5, int(round(true_demand * rng.uniform(0.86, 0.96))))
                    sold = prepared
                    leftover = 0
                    discarded = 0
                    so_hour = 9 if item.meal_period == "breakfast" else (14 if item.meal_period == "lunch" else 21)
                    so_time = time(so_hour, rng.randint(10, 50))
                else:
                    # Weekday Poori has intentional excess so wastage insights flag it cleanly
                    extra_factor = 0.22 if (item.name == "Poori" and not is_we) else waste_bias + rng.uniform(0.02, 0.09)
                    prepared = max(true_demand, int(round(true_demand * (1.0 + extra_factor))))
                    sold = true_demand
                    remaining = max(0, prepared - sold)
                    discarded = int(round(remaining * rng.uniform(0.45, 0.75)))
                    leftover = remaining - discarded
                    so_time = None

                staff_actor = staff_users[(day_offset + idx) % len(staff_users)]
                prep_dec = Decimal(str(prepared)).quantize(Decimal("0.01"))
                sold_dec = Decimal(str(sold)).quantize(Decimal("0.01"))
                left_dec = Decimal(str(leftover)).quantize(Decimal("0.01"))
                disc_dec = Decimal(str(discarded)).quantize(Decimal("0.01"))

                rec = DailyFoodRecord(
                    business_date=d,
                    food_item_id=item.id,
                    meal_period=item.meal_period,
                    quantity_prepared=prep_dec,
                    quantity_sold=sold_dec,
                    edible_leftover=left_dec,
                    discarded_quantity=disc_dec,
                    usable_opening_stock=Decimal("0.00"),
                    is_stockout=is_stockout,
                    stockout_time=so_time,
                    unit_selling_price=item.selling_price,
                    unit_cost=item.cost_per_portion,
                    is_flagged_inconsistent=False,
                    notes="[DEMO SYNTHETIC SEED] Sample operational record for dashboard & ML training",
                    entered_by=staff_actor.id,
                )
                db.add(rec)
                db.flush()

                w_cost, w_pct = compute_wastage_metrics(disc_dec, prep_dec, item.cost_per_portion)
                db.add(
                    FoodWastageRecord(
                        daily_record_id=rec.id,
                        business_date=d,
                        food_item_id=item.id,
                        meal_period=item.meal_period,
                        discarded_quantity=disc_dec,
                        edible_leftover=left_dec,
                        unit_cost=item.cost_per_portion,
                        estimated_wastage_cost=w_cost,
                        wastage_percentage=w_pct,
                        wastage_reason="overproduction",
                        recorded_by=staff_actor.id,
                    )
                )
                inserted_count += 1

        db.commit()
        print(f"Inserted {inserted_count} synthetic daily operational records across {len(created_foods)} menu items.")

        # Train hotel-specific ML model on the populated records
        run = ml_service.train_model(db, admin_user, source="hotel_specific")
        print(f"ML Training status={run.status}: {run.notes}")

        # Generate tomorrow + next 7 days predictions and tomorrow recommendations
        preds = ml_service.generate_predictions(db, admin_user, horizon="next_7_days")
        recs = recommendation_service.generate_recommendations(db, admin_user, target_date=today + timedelta(days=1))
        print(f"Generated {len(preds)} ML demand forecasts and {len(recs)} preparation recommendations for tomorrow ({today + timedelta(days=1)}).")
    finally:
        db.close()


if __name__ == "__main__":
    main()

