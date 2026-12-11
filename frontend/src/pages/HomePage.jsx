import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Calendar, Clock, Film, MapPin, Search, Sparkles, Building2 } from 'lucide-react';
import api from '../api/client';
import { useTenant } from '../context/TenantContext';

export default function HomePage() {
  const { theatre, cityFilter, resolveTheatre } = useTenant();
  const [movies, setMovies] = useState([]);
  const [theatres, setTheatres] = useState([]);
  const [statusTab, setStatusTab] = useState('running');
  const [searchQuery, setSearchQuery] = useState('');
  const [languageFilter, setLanguageFilter] = useState('');
  const [genreFilter, setGenreFilter] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      try {
        const [mRes, tRes] = await Promise.all([
          api.get('/public/movies', {
            params: {
              status: statusTab,
              city: cityFilter || undefined,
              theatre_slug: theatre?.slug || undefined,
              q: searchQuery || undefined,
              language: languageFilter || undefined,
              genre: genreFilter || undefined,
            },
          }),
          api.get('/public/theatres', {
            params: { city: cityFilter || undefined },
          }),
        ]);
        if (active) {
          setMovies(mRes.data);
          setTheatres(tRes.data);
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [statusTab, cityFilter, theatre?.slug, searchQuery, languageFilter, genreFilter]);

  const languages = useMemo(() => [...new Set(movies.map((m) => m.language))], [movies]);
  const genres = useMemo(() => [...new Set(movies.flatMap((m) => m.genres || []))], [movies]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-10">
      {/* Hero Banner */}
      <section className="relative overflow-hidden rounded-3xl border border-white/10 bg-gradient-to-br from-obsidian-900 via-obsidian-950 to-crimson-600/20 p-7 sm:p-12">
        {theatre?.banner_url && (
          <img
            src={theatre.banner_url}
            alt={theatre.name}
            className="absolute inset-0 w-full h-full object-cover opacity-20 pointer-events-none"
          />
        )}
        <div className="relative z-10 max-w-2xl space-y-4">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/5 border border-white/10 text-xs font-medium text-amberwave-400">
            <Sparkles className="h-3.5 w-3.5" />
            {theatre ? `${theatre.name} • ${theatre.city}` : 'Book Movies Across Partner Indian Theatres'}
          </div>
          <h1 className="text-3xl sm:text-5xl font-extrabold text-white leading-tight">
            {theatre ? `Experience Cinema at ${theatre.name}` : 'Reserve Your Best Seat in Seconds.'}
          </h1>
          <p className="text-slate-300 text-sm sm:text-base">
            Real-time seat availability, instant UPI/Card payments via Razorpay, GST-compliant PDF tax invoices, and contactless QR gate entry.
          </p>

          <div className="pt-2 flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="h-4 w-4 text-slate-400 absolute left-4 top-3.5" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search movies by title or synopsis..."
                className="w-full bg-obsidian-900/90 border border-white/15 rounded-xl pl-11 pr-4 py-3 text-sm text-white placeholder-slate-400 focus:outline-none focus:border-crimson-500"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Partner Theatres Strip (only in marketplace mode) */}
      {!theatre && theatres.length > 0 && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <Building2 className="h-5 w-5 text-amberwave-400" /> Partner Theatres
            </h2>
          </div>
          <div className="flex gap-3 overflow-x-auto pb-2">
            {theatres.map((t) => (
              <button
                key={t.id}
                onClick={() => resolveTheatre(t.slug)}
                className="shrink-0 glass-panel px-4 py-3 flex items-center gap-3 hover:border-white/25 transition text-left"
              >
                {t.logo_url ? (
                  <img src={t.logo_url} alt={t.name} className="h-10 w-10 rounded-lg object-cover" />
                ) : (
                  <div className="h-10 w-10 rounded-lg flex items-center justify-center font-bold text-white" style={{ backgroundColor: t.primary_color }}>
                    {t.name[0]}
                  </div>
                )}
                <div>
                  <p className="text-sm font-semibold text-white">{t.name}</p>
                  <p className="text-xs text-slate-400 flex items-center gap-1">
                    <MapPin className="h-3 w-3" /> {t.city}
                  </p>
                </div>
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Filter Bar & Tabs */}
      <section className="space-y-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-white/10 pb-4">
          <div className="flex items-center gap-2">
            {[
              { key: 'running', label: 'Now Showing' },
              { key: 'upcoming', label: 'Upcoming Releases' },
            ].map((tab) => (
              <button
                key={tab.key}
                onClick={() => setStatusTab(tab.key)}
                className={`px-4 py-2 rounded-xl text-sm font-semibold transition ${
                  statusTab === tab.key
                    ? 'btn-brand'
                    : 'bg-obsidian-900 text-slate-300 border border-white/10 hover:text-white'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap gap-2">
            <select
              value={languageFilter}
              onChange={(e) => setLanguageFilter(e.target.value)}
              className="bg-obsidian-900 border border-white/10 rounded-xl px-3 py-2 text-xs text-slate-200 focus:outline-none"
            >
              <option value="">All Languages</option>
              {languages.map((l) => (
                <option key={l} value={l}>{l}</option>
              ))}
            </select>

            <select
              value={genreFilter}
              onChange={(e) => setGenreFilter(e.target.value)}
              className="bg-obsidian-900 border border-white/10 rounded-xl px-3 py-2 text-xs text-slate-200 focus:outline-none"
            >
              <option value="">All Genres</option>
              {genres.map((g) => (
                <option key={g} value={g}>{g}</option>
              ))}
            </select>
          </div>
        </div>

        {/* Movies Grid */}
        {loading ? (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-6">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-96 rounded-2xl bg-obsidian-900 animate-pulse border border-white/5" />
            ))}
          </div>
        ) : movies.length === 0 ? (
          <div className="glass-panel p-12 text-center space-y-3">
            <Film className="h-10 w-10 text-slate-500 mx-auto" />
            <h3 className="text-lg font-semibold text-white">No movies listed yet</h3>
            <p className="text-sm text-slate-400 max-w-md mx-auto">
              Theatre administrators can onboard a cinema property, configure screens & seating layouts, and publish live movie showtimes.
            </p>
            <div className="pt-2 flex justify-center gap-3">
              <Link to="/platform-setup" className="btn-brand text-sm">
                Platform Setup / Onboard Theatre
              </Link>
              <Link to="/admin" className="px-4 py-2.5 rounded-xl border border-white/15 text-sm text-white hover:bg-white/5">
                Theatre Admin Login
              </Link>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-5">
            {movies.map((m) => (
              <Link
                key={m.id}
                to={`/movies/${m.id}`}
                className="group glass-panel overflow-hidden flex flex-col hover:border-crimson-500/50 transition-all duration-200 hover:-translate-y-1"
              >
                <div className="relative aspect-[2/3] bg-obsidian-800 overflow-hidden">
                  <img
                    src={m.poster_url}
                    alt={m.title}
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                  />
                  <div className="absolute top-2.5 left-2.5 px-2 py-0.5 rounded-md bg-black/75 backdrop-blur text-[11px] font-bold text-amberwave-400 border border-white/10">
                    {m.certificate}
                  </div>
                  <div className="absolute bottom-0 inset-x-0 bg-gradient-to-t from-black via-black/60 to-transparent p-3">
                    <span className="text-[11px] uppercase tracking-wider font-semibold text-slate-200">
                      {m.language}
                    </span>
                  </div>
                </div>
                <div className="p-4 flex-1 flex flex-col justify-between space-y-2">
                  <div>
                    <h3 className="font-bold text-white text-base line-clamp-1 group-hover:text-crimson-400 transition">
                      {m.title}
                    </h3>
                    <p className="text-xs text-slate-400 line-clamp-1 mt-0.5">
                      {(m.genres || []).join(' • ')}
                    </p>
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-slate-400 pt-2 border-t border-white/5">
                    <span className="flex items-center gap-1">
                      <Clock className="h-3 w-3" /> {m.duration_minutes}m
                    </span>
                    <span className="flex items-center gap-1">
                      <Calendar className="h-3 w-3" /> {m.release_date}
                    </span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
