import React, { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Calendar, Clock, MapPin, Play, Ticket, X } from 'lucide-react';
import api from '../api/client';

function getYoutubeEmbedUrl(url) {
  if (!url) return null;
  const match = url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/)([A-Za-z0-9_-]{11})/);
  return match ? `https://www.youtube.com/embed/${match[1]}?autoplay=1` : url;
}

export default function MovieDetailPage() {
  const { movieId } = useParams();
  const [movie, setMovie] = useState(null);
  const [theatre, setTheatre] = useState(null);
  const [shows, setShows] = useState([]);
  const [selectedDate, setSelectedDate] = useState('');
  const [showTrailer, setShowTrailer] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [mRes, sRes] = await Promise.all([
          api.get(`/public/movies/${movieId}`),
          api.get('/public/shows', { params: { movie_id: movieId } }),
        ]);
        setMovie(mRes.data.movie);
        setTheatre(mRes.data.theatre);
        setShows(sRes.data);
        if (sRes.data.length > 0) {
          setSelectedDate(sRes.data[0].show_date);
        }
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [movieId]);

  const availableDates = useMemo(() => [...new Set(shows.map((s) => s.show_date))], [shows]);
  const filteredShows = useMemo(
    () => (selectedDate ? shows.filter((s) => s.show_date === selectedDate) : shows),
    [shows, selectedDate]
  );

  if (loading) {
    return <div className="max-w-6xl mx-auto px-4 py-16 text-center text-slate-400">Loading movie details...</div>;
  }

  if (!movie) {
    return <div className="max-w-6xl mx-auto px-4 py-16 text-center text-rose-400">Movie not found.</div>;
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-10">
      {/* Movie Header Banner */}
      <div className="relative rounded-3xl overflow-hidden border border-white/10 bg-obsidian-900 p-6 sm:p-10">
        {movie.banner_url && (
          <img src={movie.banner_url} alt={movie.title} className="absolute inset-0 w-full h-full object-cover opacity-20" />
        )}
        <div className="relative z-10 flex flex-col md:flex-row gap-8 items-start">
          <img
            src={movie.poster_url}
            alt={movie.title}
            className="w-48 sm:w-56 aspect-[2/3] rounded-2xl object-cover border border-white/15 shadow-2xl shrink-0"
          />
          <div className="space-y-4 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-md bg-amberwave-500/20 text-amberwave-400 text-xs font-bold border border-amberwave-500/30">
                {movie.certificate}
              </span>
              <span className="px-2.5 py-0.5 rounded-md bg-white/10 text-slate-200 text-xs font-medium">
                {movie.language}
              </span>
              {(movie.genres || []).map((g) => (
                <span key={g} className="px-2.5 py-0.5 rounded-md bg-white/5 text-slate-300 text-xs">
                  {g}
                </span>
              ))}
            </div>

            <h1 className="text-3xl sm:text-4xl font-extrabold text-white">{movie.title}</h1>
            <p className="text-slate-300 text-sm leading-relaxed max-w-2xl">{movie.description}</p>

            <div className="flex flex-wrap items-center gap-5 text-xs text-slate-300">
              <span className="flex items-center gap-1.5"><Clock className="h-4 w-4 text-crimson-400" /> {movie.duration_minutes} mins</span>
              <span className="flex items-center gap-1.5"><Calendar className="h-4 w-4 text-crimson-400" /> Release: {movie.release_date}</span>
              {theatre && (
                <span className="flex items-center gap-1.5"><MapPin className="h-4 w-4 text-crimson-400" /> {theatre.name}, {theatre.city}</span>
              )}
            </div>

            {movie.trailer_url && (
              <button
                onClick={() => setShowTrailer(true)}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white/10 hover:bg-white/15 text-white text-sm font-semibold border border-white/15 transition"
              >
                <Play className="h-4 w-4 fill-white" /> Watch Trailer
              </button>
            )}

            {movie.cast_crew?.length > 0 && (
              <div className="pt-2">
                <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Cast & Crew</p>
                <div className="flex flex-wrap gap-2">
                  {movie.cast_crew.map((person, idx) => (
                    <div key={idx} className="px-3 py-1.5 rounded-xl bg-obsidian-950/70 border border-white/10 text-xs">
                      <span className="text-white font-medium">{person.name}</span>
                      {person.role && <span className="text-slate-400"> • {person.role}</span>}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Showtimes Selection */}
      <section className="space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <h2 className="text-2xl font-bold text-white">Select Date & Showtime</h2>
          {availableDates.length > 0 && (
            <div className="flex gap-2 overflow-x-auto pb-1">
              {availableDates.map((d) => (
                <button
                  key={d}
                  onClick={() => setSelectedDate(d)}
                  className={`px-4 py-2 rounded-xl text-xs font-semibold whitespace-nowrap border transition ${
                    selectedDate === d
                      ? 'btn-brand border-transparent'
                      : 'bg-obsidian-900 border-white/10 text-slate-300 hover:border-white/25'
                  }`}
                >
                  {new Date(d + 'T00:00:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })}
                </button>
              ))}
            </div>
          )}
        </div>

        {filteredShows.length === 0 ? (
          <div className="glass-panel p-8 text-center text-slate-400 text-sm">
            No scheduled showtimes available for this movie yet.
          </div>
        ) : (
          <div className="glass-panel p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div>
                <h3 className="font-bold text-white text-lg">{filteredShows[0].theatre_name}</h3>
                <p className="text-xs text-slate-400">{filteredShows[0].theatre_city}</p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {filteredShows.map((s) => {
                const timeStr = new Date(s.start_time).toLocaleTimeString('en-IN', {
                  hour: '2-digit',
                  minute: '2-digit',
                  hour12: true,
                });
                const prices = Object.values(s.category_prices || {});
                const minPrice = prices.length ? Math.min(...prices) : null;
                return (
                  <Link
                    key={s.id}
                    to={`/shows/${s.id}/seats`}
                    className="flex items-center justify-between p-4 rounded-xl bg-obsidian-800/80 border border-white/10 hover:border-emerald-500/60 hover:bg-obsidian-800 transition group"
                  >
                    <div>
                      <p className="text-base font-bold text-emerald-400 group-hover:text-emerald-300">{timeStr}</p>
                      <p className="text-xs text-slate-300 mt-0.5">{s.screen_name} • {s.format}</p>
                      <p className="text-[11px] text-slate-400 mt-0.5">
                        {s.available_seats} / {s.total_seats} seats available
                      </p>
                    </div>
                    <div className="text-right">
                      {minPrice !== null && (
                        <p className="text-xs font-semibold text-amberwave-400">From ₹{minPrice}</p>
                      )}
                      <span className="inline-flex items-center gap-1 mt-1 text-xs font-semibold text-white">
                        <Ticket className="h-3.5 w-3.5" /> Select
                      </span>
                    </div>
                  </Link>
                );
              })}
            </div>
          </div>
        )}
      </section>

      {/* Trailer Modal */}
      {showTrailer && (
        <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-4xl bg-obsidian-900 rounded-2xl border border-white/15 overflow-hidden">
            <div className="flex items-center justify-between px-4 py-3 border-b border-white/10">
              <span className="text-sm font-semibold text-white">{movie.title} — Official Trailer</span>
              <button onClick={() => setShowTrailer(false)} className="p-1 text-slate-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="aspect-video bg-black">
              <iframe
                src={getYoutubeEmbedUrl(movie.trailer_url)}
                title={`${movie.title} Trailer`}
                className="w-full h-full"
                allowFullScreen
                allow="autoplay; encrypted-media"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
