import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import DashboardLayout from '../layouts/DashboardLayout';
import DataTable from '../components/DataTable';
import FoodSelector from '../components/FoodSelector';
import QuantityInput from '../components/QuantityInput';
import DateRangeFilter from '../components/DateRangeFilter';
import ErrorMessage from '../components/ErrorMessage';
import LoadingIndicator from '../components/LoadingIndicator';
import { useAuth } from '../context/AuthContext';
import { foodService, recordService } from '../services';
import { MEAL_PERIODS } from '../utils/constants';
import { extractApiError, formatCurrency, getDaysAgoISO, getTodayISO } from '../utils/formatters';

export default function DailyRecordPage() {
  const { isAdmin, hotelSettings } = useAuth();
  const sym = hotelSettings?.currency_symbol || '₹';
  const [foods, setFoods] = useState([]);
  const [records, setRecords] = useState([]);
  const [dateFrom, setDateFrom] = useState(getDaysAgoISO(14));
  const [dateTo, setDateTo] = useState(getTodayISO());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [form, setForm] = useState({
    business_date: getTodayISO(),
    food_item_id: '',
    meal_period: 'breakfast',
    quantity_prepared: '',
    quantity_sold: '',
    edible_leftover: '0',
    discarded_quantity: '0',
    usable_opening_stock: '0',
    is_stockout: false,
    stockout_time: '',
    wastage_reason: 'overproduction',
    notes: '',
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [fRes, rRes] = await Promise.all([
        foodService.list({ page_size: 200 }),
        recordService.list({ date_from: dateFrom || undefined, date_to: dateTo || undefined, page_size: 100 }),
      ]);
      const fList = fRes.items || [];
      setFoods(fList);
      setRecords(rRes.items || []);
      if (!form.food_item_id && fList.length > 0) {
        setForm((prev) => ({ ...prev, food_item_id: fList[0].id, meal_period: fList[0].meal_period }));
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load daily operational records.'));
    } finally {
      setLoading(false);
    }
  }, [dateFrom, dateTo]);

  useEffect(() => {
    load();
  }, [load]);

  const selectedFood = foods.find((f) => f.id === Number(form.food_item_id));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      await recordService.create({
        business_date: form.business_date,
        food_item_id: Number(form.food_item_id),
        meal_period: form.meal_period,
        quantity_prepared: Number(form.quantity_prepared),
        quantity_sold: Number(form.quantity_sold),
        edible_leftover: Number(form.edible_leftover || 0),
        discarded_quantity: Number(form.discarded_quantity || 0),
        usable_opening_stock: Number(form.usable_opening_stock || 0),
        is_stockout: form.is_stockout,
        stockout_time: form.is_stockout && form.stockout_time ? `${form.stockout_time}:00`.slice(0, 8) : null,
        wastage_reason: form.wastage_reason,
        notes: form.notes || null,
      });
      setSuccess('Operational record saved.');
      setForm((prev) => ({
        ...prev,
        quantity_prepared: '',
        quantity_sold: '',
        edible_leftover: '0',
        discarded_quantity: '0',
        is_stockout: false,
        stockout_time: '',
        notes: '',
      }));
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Failed to save daily record.'));
    }
  };

  const columns = [
    { key: 'business_date', label: 'Date' },
    { key: 'food_name', label: 'Food Item' },
    { key: 'meal_period', label: 'Meal', render: (r) => <span className="capitalize">{r.meal_period}</span> },
    { key: 'quantity_prepared', label: 'Prepared', align: 'right' },
    { key: 'quantity_sold', label: 'Sold', align: 'right' },
    { key: 'edible_leftover', label: 'Leftover', align: 'right' },
    { key: 'discarded_quantity', label: 'Discarded', align: 'right' },
    {
      key: 'is_stockout',
      label: 'Stockout',
      render: (r) =>
        r.is_stockout ? (
          <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700">
            Yes {r.stockout_time ? `(${String(r.stockout_time).slice(0, 5)})` : ''}
          </span>
        ) : (
          'No'
        ),
    },
    ...(isAdmin ? [{ key: 'sales_revenue', label: 'Revenue', align: 'right', render: (r) => formatCurrency(r.sales_revenue, sym) }] : []),
    {
      key: 'status',
      label: 'Check',
      render: (r) =>
        r.is_flagged_inconsistent ? (
          <span title={r.inconsistency_note} className="inline-flex items-center gap-1 text-xs font-medium text-amber-700">
            <AlertTriangle className="w-3.5 h-3.5" /> Flagged
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 text-xs text-emerald-700">
            <CheckCircle2 className="w-3.5 h-3.5" /> Valid
          </span>
        ),
    },
  ];

  return (
    <DashboardLayout title="Daily Operational Records">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="text-sm font-semibold text-slate-900 mb-4">Log Daily Food Preparation & Consumption</h2>
        <ErrorMessage message={error} />
        {success && <div className="mb-3 rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs text-emerald-800">{success}</div>}

        <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 mt-2">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Business Date</label>
            <input type="date" required value={form.business_date} onChange={(e) => setForm({ ...form, business_date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <FoodSelector
            foods={foods}
            value={form.food_item_id}
            includeAllOption={false}
            required
            onChange={(val) => {
              const f = foods.find((x) => x.id === Number(val));
              setForm({ ...form, food_item_id: val, meal_period: f ? f.meal_period : form.meal_period });
            }}
          />
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Meal Period</label>
            <select value={form.meal_period} onChange={(e) => setForm({ ...form, meal_period: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
              {MEAL_PERIODS.map((m) => (
                <option key={m.value} value={m.value}>{m.label}</option>
              ))}
            </select>
          </div>
          <QuantityInput label="Quantity Prepared" unit={selectedFood?.serving_unit} required value={form.quantity_prepared} onChange={(v) => setForm({ ...form, quantity_prepared: v })} />
          <QuantityInput label="Quantity Sold" unit={selectedFood?.serving_unit} required value={form.quantity_sold} onChange={(v) => setForm({ ...form, quantity_sold: v })} />
          <QuantityInput label="Edible Leftover (Separate)" unit={selectedFood?.serving_unit} value={form.edible_leftover} onChange={(v) => setForm({ ...form, edible_leftover: v })} />
          <QuantityInput label="Discarded Food (Wastage)" unit={selectedFood?.serving_unit} value={form.discarded_quantity} onChange={(v) => setForm({ ...form, discarded_quantity: v })} />
          <QuantityInput label="Approved Opening Stock" unit={selectedFood?.serving_unit} value={form.usable_opening_stock} onChange={(v) => setForm({ ...form, usable_opening_stock: v })} />

          <div className="flex items-center gap-3 pt-4">
            <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer">
              <input type="checkbox" checked={form.is_stockout} onChange={(e) => setForm({ ...form, is_stockout: e.target.checked })} className="rounded border-slate-300" />
              Stockout Occurred (Censored Demand)
            </label>
          </div>
          {form.is_stockout && (
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Stockout Time</label>
              <input type="time" value={form.stockout_time} onChange={(e) => setForm({ ...form, stockout_time: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
            </div>
          )}
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-600 mb-1">Operational Notes</label>
            <input type="text" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="Optional notes..." className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
          </div>
          <div className="sm:col-span-2 lg:col-span-4 flex justify-end">
            <button type="submit" className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-medium text-white hover:bg-indigo-700">
              Save Operational Record
            </button>
          </div>
        </form>
      </div>

      <DateRangeFilter dateFrom={dateFrom} dateTo={dateTo} onDateFromChange={setDateFrom} onDateToChange={setDateTo} />

      {loading ? <LoadingIndicator /> : <DataTable columns={columns} rows={records} emptyMessage="No records found for this date range." />}
    </DashboardLayout>
  );
}

