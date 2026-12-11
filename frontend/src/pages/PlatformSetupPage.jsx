import React, { useEffect, useState } from 'react';
import { Building2, CheckCircle2, AlertCircle, Shield, Server } from 'lucide-react';
import api, { getErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function PlatformSetupPage() {
  const { user, setSession } = useAuth();
  const [health, setHealth] = useState(null);
  const [theatres, setTheatres] = useState([]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const [boot, setBoot] = useState({
    bootstrap_secret: '',
    full_name: '',
    email: '',
    phone: '',
    password: '',
  });

  const [theatreForm, setTheatreForm] = useState({
    name: '',
    slug: '',
    custom_domain: '',
    legal_name: '',
    gstin: '',
    address: '',
    city: '',
    state: '',
    pincode: '',
    support_email: '',
    support_phone: '',
    primary_color: '#e11d48',
    accent_color: '#f59e0b',
    convenience_fee_type: 'percentage',
    convenience_fee_value: '10',
    admin_full_name: '',
    admin_email: '',
    admin_password: '',
  });

  const loadStatus = async () => {
    try {
      const h = await api.get('/health/integrations');
      setHealth(h.data);
      if (user?.role === 'super_admin') {
        const t = await api.get('/platform/theatres');
        setTheatres(t.data);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadStatus();
  }, [user]);

  const handleBootstrap = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    try {
      const { data } = await api.post('/auth/bootstrap-superadmin', boot);
      setSession(data);
      setMsg('Platform Super Admin initialized and signed in.');
      await loadStatus();
    } catch (error) {
      setErr(getErrorMessage(error));
    }
  };

  const handleCreateTheatre = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    try {
      const payload = {
        ...theatreForm,
        custom_domain: theatreForm.custom_domain || null,
        gstin: theatreForm.gstin || null,
        convenience_fee_value: Number(theatreForm.convenience_fee_value),
      };
      const { data } = await api.post('/platform/theatres', payload);
      setMsg(`Theatre "${data.name}" onboarded successfully with slug "${data.slug}".`);
      await loadStatus();
    } catch (error) {
      setErr(getErrorMessage(error));
    }
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Server className="h-6 w-6 text-amberwave-400" /> CineWave Commercial Platform Setup
        </h1>
        <p className="text-xs text-slate-400 mt-1">
          Verify live external integrations, initialize the platform super-admin, and onboard commercial theatres.
        </p>
      </div>

      {msg && (
        <div className="flex items-center gap-2 rounded-xl bg-emerald-500/10 border border-emerald-500/30 p-4 text-xs text-emerald-300">
          <CheckCircle2 className="h-4 w-4 shrink-0" /> {msg}
        </div>
      )}
      {err && (
        <div className="flex items-center gap-2 rounded-xl bg-rose-500/10 border border-rose-500/30 p-4 text-xs text-rose-300">
          <AlertCircle className="h-4 w-4 shrink-0" /> {err}
        </div>
      )}

      {/* Integration Status Cards */}
      {health && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              label: `Database (${health.database.dialect})`,
              ok: health.database.connected,
              sub: health.database.connected ? 'Connected' : 'Disconnected',
            },
            {
              label: 'Razorpay Gateway',
              ok: health.razorpay.configured,
              sub: health.razorpay.configured ? 'Keys configured' : 'Missing RAZORPAY_KEY_ID / SECRET',
            },
            {
              label: 'SMTP Email',
              ok: health.smtp_email.configured,
              sub: health.smtp_email.configured ? 'Configured' : 'Missing SMTP credentials',
            },
            {
              label: `SMS (${health.sms.provider})`,
              ok: health.sms.configured,
              sub: health.sms.configured ? 'Configured' : 'Missing SMS API key',
            },
          ].map((item) => (
            <div key={item.label} className="glass-panel p-4 space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-300">{item.label}</span>
                <span className={`h-2.5 w-2.5 rounded-full ${item.ok ? 'bg-emerald-400' : 'bg-rose-400'}`} />
              </div>
              <p className="text-xs text-slate-400">{item.sub}</p>
            </div>
          ))}
        </div>
      )}

      {/* Bootstrap Super Admin (when not logged in as super_admin) */}
      {user?.role !== 'super_admin' && (
        <div className="glass-panel p-6 space-y-4 max-w-xl">
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <Shield className="h-5 w-5 text-crimson-400" /> First-Run Super Admin Bootstrap
          </h2>
          <p className="text-xs text-slate-400">
            Requires the <code className="text-amberwave-400">BOOTSTRAP_SECRET</code> configured in your backend environment.
          </p>
          <form onSubmit={handleBootstrap} className="space-y-3">
            <input
              type="password"
              required
              placeholder="BOOTSTRAP_SECRET"
              value={boot.bootstrap_secret}
              onChange={(e) => setBoot({ ...boot, bootstrap_secret: e.target.value })}
              className="input-dark"
            />
            <input
              type="text"
              required
              placeholder="Full Name"
              value={boot.full_name}
              onChange={(e) => setBoot({ ...boot, full_name: e.target.value })}
              className="input-dark"
            />
            <input
              type="email"
              required
              placeholder="Super Admin Email"
              value={boot.email}
              onChange={(e) => setBoot({ ...boot, email: e.target.value })}
              className="input-dark"
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="Password (min 8 chars)"
              value={boot.password}
              onChange={(e) => setBoot({ ...boot, password: e.target.value })}
              className="input-dark"
            />
            <button type="submit" className="btn-brand text-sm">Initialize Super Admin</button>
          </form>
        </div>
      )}

      {/* Onboard New Commercial Theatre */}
      {user?.role === 'super_admin' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <form onSubmit={handleCreateTheatre} className="lg:col-span-2 glass-panel p-6 space-y-4">
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <Building2 className="h-5 w-5 text-amberwave-400" /> Onboard New Commercial Theatre
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input required placeholder="Theatre Display Name" value={theatreForm.name} onChange={(e) => setTheatreForm({ ...theatreForm, name: e.target.value })} className="input-dark" />
              <input required placeholder="URL Slug (e.g. galaxy-pune)" value={theatreForm.slug} onChange={(e) => setTheatreForm({ ...theatreForm, slug: e.target.value })} className="input-dark" />
              <input placeholder="Custom Domain (optional, e.g. book.galaxycinema.in)" value={theatreForm.custom_domain} onChange={(e) => setTheatreForm({ ...theatreForm, custom_domain: e.target.value })} className="input-dark" />
              <input required placeholder="Legal Company Name" value={theatreForm.legal_name} onChange={(e) => setTheatreForm({ ...theatreForm, legal_name: e.target.value })} className="input-dark" />
              <input placeholder="GSTIN (15-digit)" value={theatreForm.gstin} onChange={(e) => setTheatreForm({ ...theatreForm, gstin: e.target.value })} className="input-dark" />
              <input required placeholder="Street Address" value={theatreForm.address} onChange={(e) => setTheatreForm({ ...theatreForm, address: e.target.value })} className="input-dark" />
              <input required placeholder="City" value={theatreForm.city} onChange={(e) => setTheatreForm({ ...theatreForm, city: e.target.value })} className="input-dark" />
              <input required placeholder="State" value={theatreForm.state} onChange={(e) => setTheatreForm({ ...theatreForm, state: e.target.value })} className="input-dark" />
              <input required placeholder="PIN Code" value={theatreForm.pincode} onChange={(e) => setTheatreForm({ ...theatreForm, pincode: e.target.value })} className="input-dark" />
              <input required type="email" placeholder="Support Email" value={theatreForm.support_email} onChange={(e) => setTheatreForm({ ...theatreForm, support_email: e.target.value })} className="input-dark" />
              <input required placeholder="Support Phone" value={theatreForm.support_phone} onChange={(e) => setTheatreForm({ ...theatreForm, support_phone: e.target.value })} className="input-dark" />
              <div className="flex gap-2 items-center">
                <span className="text-xs text-slate-400">Brand Colors:</span>
                <input type="color" value={theatreForm.primary_color} onChange={(e) => setTheatreForm({ ...theatreForm, primary_color: e.target.value })} className="h-9 w-12 bg-transparent border-0" />
                <input type="color" value={theatreForm.accent_color} onChange={(e) => setTheatreForm({ ...theatreForm, accent_color: e.target.value })} className="h-9 w-12 bg-transparent border-0" />
              </div>
            </div>

            <div className="border-t border-white/10 pt-4 space-y-3">
              <p className="text-xs font-semibold text-slate-300">Initial Theatre Admin Account</p>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <input required placeholder="Admin Name" value={theatreForm.admin_full_name} onChange={(e) => setTheatreForm({ ...theatreForm, admin_full_name: e.target.value })} className="input-dark" />
                <input required type="email" placeholder="Admin Email" value={theatreForm.admin_email} onChange={(e) => setTheatreForm({ ...theatreForm, admin_email: e.target.value })} className="input-dark" />
                <input required type="password" minLength={8} placeholder="Admin Password" value={theatreForm.admin_password} onChange={(e) => setTheatreForm({ ...theatreForm, admin_password: e.target.value })} className="input-dark" />
              </div>
            </div>

            <button type="submit" className="btn-brand text-sm">Create Theatre & Admin Account</button>
          </form>

          <div className="glass-panel p-6 space-y-3">
            <h3 className="font-bold text-white text-base">Onboarded Theatres ({theatres.length})</h3>
            <div className="space-y-2.5 max-h-[480px] overflow-y-auto">
              {theatres.map((t) => (
                <div key={t.id} className="p-3 rounded-xl bg-obsidian-800 border border-white/10 text-xs space-y-1">
                  <div className="flex justify-between items-center">
                    <span className="font-bold text-white">{t.name}</span>
                    <button
                      onClick={() => {
                        localStorage.setItem('cw_admin_theatre_id', t.id);
                        setMsg(`Switched Admin context to ${t.name}`);
                      }}
                      className="text-amberwave-400 hover:underline"
                    >
                      Manage
                    </button>
                  </div>
                  <p className="text-slate-400">{t.city} • /{t.slug}</p>
                  {t.custom_domain && <p className="text-emerald-400 font-mono">{t.custom_domain}</p>}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
