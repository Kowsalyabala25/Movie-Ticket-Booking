import React, { useState } from 'react';
import { CalendarClock } from 'lucide-react';
import api, { getErrorMessage } from '../../api/client';

export default function AdminShowsTab({ shows, movies, screens, onRefresh, onNotice }) {
  const [form, setForm] = useState({
    movie_id: '',
    screen_id: '',
    start_time: '',
    language: '',
    format: '2D',
    regular: '',
    premium: '',
    recliner: '',
    vip: '',
  });
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const category_prices = {};
      ['regular', 'premium', 'recliner', 'vip'].forEach((k) => {
        if (form[k]) category_prices[k] = Number(form[k]);
      });

      await api.post('/admin/shows', {
        movie_id: form.movie_id,
        screen_id: form.screen_id,
        start_time: new Date(form.start_time).toISOString(),
        language: form.language || null,
        format: form.format,
        category_prices,
      });
      onNotice('Showtime scheduled successfully.');
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    } finally {
      setSaving(false);
    }
  };

  const handleCancelShow = async (showId) => {
    if (!window.confirm('Cancel this showtime?')) return;
    try {
      await api.put(`/admin/shows/${showId}`, { status: 'cancelled' });
      onNotice('Show cancelled.');
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <form onSubmit={handleSubmit} className="glass-panel p-6 space-y-3 h-fit">
        <h3 className="font-bold text-white text-lg flex items-center gap-2">
          <CalendarClock className="h-5 w-5 text-amberwave-400" /> Schedule Showtime
        </h3>
        <select required value={form.movie_id} onChange={(e) => setForm({ ...form, movie_id: e.target.value })} className="input-dark">
          <option value="">Select Movie</option>
          {movies.filter((m) => m.status !== 'archived').map((m) => (
            <option key={m.id} value={m.id}>{m.title} ({m.language})</option>
          ))}
        </select>

        <select required value={form.screen_id} onChange={(e) => setForm({ ...form, screen_id: e.target.value })} className="input-dark">
          <option value="">Select Screen</option>
          {screens.map((s) => (
            <option key={s.id} value={s.id}>{s.name} ({s.total_seats} seats)</option>
          ))}
        </select>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Show Date & Start Time</label>
          <input
            required
            type="datetime-local"
            value={form.start_time}
            onChange={(e) => setForm({ ...form, start_time: e.target.value })}
            className="input-dark"
          />
        </div>

        <div className="grid grid-cols-2 gap-2">
          <input placeholder="Language override" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })} className="input-dark" />
          <select value={form.format} onChange={(e) => setForm({ ...form, format: e.target.value })} className="input-dark">
            {['2D', '3D', 'IMAX', '4DX', 'Dolby Atmos'].map((f) => <option key={f} value={f}>{f}</option>)}
          </select>
        </div>

        <p className="text-xs text-slate-400 pt-1">Price Overrides in ₹ (optional, defaults to screen layout)</p>
        <div className="grid grid-cols-2 gap-2">
          <input type="number" placeholder="Regular ₹" value={form.regular} onChange={(e) => setForm({ ...form, regular: e.target.value })} className="input-dark" />
          <input type="number" placeholder="Premium ₹" value={form.premium} onChange={(e) => setForm({ ...form, premium: e.target.value })} className="input-dark" />
          <input type="number" placeholder="Recliner ₹" value={form.recliner} onChange={(e) => setForm({ ...form, recliner: e.target.value })} className="input-dark" />
          <input type="number" placeholder="VIP ₹" value={form.vip} onChange={(e) => setForm({ ...form, vip: e.target.value })} className="input-dark" />
        </div>

        <button type="submit" disabled={saving} className="w-full btn-brand text-sm">
          {saving ? 'Scheduling...' : 'Publish Showtime'}
        </button>
      </form>

      <div className="lg:col-span-2 space-y-3">
        {shows.map((s) => (
          <div key={s.id} className="glass-panel p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h4 className="font-bold text-white">{s.movie_title}</h4>
              <p className="text-xs text-slate-300 mt-0.5">
                {s.screen_name} ({s.format} • {s.language}) —{' '}
                {new Date(s.start_time).toLocaleString('en-IN', {
                  day: 'numeric',
                  month: 'short',
                  hour: '2-digit',
                  minute: '2-digit',
                  hour12: true,
                })}
              </p>
              <p className="text-xs text-slate-400 mt-0.5">
                Occupancy: {s.booked_seats} / {s.total_seats} • Status: <span className="uppercase font-semibold">{s.status}</span>
              </p>
            </div>
            {s.status === 'scheduled' && (
              <button
                onClick={() => handleCancelShow(s.id)}
                className="px-3 py-1.5 rounded-lg border border-rose-500/40 text-rose-300 text-xs hover:bg-rose-500/10 self-start"
              >
                Cancel Show
              </button>
            )}
          </div>
        ))}
        {shows.length === 0 && <div className="glass-panel p-8 text-center text-sm text-slate-400">No shows scheduled yet.</div>}
      </div>
    </div>
  );
}
