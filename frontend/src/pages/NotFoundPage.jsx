import { Link } from 'react-router-dom';
import DashboardLayout from '../layouts/DashboardLayout';

export default function NotFoundPage() {
  return (
    <DashboardLayout title="Page Not Found">
      <div className="rounded-xl border border-slate-200 bg-white p-12 text-center">
        <h2 className="text-2xl font-bold text-slate-900">404 — Page Not Found</h2>
        <p className="mt-2 text-sm text-slate-500">The requested route does not exist.</p>
        <Link
          to="/"
          className="mt-5 inline-block rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          Return to Dashboard
        </Link>
      </div>
    </DashboardLayout>
  );
}

