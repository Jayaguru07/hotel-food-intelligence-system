export default function FoodSelector({ foods, value, onChange, includeAllOption = true, label = 'Food Item', required = false }) {
  return (
    <div>
      {label && <label className="block text-xs font-medium text-slate-600 mb-1">{label}</label>}
      <select
        value={value ?? ''}
        required={required}
        onChange={(e) => onChange(e.target.value ? Number(e.target.value) : '')}
        className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none"
      >
        {includeAllOption && <option value="">All Food Items</option>}
        {!includeAllOption && <option value="">Select Food Item...</option>}
        {foods.map((f) => (
          <option key={f.id} value={f.id}>
            {f.name} ({f.meal_period} · {f.serving_unit})
          </option>
        ))}
      </select>
    </div>
  );
}

