import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Ticket, User, CheckCircle2 } from 'lucide-react';
import api, { getErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function MyBookingsPage() {
  const { user, refreshProfile } = useAuth();
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [phone, setPhone] = useState(user?.phone || '');
  const [savedMsg, setSavedMsg] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    const load = async () => {
      try {
        const { data } = await api.get('/bookings/my');
        setBookings(data);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const handleProfileSave = async (e) => {
    e.preventDefault();
    setSavedMsg('');
    setError('');
    try {
      await api.patch('/auth/me', { full_name: fullName, phone: phone || null });
      await refreshProfile();
      setSavedMsg('Profile updated.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 grid grid-cols-1 lg:grid-cols-3 gap-8">
      {/* Customer Profile */}
      <div className="glass-panel p-6 space-y-4 h-fit">
        <div className="flex items-center gap-3">
          <div className="h-11 w-11 rounded-xl bg-crimson-500/20 border border-crimson-500/40 flex items-center justify-center">
            <User className="h-5 w-5 text-crimson-400" />
          </div>
          <div>
            <h2 className="font-bold text-white text-lg">My Profile</h2>
            <p className="text-xs text-slate-400">{user?.email}</p>
          </div>
        </div>
        {savedMsg && (
          <p className="text-xs text-emerald-400 flex items-center gap-1">
            <CheckCircle2 className="h-3.5 w-3.5" /> {savedMsg}
          </p>
        )}
        {error && <p className="text-xs text-rose-400">{error}</p>}
        <form onSubmit={handleProfileSave} className="space-y-3">
          <div>
            <label className="text-xs text-slate-300 mb-1 block">Full Name</label>
            <input type="text" required value={fullName} onChange={(e) => setFullName(e.target.value)} className="input-dark" />
          </div>
          <div>
            <label className="text-xs text-slate-300 mb-1 block">Mobile Number</label>
            <input type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} className="input-dark" />
          </div>
          <button type="submit" className="w-full btn-brand text-sm">Save Profile</button>
        </form>
      </div>

      {/* Booking History */}
      <div className="lg:col-span-2 space-y-4">
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Ticket className="h-6 w-6 text-amberwave-400" /> My Booking History
        </h1>

        {loading ? (
          <p className="text-sm text-slate-400">Loading bookings...</p>
        ) : bookings.length === 0 ? (
          <div className="glass-panel p-10 text-center space-y-3">
            <p className="text-slate-300 text-sm">You haven't booked any tickets yet.</p>
            <Link to="/" className="btn-brand inline-block text-sm">Browse Movies</Link>
          </div>
        ) : (
          <div className="space-y-4">
            {bookings.map((item) => {
              const b = item.booking;
              return (
                <Link
                  key={b.id}
                  to={`/tickets/${b.id}`}
                  className="glass-panel p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:border-white/25 transition block"
                >
                  <div className="flex gap-4 items-center">
                    <img src={item.poster_url} alt={item.movie_title} className="w-14 rounded-xl object-cover aspect-[2/3]" />
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-mono text-amberwave-400">{b.booking_code}</span>
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                            b.status === 'confirmed'
                              ? 'bg-emerald-500/20 text-emerald-300'
                              : b.status === 'refunded'
                              ? 'bg-sky-500/20 text-sky-300'
                              : 'bg-rose-500/20 text-rose-300'
                          }`}
                        >
                          {b.status}
                        </span>
                      </div>
                      <h3 className="font-bold text-white text-base mt-0.5">{item.movie_title}</h3>
                      <p className="text-xs text-slate-400">
                        {item.theatre_name} • {item.screen_name} • {new Date(item.show_time).toLocaleString('en-IN')}
                      </p>
                      <p className="text-xs text-slate-200 mt-1">Seats: {b.seat_codes.join(', ')}</p>
                    </div>
                  </div>
                  <div className="text-left sm:text-right">
                    <p className="text-base font-bold text-white">₹{Number(b.total_amount).toFixed(2)}</p>
                    {item.refund_amount != null && (
                      <p className="text-xs text-sky-400">Refund: ₹{item.refund_amount.toFixed(2)}</p>
                    )}
                    <span className="text-xs text-crimson-400 font-semibold mt-1 inline-block">View Ticket &rarr;</span>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
