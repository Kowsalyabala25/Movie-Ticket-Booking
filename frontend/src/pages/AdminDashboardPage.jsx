import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BarChart3, CheckCircle2, AlertCircle, Building2 } from 'lucide-react';
import api, { getErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import SeatLayoutDesigner from '../components/admin/SeatLayoutDesigner';
import AdminMoviesTab from '../components/admin/AdminMoviesTab';
import AdminShowsTab from '../components/admin/AdminShowsTab';
import { AdminBookingsTab, AdminCouponsTab, AdminStaffTab } from '../components/admin/AdminOperationsTab';
import AdminSettingsTab from '../components/admin/AdminSettingsTab';

const TABS = [
  { key: 'overview', label: 'Overview' },
  { key: 'movies', label: 'Movies' },
  { key: 'screens', label: 'Screens & Seating' },
  { key: 'shows', label: 'Showtimes' },
  { key: 'bookings', label: 'Bookings & Refunds' },
  { key: 'coupons', label: 'Coupons' },
  { key: 'staff', label: 'Staff & Permissions' },
  { key: 'settings', label: 'Branding & GST Policy' },
];

export default function AdminDashboardPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState('overview');
  const [dashboard, setDashboard] = useState(null);
  const [theatre, setTheatre] = useState(null);
  const [movies, setMovies] = useState([]);
  const [screens, setScreens] = useState([]);
  const [shows, setShows] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [coupons, setCoupons] = useState([]);
  const [staff, setStaff] = useState([]);
  const [notice, setNotice] = useState({ msg: '', isError: false });
  const [loading, setLoading] = useState(true);

  const notify = (msg, isError = false) => setNotice({ msg, isError });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [dRes, tRes, mRes, scRes, shRes] = await Promise.all([
        api.get('/admin/dashboard'),
        api.get('/admin/theatre'),
        api.get('/admin/movies'),
        api.get('/admin/screens'),
        api.get('/admin/shows'),
      ]);
      setDashboard(dRes.data);
      setTheatre(tRes.data);
      setMovies(mRes.data);
      setScreens(scRes.data);
      setShows(shRes.data);

      // Load optional permission-gated tabs safely
      api.get('/admin/bookings').then((r) => setBookings(r.data)).catch(() => {});
      api.get('/admin/coupons').then((r) => setCoupons(r.data)).catch(() => {});
      api.get('/admin/staff').then((r) => setStaff(r.data)).catch(() => {});
    } catch (err) {
      notify(getErrorMessage(err), true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  if (loading && !theatre) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-16 text-center space-y-4">
        <p className="text-slate-400">Loading Theatre Admin Console...</p>
        {user?.role === 'super_admin' && (
          <Link to="/platform-setup" className="btn-brand inline-block text-sm">
            Select or Onboard a Theatre in Platform Setup
          </Link>
        )}
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-widest text-amberwave-400 font-semibold flex items-center gap-1.5">
            <Building2 className="h-3.5 w-3.5" /> {theatre?.name || 'Theatre Admin'} • {theatre?.city}
          </p>
          <h1 className="text-2xl font-bold text-white mt-0.5 flex items-center gap-2">
            <BarChart3 className="h-6 w-6 text-crimson-400" /> Theatre Management Console
          </h1>
        </div>
        <div className="flex gap-2">
          <Link to="/scanner" className="px-4 py-2 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs font-semibold">
            Open QR Scanner
          </Link>
        </div>
      </div>

      {notice.msg && (
        <div
          className={`flex items-center gap-2 rounded-xl p-3 text-xs border ${
            notice.isError
              ? 'bg-rose-500/10 border-rose-500/30 text-rose-300'
              : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
          }`}
        >
          {notice.isError ? <AlertCircle className="h-4 w-4 shrink-0" /> : <CheckCircle2 className="h-4 w-4 shrink-0" />}
          <span>{notice.msg}</span>
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex gap-2 overflow-x-auto pb-2 border-b border-white/10">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`px-4 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition ${
              tab === t.key ? 'btn-brand' : 'bg-obsidian-900 text-slate-300 border border-white/10 hover:text-white'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'overview' && dashboard && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { label: 'Gross Revenue', value: `₹${dashboard.kpis.total_revenue.toFixed(2)}` },
              { label: 'Confirmed Bookings', value: dashboard.kpis.confirmed_bookings },
              { label: 'Tickets Sold', value: dashboard.kpis.tickets_sold },
              { label: 'GST Collected', value: `₹${dashboard.kpis.total_gst_collected.toFixed(2)}` },
            ].map((kpi) => (
              <div key={kpi.label} className="glass-panel p-5">
                <p className="text-xs text-slate-400">{kpi.label}</p>
                <p className="text-2xl font-extrabold text-white mt-1">{kpi.value}</p>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="glass-panel p-6 space-y-3">
              <h3 className="font-bold text-white">Upcoming Scheduled Shows</h3>
              <div className="space-y-2.5">
                {dashboard.upcoming_shows.map((s) => (
                  <div key={s.id} className="p-3 rounded-xl bg-obsidian-800/80 border border-white/10 flex justify-between items-center text-xs">
                    <div>
                      <p className="font-bold text-white">{s.movie_title}</p>
                      <p className="text-slate-400">{s.screen_name} ({s.format}) • {new Date(s.start_time).toLocaleString('en-IN')}</p>
                    </div>
                    <span className="font-semibold text-amberwave-400">{s.booked_seats}/{s.total_seats}</span>
                  </div>
                ))}
                {dashboard.upcoming_shows.length === 0 && <p className="text-xs text-slate-500">No upcoming shows scheduled.</p>}
              </div>
            </div>

            <div className="glass-panel p-6 space-y-3">
              <h3 className="font-bold text-white">Recent Bookings</h3>
              <div className="space-y-2.5">
                {dashboard.recent_bookings.map((b) => (
                  <div key={b.id} className="p-3 rounded-xl bg-obsidian-800/80 border border-white/10 flex justify-between items-center text-xs">
                    <div>
                      <p className="font-mono text-amberwave-400">{b.booking_code} • {b.customer_name}</p>
                      <p className="text-slate-400">{b.movie_title} • Seats: {(b.seat_codes || []).join(', ')}</p>
                    </div>
                    <div className="text-right">
                      <p className="font-bold text-white">₹{b.total_amount.toFixed(2)}</p>
                      <p className="uppercase text-[10px] text-slate-400">{b.status}</p>
                    </div>
                  </div>
                ))}
                {dashboard.recent_bookings.length === 0 && <p className="text-xs text-slate-500">No bookings yet.</p>}
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === 'movies' && <AdminMoviesTab movies={movies} onRefresh={loadAll} onNotice={notify} />}
      {tab === 'screens' && <SeatLayoutDesigner screens={screens} onRefresh={loadAll} onNotice={notify} />}
      {tab === 'shows' && <AdminShowsTab shows={shows} movies={movies} screens={screens} onRefresh={loadAll} onNotice={notify} />}
      {tab === 'bookings' && <AdminBookingsTab bookings={bookings} onRefresh={loadAll} onNotice={notify} />}
      {tab === 'coupons' && <AdminCouponsTab coupons={coupons} onRefresh={loadAll} onNotice={notify} />}
      {tab === 'staff' && <AdminStaffTab staffList={staff} onRefresh={loadAll} onNotice={notify} />}
      {tab === 'settings' && <AdminSettingsTab theatre={theatre} onRefresh={loadAll} onNotice={notify} />}
    </div>
  );
}
