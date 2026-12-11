import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Film, LogOut, QrCode, ShieldCheck, Ticket, User, Menu, X, MapPin } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTenant } from '../context/TenantContext';

export default function Navbar() {
  const { user, logout, hasPermission } = useAuth();
  const { theatre, cityFilter, setCityFilter, clearTheatreScope } = useTenant();
  const [mobileOpen, setMobileOpen] = useState(false);
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  const isAdminOrStaff = user && ['super_admin', 'theatre_admin', 'staff'].includes(user.role);

  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-obsidian-950/90 backdrop-blur-xl">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Link to="/" onClick={() => !theatre?.custom_domain && clearTheatreScope()} className="flex items-center gap-2.5 group">
            {theatre?.logo_url ? (
              <img src={theatre.logo_url} alt={theatre.name} className="h-9 w-9 rounded-lg object-cover border border-white/10" />
            ) : (
              <div className="h-9 w-9 rounded-xl flex items-center justify-center shadow-lg" style={{ backgroundColor: 'var(--brand-primary)' }}>
                <Film className="h-5 w-5 text-white" />
              </div>
            )}
            <div>
              <span className="font-display font-bold text-lg tracking-tight text-white">
                {theatre ? theatre.name : 'CineWave'}
              </span>
              <span className="hidden sm:block text-[10px] uppercase tracking-widest text-slate-400">
                {theatre ? theatre.city : 'Cinema Network India'}
              </span>
            </div>
          </Link>

          {!theatre && (
            <div className="hidden md:flex items-center gap-1.5 bg-obsidian-900 border border-white/10 rounded-xl px-3 py-1.5">
              <MapPin className="h-3.5 w-3.5 text-amberwave-400" />
              <input
                type="text"
                value={cityFilter}
                onChange={(e) => setCityFilter(e.target.value)}
                placeholder="Filter city (e.g. Mumbai)"
                className="bg-transparent text-xs text-white placeholder-slate-400 focus:outline-none w-36"
              />
            </div>
          )}
        </div>

        <nav className="hidden md:flex items-center gap-2">
          <Link to="/" className="px-3 py-2 text-sm text-slate-300 hover:text-white rounded-lg hover:bg-white/5 transition">
            Movies
          </Link>

          {user && (
            <Link to="/my-bookings" className="flex items-center gap-1.5 px-3 py-2 text-sm text-slate-300 hover:text-white rounded-lg hover:bg-white/5 transition">
              <Ticket className="h-4 w-4 text-amberwave-400" />
              My Tickets
            </Link>
          )}

          {hasPermission('scan_tickets') && (
            <Link to="/scanner" className="flex items-center gap-1.5 px-3 py-2 text-sm text-emerald-300 hover:text-emerald-200 rounded-lg bg-emerald-500/10 border border-emerald-500/20 transition">
              <QrCode className="h-4 w-4" />
              QR Gate Scanner
            </Link>
          )}

          {isAdminOrStaff && (
            <Link to="/admin" className="flex items-center gap-1.5 px-3 py-2 text-sm text-amberwave-400 hover:text-amberwave-300 rounded-lg bg-amberwave-500/10 border border-amberwave-500/20 transition">
              <ShieldCheck className="h-4 w-4" />
              Theatre Admin
            </Link>
          )}

          {!user ? (
            <div className="flex items-center gap-2 ml-2">
              <Link to="/auth" className="px-4 py-2 text-sm font-medium text-slate-200 hover:text-white border border-white/15 rounded-xl hover:bg-white/5 transition">
                Sign In
              </Link>
              <Link to="/auth?mode=register" className="btn-brand text-sm py-2">
                Register
              </Link>
            </div>
          ) : (
            <div className="flex items-center gap-2 ml-2 pl-3 border-l border-white/10">
              <Link to="/my-bookings" className="flex items-center gap-2 px-2.5 py-1.5 rounded-xl bg-obsidian-900 border border-white/10 hover:border-white/20">
                <User className="h-4 w-4 text-slate-300" />
                <span className="text-xs font-medium text-white max-w-[110px] truncate">{user.full_name}</span>
              </Link>
              <button
                onClick={handleLogout}
                title="Sign Out"
                className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-white/5 transition"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          )}
        </nav>

        <button className="md:hidden p-2 text-slate-300" onClick={() => setMobileOpen(!mobileOpen)}>
          {mobileOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
        </button>
      </div>

      {mobileOpen && (
        <div className="md:hidden border-t border-white/10 bg-obsidian-900 px-4 py-3 space-y-2">
          {!theatre && (
            <div className="flex items-center gap-2 bg-obsidian-950 border border-white/10 rounded-xl px-3 py-2 mb-2">
              <MapPin className="h-4 w-4 text-amberwave-400 shrink-0" />
              <input
                type="text"
                value={cityFilter}
                onChange={(e) => setCityFilter(e.target.value)}
                placeholder="Filter city (e.g. Mumbai)"
                className="bg-transparent text-xs text-white placeholder-slate-400 focus:outline-none w-full"
              />
            </div>
          )}
          <Link to="/" onClick={() => setMobileOpen(false)} className="block px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-white/5">
            Movies
          </Link>
          {user && (
            <Link to="/my-bookings" onClick={() => setMobileOpen(false)} className="block px-3 py-2 rounded-lg text-sm text-slate-200 hover:bg-white/5">
              My Tickets & Profile
            </Link>
          )}
          {hasPermission('scan_tickets') && (
            <Link to="/scanner" onClick={() => setMobileOpen(false)} className="block px-3 py-2 rounded-lg text-sm text-emerald-300 hover:bg-white/5">
              QR Gate Scanner
            </Link>
          )}
          {isAdminOrStaff && (
            <Link to="/admin" onClick={() => setMobileOpen(false)} className="block px-3 py-2 rounded-lg text-sm text-amberwave-400 hover:bg-white/5">
              Theatre Admin Panel
            </Link>
          )}
          {!user ? (
            <Link to="/auth" onClick={() => setMobileOpen(false)} className="block btn-brand text-center text-sm">
              Sign In / Register
            </Link>
          ) : (
            <button onClick={handleLogout} className="w-full text-left px-3 py-2 rounded-lg text-sm text-rose-400 hover:bg-white/5">
              Sign Out
            </button>
          )}
        </div>
      )}
    </header>
  );
}
