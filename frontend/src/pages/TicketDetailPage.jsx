import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { QRCodeSVG } from 'qrcode.react';
import { Download, Ban, CheckCircle2, AlertCircle, MapPin, Ticket } from 'lucide-react';
import api, { getErrorMessage } from '../api/client';

export default function TicketDetailPage() {
  const { bookingId } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get(`/bookings/${bookingId}`);
      setData(res.data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [bookingId]);

  const handleDownloadPdf = async () => {
    setDownloading(true);
    try {
      const response = await api.get(`/bookings/${bookingId}/ticket-pdf`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${data.booking.booking_code}-ticket.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setDownloading(false);
    }
  };

  const handleCancel = async () => {
    if (!window.confirm('Are you sure you want to cancel this ticket and initiate refund per theatre policy?')) return;
    setCancelling(true);
    setError('');
    try {
      const res = await api.post(`/bookings/${bookingId}/cancel`, {
        reason: 'Customer requested cancellation',
      });
      setMessage(`${res.data.message} Refund initiated: ₹${res.data.refund_amount}`);
      await load();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCancelling(false);
    }
  };

  if (loading) return <div className="max-w-3xl mx-auto px-4 py-16 text-center text-slate-400">Loading ticket...</div>;
  if (!data) return <div className="max-w-3xl mx-auto px-4 py-16 text-center text-rose-400">{error || 'Ticket not found.'}</div>;

  const b = data.booking;

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      {message && (
        <div className="flex items-center gap-2 rounded-xl bg-emerald-500/10 border border-emerald-500/30 p-4 text-xs text-emerald-300">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{message}</span>
        </div>
      )}
      {error && (
        <div className="flex items-center gap-2 rounded-xl bg-rose-500/10 border border-rose-500/30 p-4 text-xs text-rose-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="glass-panel overflow-hidden">
        <div className="bg-gradient-to-r from-obsidian-900 to-crimson-600/20 p-6 border-b border-white/10 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <span className="text-xs font-mono uppercase tracking-widest text-amberwave-400">{b.booking_code}</span>
            <h1 className="text-2xl font-extrabold text-white mt-1">{data.movie_title}</h1>
            <p className="text-xs text-slate-300 mt-0.5">
              {data.certificate} • {data.language} ({data.format})
            </p>
          </div>
          <span
            className={`px-3 py-1 rounded-full text-xs font-bold uppercase self-start ${
              b.status === 'confirmed'
                ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                : 'bg-rose-500/20 text-rose-300 border border-rose-500/40'
            }`}
          >
            {b.status}
          </span>
        </div>

        <div className="p-6 grid grid-cols-1 md:grid-cols-3 gap-6 items-center">
          <div className="md:col-span-2 space-y-3 text-sm">
            <div>
              <p className="text-xs text-slate-400">Theatre & Screen</p>
              <p className="font-semibold text-white">{data.theatre_name} — {data.screen_name}</p>
              <p className="text-xs text-slate-400 flex items-center gap-1 mt-0.5">
                <MapPin className="h-3 w-3" /> {data.theatre_address}
              </p>
            </div>
            <div className="grid grid-cols-2 gap-4 pt-2">
              <div>
                <p className="text-xs text-slate-400">Showtime</p>
                <p className="font-semibold text-white">
                  {new Date(data.show_time).toLocaleString('en-IN', {
                    day: 'numeric',
                    month: 'short',
                    year: 'numeric',
                    hour: '2-digit',
                    minute: '2-digit',
                    hour12: true,
                  })}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-400">Seats ({b.seat_codes.length})</p>
                <p className="font-bold text-amberwave-400 text-base">{b.seat_codes.join(', ')}</p>
              </div>
            </div>
            <div className="pt-2 border-t border-white/10 text-xs text-slate-400 space-y-1">
              <p>Tax Invoice: <span className="text-slate-200 font-mono">{b.invoice_number || 'Pending'}</span></p>
              <p>Total Paid (incl. CGST/SGST): <span className="text-white font-semibold">₹{Number(b.total_amount).toFixed(2)}</span></p>
              {data.theatre_gstin && <p>Theatre GSTIN: <span className="font-mono">{data.theatre_gstin}</span></p>}
              {b.qr_used && (
                <p className="text-amberwave-400 font-semibold">
                  Checked-in at Gate: {new Date(b.qr_used_at).toLocaleString('en-IN')}
                </p>
              )}
            </div>
          </div>

          <div className="flex flex-col items-center justify-center bg-white rounded-2xl p-4 text-center">
            {b.status === 'confirmed' && b.qr_token ? (
              <>
                <QRCodeSVG value={b.qr_token} size={156} level="M" />
                <p className="text-[10px] font-mono text-slate-700 mt-2 break-all">{b.booking_code}</p>
              </>
            ) : (
              <div className="py-10 text-slate-500 text-xs">
                <Ticket className="h-8 w-8 mx-auto mb-2" />
                QR inactive ({b.status})
              </div>
            )}
          </div>
        </div>

        {b.status === 'confirmed' && (
          <div className="px-6 py-4 bg-obsidian-950/60 border-t border-white/10 flex flex-wrap gap-3 justify-between items-center">
            <button onClick={handleDownloadPdf} disabled={downloading} className="btn-brand flex items-center gap-2 text-sm">
              <Download className="h-4 w-4" />
              {downloading ? 'Generating PDF...' : 'Download PDF Ticket & GST Invoice'}
            </button>
            {!b.qr_used && (
              <button
                onClick={handleCancel}
                disabled={cancelling}
                className="px-4 py-2.5 rounded-xl border border-rose-500/40 text-rose-300 hover:bg-rose-500/10 text-xs font-semibold flex items-center gap-1.5"
              >
                <Ban className="h-3.5 w-3.5" />
                {cancelling ? 'Cancelling...' : 'Cancel Booking & Refund'}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
