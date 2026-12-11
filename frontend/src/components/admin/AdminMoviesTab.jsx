import React, { useState } from 'react';
import { Film, Trash2, Edit3 } from 'lucide-react';
import api, { getErrorMessage } from '../../api/client';

const EMPTY = {
  title: '',
  description: '',
  poster_url: '',
  banner_url: '',
  trailer_url: '',
  duration_minutes: 135,
  language: 'Hindi',
  genres_text: 'Action, Thriller',
  certificate: 'UA',
  release_date: new Date().toISOString().slice(0, 10),
  cast_text: '',
  status: 'running',
};

export default function AdminMoviesTab({ movies, onRefresh, onNotice }) {
  const [form, setForm] = useState(EMPTY);
  const [editId, setEditId] = useState(null);
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        title: form.title,
        description: form.description,
        poster_url: form.poster_url,
        banner_url: form.banner_url || null,
        trailer_url: form.trailer_url || null,
        duration_minutes: Number(form.duration_minutes),
        language: form.language,
        genres: form.genres_text.split(',').map((g) => g.trim()).filter(Boolean),
        certificate: form.certificate,
        release_date: form.release_date,
        cast_crew: form.cast_text
          ? form.cast_text.split(',').map((n) => ({ name: n.trim(), role: 'Cast' })).filter((x) => x.name)
          : [],
        status: form.status,
      };
      if (editId) {
        await api.put(`/admin/movies/${editId}`, payload);
        onNotice('Movie updated.');
      } else {
        await api.post('/admin/movies', payload);
        onNotice('Movie added.');
      }
      setEditId(null);
      setForm(EMPTY);
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    } finally {
      setSaving(false);
    }
  };

  const handleEdit = (m) => {
    setEditId(m.id);
    setForm({
      title: m.title,
      description: m.description,
      poster_url: m.poster_url,
      banner_url: m.banner_url || '',
      trailer_url: m.trailer_url || '',
      duration_minutes: m.duration_minutes,
      language: m.language,
      genres_text: (m.genres || []).join(', '),
      certificate: m.certificate,
      release_date: m.release_date,
      cast_text: (m.cast_crew || []).map((c) => c.name).join(', '),
      status: m.status,
    });
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Remove/Archive this movie?')) return;
    try {
      await api.delete(`/admin/movies/${id}`);
      onNotice('Movie removed/archived.');
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <form onSubmit={handleSubmit} className="glass-panel p-6 space-y-3 h-fit">
        <h3 className="font-bold text-white text-lg flex items-center gap-2">
          <Film className="h-5 w-5 text-crimson-400" /> {editId ? 'Edit Movie' : 'Add Movie'}
        </h3>
        <input required placeholder="Movie Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="input-dark" />
        <textarea required rows={3} placeholder="Synopsis / Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="input-dark" />
        <input required placeholder="Poster Image URL" value={form.poster_url} onChange={(e) => setForm({ ...form, poster_url: e.target.value })} className="input-dark" />
        <input placeholder="Banner Image URL (optional)" value={form.banner_url} onChange={(e) => setForm({ ...form, banner_url: e.target.value })} className="input-dark" />
        <input placeholder="YouTube Trailer URL (optional)" value={form.trailer_url} onChange={(e) => setForm({ ...form, trailer_url: e.target.value })} className="input-dark" />
        <div className="grid grid-cols-2 gap-2">
          <input required type="number" min={20} placeholder="Duration (mins)" value={form.duration_minutes} onChange={(e) => setForm({ ...form, duration_minutes: e.target.value })} className="input-dark" />
          <input required placeholder="Language" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })} className="input-dark" />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <select value={form.certificate} onChange={(e) => setForm({ ...form, certificate: e.target.value })} className="input-dark">
            {['U', 'UA', 'A', 'S'].map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })} className="input-dark">
            <option value="running">Now Running</option>
            <option value="upcoming">Upcoming</option>
            <option value="archived">Archived</option>
          </select>
        </div>
        <input required placeholder="Genres (comma separated)" value={form.genres_text} onChange={(e) => setForm({ ...form, genres_text: e.target.value })} className="input-dark" />
        <input placeholder="Cast Names (comma separated)" value={form.cast_text} onChange={(e) => setForm({ ...form, cast_text: e.target.value })} className="input-dark" />
        <input required type="date" value={form.release_date} onChange={(e) => setForm({ ...form, release_date: e.target.value })} className="input-dark" />
        <div className="flex gap-2">
          <button type="submit" disabled={saving} className="flex-1 btn-brand text-sm">
            {saving ? 'Saving...' : editId ? 'Update Movie' : 'Publish Movie'}
          </button>
          {editId && (
            <button type="button" onClick={() => { setEditId(null); setForm(EMPTY); }} className="px-3 py-2 rounded-xl bg-white/10 text-xs text-white">
              Cancel
            </button>
          )}
        </div>
      </form>

      <div className="lg:col-span-2 space-y-3">
        {movies.map((m) => (
          <div key={m.id} className="glass-panel p-4 flex items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <img src={m.poster_url} alt={m.title} className="w-12 rounded-lg aspect-[2/3] object-cover" />
              <div>
                <h4 className="font-bold text-white">{m.title}</h4>
                <p className="text-xs text-slate-400">
                  {m.language} • {m.certificate} • {m.duration_minutes}m • <span className="uppercase text-amberwave-400">{m.status}</span>
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button onClick={() => handleEdit(m)} className="p-2 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300">
                <Edit3 className="h-4 w-4" />
              </button>
              <button onClick={() => handleDelete(m.id)} className="p-2 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 text-rose-400">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </div>
        ))}
        {movies.length === 0 && <div className="glass-panel p-8 text-center text-sm text-slate-400">No movies added yet.</div>}
      </div>
    </div>
  );
}
