import React, { createContext, useContext, useEffect, useState } from 'react';
import api from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem('cw_user');
    return saved ? JSON.parse(saved) : null;
  });
  const [loading, setLoading] = useState(true);

  const refreshProfile = async () => {
    const token = localStorage.getItem('cw_access_token');
    if (!token) {
      setLoading(false);
      return;
    }
    try {
      const { data } = await api.get('/auth/me');
      setUser(data);
      localStorage.setItem('cw_user', JSON.stringify(data));
    } catch {
      logout();
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshProfile();
  }, []);

  const setSession = (tokenPayload) => {
    localStorage.setItem('cw_access_token', tokenPayload.access_token);
    localStorage.setItem('cw_refresh_token', tokenPayload.refresh_token);
    localStorage.setItem('cw_user', JSON.stringify(tokenPayload.user));
    if (tokenPayload.user?.theatre_id) {
      localStorage.setItem('cw_admin_theatre_id', tokenPayload.user.theatre_id);
    }
    setUser(tokenPayload.user);
  };

  const logout = () => {
    localStorage.removeItem('cw_access_token');
    localStorage.removeItem('cw_refresh_token');
    localStorage.removeItem('cw_user');
    localStorage.removeItem('cw_admin_theatre_id');
    setUser(null);
  };

  const hasPermission = (perm) => {
    if (!user) return false;
    if (user.role === 'super_admin' || user.role === 'theatre_admin') return true;
    return user.role === 'staff' && (user.permissions || []).includes(perm);
  };

  return (
    <AuthContext.Provider value={{ user, loading, setSession, logout, refreshProfile, hasPermission }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
