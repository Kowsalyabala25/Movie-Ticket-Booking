import React, { createContext, useContext, useEffect, useState } from 'react';
import api from '../api/client';

const TenantContext = createContext(null);

export function TenantProvider({ children }) {
  const [theatre, setTheatre] = useState(null);
  const [cityFilter, setCityFilter] = useState('');

  const applyThemeColors = (t) => {
    const root = document.documentElement;
    root.style.setProperty('--brand-primary', t?.primary_color || '#e11d48');
    root.style.setProperty('--brand-accent', t?.accent_color || '#f59e0b');
  };

  const resolveTheatre = async (slug = null) => {
    try {
      const { data } = await api.get('/public/theatres/resolve', {
        params: slug ? { slug } : undefined,
      });
      if (data) {
        setTheatre(data);
        localStorage.setItem('cw_theatre_slug', data.slug);
        applyThemeColors(data);
      } else if (!slug) {
        setTheatre(null);
        applyThemeColors(null);
      }
    } catch {
      // Root multi-theatre marketplace mode
    }
  };

  const clearTheatreScope = () => {
    localStorage.removeItem('cw_theatre_slug');
    setTheatre(null);
    applyThemeColors(null);
  };

  useEffect(() => {
    resolveTheatre();
  }, []);

  return (
    <TenantContext.Provider
      value={{
        theatre,
        cityFilter,
        setCityFilter,
        resolveTheatre,
        clearTheatreScope,
      }}
    >
      {children}
    </TenantContext.Provider>
  );
}

export const useTenant = () => useContext(TenantContext);
