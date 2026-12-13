import { useCallback, useEffect, useState } from 'react';
import { UserPlus } from 'lucide-react';
import DashboardLayout from '../layouts/DashboardLayout';
import DataTable from '../components/DataTable';
import ErrorMessage from '../components/ErrorMessage';
import LoadingIndicator from '../components/LoadingIndicator';
import { staffService } from '../services';
import { extractApiError } from '../utils/formatters';

export default function StaffManagementPage() {
  const [staff, setStaff] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    username: '',
    email: '',
    full_name: '',
    password: '',
    can_import_excel: false,
    can_edit_own_records: true,
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await staffService.list({ page_size: 100 });
      setStaff(res.items || []);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load staff list.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await staffService.create(form);
      setShowModal(false);
      setForm({ username: '', email: '', full_name: '', password: '', can_import_excel: false, can_edit_own_records: true });
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Failed to create staff account.'));
    }
  };

  const toggleStatus = async (row) => {
    try {
      await staffService.setStatus(row.id, !row.is_active);
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Failed to update staff status.'));
    }
  };

  const toggleExcel = async (row) => {
    try {
      await staffService.update(row.id, { can_import_excel: !row.can_import_excel });
      await load();
    } catch (err) {
      setError(extractApiError(err, 'Failed to update staff permissions.'));
    }
  };

  return (
    <DashboardLayout title="Staff Management">
      <div className="flex justify-end">
        <button onClick={() => setShowModal(true)} className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
          <UserPlus className="w-4 h-4" /> Create Staff Account
        </button>
      </div>

      <ErrorMessage message={error} onRetry={load} />
      {loading ? (
        <LoadingIndicator />
      ) : (
        <DataTable
          columns={[
            { key: 'full_name', label: 'Full Name' },
            { key: 'username', label: 'Username' },
            { key: 'email', label: 'Email' },
            {
              key: 'can_import_excel',
              label: 'Excel Import',
              render: (r) => (
                <button onClick={() => toggleExcel(r)} className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${r.can_import_excel ? 'bg-indigo-50 text-indigo-700' : 'bg-slate-100 text-slate-600'}`}>
                  {r.can_import_excel ? 'Permitted' : 'Disabled'}
                </button>
              ),
            },
            {
              key: 'can_edit_own_records',
              label: 'Edit Own Records',
              render: (r) => (r.can_edit_own_records ? 'Yes' : 'No'),
            },
            {
              key: 'is_active',
              label: 'Status',
              render: (r) => (
                <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${r.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
                  {r.is_active ? 'Active' : 'Inactive'}
                </span>
              ),
            },
            {
              key: 'actions',
              label: 'Actions',
              render: (r) => (
                <button onClick={() => toggleStatus(r)} className="text-xs font-medium text-indigo-600 hover:underline">
                  {r.is_active ? 'Deactivate' : 'Activate'}
                </button>
              ),
            },
          ]}
          rows={staff}
          emptyMessage="No staff accounts created yet."
        />
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <h3 className="text-base font-semibold text-slate-900">Create Staff Account</h3>
            <form onSubmit={handleCreate} className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Full Name</label>
                <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Username</label>
                <input required minLength={3} value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Email</label>
                <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Initial Password (min 8 chars)</label>
                <input type="password" required minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input type="checkbox" checked={form.can_import_excel} onChange={(e) => setForm({ ...form, can_import_excel: e.target.checked })} />
                Permit Excel Operational Imports
              </label>
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input type="checkbox" checked={form.can_edit_own_records} onChange={(e) => setForm({ ...form, can_edit_own_records: e.target.checked })} />
                Permit Editing Own Daily Records
              </label>
              <div className="flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setShowModal(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm">Cancel</button>
                <button type="submit" className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">Create Staff</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}

