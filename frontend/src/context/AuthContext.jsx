import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { authService, settingsService } from '../services';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('hfi_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [adminExists, setAdminExists] = useState(true);
  const [hotelSettings, setHotelSettings] = useState({
    hotel_name: 'Hotel Food Intelligence',
    currency_symbol: '₹',
    currency_code: 'INR',
  });
  const [loading, setLoading] = useState(true);

  const refreshSettings = useCallback(async () => {
    try {
      const s = await settingsService.get();
      setHotelSettings(s);
    } catch {
      // Ignore if unauthenticated
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const status = await authService.getSetupStatus();
        if (active) setAdminExists(status.admin_exists);
        const token = localStorage.getItem('hfi_token');
        if (token) {
          const me = await authService.me();
          if (active) {
            setUser(me);
            localStorage.setItem('hfi_user', JSON.stringify(me));
          }
          await refreshSettings();
        }
      } catch {
        localStorage.removeItem('hfi_token');
        localStorage.removeItem('hfi_user');
        if (active) setUser(null);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [refreshSettings]);

  const login = async (identifier, password) => {
    const res = await authService.login({ identifier, password });
    localStorage.setItem('hfi_token', res.access_token);
    localStorage.setItem('hfi_user', JSON.stringify(res.user));
    setUser(res.user);
    setAdminExists(true);
    await refreshSettings();
    return res.user;
  };

  const registerAdmin = async (payload) => {
    const res = await authService.registerAdmin(payload);
    localStorage.setItem('hfi_token', res.access_token);
    localStorage.setItem('hfi_user', JSON.stringify(res.user));
    setUser(res.user);
    setAdminExists(true);
    await refreshSettings();
    return res.user;
  };

  const logout = async () => {
    try {
      await authService.logout();
    } catch {
      // Proceed with local sign-out even if token expired
    }
    localStorage.removeItem('hfi_token');
    localStorage.removeItem('hfi_user');
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAdmin: user?.role === 'admin',
        adminExists,
        hotelSettings,
        refreshSettings,
        loading,
        login,
        registerAdmin,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}

