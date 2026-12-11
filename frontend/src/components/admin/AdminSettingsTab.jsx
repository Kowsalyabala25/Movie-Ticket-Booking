import React, { useEffect, useState } from 'react';
import { Save, Settings } from 'lucide-react';
import api, { getErrorMessage } from '../../api/client';

export default function AdminSettingsTab({ theatre, onRefresh, onNotice }) {
  const [form, setForm] = useState(theatre || {});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (theatre) setForm(theatre);
  }, [theatre]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.put('/admin/theatre', {
        name: form.name,
        custom_domain: form.custom_domain || null,
        logo_url: form.logo_url || null,
        banner_url: form.banner_url || null,
        primary_color: form.primary_color,
        accent_color: form.accent_color,
        legal_name: form.legal_name,
        gstin: form.gstin || null,
        address: form.address,
        city: form.city,
        state: form.state,
        pincode: form.pincode,
        support_email: form.support_email,
        support_phone: form.support_phone,
        support_hours: form.support_hours,
        convenience_fee_type: form.convenience_fee_type,
        convenience_fee_value: Number(form.convenience_fee_value),
        convenience_fee_gst_rate: Number(form.convenience_fee_gst_rate),
        ticket_gst_below_100_rate: Number(form.ticket_gst_below_100_rate),
        ticket_gst_above_100_rate: Number(form.ticket_gst_above_100_rate),
        cancellation_allowed: Boolean(form.cancellation_allowed),
        cancellation_cutoff_hours: Number(form.cancellation_cutoff_hours),
        refund_percentage_before_cutoff: Number(form.refund_percentage_before_cutoff),
        cancellation_policy_text: form.cancellation_policy_text,
      });
      onNotice('Theatre branding, GST, fees & policy settings updated.');
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    } finally {
      setSaving(false);
    }
  };

  if (!form?.id) return null;

  return (
    <form onSubmit={handleSubmit} className="glass-panel p-6 space-y-6">
      <h3 className="text-lg font-bold text-white flex items-center gap-2">
        <Settings className="h-5 w-5 text-amberwave-400" /> Theatre Branding, Custom Domain, GST & Policies
      </h3>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="text-xs text-slate-400 block mb-1">Theatre Name</label>
          <input required value={form.name || ''} onChange={(e) => setForm({ ...form, name: e.target.value })} className="input-dark" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Custom Domain (e.g. tickets.yourcinema.in)</label>
          <input value={form.custom_domain || ''} onChange={(e) => setForm({ ...form, custom_domain: e.target.value })} className="input-dark" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Logo URL</label>
          <input value={form.logo_url || ''} onChange={(e) => setForm({ ...form, logo_url: e.target.value })} className="input-dark" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Hero Banner URL</label>
          <input value={form.banner_url || ''} onChange={(e) => setForm({ ...form, banner_url: e.target.value })} className="input-dark" />
        </div>
        <div className="flex gap-4 items-center">
          <div>
            <label className="text-xs text-slate-400 block mb-1">Primary Color</label>
            <input type="color" value={form.primary_color || '#e11d48'} onChange={(e) => setForm({ ...form, primary_color: e.target.value })} className="h-9 w-16 bg-transparent" />
          </div>
          <div>
            <label className="text-xs text-slate-400 block mb-1">Accent Color</label>
            <input type="color" value={form.accent_color || '#f59e0b'} onChange={(e) => setForm({ ...form, accent_color: e.target.value })} className="h-9 w-16 bg-transparent" />
          </div>
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">GSTIN (15-char)</label>
          <input value={form.gstin || ''} onChange={(e) => setForm({ ...form, gstin: e.target.value.toUpperCase() })} className="input-dark font-mono" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Legal Entity Name</label>
          <input required value={form.legal_name || ''} onChange={(e) => setForm({ ...form, legal_name: e.target.value })} className="input-dark" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Address</label>
          <input required value={form.address || ''} onChange={(e) => setForm({ ...form, address: e.target.value })} className="input-dark" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Support Email</label>
          <input required type="email" value={form.support_email || ''} onChange={(e) => setForm({ ...form, support_email: e.target.value })} className="input-dark" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Support Phone</label>
          <input required value={form.support_phone || ''} onChange={(e) => setForm({ ...form, support_phone: e.target.value })} className="input-dark" />
        </div>
      </div>

      <div className="border-t border-white/10 pt-4 grid grid-cols-1 sm:grid-cols-4 gap-4">
        <div>
          <label className="text-xs text-slate-400 block mb-1">Convenience Fee Type</label>
          <select value={form.convenience_fee_type || 'percentage'} onChange={(e) => setForm({ ...form, convenience_fee_type: e.target.value })} className="input-dark">
            <option value="percentage">Percentage (%)</option>
            <option value="fixed">Fixed per seat (₹)</option>
          </select>
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Fee Value</label>
          <input type="number" step="0.01" value={form.convenience_fee_value ?? 10} onChange={(e) => setForm({ ...form, convenience_fee_value: e.target.value })} className="input-dark" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Ticket GST (&le;₹100) %</label>
          <input type="number" step="0.01" value={form.ticket_gst_below_100_rate ?? 12} onChange={(e) => setForm({ ...form, ticket_gst_below_100_rate: e.target.value })} className="input-dark" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Ticket GST (&gt;₹100) %</label>
          <input type="number" step="0.01" value={form.ticket_gst_above_100_rate ?? 18} onChange={(e) => setForm({ ...form, ticket_gst_above_100_rate: e.target.value })} className="input-dark" />
        </div>
      </div>

      <div className="border-t border-white/10 pt-4 space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-center">
          <label className="flex items-center gap-2 text-sm text-white">
            <input type="checkbox" checked={Boolean(form.cancellation_allowed)} onChange={(e) => setForm({ ...form, cancellation_allowed: e.target.checked })} />
            Allow Customer Cancellations
          </label>
          <div>
            <label className="text-xs text-slate-400 block mb-1">Cutoff Hours Before Show</label>
            <input type="number" min={0} value={form.cancellation_cutoff_hours ?? 2} onChange={(e) => setForm({ ...form, cancellation_cutoff_hours: e.target.value })} className="input-dark" />
          </div>
          <div>
            <label className="text-xs text-slate-400 block mb-1">Refund % Before Cutoff</label>
            <input type="number" min={0} max={100} value={form.refund_percentage_before_cutoff ?? 85} onChange={(e) => setForm({ ...form, refund_percentage_before_cutoff: e.target.value })} className="input-dark" />
          </div>
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Cancellation Policy Text</label>
          <textarea rows={2} value={form.cancellation_policy_text || ''} onChange={(e) => setForm({ ...form, cancellation_policy_text: e.target.value })} className="input-dark" />
        </div>
      </div>

      <button type="submit" disabled={saving} className="btn-brand flex items-center gap-2 text-sm">
        <Save className="h-4 w-4" />
        {saving ? 'Saving Settings...' : 'Save Theatre Settings'}
      </button>
    </form>
  );
}
