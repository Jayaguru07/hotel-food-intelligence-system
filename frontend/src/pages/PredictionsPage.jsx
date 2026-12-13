import { useCallback, useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { BrainCircuit, Play, Sparkles } from 'lucide-react';
import DashboardLayout from '../layouts/DashboardLayout';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import ErrorMessage from '../components/ErrorMessage';
import LoadingIndicator from '../components/LoadingIndicator';
import { mlService } from '../services';
import { extractApiError, getTodayISO } from '../utils/formatters';

export default function PredictionsPage() {
  const [horizon, setHorizon] = useState('tomorrow');
  const [specificDate, setSpecificDate] = useState(getTodayISO());
  const [predictions, setPredictions] = useState([]);
  const [perf, setPerf] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [banner, setBanner] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [pRes, mRes] = await Promise.all([mlService.predictions({}), mlService.performance()]);
      setPredictions(pRes || []);
      setPerf(mRes);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load ML predictions.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handlePredict = async () => {
    setBusy(true);
    setError('');
    setBanner('');
    try {
      const res = await mlService.predict({
        horizon,
        target_date: horizon === 'specific_date' ? specificDate : undefined,
      });
      setPredictions(res);
      setBanner(`Generated ${res.length} item-level demand forecasts.`);
    } catch (err) {
      setError(extractApiError(err, 'Prediction generation failed.'));
    } finally {
      setBusy(false);
    }
  };

  const handleTrain = async (source) => {
    setBusy(true);
    setError('');
    setBanner('');
    try {
      const run = await mlService.train(source);
      setBanner(run.notes || `Training finished with status: ${run.status}`);
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Model training failed.'));
    } finally {
      setBusy(false);
    }
  };

  const active = perf?.active_model;

  return (
    <DashboardLayout title="ML Demand Predictions & Model Management">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Forecast Horizon</label>
              <select value={horizon} onChange={(e) => setHorizon(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm">
                <option value="tomorrow">Tomorrow</option>
                <option value="next_3_days">Next 3 Days</option>
                <option value="next_7_days">Next 7 Days</option>
                <option value="specific_date">Specific Date</option>
              </select>
            </div>
            {horizon === 'specific_date' && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Target Date</label>
                <input type="date" value={specificDate} onChange={(e) => setSpecificDate(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
            )}
            <button
              disabled={busy}
              onClick={handlePredict}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              <Sparkles className="w-4 h-4" /> Generate Forecasts
            </button>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              disabled={busy}
              onClick={() => handleTrain('public_bootstrap')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" /> Train Public Bootstrap Model
            </button>
            <button
              disabled={busy}
              onClick={() => handleTrain('hotel_specific')}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <BrainCircuit className="w-3.5 h-3.5" /> Train Hotel-Specific ML Model
            </button>
          </div>
        </div>

        <ErrorMessage message={error} />
        {banner && <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs text-indigo-900">{banner}</div>}

        {active ? (
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 rounded-lg bg-slate-50 p-3 text-xs border border-slate-200">
            <div><span className="text-slate-500">Active Model:</span> <b>{active.model_name}</b></div>
            <div><span className="text-slate-500">Version:</span> <b>{active.version}</b></div>
            <div><span className="text-slate-500">Source:</span> <b>{active.data_source_type}</b></div>
            <div><span className="text-slate-500">Test MAE / RMSE:</span> <b>{active.mae} / {active.rmse}</b></div>
            <div><span className="text-slate-500">Test WAPE:</span> <b>{active.wape}%</b> (Baseline MAE: {active.baseline_mae})</div>
          </div>
        ) : (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
            No active ML model trained yet. Cold-start historical fallback is active until you train a public bootstrap or hotel-specific model.
          </div>
        )}
      </div>

      {loading && <LoadingIndicator />}

      {!loading && predictions.length > 0 && (
        <>
          <ChartCard title="Predicted Demand vs Historical Average" subtitle="Item-level forecast comparison">
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={predictions.slice(0, 14)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="food_name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="historical_avg" name="Historical Avg" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="predicted_demand" name="Predicted Demand" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          <DataTable
            columns={[
              { key: 'target_date', label: 'Date' },
              { key: 'food_name', label: 'Food Item' },
              { key: 'meal_period', label: 'Meal' },
              { key: 'predicted_demand', label: 'Predicted', align: 'right', render: (r) => <b>{r.predicted_demand} {r.serving_unit}</b> },
              { key: 'interval', label: 'Range', align: 'right', render: (r) => `${r.prediction_lower ?? 0} – ${r.prediction_upper ?? 0}` },
              { key: 'historical_avg', label: 'Hist. Avg', align: 'right' },
              { key: 'comparable_weekday_avg', label: 'Weekday Avg', align: 'right' },
              {
                key: 'confidence_level',
                label: 'Confidence',
                render: (r) => (
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                      r.confidence_level === 'High'
                        ? 'bg-emerald-50 text-emerald-700'
                        : r.confidence_level === 'Medium'
                        ? 'bg-indigo-50 text-indigo-700'
                        : 'bg-amber-50 text-amber-700'
                    }`}
                  >
                    {r.confidence_level}
                  </span>
                ),
              },
              { key: 'prediction_mode', label: 'Mode' },
              {
                key: 'explanation',
                label: 'Feature Explanation',
                render: (r) => <span className="whitespace-normal text-xs text-slate-600 block min-w-[260px]">{r.explanation}</span>,
              },
            ]}
            rows={predictions}
          />
        </>
      )}
    </DashboardLayout>
  );
}

