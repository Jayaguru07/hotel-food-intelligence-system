import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import ProtectedRoute from './components/ProtectedRoute';

import LoginPage from './pages/LoginPage';
import InitialAdminSetupPage from './pages/InitialAdminSetupPage';
import DashboardPage from './pages/DashboardPage';
import FoodManagementPage from './pages/FoodManagementPage';
import DailyRecordPage from './pages/DailyRecordPage';
import ExcelImportPage from './pages/ExcelImportPage';
import AnalyticsPage from './pages/AnalyticsPage';
import WastagePage from './pages/WastagePage';
import PredictionsPage from './pages/PredictionsPage';
import RecommendationsPage from './pages/RecommendationsPage';
import ReportsPage from './pages/ReportsPage';
import StaffManagementPage from './pages/StaffManagementPage';
import SettingsPage from './pages/SettingsPage';
import NotFoundPage from './pages/NotFoundPage';

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/setup" element={<InitialAdminSetupPage />} />

            <Route path="/" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
            <Route path="/foods" element={<ProtectedRoute><FoodManagementPage /></ProtectedRoute>} />
            <Route path="/records" element={<ProtectedRoute><DailyRecordPage /></ProtectedRoute>} />
            <Route path="/excel-import" element={<ProtectedRoute requireExcel><ExcelImportPage /></ProtectedRoute>} />
            <Route path="/analytics" element={<ProtectedRoute adminOnly><AnalyticsPage /></ProtectedRoute>} />
            <Route path="/wastage" element={<ProtectedRoute adminOnly><WastagePage /></ProtectedRoute>} />
            <Route path="/predictions" element={<ProtectedRoute adminOnly><PredictionsPage /></ProtectedRoute>} />
            <Route path="/recommendations" element={<ProtectedRoute adminOnly><RecommendationsPage /></ProtectedRoute>} />
            <Route path="/reports" element={<ProtectedRoute><ReportsPage /></ProtectedRoute>} />
            <Route path="/staff" element={<ProtectedRoute adminOnly><StaffManagementPage /></ProtectedRoute>} />
            <Route path="/settings" element={<ProtectedRoute adminOnly><SettingsPage /></ProtectedRoute>} />

            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

