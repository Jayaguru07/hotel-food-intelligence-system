import { useCallback, useEffect, useState } from 'react';
import DashboardLayout from '../layouts/DashboardLayout';
import DataTable from '../components/DataTable';
import ErrorMessage from '../components/ErrorMessage';
import LoadingIndicator from '../components/LoadingIndicator';
import { useAuth } from '../context/AuthContext';
import { settingsService } from '../services';
import { extractApiError } from '../utils/formatters';

export default function SettingsPage() {
  const { refreshSettings } = useAuth();
  const [form, setForm] = useState(null);
  const [holidaysText, setHolidaysText] = useState('');
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [s, a] = await Promise.all([settingsService.get(), settingsService.auditLogs({ page_size: 25 })]);
      setForm(s);
      setHolidaysText((s.holidays_json || []).join(', '));
      setLogs(a.items || []);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load settings.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleSave = async (e) => {
    e.preventDefault();
    setError('');
    setSaved('');
    try {
      const holidays = holidaysText
        .split(',')
        .map((x) => x.trim())
        .filter(Boolean);
      await settingsService.update({
        hotel_name: form.hotel_name,
        currency_symbol: form.currency_symbol,
        currency_code: form.currency_code,
        default_safety_buffer_pct: Number(form.default_safety_buffer_pct),
        stockout_risk_weight: Number(form.stockout_risk_weight),
        wastage_penalty_weight: Number(form.wastage_penalty_weight),
        allow_leftover_reuse: form.allow_leftover_reuse,
        min_days_for_hotel_ml: Number(form.min_days_for_hotel_ml),
        holidays_json: holidays,
      });
      await refreshSettings();
      setSaved('Application settings updated.');
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Failed to save settings.'));
    }
  };

  return (
    <DashboardLayout title="Hotel Settings & Audit Logs">
      <ErrorMessage message={error} onRetry={load} />
      {loading && <LoadingIndicator />}

      {!loading && form && (
        <div className="space-y-6">
          <form onSubmit={handleSave} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">Operational, ML & Recommendation Configuration</h2>
            {saved && <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs text-emerald-800">{saved}</div>}

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Hotel Name</label>
                <input required value={form.hotel_name} onChange={(e) => setForm({ ...form, hotel_name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Currency Symbol</label>
                <input required value={form.currency_symbol} onChange={(e) => setForm({ ...form, currency_symbol: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Default Safety Buffer (%)</label>
                <input type="number" step="0.5" min="0" max="50" value={form.default_safety_buffer_pct} onChange={(e) => setForm({ ...form, default_safety_buffer_pct: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Stockout Risk Weight</label>
                <input type="number" step="0.1" min="0" max="5" value={form.stockout_risk_weight} onChange={(e) => setForm({ ...form, stockout_risk_weight: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Wastage Penalty Weight</label>
                <input type="number" step="0.1" min="0" max="5" value={form.wastage_penalty_weight} onChange={(e) => setForm({ ...form, wastage_penalty_weight: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Min Days for Hotel ML</label>
                <input type="number" min="7" max="90" value={form.min_days_for_hotel_ml} onChange={(e) => setForm({ ...form, min_days_for_hotel_ml: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-slate-600 mb-1">Verified Holiday Dates (YYYY-MM-DD, comma-separated)</label>
                <input value={holidaysText} onChange={(e) => setHolidaysText(e.target.value)} placeholder="2026-01-01, 2026-08-15, 2026-12-25" className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div className="flex items-center pt-4">
                <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                  <input type="checkbox" checked={form.allow_leftover_reuse} onChange={(e) => setForm({ ...form, allow_leftover_reuse: e.target.checked })} />
                  Deduct approved prior-day edible leftovers (Food Safety Policy)
                </label>
              </div>
            </div>
            <div className="flex justify-end">
              <button type="submit" className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-medium text-white hover:bg-indigo-700">Save Settings</button>
            </div>
          </form>

          <div className="space-y-2">
            <h3 className="text-sm font-semibold text-slate-900">Recent Audit Logs</h3>
            <DataTable
              columns={[
                { key: 'created_at', label: 'Timestamp', render: (r) => String(r.created_at).replace('T', ' ').slice(0, 19) },
                { key: 'username', label: 'User' },
                { key: 'action', label: 'Action' },
                { key: 'entity_type', label: 'Entity' },
                { key: 'entity_id', label: 'Entity ID' },
              ]}
              rows={logs}
            />
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}

