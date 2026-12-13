import { useCallback, useEffect, useState } from 'react';
import { Plus, Power } from 'lucide-react';
import DashboardLayout from '../layouts/DashboardLayout';
import DataTable from '../components/DataTable';
import ErrorMessage from '../components/ErrorMessage';
import LoadingIndicator from '../components/LoadingIndicator';
import ConfirmationDialog from '../components/ConfirmationDialog';
import { useAuth } from '../context/AuthContext';
import { foodService } from '../services';
import { MEAL_PERIODS, SERVING_UNITS } from '../utils/constants';
import { extractApiError, formatCurrency } from '../utils/formatters';

export default function FoodManagementPage() {
  const { isAdmin, hotelSettings } = useAuth();
  const sym = hotelSettings?.currency_symbol || '₹';
  const [foods, setFoods] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState(null);
  const [confirmDeactivate, setConfirmDeactivate] = useState(null);
  const [historyData, setHistoryData] = useState(null);
  const [form, setForm] = useState({
    category_id: '',
    name: '',
    sku_code: '',
    meal_period: 'breakfast',
    serving_unit: 'portions',
    selling_price: '',
    cost_per_portion: '',
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [fRes, cRes] = await Promise.all([
        foodService.list({ page_size: 200, is_active: undefined, search: search || undefined }),
        foodService.getCategories(),
      ]);
      setFoods(fRes.items || []);
      setCategories(cRes || []);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load menu items.'));
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    load();
  }, [load]);

  const openCreate = () => {
    setEditing(null);
    setForm({
      category_id: categories[0]?.id || '',
      name: '',
      sku_code: '',
      meal_period: 'breakfast',
      serving_unit: 'portions',
      selling_price: '',
      cost_per_portion: '',
    });
    setShowModal(true);
  };

  const openEdit = (item) => {
    setEditing(item);
    setForm({
      category_id: item.category_id,
      name: item.name,
      sku_code: item.sku_code || '',
      meal_period: item.meal_period,
      serving_unit: item.serving_unit,
      selling_price: item.selling_price,
      cost_per_portion: item.cost_per_portion ?? '',
    });
    setShowModal(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const payload = {
        ...form,
        category_id: Number(form.category_id),
        sku_code: form.sku_code || null,
        selling_price: Number(form.selling_price),
        cost_per_portion: Number(form.cost_per_portion),
      };
      if (editing) {
        await foodService.update(editing.id, payload);
      } else {
        await foodService.create(payload);
      }
      setShowModal(false);
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Failed to save food item.'));
    }
  };

  const handleDeactivate = async () => {
    if (!confirmDeactivate) return;
    try {
      await foodService.remove(confirmDeactivate.id);
      setConfirmDeactivate(null);
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Failed to deactivate item.'));
    }
  };

  const viewHistory = async (id) => {
    try {
      const h = await foodService.history(id);
      setHistoryData(h);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load item history.'));
    }
  };

  const columns = [
    { key: 'id', label: 'ID' },
    { key: 'name', label: 'Food Item' },
    { key: 'category_name', label: 'Category' },
    { key: 'meal_period', label: 'Meal Period', render: (r) => <span className="capitalize">{r.meal_period.replace('_', ' ')}</span> },
    { key: 'serving_unit', label: 'Unit' },
    { key: 'selling_price', label: 'Selling Price', align: 'right', render: (r) => formatCurrency(r.selling_price, sym) },
    ...(isAdmin
      ? [{ key: 'cost_per_portion', label: 'Est. Prep Cost', align: 'right', render: (r) => formatCurrency(r.cost_per_portion, sym) }]
      : []),
    {
      key: 'is_active',
      label: 'Status',
      render: (r) => (
        <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${r.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'}`}>
          {r.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    ...(isAdmin
      ? [
          {
            key: 'actions',
            label: 'Actions',
            render: (r) => (
              <div className="flex items-center gap-2">
                <button onClick={() => openEdit(r)} className="text-xs font-medium text-indigo-600 hover:underline">
                  Edit
                </button>
                <button onClick={() => viewHistory(r.id)} className="text-xs font-medium text-slate-600 hover:underline">
                  History
                </button>
                <button
                  onClick={() => setConfirmDeactivate(r)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-rose-600 hover:underline"
                >
                  <Power className="w-3 h-3" /> Deactivate
                </button>
              </div>
            ),
          },
        ]
      : []),
  ];

  return (
    <DashboardLayout title="Food & Menu Management">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search menu items..."
          className="w-64 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm"
        />
        {isAdmin && (
          <button
            onClick={openCreate}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <Plus className="w-4 h-4" /> Add Food Item
          </button>
        )}
      </div>

      <ErrorMessage message={error} onRetry={load} />
      {loading ? <LoadingIndicator /> : <DataTable columns={columns} rows={foods} emptyMessage="No menu items found. Add items to get started." />}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-xl">
            <h3 className="text-base font-semibold text-slate-900">{editing ? 'Edit Food Item' : 'Add Food Item'}</h3>
            <form onSubmit={handleSave} className="mt-4 space-y-3.5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Food Name</label>
                  <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Category</label>
                  <select required value={form.category_id} onChange={(e) => setForm({ ...form, category_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Meal Period</label>
                  <select value={form.meal_period} onChange={(e) => setForm({ ...form, meal_period: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
                    {MEAL_PERIODS.map((m) => (
                      <option key={m.value} value={m.value}>{m.label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Serving Unit</label>
                  <select value={form.serving_unit} onChange={(e) => setForm({ ...form, serving_unit: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
                    {SERVING_UNITS.map((u) => (
                      <option key={u.value} value={u.value}>{u.label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Selling Price ({sym})</label>
                  <input type="number" step="0.01" min="0.01" required value={form.selling_price} onChange={(e) => setForm({ ...form, selling_price: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Est. Prep Cost ({sym})</label>
                  <input type="number" step="0.01" min="0" required value={form.cost_per_portion} onChange={(e) => setForm({ ...form, cost_per_portion: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setShowModal(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm">Cancel</button>
                <button type="submit" className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">Save</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {historyData && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-xl rounded-xl bg-white p-6 shadow-xl space-y-3">
            <h3 className="text-base font-semibold text-slate-900">{historyData.food.name} — Item History</h3>
            <div className="grid grid-cols-4 gap-2 text-xs bg-slate-50 p-3 rounded-lg">
              <div><span className="text-slate-500">Records:</span> <b>{historyData.total_records}</b></div>
              <div><span className="text-slate-500">Prepared:</span> <b>{historyData.total_prepared}</b></div>
              <div><span className="text-slate-500">Sold:</span> <b>{historyData.total_sold}</b></div>
              <div><span className="text-slate-500">Discarded:</span> <b>{historyData.total_discarded}</b></div>
            </div>
            <div className="max-h-56 overflow-y-auto text-xs border rounded-lg">
              <table className="min-w-full divide-y divide-slate-200">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-3 py-2 text-left">Effective Date</th>
                    <th className="px-3 py-2 text-right">Selling Price</th>
                    <th className="px-3 py-2 text-right">Prep Cost</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {historyData.price_history.map((ph) => (
                    <tr key={ph.id}>
                      <td className="px-3 py-2">{ph.effective_from}</td>
                      <td className="px-3 py-2 text-right">{formatCurrency(ph.selling_price, sym)}</td>
                      <td className="px-3 py-2 text-right">{formatCurrency(ph.cost_per_portion, sym)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex justify-end">
              <button onClick={() => setHistoryData(null)} className="rounded-lg border border-slate-300 px-4 py-1.5 text-sm">Close</button>
            </div>
          </div>
        </div>
      )}

      <ConfirmationDialog
        open={Boolean(confirmDeactivate)}
        title="Deactivate Food Item"
        message={`Deactivate '${confirmDeactivate?.name}'? Historical records remain intact.`}
        confirmLabel="Deactivate"
        danger
        onConfirm={handleDeactivate}
        onCancel={() => setConfirmDeactivate(null)}
      />
    </DashboardLayout>
  );
}

