import React from 'react';
import { Link } from 'react-router-dom';
import { Mail, Phone, Clock, ShieldCheck } from 'lucide-react';
import { useTenant } from '../context/TenantContext';

export default function Footer() {
  const { theatre } = useTenant();

  return (
    <footer className="border-t border-white/10 bg-obsidian-950 mt-16">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-10 grid grid-cols-1 md:grid-cols-3 gap-8 text-sm text-slate-400">
        <div>
          <h3 className="font-display font-bold text-white text-base mb-2">
            {theatre ? theatre.name : 'CineWave India'}
          </h3>
          <p className="text-xs leading-relaxed">
            {theatre
              ? `${theatre.legal_name} — ${theatre.address}, ${theatre.city}, ${theatre.state} ${theatre.pincode}.`
              : 'Commercial cinema ticketing, seat locking, GST invoicing, and theatre operations platform for Indian multiplexes and single screens.'}
          </p>
          {theatre?.gstin && (
            <p className="text-xs text-slate-300 mt-2 font-mono">GSTIN: {theatre.gstin}</p>
          )}
        </div>

        <div>
          <h4 className="font-semibold text-white mb-2">Customer Support</h4>
          {theatre ? (
            <div className="space-y-1.5 text-xs">
              <p className="flex items-center gap-2"><Mail className="h-3.5 w-3.5 text-crimson-400" /> {theatre.support_email}</p>
              <p className="flex items-center gap-2"><Phone className="h-3.5 w-3.5 text-crimson-400" /> {theatre.support_phone}</p>
              <p className="flex items-center gap-2"><Clock className="h-3.5 w-3.5 text-crimson-400" /> {theatre.support_hours}</p>
            </div>
          ) : (
            <p className="text-xs">Select a theatre or movie to view property-specific customer support and cancellation policies.</p>
          )}
        </div>

        <div>
          <h4 className="font-semibold text-white mb-2">Operations & Compliance</h4>
          <div className="space-y-1.5 text-xs">
            <p className="flex items-center gap-1.5 text-emerald-400">
              <ShieldCheck className="h-4 w-4" /> Razorpay Verified UPI / Card / NetBanking
            </p>
            <p>SAC 999641 Compliant GST Tax Invoices</p>
            <div className="pt-2 flex gap-4">
              <Link to="/platform-setup" className="text-slate-300 hover:text-white underline">
                Platform Setup
              </Link>
              <Link to="/admin" className="text-slate-300 hover:text-white underline">
                Theatre Portal
              </Link>
            </div>
          </div>
        </div>
      </div>
    </footer>
  );
}
