import { useCallback, useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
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

export default function AnalyticsPage() {
  const { hotelSettings } = useAuth();
  const sym = hotelSettings?.currency_symbol || '₹';
  const [tab, setTab] = useState('daily');
  const [dateFrom, setDateFrom] = useState(getDaysAgoISO(29));
  const [dateTo, setDateTo] = useState(getTodayISO());
  const [year, setYear] = useState(new Date().getFullYear());
  const [month, setMonth] = useState(new Date().getMonth() + 1);
  const [foodItemId, setFoodItemId] = useState('');
  const [foods, setFoods] = useState([]);
  const [dailyData, setDailyData] = useState(null);
  const [monthlyData, setMonthlyData] = useState(null);
  const [yearlyData, setYearlyData] = useState(null);
  const [weekendData, setWeekendData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const fid = foodItemId || undefined;
      const [fRes, dRes, mRes, yRes, wRes] = await Promise.all([
        foodService.list({ page_size: 200 }),
        analyticsService.daily({ date_from: dateFrom, date_to: dateTo, food_item_id: fid }),
        analyticsService.monthly({ year, month, food_item_id: fid }),
        analyticsService.yearly({ year, food_item_id: fid }),
        analyticsService.weekend({ date_from: dateFrom, date_to: dateTo, food_item_id: fid }),
      ]);
      setFoods(fRes.items || []);
      setDailyData(dRes);
      setMonthlyData(mRes);
      setYearlyData(yRes);
      setWeekendData(wRes);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load analytics.'));
    } finally {
      setLoading(false);
    }
  }, [dateFrom, dateTo, year, month, foodItemId]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <DashboardLayout title="Hotel Food & Financial Analytics">
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'daily', label: 'Daily Analytics' },
          { id: 'monthly', label: 'Monthly Analytics' },
          { id: 'yearly', label: 'Yearly Analytics' },
          { id: 'weekend', label: 'Weekend Demand Analysis' },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`rounded-lg px-4 py-2 text-xs font-semibold transition-colors ${
              tab === t.id ? 'bg-indigo-600 text-white' : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <DateRangeFilter dateFrom={dateFrom} dateTo={dateTo} onDateFromChange={setDateFrom} onDateToChange={setDateTo}>
        <div className="min-w-[200px]">
          <FoodSelector foods={foods} value={foodItemId} onChange={setFoodItemId} />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Year</label>
          <input type="number" value={year} onChange={(e) => setYear(Number(e.target.value))} className="w-24 rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Month</label>
          <input type="number" min={1} max={12} value={month} onChange={(e) => setMonth(Number(e.target.value))} className="w-20 rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
        </div>
      </DateRangeFilter>

      <ErrorMessage message={error} onRetry={load} />
      {loading && <LoadingIndicator />}

      {!loading && tab === 'daily' && dailyData && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <DashboardCard title="Sales Revenue" value={formatCurrency(dailyData.sales_revenue, sym)} subtitle="Sold × Selling Price" tone="accent" />
            <DashboardCard title="Est. Prep Cost" value={formatCurrency(dailyData.prep_cost, sym)} subtitle="Prepared × Unit Cost" />
            <DashboardCard title="Est. Gross Contribution" value={formatCurrency(dailyData.gross_contribution, sym)} subtitle="Revenue − Prep Cost (Excl. overheads)" tone="success" />
            <DashboardCard title="Est. Wastage Cost" value={formatCurrency(dailyData.wastage_cost, sym)} subtitle={`${formatNumber(dailyData.total_discarded)} units discarded`} tone="danger" />
          </div>

          <ChartCard title="Daily Sales Revenue vs Prep & Wastage Cost" subtitle={`${dailyData.date_from} to ${dailyData.date_to}`}>
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={dailyData.series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="revenue" name="Sales Revenue" stroke="#4f46e5" strokeWidth={2} />
                  <Line type="monotone" dataKey="prep_cost" name="Prep Cost" stroke="#64748b" strokeWidth={2} />
                  <Line type="monotone" dataKey="gross_contribution" name="Est. Gross Contribution" stroke="#10b981" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>
      )}

      {!loading && tab === 'monthly' && monthlyData && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <DashboardCard title="Monthly Sales Revenue" value={formatCurrency(monthlyData.sales_revenue, sym)} subtitle={monthlyData.prev_month_comparison ? `Prev month change: ${monthlyData.prev_month_comparison.revenue_change_pct ?? 'N/A'}%` : 'No previous month data'} tone="accent" />
            <DashboardCard title="Monthly Prepared" value={formatNumber(monthlyData.total_prepared)} subtitle={`Consumed: ${formatNumber(monthlyData.total_sold)}`} />
            <DashboardCard title="Monthly Wastage Cost" value={formatCurrency(monthlyData.wastage_cost, sym)} subtitle={`${formatNumber(monthlyData.total_discarded)} units discarded`} tone="danger" />
            <DashboardCard title="Est. Gross Contribution" value={formatCurrency(monthlyData.gross_contribution, sym)} subtitle="Excludes fixed overheads" tone="success" />
          </div>

          <ChartCard title={`Monthly Performance Across ${year}`} subtitle="Revenue, Cost & Gross Contribution">
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthlyData.yearly_monthly_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="revenue" name="Revenue" fill="#4f46e5" />
                  <Bar dataKey="gross_contribution" name="Est. Gross Contribution" fill="#10b981" />
                  <Bar dataKey="wastage_cost" name="Wastage Cost" fill="#f43f5e" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>
      )}

      {!loading && tab === 'yearly' && yearlyData && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <DashboardCard title={`${yearlyData.year} Annual Revenue`} value={formatCurrency(yearlyData.sales_revenue, sym)} subtitle={yearlyData.yoy_comparison ? `YoY change: ${yearlyData.yoy_comparison.revenue_change_pct ?? 'N/A'}%` : 'No prior-year records'} tone="accent" />
            <DashboardCard title="Annual Units Sold" value={formatNumber(yearlyData.total_sold)} subtitle={`Prepared: ${formatNumber(yearlyData.total_prepared)}`} />
            <DashboardCard title="Annual Wastage Loss" value={formatCurrency(yearlyData.wastage_cost, sym)} subtitle={`${formatNumber(yearlyData.total_discarded)} discarded`} tone="danger" />
            <DashboardCard title="Annual Gross Contribution" value={formatCurrency(yearlyData.gross_contribution, sym)} subtitle="Revenue − Prep Cost" tone="success" />
          </div>

          <DataTable
            columns={[
              { key: 'food_name', label: 'Best-Selling Food' },
              { key: 'meal_period', label: 'Meal' },
              { key: 'total_prepared', label: 'Prepared', align: 'right' },
              { key: 'total_sold', label: 'Sold', align: 'right' },
              { key: 'sales_revenue', label: 'Revenue', align: 'right', render: (r) => formatCurrency(r.sales_revenue, sym) },
              { key: 'gross_contribution', label: 'Est. Gross Contribution', align: 'right', render: (r) => formatCurrency(r.gross_contribution, sym) },
            ]}
            rows={yearlyData.best_selling_items}
          />
        </div>
      )}

      {!loading && tab === 'weekend' && weekendData && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <DashboardCard title="Weekday Daily Total Avg" value={formatNumber(weekendData.overall_weekday_avg_total)} subtitle="Monday – Friday" />
            <DashboardCard title="Weekend Daily Total Avg" value={formatNumber(weekendData.overall_weekend_avg_total)} subtitle="Saturday – Sunday" tone="accent" />
            <DashboardCard title="Weekend Demand Shift" value={weekendData.overall_pct_change !== null ? `${weekendData.overall_pct_change > 0 ? '+' : ''}${weekendData.overall_pct_change}%` : 'N/A'} subtitle="Weekend vs Weekday" tone="success" />
          </div>

          <DataTable
            columns={[
              { key: 'food_name', label: 'Food Item' },
              { key: 'meal_period', label: 'Meal' },
              { key: 'weekday_avg', label: 'Mon–Fri Avg', align: 'right' },
              { key: 'saturday_avg', label: 'Saturday Avg', align: 'right' },
              { key: 'sunday_avg', label: 'Sunday Avg', align: 'right' },
              { key: 'weekend_avg', label: 'Weekend Avg', align: 'right' },
              {
                key: 'pct_change',
                label: 'Change %',
                align: 'right',
                render: (r) => (r.pct_change !== null ? `${r.pct_change > 0 ? '+' : ''}${r.pct_change}%` : '—'),
              },
              { key: 'summary', label: 'Interpretation' },
            ]}
            rows={weekendData.items}
          />
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600 space-y-1">
        <p className="font-semibold text-slate-800">Financial Calculation Definitions</p>
        <p><b>Sales Revenue</b> = Quantity Sold × Unit Selling Price | <b>Est. Prep Cost</b> = Quantity Prepared × Cost per Portion</p>
        <p><b>Est. Wastage Cost</b> = Discarded Quantity × Cost per Portion | <b>Est. Gross Contribution</b> = Sales Revenue − Est. Prep Cost (excludes rent, staff salaries & utilities; not net profit).</p>
      </div>
    </DashboardLayout>
  );
}

