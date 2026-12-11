import React, { useState } from 'react';
import { Ban, Tag, Users } from 'lucide-react';
import api, { getErrorMessage } from '../../api/client';

const ALL_PERMISSIONS = [
  'scan_tickets',
  'manage_movies',
  'manage_shows',
  'manage_screens',
  'manage_bookings',
  'manage_refunds',
  'manage_coupons',
  'manage_staff',
  'manage_settings',
];

export function AdminBookingsTab({ bookings, onRefresh, onNotice }) {
  const handleRefund = async (bookingId) => {
    if (!window.confirm('Cancel booking & issue full refund via Razorpay?')) return;
    try {
      const { data } = await api.post(`/bookings/${bookingId}/cancel`, {
        reason: 'Theatre admin refund',
      });
      onNotice(`Refund processed: ₹${data.refund_amount}`);
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    }
  };

  return (
    <div className="glass-panel p-6 overflow-x-auto">
      <h3 className="font-bold text-white text-lg mb-4">Bookings, Payments & Customer Directory</h3>
      <table className="w-full text-left text-xs">
        <thead className="text-slate-400 border-b border-white/10">
          <tr>
            <th className="py-2 pr-3">Booking ID</th>
            <th className="py-2 pr-3">Customer</th>
            <th className="py-2 pr-3">Movie & Show</th>
            <th className="py-2 pr-3">Seats</th>
            <th className="py-2 pr-3">Total (GST)</th>
            <th className="py-2 pr-3">Payment</th>
            <th className="py-2 pr-3">Status</th>
            <th className="py-2">Action</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/5 text-slate-200">
          {bookings.map((b) => (
            <tr key={b.id}>
              <td className="py-3 pr-3 font-mono text-amberwave-400">{b.booking_code}</td>
              <td className="py-3 pr-3">
                <p className="font-semibold text-white">{b.customer_name}</p>
                <p className="text-slate-400">{b.customer_email}</p>
                {b.customer_phone && <p className="text-slate-400">{b.customer_phone}</p>}
              </td>
              <td className="py-3 pr-3">
                <p className="font-semibold text-white">{b.movie_title}</p>
                <p className="text-slate-400">{b.screen_name} • {new Date(b.show_time).toLocaleString('en-IN')}</p>
              </td>
              <td className="py-3 pr-3 font-semibold">{(b.seat_codes || []).join(', ')}</td>
              <td className="py-3 pr-3">
                <p className="font-bold text-white">₹{b.total_amount.toFixed(2)}</p>
                <p className="text-slate-400">GST: ₹{b.gst_amount.toFixed(2)}</p>
              </td>
              <td className="py-3 pr-3">
                <p className="uppercase">{b.payment_method || b.payment_status || '-'}</p>
                {b.razorpay_payment_id && <p className="font-mono text-[10px] text-slate-400">{b.razorpay_payment_id}</p>}
              </td>
              <td className="py-3 pr-3">
                <span className="uppercase font-bold text-[11px]">{b.status}</span>
                {b.qr_used && <span className="block text-[10px] text-emerald-400">Gate Scanned</span>}
              </td>
              <td className="py-3">
                {b.status === 'confirmed' && !b.qr_used && (
                  <button
                    onClick={() => handleRefund(b.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-rose-500/40 text-rose-300 hover:bg-rose-500/10"
                  >
                    <Ban className="h-3 w-3" /> Refund
                  </button>
                )}
              </td>
            </tr>
          ))}
          {bookings.length === 0 && (
            <tr><td colSpan={8} className="py-8 text-center text-slate-500">No bookings recorded yet.</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

export function AdminCouponsTab({ coupons, onRefresh, onNotice }) {
  const [form, setForm] = useState({
    code: '',
    description: '',
    discount_type: 'percentage',
    discount_value: 15,
    max_discount: 150,
    min_order_amount: 300,
    valid_from: new Date().toISOString().slice(0, 16),
    valid_until: new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 16),
    usage_limit: '',
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      await api.post('/admin/coupons', {
        ...form,
        discount_value: Number(form.discount_value),
        max_discount: form.max_discount ? Number(form.max_discount) : null,
        min_order_amount: Number(form.min_order_amount || 0),
        valid_from: new Date(form.valid_from).toISOString(),
        valid_until: new Date(form.valid_until).toISOString(),
        usage_limit: form.usage_limit ? Number(form.usage_limit) : null,
      });
      onNotice('Coupon created.');
      setForm({ ...form, code: '', description: '' });
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    }
  };

  const handleToggle = async (id) => {
    try {
      await api.patch(`/admin/coupons/${id}/toggle`);
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <form onSubmit={handleSubmit} className="glass-panel p-6 space-y-3 h-fit">
        <h3 className="font-bold text-white text-lg flex items-center gap-2">
          <Tag className="h-5 w-5 text-amberwave-400" /> Create Promo Coupon
        </h3>
        <input required placeholder="Code (e.g. WEEKEND20)" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} className="input-dark uppercase font-mono" />
        <input placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="input-dark" />
        <div className="grid grid-cols-2 gap-2">
          <select value={form.discount_type} onChange={(e) => setForm({ ...form, discount_type: e.target.value })} className="input-dark">
            <option value="percentage">Percentage (%)</option>
            <option value="flat">Flat (₹)</option>
          </select>
          <input required type="number" min={1} placeholder="Value" value={form.discount_value} onChange={(e) => setForm({ ...form, discount_value: e.target.value })} className="input-dark" />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <input type="number" placeholder="Max Cap ₹" value={form.max_discount} onChange={(e) => setForm({ ...form, max_discount: e.target.value })} className="input-dark" />
          <input type="number" placeholder="Min Order ₹" value={form.min_order_amount} onChange={(e) => setForm({ ...form, min_order_amount: e.target.value })} className="input-dark" />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <input required type="datetime-local" value={form.valid_from} onChange={(e) => setForm({ ...form, valid_from: e.target.value })} className="input-dark text-xs" />
          <input required type="datetime-local" value={form.valid_until} onChange={(e) => setForm({ ...form, valid_until: e.target.value })} className="input-dark text-xs" />
        </div>
        <input type="number" placeholder="Usage limit (optional)" value={form.usage_limit} onChange={(e) => setForm({ ...form, usage_limit: e.target.value })} className="input-dark" />
        <button type="submit" className="w-full btn-brand text-sm">Save Coupon</button>
      </form>

      <div className="lg:col-span-2 space-y-3">
        {coupons.map((c) => (
          <div key={c.id} className="glass-panel p-4 flex items-center justify-between">
            <div>
              <span className="font-mono font-bold text-amberwave-400 text-base">{c.code}</span>
              <p className="text-xs text-slate-300 mt-0.5">
                {c.discount_type === 'percentage' ? `${c.discount_value}% off` : `₹${c.discount_value} off`} • Min ₹{c.min_order_amount} • Used {c.used_count}{c.usage_limit ? `/${c.usage_limit}` : ''}
              </p>
            </div>
            <button onClick={() => handleToggle(c.id)} className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${c.is_active ? 'bg-emerald-500/20 text-emerald-300' : 'bg-slate-700 text-slate-300'}`}>
              {c.is_active ? 'Active' : 'Paused'}
            </button>
          </div>
        ))}
        {coupons.length === 0 && <div className="glass-panel p-8 text-center text-sm text-slate-400">No coupons created yet.</div>}
      </div>
    </div>
  );
}

export function AdminStaffTab({ staffList, onRefresh, onNotice }) {
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    password: '',
    role: 'staff',
    permissions: ['scan_tickets'],
  });
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState({
    full_name: '',
    phone: '',
    role: 'staff',
    permissions: [],
  });
  const [savingEdit, setSavingEdit] = useState(false);

  const togglePerm = (perm) => {
    setForm((prev) => ({
      ...prev,
      permissions: prev.permissions.includes(perm)
        ? prev.permissions.filter((p) => p !== perm)
        : [...prev.permissions, perm],
    }));
  };

  const toggleEditPerm = (perm) => {
    setEditForm((prev) => ({
      ...prev,
      permissions: prev.permissions.includes(perm)
        ? prev.permissions.filter((p) => p !== perm)
        : [...prev.permissions, perm],
    }));
  };

  const startEdit = (member) => {
    setEditingId(member.id);
    setEditForm({
      full_name: member.full_name,
      phone: member.phone || '',
      role: member.role,
      permissions: member.permissions || [],
    });
  };

  const saveEdit = async (e) => {
    e.preventDefault();
    setSavingEdit(true);
    try {
      await api.patch(`/admin/staff/${editingId}`, {
        full_name: editForm.full_name,
        phone: editForm.phone || null,
        role: editForm.role,
        permissions: editForm.role === 'theatre_admin' ? ALL_PERMISSIONS : editForm.permissions,
      });
      onNotice('Staff role & permissions updated.');
      setEditingId(null);
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    } finally {
      setSavingEdit(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      await api.post('/admin/staff', form);
      onNotice('Staff account created.');
      setForm({ full_name: '', email: '', phone: '', password: '', role: 'staff', permissions: ['scan_tickets'] });
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    }
  };

  const toggleActive = async (member) => {
    try {
      await api.patch(`/admin/staff/${member.id}`, { is_active: !member.is_active });
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <form onSubmit={handleSubmit} className="glass-panel p-6 space-y-3 h-fit">
        <h3 className="font-bold text-white text-lg flex items-center gap-2">
          <Users className="h-5 w-5 text-emerald-400" /> Add Theatre Staff
        </h3>
        <input required placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="input-dark" />
        <input required type="email" placeholder="Staff Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="input-dark" />
        <input placeholder="Phone" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="input-dark" />
        <input required type="password" minLength={8} placeholder="Initial Password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="input-dark" />
        <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="input-dark">
          <option value="staff">Staff (Gate / Operations)</option>
          <option value="theatre_admin">Theatre Admin (Full Access)</option>
        </select>

        {form.role === 'staff' && (
          <div className="space-y-1.5 pt-1">
            <p className="text-xs text-slate-400">Granular Permissions:</p>
            <div className="flex flex-wrap gap-1.5">
              {ALL_PERMISSIONS.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => togglePerm(p)}
                  className={`px-2 py-1 rounded text-[11px] border ${
                    form.permissions.includes(p)
                      ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-200'
                      : 'bg-obsidian-800 border-white/10 text-slate-400'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>
        )}

        <button type="submit" className="w-full btn-brand text-sm">Create Staff Account</button>
      </form>

      <div className="lg:col-span-2 space-y-3">
        {staffList.map((m) => (
          <div key={m.id} className="glass-panel p-4 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h4 className="font-bold text-white">
                  {m.full_name} <span className="text-xs font-normal text-amberwave-400 uppercase">({m.role})</span>
                </h4>
                <p className="text-xs text-slate-400">{m.email}{m.phone ? ` • ${m.phone}` : ''}</p>
                <div className="flex flex-wrap gap-1 mt-1.5">
                  {(m.permissions || []).map((p) => (
                    <span key={p} className="px-2 py-0.5 rounded bg-white/5 text-[10px] text-slate-300">{p}</span>
                  ))}
                </div>
              </div>
              <div className="flex items-center gap-2 self-start sm:self-center">
                <button
                  type="button"
                  onClick={() => (editingId === m.id ? setEditingId(null) : startEdit(m))}
                  className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-white/10 hover:bg-white/15 text-white"
                >
                  {editingId === m.id ? 'Cancel' : 'Edit Permissions'}
                </button>
                <button
                  type="button"
                  onClick={() => toggleActive(m)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${m.is_active ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}`}
                >
                  {m.is_active ? 'Active' : 'Suspended'}
                </button>
              </div>
            </div>

            {editingId === m.id && (
              <form onSubmit={saveEdit} className="border-t border-white/10 pt-3 space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <input
                    required
                    value={editForm.full_name}
                    onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                    placeholder="Full Name"
                    className="input-dark text-xs"
                  />
                  <input
                    value={editForm.phone}
                    onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })}
                    placeholder="Phone"
                    className="input-dark text-xs"
                  />
                  <select
                    value={editForm.role}
                    onChange={(e) => setEditForm({ ...editForm, role: e.target.value })}
                    className="input-dark text-xs"
                  >
                    <option value="staff">Staff (Granular Permissions)</option>
                    <option value="theatre_admin">Theatre Admin (All Permissions)</option>
                  </select>
                </div>

                {editForm.role === 'staff' && (
                  <div className="flex flex-wrap gap-1.5">
                    {ALL_PERMISSIONS.map((p) => (
                      <button
                        key={p}
                        type="button"
                        onClick={() => toggleEditPerm(p)}
                        className={`px-2 py-1 rounded text-[11px] border ${
                          editForm.permissions.includes(p)
                            ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-200'
                            : 'bg-obsidian-800 border-white/10 text-slate-400'
                        }`}
                      >
                        {p}
                      </button>
                    ))}
                  </div>
                )}

                <div className="flex justify-end">
                  <button type="submit" disabled={savingEdit} className="btn-brand text-xs py-2">
                    {savingEdit ? 'Saving...' : 'Save Changes'}
                  </button>
                </div>
              </form>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
