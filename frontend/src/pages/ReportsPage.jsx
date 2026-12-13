import { useCallback, useEffect, useState } from 'react';
import { FileDown, FileSpreadsheet } from 'lucide-react';
import DashboardLayout from '../layouts/DashboardLayout';
import DateRangeFilter from '../components/DateRangeFilter';
import FoodSelector from '../components/FoodSelector';
import ErrorMessage from '../components/ErrorMessage';
import LoadingIndicator from '../components/LoadingIndicator';
import { useAuth } from '../context/AuthContext';
import { foodService, reportService } from '../services';
import { MEAL_PERIODS, REPORT_TYPES } from '../utils/constants';
import { extractApiError, getDaysAgoISO, getTodayISO } from '../utils/formatters';

function saveBlob(blob, filename) {
  const url = window.URL.createObjectURL(new Blob([blob]));
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

export default function ReportsPage() {
  const { isAdmin } = useAuth();
  const allowedReports = REPORT_TYPES.filter((r) => isAdmin || !r.adminOnly);
  const [reportType, setReportType] = useState(allowedReports[0]?.value || 'staff_data_entry');
  const [dateFrom, setDateFrom] = useState(getDaysAgoISO(29));
  const [dateTo, setDateTo] = useState(getTodayISO());
  const [foodItemId, setFoodItemId] = useState('');
  const [mealPeriod, setMealPeriod] = useState('');
  const [foods, setFoods] = useState([]);
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    foodService.list({ page_size: 200 }).then((r) => setFoods(r.items || [])).catch(() => {});
  }, []);

  const loadPreview = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await reportService.preview({
        report_type: reportType,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        food_item_id: foodItemId || undefined,
        meal_period: mealPeriod || undefined,
      });
      setPreview(res);
    } catch (err) {
      setError(extractApiError(err, 'Failed to generate report preview.'));
    } finally {
      setLoading(false);
    }
  }, [reportType, dateFrom, dateTo, foodItemId, mealPeriod]);

  useEffect(() => {
    loadPreview();
  }, [loadPreview]);

  const handleExport = async (format) => {
    try {
      const res = await reportService.exportFile({
        report_type: reportType,
        format,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        food_item_id: foodItemId || undefined,
        meal_period: mealPeriod || undefined,
      });
      saveBlob(res.data, `${reportType}.${format === 'excel' ? 'xlsx' : 'pdf'}`);
    } catch (err) {
      setError(extractApiError(err, 'Failed to export report.'));
    }
  };

  return (
    <DashboardLayout title="Reports & Exports">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="min-w-[260px]">
            <label className="block text-xs font-medium text-slate-600 mb-1">Report Type</label>
            <select value={reportType} onChange={(e) => setReportType(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
              {allowedReports.map((r) => (
                <option key={r.value} value={r.value}>{r.label}</option>
              ))}
            </select>
          </div>
          <div className="flex gap-2">
            <button onClick={() => handleExport('excel')} className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-700">
              <FileSpreadsheet className="w-4 h-4" /> Export Excel (.xlsx)
            </button>
            <button onClick={() => handleExport('pdf')} className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800">
              <FileDown className="w-4 h-4" /> Export PDF
            </button>
          </div>
        </div>

        <DateRangeFilter dateFrom={dateFrom} dateTo={dateTo} onDateFromChange={setDateFrom} onDateToChange={setDateTo}>
          <div className="min-w-[200px]">
            <FoodSelector foods={foods} value={foodItemId} onChange={setFoodItemId} />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Meal Period</label>
            <select value={mealPeriod} onChange={(e) => setMealPeriod(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
              <option value="">All Meals</option>
              {MEAL_PERIODS.map((m) => (
                <option key={m.value} value={m.value}>{m.label}</option>
              ))}
            </select>
          </div>
        </DateRangeFilter>
      </div>

      <ErrorMessage message={error} onRetry={loadPreview} />
      {loading && <LoadingIndicator />}

      {!loading && preview && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-xs">
          <div className="border-b border-slate-200 px-4 py-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">{preview.title}</h3>
            <span className="text-xs text-slate-500">{preview.total_rows} rows</span>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50">
                <tr>
                  {preview.headers.map((h) => (
                    <th key={h} className="px-4 py-2.5 text-left font-semibold text-slate-600 uppercase">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {preview.rows.length === 0 ? (
                  <tr><td colSpan={preview.headers.length} className="px-4 py-8 text-center text-slate-500">No records match the selected filters.</td></tr>
                ) : (
                  preview.rows.map((r, i) => (
                    <tr key={i} className="hover:bg-slate-50">
                      {r.map((cell, j) => (
                        <td key={j} className="px-4 py-2.5 text-slate-700 whitespace-nowrap">{cell}</td>
                      ))}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}

