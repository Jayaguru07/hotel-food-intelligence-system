import { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Award,
  BrainCircuit,
  ChefHat,
  DollarSign,
  Lightbulb,
  PackageCheck,
  ShoppingBag,
  Trash2,
  TrendingDown,
} from 'lucide-react';
import DashboardLayout from '../layouts/DashboardLayout';
import DashboardCard from '../components/DashboardCard';
import ChartCard from '../components/ChartCard';
import FoodSelector from '../components/FoodSelector';
import LoadingIndicator from '../components/LoadingIndicator';
import ErrorMessage from '../components/ErrorMessage';
import { useAuth } from '../context/AuthContext';
import { analyticsService, foodService } from '../services';
import { extractApiError, formatCurrency, formatNumber, getTodayISO } from '../utils/formatters';

export default function DashboardPage() {
  const { isAdmin, hotelSettings } = useAuth();
  const sym = hotelSettings?.currency_symbol || '₹';
  const [targetDate, setTargetDate] = useState(getTodayISO());
  const [foodItemId, setFoodItemId] = useState('');
  const [foods, setFoods] = useState([]);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [ov, fRes] = await Promise.all([
        analyticsService.overview({
          target_date: targetDate || undefined,
          food_item_id: foodItemId || undefined,
        }),
        foodService.list({ page_size: 200 }),
      ]);
      setData(ov);
      setFoods(fRes.items || []);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load dashboard overview.'));
    } finally {
      setLoading(false);
    }
  }, [targetDate, foodItemId]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <DashboardLayout title="Operational Dashboard">
      <div className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Business Date</label>
          <input
            type="date"
            value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div className="min-w-[220px]">
          <FoodSelector foods={foods} value={foodItemId} onChange={setFoodItemId} />
        </div>
      </div>

      <ErrorMessage message={error} onRetry={load} />

      {loading && <LoadingIndicator />}

      {!loading && data && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <DashboardCard title="Today's Prepared" value={formatNumber(data.today_prepared)} subtitle="Total units prepared" icon={ChefHat} />
            <DashboardCard title="Today's Sold" value={formatNumber(data.today_sold)} subtitle="Total units consumed" icon={ShoppingBag} tone="success" />
            <DashboardCard title="Today's Leftover" value={formatNumber(data.today_leftover)} subtitle="Edible remaining stock" icon={PackageCheck} />
            <DashboardCard title="Today's Wastage" value={formatNumber(data.today_wastage)} subtitle="Discarded food units" icon={Trash2} tone="warn" />
            {isAdmin ? (
              <DashboardCard title="Today's Sales Revenue" value={formatCurrency(data.today_revenue, sym)} subtitle="Quantity sold × Price" icon={DollarSign} tone="accent" />
            ) : (
              <DashboardCard title="Best-Selling Item" value={data.best_selling_item?.food_name || '—'} subtitle={data.best_selling_item ? `${data.best_selling_item.quantity_sold} sold` : 'No data'} icon={Award} />
            )}

            {isAdmin && (
              <DashboardCard title="Est. Wastage Cost" value={formatCurrency(data.today_wastage_cost, sym)} subtitle="Discarded × Unit cost" icon={TrendingDown} tone="danger" />
            )}
            {isAdmin && (
              <DashboardCard title="Best-Selling Item" value={data.best_selling_item?.food_name || '—'} subtitle={data.best_selling_item ? `${data.best_selling_item.quantity_sold} units sold` : 'No recent records'} icon={Award} />
            )}
            <DashboardCard title="Lowest-Selling Item" value={data.lowest_selling_item?.food_name || '—'} subtitle={data.lowest_selling_item ? `${data.lowest_selling_item.quantity_sold} units sold` : 'No recent records'} icon={TrendingDown} />
            <DashboardCard title="Tomorrow Forecast" value={formatNumber(data.tomorrow_predicted_demand)} subtitle="ML predicted demand" icon={BrainCircuit} tone="accent" />
            <DashboardCard title="Recommended Prep" value={formatNumber(data.tomorrow_recommended_prep)} subtitle="Suggested tomorrow total" icon={Lightbulb} tone="success" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <ChartCard title="Daily Preparation vs Sales Trend" subtitle="Last 30 days operational volume">
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.daily_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="prepared" name="Prepared" stroke="#6366f1" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="sold" name="Sold" stroke="#10b981" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="discarded" name="Discarded" stroke="#f43f5e" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Top & Least-Selling Items (Recent 30 Days)" subtitle="Ordered by total units sold">
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={[...data.top_items, ...data.least_items.filter((l) => !data.top_items.some((t) => t.food_item_id === l.food_item_id))]}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="food_name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="total_sold" name="Sold" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="total_discarded" name="Discarded" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Weekday vs Weekend Average Demand" subtitle="Monday–Friday vs Saturday–Sunday">
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.weekend_comparison}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="food_name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="weekday_avg" name="Weekday Avg" fill="#64748b" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="weekend_avg" name="Weekend Avg" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            {isAdmin && (
              <ChartCard title="Monthly Sales & Gross Contribution Trend" subtitle="Year-to-date financial performance">
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.monthly_trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="revenue" name="Sales Revenue" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="gross_contribution" name="Est. Gross Contribution" fill="#10b981" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="wastage_cost" name="Wastage Cost" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            )}
          </div>
        </>
      )}
    </DashboardLayout>
  );
}

