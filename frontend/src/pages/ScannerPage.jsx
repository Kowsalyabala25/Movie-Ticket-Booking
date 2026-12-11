import React, { useEffect, useRef, useState } from 'react';
import { Html5Qrcode } from 'html5-qrcode';
import { Camera, CameraOff, CheckCircle2, QrCode, Search, ShieldAlert, XCircle } from 'lucide-react';
import api, { getErrorMessage } from '../api/client';

export default function ScannerPage() {
  const [manualCode, setManualCode] = useState('');
  const [result, setResult] = useState(null);
  const [logs, setLogs] = useState([]);
  const [cameraActive, setCameraActive] = useState(false);
  const [error, setError] = useState('');
  const [verifying, setVerifying] = useState(false);
  const scannerRef = useRef(null);

  const loadLogs = async () => {
    try {
      const { data } = await api.get('/scanner/logs');
      setLogs(data);
    } catch {
      // Ignore if unauthorized
    }
  };

  useEffect(() => {
    loadLogs();
    return () => {
      if (scannerRef.current) {
        scannerRef.current.stop().catch(() => {});
      }
    };
  }, []);

  const verifyTicket = async (codeText) => {
    if (!codeText?.trim() || verifying) return;
    setVerifying(true);
    setError('');
    try {
      const { data } = await api.post('/scanner/verify', {
        qr_code: codeText.trim(),
        mark_used: true,
      });
      setResult(data);
      await loadLogs();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setVerifying(false);
    }
  };

  const startCamera = async () => {
    setError('');
    try {
      const html5Qr = new Html5Qrcode('qr-reader');
      scannerRef.current = html5Qr;
      await html5Qr.start(
        { facingMode: 'environment' },
        { fps: 10, qrbox: { width: 240, height: 240 } },
        async (decodedText) => {
          await html5Qr.stop().catch(() => {});
          setCameraActive(false);
          setManualCode(decodedText);
          await verifyTicket(decodedText);
        },
        () => {}
      );
      setCameraActive(true);
    } catch (err) {
      setError(`Camera access failed: ${err?.message || err}. Use manual code / USB scanner input below.`);
      setCameraActive(false);
    }
  };

  const stopCamera = async () => {
    if (scannerRef.current) {
      await scannerRef.current.stop().catch(() => {});
    }
    setCameraActive(false);
  };

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <QrCode className="h-6 w-6 text-emerald-400" /> Staff Gate QR Verification
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Scan customer e-tickets to validate entry and automatically prevent duplicate or cancelled ticket reuse.
          </p>
        </div>

        <button
          onClick={cameraActive ? stopCamera : startCamera}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold ${
            cameraActive
              ? 'bg-rose-500/20 text-rose-300 border border-rose-500/40'
              : 'btn-brand'
          }`}
        >
          {cameraActive ? <CameraOff className="h-4 w-4" /> : <Camera className="h-4 w-4" />}
          {cameraActive ? 'Stop Camera Scanner' : 'Open Camera QR Scanner'}
        </button>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 p-3 text-xs text-rose-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Scanner & Manual Input */}
        <div className="glass-panel p-6 space-y-5">
          <div
            id="qr-reader"
            className={`w-full rounded-xl overflow-hidden bg-black border border-white/10 ${
              cameraActive ? 'min-h-[280px]' : 'h-16 flex items-center justify-center text-xs text-slate-500'
            }`}
          >
            {!cameraActive && 'Camera scanner inactive. Click "Open Camera QR Scanner" or use USB/Manual entry.'}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              verifyTicket(manualCode);
            }}
            className="space-y-3"
          >
            <label className="text-xs font-medium text-slate-300 block">
              Booking ID or Raw QR Payload (supports USB barcode scanners)
            </label>
            <div className="flex gap-2">
              <div className="relative flex-1">
                <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="text"
                  value={manualCode}
                  onChange={(e) => setManualCode(e.target.value)}
                  placeholder="CW-20261211-XXXXXX or CW1|..."
                  className="input-dark pl-10 font-mono text-xs"
                />
              </div>
              <button type="submit" disabled={verifying} className="btn-brand text-sm">
                {verifying ? 'Checking...' : 'Verify Ticket'}
              </button>
            </div>
          </form>
        </div>

        {/* Result Display */}
        <div className="glass-panel p-6 flex flex-col justify-center">
          {!result ? (
            <div className="text-center py-10 text-slate-400 text-sm">
              Scan or enter a ticket code to inspect verification result.
            </div>
          ) : (
            <div
              className={`rounded-2xl p-6 border space-y-4 ${
                result.valid
                  ? 'bg-emerald-500/10 border-emerald-500/40'
                  : result.status === 'already_used'
                  ? 'bg-amberwave-500/10 border-amberwave-500/40'
                  : 'bg-rose-500/10 border-rose-500/40'
              }`}
            >
              <div className="flex items-center gap-3">
                {result.valid ? (
                  <CheckCircle2 className="h-8 w-8 text-emerald-400 shrink-0" />
                ) : result.status === 'already_used' ? (
                  <ShieldAlert className="h-8 w-8 text-amberwave-400 shrink-0" />
                ) : (
                  <XCircle className="h-8 w-8 text-rose-400 shrink-0" />
                )}
                <div>
                  <p className="text-xs uppercase font-bold tracking-wider text-slate-300">{result.status}</p>
                  <h2 className="text-lg font-bold text-white">{result.message}</h2>
                </div>
              </div>

              {result.booking_code && (
                <div className="grid grid-cols-2 gap-3 pt-3 border-t border-white/10 text-xs">
                  <div>
                    <span className="text-slate-400 block">Booking ID</span>
                    <span className="font-mono text-white font-semibold">{result.booking_code}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Customer</span>
                    <span className="text-white font-semibold">{result.customer_name || '-'}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Movie</span>
                    <span className="text-white font-semibold">{result.movie_title || '-'}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Screen & Seats</span>
                    <span className="text-amberwave-400 font-bold">
                      {result.screen_name} ({(result.seat_codes || []).join(', ')})
                    </span>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Recent Scan Logs */}
      <div className="glass-panel p-6 space-y-4">
        <h2 className="text-lg font-bold text-white">Recent Gate Scan Audit Logs</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-white/10">
              <tr>
                <th className="py-2 pr-4">Time</th>
                <th className="py-2 pr-4">Result</th>
                <th className="py-2 pr-4">QR / Code</th>
                <th className="py-2">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5 text-slate-200">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="py-2.5 pr-4 whitespace-nowrap">{new Date(l.scanned_at).toLocaleString('en-IN')}</td>
                  <td className="py-2.5 pr-4 font-semibold">{l.scan_result}</td>
                  <td className="py-2.5 pr-4 font-mono max-w-[200px] truncate">{l.qr_code_raw}</td>
                  <td className="py-2.5 text-slate-400">{l.notes}</td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-6 text-center text-slate-500">No scans recorded yet.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
