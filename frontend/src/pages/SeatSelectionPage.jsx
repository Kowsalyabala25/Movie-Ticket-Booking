import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Armchair, ArrowRight, AlertCircle, RefreshCw } from 'lucide-react';
import api, { getErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

const CATEGORY_ORDER = ['vip', 'recliner', 'premium', 'regular'];
const CATEGORY_STYLES = {
  vip: 'border-amberwave-400/70 text-amberwave-300',
  recliner: 'border-purple-400/70 text-purple-300',
  premium: 'border-sky-400/70 text-sky-300',
  regular: 'border-emerald-400/70 text-emerald-300',
};

export default function SeatSelectionPage() {
  const { showId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [data, setData] = useState(null);
  const [selectedIds, setSelectedIds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [locking, setLocking] = useState(false);
  const [error, setError] = useState('');

  const loadSeats = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get(`/public/shows/${showId}/seats`);
      setData(res.data);
      // Deselect any seat that became unavailable
      setSelectedIds((prev) =>
        prev.filter((id) => {
          const s = res.data.seats.find((x) => x.id === id);
          return s && (s.status === 'available' || s.locked_by_me);
        })
      );
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSeats();
  }, [showId]);

  const groupedByCategoryAndRow = useMemo(() => {
    if (!data?.seats) return [];
    const byCat = {};
    for (const seat of data.seats) {
      if (!byCat[seat.category]) byCat[seat.category] = {};
      if (!byCat[seat.category][seat.row_label]) byCat[seat.category][seat.row_label] = [];
      byCat[seat.category][seat.row_label].push(seat);
    }
    const result = [];
    for (const cat of CATEGORY_ORDER) {
      if (!byCat[cat]) continue;
      const rows = Object.keys(byCat[cat])
        .sort()
        .map((rowLabel) => ({
          rowLabel,
          seats: byCat[cat][rowLabel].sort((a, b) => a.col_number - b.col_number),
        }));
      const price = data.categories?.[cat] ?? rows[0]?.seats.find((s) => !s.is_aisle)?.price ?? 0;
      result.push({ category: cat, price, rows });
    }
    return result;
  }, [data]);

  const selectedSeats = useMemo(
    () => (data?.seats || []).filter((s) => selectedIds.includes(s.id)),
    [data, selectedIds]
  );

  const subtotal = useMemo(
    () => selectedSeats.reduce((acc, s) => acc + Number(s.price), 0),
    [selectedSeats]
  );

  const toggleSeat = (seat) => {
    if (seat.is_aisle) return;
    if (seat.status === 'booked' || (seat.status === 'locked' && !seat.locked_by_me)) return;
    setError('');
    setSelectedIds((prev) => {
      if (prev.includes(seat.id)) return prev.filter((id) => id !== seat.id);
      if (prev.length >= 10) {
        setError('Maximum 10 seats can be booked per transaction.');
        return prev;
      }
      return [...prev, seat.id];
    });
  };

  const handleProceed = async () => {
    if (!user) {
      navigate(`/auth?redirect=/shows/${showId}/seats`);
      return;
    }
    if (selectedIds.length === 0) return;

    setLocking(true);
    setError('');
    try {
      const { data: lockData } = await api.post(`/bookings/shows/${showId}/lock-seats`, {
        seat_ids: selectedIds,
      });
      const checkoutPayload = {
        showId,
        lockToken: lockData.lock_token,
        seatIds: lockData.seat_ids,
        seatCodes: lockData.seat_codes,
        expiresAt: lockData.expires_at,
        movie: data.movie,
        theatre: data.theatre,
        screen: data.screen,
        show: data.show,
      };
      sessionStorage.setItem('cw_checkout_lock', JSON.stringify(checkoutPayload));
      navigate('/checkout', { state: checkoutPayload });
    } catch (err) {
      setError(getErrorMessage(err));
      await loadSeats();
    } finally {
      setLocking(false);
    }
  };

  if (loading) {
    return <div className="max-w-6xl mx-auto px-4 py-16 text-center text-slate-400">Loading seating layout...</div>;
  }

  if (!data) {
    return <div className="max-w-6xl mx-auto px-4 py-16 text-center text-rose-400">{error || 'Show unavailable.'}</div>;
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 pb-32 space-y-6">
      {/* Header Summary */}
      <div className="glass-panel p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-white">{data.movie?.title}</h1>
          <p className="text-xs text-slate-300 mt-1">
            {data.theatre?.name} • {data.screen?.name} ({data.show?.format}) •{' '}
            {new Date(data.show?.start_time).toLocaleString('en-IN', {
              day: 'numeric',
              month: 'short',
              hour: '2-digit',
              minute: '2-digit',
              hour12: true,
            })}
          </p>
        </div>
        <button
          onClick={loadSeats}
          className="inline-flex items-center gap-1.5 text-xs px-3 py-2 rounded-xl bg-obsidian-800 border border-white/10 text-slate-300 hover:text-white self-start sm:self-auto"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh Availability
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl bg-rose-500/10 border border-rose-500/30 p-3 text-xs text-rose-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Legend */}
      <div className="flex flex-wrap items-center justify-center gap-6 text-xs text-slate-300">
        <div className="flex items-center gap-2">
          <span className="h-5 w-5 rounded border border-emerald-400/70 bg-obsidian-900" /> Available
        </div>
        <div className="flex items-center gap-2">
          <span className="h-5 w-5 rounded bg-crimson-500 border border-crimson-400" /> Selected
        </div>
        <div className="flex items-center gap-2">
          <span className="h-5 w-5 rounded bg-amberwave-500/40 border border-amberwave-400/60" /> Held by another user
        </div>
        <div className="flex items-center gap-2">
          <span className="h-5 w-5 rounded bg-slate-700/60 border border-slate-600/40" /> Sold
        </div>
      </div>

      {/* Screen Curve */}
      <div className="glass-panel p-6 sm:p-8 overflow-x-auto">
        <div className="min-w-[540px] space-y-8">
          <div className="max-w-lg mx-auto text-center space-y-1.5">
            <div className="h-2.5 rounded-t-full bg-gradient-to-r from-transparent via-sky-400 to-transparent opacity-80 shadow-[0_-6px_24px_rgba(56,189,248,0.5)]" />
            <p className="text-[11px] uppercase tracking-[0.3em] text-slate-400">Screen This Way</p>
          </div>

          <div className="space-y-6">
            {groupedByCategoryAndRow.map((group) => (
              <div key={group.category} className="space-y-2.5">
                <div className="flex items-center gap-2 border-b border-white/10 pb-1.5">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-200">{group.category}</span>
                  <span className="text-xs font-semibold text-amberwave-400">₹{group.price}</span>
                </div>
                <div className="space-y-2">
                  {group.rows.map((row) => (
                    <div key={row.rowLabel} className="flex items-center justify-center gap-2">
                      <span className="w-6 text-xs font-mono text-slate-400 text-right">{row.rowLabel}</span>
                      <div className="flex items-center gap-1.5">
                        {row.seats.map((seat) => {
                          if (seat.is_aisle) {
                            return <div key={seat.id} className="w-6 h-7" />;
                          }
                          const isSelected = selectedIds.includes(seat.id);
                          const isBooked = seat.status === 'booked';
                          const isHeldOther = seat.status === 'locked' && !seat.locked_by_me;

                          let seatClass = `bg-obsidian-900 hover:bg-white/10 ${CATEGORY_STYLES[seat.category] || CATEGORY_STYLES.regular}`;
                          if (isSelected) {
                            seatClass = 'bg-crimson-500 border-crimson-400 text-white shadow-lg shadow-crimson-500/30';
                          } else if (isBooked) {
                            seatClass = 'bg-slate-800/80 border-slate-700 text-slate-600 cursor-not-allowed';
                          } else if (isHeldOther) {
                            seatClass = 'bg-amberwave-500/25 border-amberwave-400/50 text-amberwave-300 cursor-not-allowed';
                          }

                          return (
                            <button
                              key={seat.id}
                              type="button"
                              disabled={isBooked || isHeldOther}
                              onClick={() => toggleSeat(seat)}
                              title={`${seat.seat_code} (${seat.category.toUpperCase()} - ₹${seat.price})`}
                              className={`w-8 h-8 rounded-lg border text-[10px] font-semibold flex items-center justify-center transition ${seatClass}`}
                            >
                              {seat.seat_code.startsWith(seat.row_label) ? seat.seat_code.slice(seat.row_label.length) : seat.seat_code}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bottom Sticky Checkout Bar */}
      {selectedSeats.length > 0 && (
        <div className="fixed bottom-0 inset-x-0 z-30 bg-obsidian-900/95 backdrop-blur-xl border-t border-white/15 px-4 py-4">
          <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-xl bg-crimson-500/20 border border-crimson-500/40 flex items-center justify-center">
                <Armchair className="h-5 w-5 text-crimson-400" />
              </div>
              <div>
                <p className="text-sm font-bold text-white">
                  {selectedSeats.length} {selectedSeats.length === 1 ? 'Seat' : 'Seats'}:{' '}
                  <span className="text-amberwave-400">{selectedSeats.map((s) => s.seat_code).join(', ')}</span>
                </p>
                <p className="text-xs text-slate-400">Ticket Subtotal: ₹{subtotal.toFixed(2)} (+ taxes & convenience fee)</p>
              </div>
            </div>
            <button onClick={handleProceed} disabled={locking} className="btn-brand flex items-center gap-2 w-full sm:w-auto justify-center">
              {locking ? 'Locking Seats...' : 'Lock Seats & Proceed'}
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
