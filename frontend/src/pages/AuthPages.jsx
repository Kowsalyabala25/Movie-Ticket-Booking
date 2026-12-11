import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Lock, Mail, Phone, User, KeyRound, CheckCircle2, AlertCircle } from 'lucide-react';
import api, { getErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function AuthPages() {
  const [searchParams] = useSearchParams();
  const initialMode = searchParams.get('mode') === 'register' ? 'register' : 'login';
  const [mode, setMode] = useState(initialMode); // login | register | verify_otp | forgot | reset
  const { setSession } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    password: '',
    otp_channel: 'email',
    target: '',
    code: '',
    new_password: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [resendCooldown, setResendCooldown] = useState(0);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const t = setTimeout(() => setResendCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearTimeout(t);
  }, [resendCooldown]);

  const update = (k, v) => setForm((p) => ({ ...p, [k]: v }));

  const switchMode = (nextMode) => {
    setError('');
    setInfo('');
    setMode(nextMode);
  };

  const redirectAfterAuth = (user) => {
    const redirect = searchParams.get('redirect');
    if (redirect && redirect.startsWith('/') && !redirect.startsWith('//')) {
      navigate(redirect);
    } else if (user.role === 'theatre_admin' || user.role === 'super_admin') {
      navigate('/admin');
    } else if (user.role === 'staff') {
      navigate('/scanner');
    } else {
      navigate('/');
    }
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const { data } = await api.post('/auth/login', {
        email: form.email,
        password: form.password,
      });
      setSession(data);
      redirectAfterAuth(data.user);
    } catch (err) {
      const msg = getErrorMessage(err);
      setError(msg);
      if (msg.toLowerCase().includes('verification pending')) {
        update('target', form.email);
        setMode('verify_otp');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setLoading(true);
    try {
      const { data } = await api.post('/auth/register', {
        full_name: form.full_name,
        email: form.email,
        phone: form.phone || null,
        password: form.password,
        otp_channel: form.otp_channel,
      });
      update('target', data.target);
      setInfo(data.message);
      setResendCooldown(60);
      setMode('verify_otp');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const { data } = await api.post('/auth/verify-otp', {
        target: form.target || form.email,
        code: form.code,
        purpose: 'verify_account',
      });
      setSession(data);
      redirectAfterAuth(data.user);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    if (resendCooldown > 0) return;
    setError('');
    setInfo('');
    setLoading(true);
    try {
      const { data } = await api.post('/auth/resend-otp', {
        target: form.target || form.email,
        channel: form.otp_channel,
        purpose: mode === 'reset' ? 'forgot_password' : 'verify_account',
      });
      setInfo(data.message);
      setResendCooldown(60);
    } catch (err) {
      const retryAfter = Number(err?.response?.headers?.['retry-after']);
      if (retryAfter > 0) setResendCooldown(retryAfter);
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleForgot = async (e) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setLoading(true);
    try {
      const { data } = await api.post('/auth/forgot-password', {
        target: form.target,
        channel: form.otp_channel,
      });
      setInfo(data.message);
      setResendCooldown(60);
      setMode('reset');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const { data } = await api.post('/auth/reset-password', {
        target: form.target,
        code: form.code,
        new_password: form.new_password,
      });
      setInfo(data.message);
      setMode('login');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-140px)] flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md glass-panel p-7 shadow-2xl">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-white">
            {mode === 'login' && 'Sign in to CineWave'}
            {mode === 'register' && 'Create your CineWave account'}
            {mode === 'verify_otp' && 'Verify your account'}
            {mode === 'forgot' && 'Reset your password'}
            {mode === 'reset' && 'Enter OTP & New Password'}
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            {mode === 'login' && 'Book tickets, access QR passes, or manage your theatre.'}
            {mode === 'register' && 'Real OTP verification required for secure ticketing.'}
            {mode === 'verify_otp' && `Enter the 6-digit OTP sent to ${form.target || form.email}.`}
          </p>
        </div>

        {error && (
          <div className="mb-4 flex items-start gap-2 rounded-xl bg-rose-500/10 border border-rose-500/30 p-3 text-xs text-rose-300">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}
        {info && (
          <div className="mb-4 flex items-start gap-2 rounded-xl bg-emerald-500/10 border border-emerald-500/30 p-3 text-xs text-emerald-300">
            <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{info}</span>
          </div>
        )}

        {mode === 'login' && (
          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="text-xs text-slate-300 mb-1 block">Email Address</label>
              <div className="relative">
                <Mail className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="email"
                  required
                  value={form.email}
                  onChange={(e) => update('email', e.target.value)}
                  className="input-dark pl-10"
                  placeholder="you@example.com"
                />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-300 mb-1 block">Password</label>
              <div className="relative">
                <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="password"
                  required
                  value={form.password}
                  onChange={(e) => update('password', e.target.value)}
                  className="input-dark pl-10"
                  placeholder="Enter password"
                />
              </div>
            </div>
            <div className="flex justify-end">
              <button type="button" onClick={() => setMode('forgot')} className="text-xs text-amberwave-400 hover:underline">
                Forgot password?
              </button>
            </div>
            <button type="submit" disabled={loading} className="w-full btn-brand">
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
            <p className="text-xs text-center text-slate-400 pt-2">
              New to CineWave?{' '}
              <button type="button" onClick={() => setMode('register')} className="text-white font-semibold hover:underline">
                Create account
              </button>
            </p>
          </form>
        )}

        {mode === 'register' && (
          <form onSubmit={handleRegister} className="space-y-4">
            <div>
              <label className="text-xs text-slate-300 mb-1 block">Full Name</label>
              <div className="relative">
                <User className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="text"
                  required
                  value={form.full_name}
                  onChange={(e) => update('full_name', e.target.value)}
                  className="input-dark pl-10"
                  placeholder="Aarav Sharma"
                />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-300 mb-1 block">Email Address</label>
              <div className="relative">
                <Mail className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="email"
                  required
                  value={form.email}
                  onChange={(e) => update('email', e.target.value)}
                  className="input-dark pl-10"
                  placeholder="aarav@example.in"
                />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-300 mb-1 block">Mobile Number (India)</label>
              <div className="relative">
                <Phone className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="tel"
                  required={form.otp_channel === 'sms'}
                  value={form.phone}
                  onChange={(e) => update('phone', e.target.value)}
                  className="input-dark pl-10"
                  placeholder="+91 9876543210"
                />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-300 mb-1 block">Password (min 8 chars)</label>
              <div className="relative">
                <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="password"
                  required
                  minLength={8}
                  value={form.password}
                  onChange={(e) => update('password', e.target.value)}
                  className="input-dark pl-10"
                  placeholder="Strong password"
                />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-300 mb-1 block">Verify via OTP Channel</label>
              <div className="grid grid-cols-2 gap-2">
                {['email', 'sms'].map((ch) => (
                  <button
                    key={ch}
                    type="button"
                    onClick={() => update('otp_channel', ch)}
                    className={`py-2 rounded-xl text-xs font-semibold border transition ${
                      form.otp_channel === ch
                        ? 'bg-crimson-500/20 border-crimson-500 text-white'
                        : 'bg-obsidian-800 border-white/10 text-slate-400'
                    }`}
                  >
                    {ch === 'email' ? 'Email OTP' : 'SMS OTP'}
                  </button>
                ))}
              </div>
            </div>
            <button type="submit" disabled={loading} className="w-full btn-brand">
              {loading ? 'Sending OTP...' : 'Register & Send OTP'}
            </button>
            <p className="text-xs text-center text-slate-400 pt-2">
              Already have an account?{' '}
              <button type="button" onClick={() => setMode('login')} className="text-white font-semibold hover:underline">
                Sign in
              </button>
            </p>
          </form>
        )}

        {mode === 'verify_otp' && (
          <form onSubmit={handleVerifyOtp} className="space-y-4">
            <div>
              <label className="text-xs text-slate-300 mb-1 block">6-Digit OTP Code</label>
              <div className="relative">
                <KeyRound className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="text"
                  required
                  maxLength={6}
                  value={form.code}
                  onChange={(e) => update('code', e.target.value)}
                  className="input-dark pl-10 tracking-[0.4em] font-mono text-center text-lg"
                  placeholder="000000"
                />
              </div>
            </div>
            <button type="submit" disabled={loading} className="w-full btn-brand">
              {loading ? 'Verifying...' : 'Verify & Continue'}
            </button>
            <div className="flex justify-between text-xs pt-2">
              <button
                type="button"
                disabled={resendCooldown > 0 || loading}
                onClick={handleResendOtp}
                className="text-amberwave-400 hover:underline disabled:opacity-50 disabled:no-underline"
              >
                {resendCooldown > 0 ? `Resend OTP (${resendCooldown}s)` : 'Resend OTP'}
              </button>
              <button type="button" onClick={() => switchMode('login')} className="text-slate-400 hover:text-white">
                Back to Sign In
              </button>
            </div>
          </form>
        )}

        {mode === 'forgot' && (
          <form onSubmit={handleForgot} className="space-y-4">
            <div>
              <label className="text-xs text-slate-300 mb-1 block">Registered Email or Phone</label>
              <input
                type="text"
                required
                value={form.target}
                onChange={(e) => update('target', e.target.value)}
                className="input-dark"
                placeholder="you@example.com or +91..."
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              {['email', 'sms'].map((ch) => (
                <button
                  key={ch}
                  type="button"
                  onClick={() => update('otp_channel', ch)}
                  className={`py-2 rounded-xl text-xs font-semibold border transition ${
                    form.otp_channel === ch
                      ? 'bg-crimson-500/20 border-crimson-500 text-white'
                      : 'bg-obsidian-800 border-white/10 text-slate-400'
                  }`}
                >
                  Send via {ch.toUpperCase()}
                </button>
              ))}
            </div>
            <button type="submit" disabled={loading} className="w-full btn-brand">
              {loading ? 'Sending Reset OTP...' : 'Send Reset OTP'}
            </button>
            <button type="button" onClick={() => setMode('login')} className="w-full text-xs text-slate-400 hover:text-white">
              Back to Sign In
            </button>
          </form>
        )}

        {mode === 'reset' && (
          <form onSubmit={handleResetPassword} className="space-y-4">
            <div>
              <label className="text-xs text-slate-300 mb-1 block">6-Digit Reset OTP</label>
              <input
                type="text"
                required
                maxLength={6}
                value={form.code}
                onChange={(e) => update('code', e.target.value)}
                className="input-dark tracking-[0.4em] font-mono text-center"
                placeholder="000000"
              />
            </div>
            <div>
              <label className="text-xs text-slate-300 mb-1 block">New Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={form.new_password}
                onChange={(e) => update('new_password', e.target.value)}
                className="input-dark"
                placeholder="Min 8 characters"
              />
            </div>
            <button type="submit" disabled={loading} className="w-full btn-brand">
              {loading ? 'Updating...' : 'Update Password'}
            </button>
            <div className="flex justify-between text-xs pt-2">
              <button
                type="button"
                disabled={resendCooldown > 0 || loading}
                onClick={handleResendOtp}
                className="text-amberwave-400 hover:underline disabled:opacity-50 disabled:no-underline"
              >
                {resendCooldown > 0 ? `Resend Reset OTP (${resendCooldown}s)` : 'Resend Reset OTP'}
              </button>
              <button type="button" onClick={() => switchMode('login')} className="text-slate-400 hover:text-white">
                Back to Sign In
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
