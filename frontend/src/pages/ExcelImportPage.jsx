import { useCallback, useEffect, useState } from 'react';
import { Download, Upload } from 'lucide-react';
import DashboardLayout from '../layouts/DashboardLayout';
import DataTable from '../components/DataTable';
import ErrorMessage from '../components/ErrorMessage';
import LoadingIndicator from '../components/LoadingIndicator';
import { excelService } from '../services';
import { extractApiError } from '../utils/formatters';

function downloadBlob(blob, filename) {
  const url = window.URL.createObjectURL(new Blob([blob]));
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

export default function ExcelImportPage() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadHistory = useCallback(async () => {
    try {
      const h = await excelService.history();
      setHistory(h || []);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load import history.'));
    }
  }, []);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleTemplate = async () => {
    try {
      const res = await excelService.downloadTemplate();
      downloadBlob(res.data, 'hotel_daily_records_template.xlsx');
    } catch (err) {
      setError(extractApiError(err, 'Failed to download template.'));
    }
  };

  const handlePreview = async () => {
    if (!file) return;
    setLoading(true);
    setError('');
    try {
      const res = await excelService.upload(file, true);
      setPreview(res);
      await loadHistory();
    } catch (err) {
      setError(extractApiError(err, 'Failed to validate Excel file.'));
    } finally {
      setLoading(false);
    }
  };

  const handleCommit = async () => {
    if (!file) return;
    setLoading(true);
    setError('');
    try {
      const res = await excelService.upload(file, false);
      setPreview(res);
      await loadHistory();
    } catch (err) {
      setError(extractApiError(err, 'Failed to commit Excel import.'));
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadRejected = async (id) => {
    try {
      const res = await excelService.downloadRejected(id);
      downloadBlob(res.data, `rejected_rows_${id}.xlsx`);
    } catch (err) {
      setError(extractApiError(err, 'Failed to download rejected rows.'));
    }
  };

  return (
    <DashboardLayout title="Excel Import & Export">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Upload Historical or Daily Operational Records (.xlsx)</h2>
            <p className="text-xs text-slate-500">Transaction-safe import: preview and validate rows before saving.</p>
          </div>
          <button onClick={handleTemplate} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">
            <Download className="w-4 h-4" /> Download Excel Template
          </button>
        </div>

        <ErrorMessage message={error} />

        <div className="flex flex-wrap items-center gap-3">
          <input
            type="file"
            accept=".xlsx"
            onChange={(e) => {
              setFile(e.target.files?.[0] || null);
              setPreview(null);
            }}
            className="text-sm text-slate-600"
          />
          <button
            disabled={!file || loading}
            onClick={handlePreview}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-800 px-4 py-2 text-xs font-medium text-white hover:bg-slate-900 disabled:opacity-50"
          >
            <Upload className="w-4 h-4" /> Validate & Preview
          </button>
          {preview && preview.rejected_rows === 0 && preview.status !== 'committed' && (
            <button
              disabled={loading}
              onClick={handleCommit}
              className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-700"
            >
              Confirm & Commit ({preview.valid_rows} rows)
            </button>
          )}
        </div>

        {loading && <LoadingIndicator label="Validating workbook..." />}

        {preview && (
          <div className="space-y-3 border-t pt-4">
            <div className="flex flex-wrap gap-4 text-xs">
              <span>Status: <b className="uppercase">{preview.status}</b></span>
              <span>Total Rows: <b>{preview.total_rows}</b></span>
              <span className="text-emerald-700">Valid: <b>{preview.valid_rows}</b></span>
              <span className="text-rose-700">Rejected: <b>{preview.rejected_rows}</b></span>
              {preview.rejected_rows > 0 && (
                <button onClick={() => handleDownloadRejected(preview.import_id)} className="text-indigo-600 font-medium hover:underline">
                  Download Rejected Rows (.xlsx)
                </button>
              )}
            </div>

            {preview.errors?.length > 0 && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 space-y-1 max-h-48 overflow-y-auto">
                {preview.errors.map((err, i) => (
                  <div key={i}><b>Row {err.row_number}:</b> {err.error}</div>
                ))}
              </div>
            )}

            {preview.preview_rows?.length > 0 && (
              <DataTable
                columns={[
                  { key: 'row_number', label: 'Row' },
                  { key: 'business_date', label: 'Date' },
                  { key: 'food_name', label: 'Food Item' },
                  { key: 'meal_period', label: 'Meal' },
                  { key: 'quantity_prepared', label: 'Prepared', align: 'right' },
                  { key: 'quantity_sold', label: 'Sold', align: 'right' },
                  { key: 'discarded_quantity', label: 'Discarded', align: 'right' },
                ]}
                rows={preview.preview_rows}
              />
            )}
          </div>
        )}
      </div>

      <div className="space-y-2">
        <h3 className="text-sm font-semibold text-slate-900">Import History</h3>
        <DataTable
          columns={[
            { key: 'id', label: 'Batch #' },
            { key: 'filename', label: 'Filename' },
            { key: 'uploaded_by_name', label: 'Uploaded By' },
            { key: 'total_rows', label: 'Total', align: 'right' },
            { key: 'valid_rows', label: 'Valid', align: 'right' },
            { key: 'rejected_rows', label: 'Rejected', align: 'right' },
            { key: 'status', label: 'Status' },
            {
              key: 'action',
              label: 'Errors',
              render: (r) =>
                r.rejected_rows > 0 ? (
                  <button onClick={() => handleDownloadRejected(r.id)} className="text-xs text-indigo-600 hover:underline">
                    Download Rejected
                  </button>
                ) : (
                  '—'
                ),
            },
          ]}
          rows={history}
        />
      </div>
    </DashboardLayout>
  );
}

