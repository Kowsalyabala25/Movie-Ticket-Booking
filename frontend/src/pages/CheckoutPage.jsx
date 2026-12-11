import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Clock, CreditCard, ShieldCheck, Tag } from 'lucide-react';
import api, { getErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function CheckoutPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [checkoutData] = useState(() => {
    if (location.state) return location.state;
    const saved = sessionStorage.getItem('cw_checkout_lock');
    return saved ? JSON.parse(saved) : null;
  });

  const [couponInput, setCouponInput] = useState('');
  const [appliedCoupon, setAppliedCoupon] = useState('');
  const [quote, setQuote] = useState(null);
  const [secondsLeft, setSecondsLeft] = useState(600);
  const [paying, setPaying] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!checkoutData) {
      navigate('/');
      return;
    }
    const fetchQuote = async () => {
      try {
        const { data } = await api.post('/bookings/quote', {
          show_id: checkoutData.showId,
          seat_ids: checkoutData.seatIds,
          coupon_code: appliedCoupon || null,
        });
        setQuote(data);
      } catch (err) {
        setError(getErrorMessage(err));
      }
    };
    fetchQuote();
  }, [checkoutData, appliedCoupon, navigate]);

  useEffect(() => {
    if (!checkoutData?.expiresAt) return;
    const updateTimer = () => {
      const diff = Math.max(0, Math.floor((new Date(checkoutData.expiresAt).getTime() - Date.now()) / 1000));
      setSecondsLeft(diff);
    };
    updateTimer();
    const timer = setInterval(updateTimer, 1000);
    return () => clearInterval(timer);
  }, [checkoutData]);

  const handleApplyCoupon = (e) => {
    e.preventDefault();
    setError('');
    setAppliedCoupon(couponInput.trim().toUpperCase());
  };

  const handlePayWithRazorpay = async () => {
    if (!checkoutData || secondsLeft <= 0) {
      setError('Seat hold has expired. Please select seats again.');
      return;
    }
    if (!window.Razorpay) {
      setError('Razorpay Checkout SDK is still loading or blocked. Please check your internet connection.');
      return;
    }

    setPaying(true);
    setError('');
    try {
      const { data: booking } = await api.post('/bookings', {
        show_id: checkoutData.showId,
        seat_ids: checkoutData.seatIds,
        lock_token: checkoutData.lockToken,
        coupon_code: quote?.coupon_applied ? quote.coupon_code : null,
      });

      const idempotencyKey = `ord-${booking.id}-${Date.now()}`;
      const { data: order } = await api.post('/payments/create-order', {
        booking_id: booking.id,
        idempotency_key: idempotencyKey,
      });

      const options = {
        key: order.razorpay_key_id || import.meta.env.VITE_RAZORPAY_KEY_ID,
        amount: order.amount_paise,
        currency: order.currency,
        name: checkoutData.theatre?.name || 'CineWave',
        description: `${checkoutData.movie?.title} • Seats: ${checkoutData.seatCodes.join(', ')}`,
        order_id: order.razorpay_order_id,
        prefill: {
          name: user?.full_name || '',
          email: user?.email || '',
          contact: user?.phone || '',
        },
        theme: {
          color: checkoutData.theatre?.primary_color || '#e11d48',
        },
        handler: async (response) => {
          try {
            await api.post('/payments/verify', {
              booking_id: booking.id,
              razorpay_order_id: response.razorpay_order_id,
              razorpay_payment_id: response.razorpay_payment_id,
              razorpay_signature: response.razorpay_signature,
            });
            sessionStorage.removeItem('cw_checkout_lock');
            navigate(`/tickets/${booking.id}`);
          } catch (verifyErr) {
            setError(getErrorMessage(verifyErr, 'Payment verification failed.'));
            setPaying(false);
          }
        },
        modal: {
          ondismiss: () => {
            setPaying(false);
          },
        },
      };

      const rzp = new window.Razorpay(options);
      rzp.on('payment.failed', (resp) => {
        setError(resp?.error?.description || 'Payment failed in Razorpay.');
        setPaying(false);
      });
      rzp.open();
    } catch (err) {
      setError(getErrorMessage(err));
      setPaying(false);
    }
  };

  if (!checkoutData) return null;

  const mins = String(Math.floor(secondsLeft / 60)).padStart(2, '0');
  const secs = String(secondsLeft % 60).padStart(2, '0');

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      {/* Lock Timer Banner */}
      <div className="glass-panel p-4 flex items-center justify-between border-amberwave-500/30 bg-amberwave-500/5">
        <div className="flex items-center gap-2 text-sm text-amberwave-300">
          <Clock className="h-4 w-4" />
          <span>{secondsLeft > 0 ? 'Seats locked exclusively for you' : 'Seat hold expired'}</span>
        </div>
        <div className="flex items-center gap-3">
          {secondsLeft <= 0 && (
            <button
              type="button"
              onClick={() => {
                sessionStorage.removeItem('cw_checkout_lock');
                navigate(`/shows/${checkoutData.showId}/seats`);
              }}
              className="text-xs font-semibold text-white underline"
            >
              Re-select Seats
            </button>
          )}
          <span className={`font-mono font-bold text-base ${secondsLeft < 90 ? 'text-rose-400' : 'text-amberwave-400'}`}>
            {mins}:{secs}
          </span>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl bg-rose-500/10 border border-rose-500/30 p-4 text-xs text-rose-300">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-5 gap-6">
        {/* Left Summary & Coupon */}
        <div className="md:col-span-3 space-y-6">
          <div className="glass-panel p-6 space-y-4">
            <h1 className="text-xl font-bold text-white">Booking Summary</h1>
            <div className="flex gap-4 items-start border-b border-white/10 pb-4">
              {checkoutData.movie?.poster_url && (
                <img src={checkoutData.movie.poster_url} alt="" className="w-16 rounded-xl object-cover aspect-[2/3]" />
              )}
              <div className="space-y-1">
                <h2 className="font-bold text-white text-lg">{checkoutData.movie?.title}</h2>
                <p className="text-xs text-slate-300">
                  {checkoutData.theatre?.name} • {checkoutData.screen?.name} ({checkoutData.show?.format})
                </p>
                <p className="text-xs text-slate-400">
                  {new Date(checkoutData.show?.start_time).toLocaleString('en-IN', {
                    weekday: 'short',
                    day: 'numeric',
                    month: 'short',
                    hour: '2-digit',
                    minute: '2-digit',
                    hour12: true,
                  })}
                </p>
                <p className="text-sm font-semibold text-amberwave-400 pt-1">
                  Seats: {checkoutData.seatCodes.join(', ')} ({checkoutData.seatCodes.length})
                </p>
              </div>
            </div>

            {/* Coupon Box */}
            <form onSubmit={handleApplyCoupon} className="space-y-2">
              <label className="text-xs font-medium text-slate-300 flex items-center gap-1.5">
                <Tag className="h-3.5 w-3.5 text-amberwave-400" /> Have a Promo Coupon?
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={couponInput}
                  onChange={(e) => setCouponInput(e.target.value.toUpperCase())}
                  placeholder="Enter coupon code"
                  className="input-dark uppercase"
                />
                <button type="submit" className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-sm font-semibold text-white">
                  Apply
                </button>
              </div>
              {quote?.coupon_message && (
                <p className={`text-xs flex items-center gap-1 ${quote.coupon_applied ? 'text-emerald-400' : 'text-rose-400'}`}>
                  {quote.coupon_applied && <CheckCircle2 className="h-3.5 w-3.5" />}
                  {quote.coupon_message}
                </p>
              )}
            </form>
          </div>

          {/* Cancellation Policy */}
          {checkoutData.theatre && (
            <div className="glass-panel p-5 space-y-2 text-xs text-slate-400">
              <p className="font-semibold text-slate-200">Cancellation & Refund Policy</p>
              <p className="leading-relaxed">{checkoutData.theatre.cancellation_policy_text}</p>
            </div>
          )}
        </div>

        {/* Right Price Breakdown & Razorpay Trigger */}
        <div className="md:col-span-2">
          <div className="glass-panel p-6 space-y-4 sticky top-24">
            <h3 className="font-bold text-white text-lg">GST Invoice Breakdown</h3>
            {quote ? (
              <div className="space-y-2.5 text-sm">
                <div className="flex justify-between text-slate-300">
                  <span>Ticket Base Fare ({checkoutData.seatCodes.length})</span>
                  <span>₹{Number(quote.base_amount).toFixed(2)}</span>
                </div>
                {Number(quote.discount_amount) > 0 && (
                  <div className="flex justify-between text-emerald-400">
                    <span>Coupon ({quote.coupon_code})</span>
                    <span>-₹{Number(quote.discount_amount).toFixed(2)}</span>
                  </div>
                )}
                <div className="flex justify-between text-slate-300">
                  <span>Convenience Fee</span>
                  <span>₹{Number(quote.convenience_fee).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-slate-400 text-xs">
                  <span>Ticket GST (CGST + SGST)</span>
                  <span>₹{Number(quote.ticket_gst_amount).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-slate-400 text-xs">
                  <span>Fee GST (18% IGST/CGST+SGST)</span>
                  <span>₹{Number(quote.fee_gst_amount).toFixed(2)}</span>
                </div>
                <div className="border-t border-white/10 pt-3 flex justify-between text-lg font-bold text-white">
                  <span>Total Payable</span>
                  <span className="text-amberwave-400">₹{Number(quote.total_amount).toFixed(2)}</span>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-400">Calculating GST breakdown...</p>
            )}

            <button
              onClick={handlePayWithRazorpay}
              disabled={paying || !quote || secondsLeft <= 0}
              className="w-full btn-brand flex items-center justify-center gap-2 py-3 text-sm"
            >
              <CreditCard className="h-4 w-4" />
              {paying ? 'Processing Payment...' : 'Pay via UPI / Card / NetBanking'}
            </button>

            <p className="text-[11px] text-slate-400 flex items-center justify-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
              Secured by Razorpay India
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
