import { NavLink } from 'react-router-dom';
import {
  BarChart3,
  BrainCircuit,
  ClipboardList,
  FileSpreadsheet,
  FileText,
  LayoutDashboard,
  Lightbulb,
  Settings,
  Trash2,
  Users,
  UtensilsCrossed,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function Sidebar({ open, onClose }) {
  const { user, isAdmin, hotelSettings } = useAuth();

  const navItems = [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard, show: true },
    { to: '/foods', label: 'Food Management', icon: UtensilsCrossed, show: true },
    { to: '/records', label: 'Daily Records', icon: ClipboardList, show: true },
    { to: '/excel-import', label: 'Excel Import', icon: FileSpreadsheet, show: isAdmin || user?.can_import_excel },
    { to: '/analytics', label: 'Analytics', icon: BarChart3, show: isAdmin },
    { to: '/wastage', label: 'Food Wastage', icon: Trash2, show: isAdmin },
    { to: '/predictions', label: 'ML Predictions', icon: BrainCircuit, show: isAdmin },
    { to: '/recommendations', label: 'Preparation Recommendations', icon: Lightbulb, show: isAdmin },
    { to: '/reports', label: 'Reports', icon: FileText, show: true },
    { to: '/staff', label: 'Staff Management', icon: Users, show: isAdmin },
    { to: '/settings', label: 'Settings', icon: Settings, show: isAdmin },
  ].filter((item) => item.show);

  return (
    <>
      {open && <div className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden" onClick={onClose} />}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 transform bg-slate-900 text-slate-100 transition-transform duration-200 lg:static lg:translate-x-0 flex flex-col ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="min-w-0">
            <p className="text-sm font-bold tracking-tight text-white truncate">
              {hotelSettings?.hotel_name || 'Hotel Food Intel'}
            </p>
            <p className="text-[11px] text-slate-400">Food Intelligence & Waste</p>
          </div>
          <button onClick={onClose} className="rounded p-1 text-slate-400 hover:text-white lg:hidden">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 px-4 py-3 text-xs text-slate-400">
          <p className="font-medium text-slate-200 truncate">{user?.full_name}</p>
          <p className="capitalize">{user?.role} Account</p>
        </div>
      </aside>
    </>
  );
}

