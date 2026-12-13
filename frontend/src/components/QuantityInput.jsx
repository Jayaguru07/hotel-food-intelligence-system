export default function QuantityInput({ label, value, onChange, unit, min = 0, step = '0.01', required = false }) {
  return (
    <div>
      {label && (
        <label className="block text-xs font-medium text-slate-600 mb-1">
          {label} {unit ? <span className="text-slate-400">({unit})</span> : null}
        </label>
      )}
      <input
        type="number"
        min={min}
        step={step}
        required={required}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-800 tabular-nums focus:border-indigo-500 focus:outline-none"
      />
    </div>
  );
}

