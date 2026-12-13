export const MEAL_PERIODS = [
  { value: 'breakfast', label: 'Breakfast' },
  { value: 'lunch', label: 'Lunch' },
  { value: 'dinner', label: 'Dinner' },
  { value: 'snacks', label: 'Snacks' },
  { value: 'all_day', label: 'All Day' },
];

export const SERVING_UNITS = [
  { value: 'portions', label: 'Portions' },
  { value: 'kg', label: 'Kilograms (kg)' },
  { value: 'litres', label: 'Litres' },
];

export const REPORT_TYPES = [
  { value: 'daily_operational', label: 'Daily Operational Report', adminOnly: true },
  { value: 'weekly_consumption', label: 'Weekly Food Consumption Report', adminOnly: true },
  { value: 'monthly_sales', label: 'Monthly Sales Report', adminOnly: true },
  { value: 'yearly_performance', label: 'Yearly Performance Report', adminOnly: true },
  { value: 'food_wastage', label: 'Food Wastage Report', adminOnly: true },
  { value: 'food_performance', label: 'Food Item Performance Report', adminOnly: true },
  { value: 'ml_predictions', label: 'ML Demand Prediction Report', adminOnly: true },
  { value: 'preparation_recommendations', label: 'Preparation Recommendation Report', adminOnly: true },
  { value: 'staff_data_entry', label: 'Staff Data-Entry Report', adminOnly: false },
];

