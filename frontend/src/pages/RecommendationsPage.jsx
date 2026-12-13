import { useCallback, useEffect, useState } from 'react';
import { Check, Lightbulb, X } from 'lucide-react';
import DashboardLayout from '../layouts/DashboardLayout';
import DataTable from '../components/DataTable';
import ErrorMessage from '../components/ErrorMessage';
import LoadingIndicator from '../components/LoadingIndicator';
import { recommendationService } from '../services';
import { extractApiError } from '../utils/formatters';

function getTomorrowISO() {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return d.toISOString().slice(0, 10);
}

export default function RecommendationsPage() {
  const [targetDate, setTargetDate] = useState(getTomorrowISO());
  const [items, setItems] = useState([]);
  const [edits, setEdits] = useState({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await recommendationService.list({ target_date: targetDate || undefined });
      setItems(res || []);
      const map = {};
      (res || []).forEach((r) => {
        map[r.id] = r.approved_quantity ?? r.recommended_quantity;
      });
      setEdits(map);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load recommendations.'));
    } finally {
      setLoading(false);
    }
  }, [targetDate]);

  useEffect(() => {
    load();
  }, [load]);

  const handleGenerate = async () => {
    setBusy(true);
    setError('');
    try {
      const res = await recommendationService.generate({ target_date: targetDate });
      setItems(res);
      const map = {};
      res.forEach((r) => {
        map[r.id] = r.approved_quantity ?? r.recommended_quantity;
      });
      setEdits(map);
    } catch (err) {
      setError(extractApiError(err, 'Failed to generate recommendations.'));
    } finally {
      setBusy(false);
    }
  };

  const handleApprove = async (id) => {
    try {
      await recommendationService.approve(id, { approved_quantity: Number(edits[id]) });
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Failed to approve recommendation.'));
    }
  };

  const handleReject = async (id) => {
    try {
      await recommendationService.reject(id, 'Rejected by hotel administrator');
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Failed to reject recommendation.'));
    }
  };

  return (
    <DashboardLayout title="Intelligent Preparation Recommendations">
      <div className="flex flex-wrap items-end justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex items-end gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Preparation Target Date</label>
            <input type="date" value={targetDate} onChange={(e) => setTargetDate(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <button
            disabled={busy}
            onClick={handleGenerate}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            <Lightbulb className="w-4 h-4" /> Generate Preparation Plan
          </button>
        </div>
        <p className="text-xs text-slate-500">Formula: Predicted Demand + Dynamic Risk Buffer − Approved Safe Opening Stock</p>
      </div>

      <ErrorMessage message={error} onRetry={load} />

      {loading ? (
        <LoadingIndicator />
      ) : (
        <DataTable
          columns={[
            { key: 'food_name', label: 'Food Item' },
            { key: 'meal_period', label: 'Meal' },
            { key: 'predicted_demand', label: 'Predicted', align: 'right' },
            { key: 'safety_buffer', label: 'Safety Buffer', align: 'right', render: (r) => `${r.safety_buffer >= 0 ? '+' : ''}${r.safety_buffer}` },
            { key: 'recommended_quantity', label: 'Suggested Prep', align: 'right', render: (r) => <b>{r.recommended_quantity} {r.serving_unit}</b> },
            {
              key: 'approved_qty',
              label: 'Approved Qty',
              render: (r) => (
                <input
                  type="number"
                  step="1"
                  min="0"
                  value={edits[r.id] ?? r.recommended_quantity}
                  onChange={(e) => setEdits({ ...edits, [r.id]: e.target.value })}
                  className="w-24 rounded border border-slate-300 px-2 py-1 text-xs tabular-nums"
                />
              ),
            },
            {
              key: 'status',
              label: 'Status',
              render: (r) => (
                <span className={`rounded-full px-2 py-0.5 text-xs font-medium capitalize ${r.status === 'approved' ? 'bg-emerald-50 text-emerald-700' : r.status === 'modified' ? 'bg-indigo-50 text-indigo-700' : r.status === 'rejected' ? 'bg-rose-50 text-rose-700' : 'bg-slate-100 text-slate-600'}`}>
                  {r.status}
                </span>
              ),
            },
            {
              key: 'explanation',
              label: 'Reasoning',
              render: (r) => <span className="whitespace-normal text-xs text-slate-600 block min-w-[260px]">{r.explanation}</span>,
            },
            {
              key: 'actions',
              label: 'Actions',
              render: (r) => (
                <div className="flex items-center gap-1.5">
                  <button onClick={() => handleApprove(r.id)} className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700">
                    <Check className="w-3 h-3" /> Save
                  </button>
                  <button onClick={() => handleReject(r.id)} className="inline-flex items-center gap-1 rounded border border-rose-300 px-2 py-1 text-xs font-medium text-rose-700 hover:bg-rose-50">
                    <X className="w-3 h-3" /> Reject
                  </button>
                </div>
              ),
            },
          ]}
          rows={items}
          emptyMessage="No recommendations generated for this date yet. Click 'Generate Preparation Plan'."
        />
      )}
    </DashboardLayout>
  );
}

