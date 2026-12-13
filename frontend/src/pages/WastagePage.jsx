import { useCallback, useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AlertCircle } from 'lucide-react';
import DashboardLayout from '../layouts/DashboardLayout';
import DashboardCard from '../components/DashboardCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import DateRangeFilter from '../components/DateRangeFilter';
import FoodSelector from '../components/FoodSelector';
import LoadingIndicator from '../components/LoadingIndicator';
import ErrorMessage from '../components/ErrorMessage';
import { useAuth } from '../context/AuthContext';
import { analyticsService, foodService } from '../services';
import { extractApiError, formatCurrency, formatNumber, getDaysAgoISO, getTodayISO } from '../utils/formatters';

export default function WastagePage() {
  const { hotelSettings } = useAuth();
  const sym = hotelSettings?.currency_symbol || '₹';
  const [dateFrom, setDateFrom] = useState(getDaysAgoISO(29));
  const [dateTo, setDateTo] = useState(getTodayISO());
  const [foodItemId, setFoodItemId] = useState('');
  const [foods, setFoods] = useState([]);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [fRes, wRes] = await Promise.all([
        foodService.list({ page_size: 200 }),
        analyticsService.wastage({ date_from: dateFrom, date_to: dateTo, food_item_id: foodItemId || undefined }),
      ]);
      setFoods(fRes.items || []);
      setData(wRes);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load wastage analytics.'));
    } finally {
      setLoading(false);
    }
  }, [dateFrom, dateTo, foodItemId]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <DashboardLayout title="Food Wastage Management">
      <DateRangeFilter dateFrom={dateFrom} dateTo={dateTo} onDateFromChange={setDateFrom} onDateToChange={setDateTo}>
        <div className="min-w-[220px]">
          <FoodSelector foods={foods} value={foodItemId} onChange={setFoodItemId} />
        </div>
      </DateRangeFilter>

      <ErrorMessage message={error} onRetry={load} />
      {loading && <LoadingIndicator />}

      {!loading && data && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <DashboardCard title="Total Discarded Food" value={formatNumber(data.total_discarded)} subtitle={`Out of ${formatNumber(data.total_prepared)} prepared`} tone="danger" />
            <DashboardCard title="Wastage Percentage" value={`${data.overall_wastage_pct}%`} subtitle="Discarded ÷ Prepared × 100" tone="warn" />
            <DashboardCard title="Est. Discarded Cost" value={formatCurrency(data.total_wastage_cost, sym)} subtitle="Direct ingredient/prep loss" tone="danger" />
            <DashboardCard title="Edible Leftovers" value={formatNumber(data.total_edible_leftover)} subtitle="Tracked separately from discarded" />
          </div>

          {data.insights?.length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-amber-800 flex items-center gap-1.5">
                <AlertCircle className="w-4 h-4" /> Data-Backed Wastage Reduction Observations
              </p>
              <ul className="list-disc pl-5 text-xs text-amber-900 space-y-1">
                {data.insights.map((ins, i) => (
                  <li key={i}>{ins}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <ChartCard title="Daily Discarded & Leftover Trend" subtitle="Operational wastage over time">
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.trend_series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="discarded" name="Discarded" stroke="#f43f5e" strokeWidth={2} />
                    <Line type="monotone" dataKey="leftover" name="Edible Leftover" stroke="#f59e0b" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Highest Wastage Cost by Food Item" subtitle="Direct financial wastage impact">
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.highest_wastage_items.slice(0, 8)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="food_name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="wastage_cost" name="Est. Wastage Cost" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          <DataTable
            columns={[
              { key: 'food_name', label: 'Food Item' },
              { key: 'meal_period', label: 'Meal Period' },
              { key: 'total_prepared', label: 'Prepared', align: 'right' },
              { key: 'total_sold', label: 'Sold', align: 'right' },
              { key: 'total_leftover', label: 'Edible Leftover', align: 'right' },
              { key: 'total_discarded', label: 'Discarded', align: 'right' },
              { key: 'wastage_percentage', label: 'Wastage %', align: 'right', render: (r) => `${r.wastage_percentage}%` },
              { key: 'wastage_cost', label: 'Est. Wastage Cost', align: 'right', render: (r) => formatCurrency(r.wastage_cost, sym) },
            ]}
            rows={data.highest_wastage_items}
          />
        </>
      )}
    </DashboardLayout>
  );
}

