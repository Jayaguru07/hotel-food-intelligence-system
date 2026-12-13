export default function DashboardCard({ title, value, subtitle, icon: Icon, tone = 'default' }) {
  const toneClasses = {
    default: 'bg-white border-slate-200',
    accent: 'bg-indigo-50/70 border-indigo-200',
    warn: 'bg-amber-50/70 border-amber-200',
    danger: 'bg-rose-50/70 border-rose-200',
    success: 'bg-emerald-50/70 border-emerald-200',
  };

  return (
    <div className={`rounded-xl border p-4 shadow-xs transition-colors ${toneClasses[tone] || toneClasses.default}`}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">{title}</p>
          <p className="mt-1.5 text-2xl font-bold text-slate-900 tabular-nums">{value}</p>
          {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
        </div>
        {Icon && (
          <div className="rounded-lg bg-slate-100 p-2 text-slate-600">
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
    </div>
  );
}

