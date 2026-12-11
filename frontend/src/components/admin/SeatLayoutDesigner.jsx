import React, { useState } from 'react';
import { Monitor, Plus, Save } from 'lucide-react';
import api, { getErrorMessage } from '../../api/client';

const ROW_LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('');
const CATEGORIES = [
  { key: 'regular', label: 'Regular', color: 'border-emerald-400/70 text-emerald-300', defaultPrice: 180 },
  { key: 'premium', label: 'Premium', color: 'border-sky-400/70 text-sky-300', defaultPrice: 260 },
  { key: 'recliner', label: 'Recliner', color: 'border-purple-400/70 text-purple-300', defaultPrice: 450 },
  { key: 'vip', label: 'VIP', color: 'border-amberwave-400/70 text-amberwave-300', defaultPrice: 600 },
];

export default function SeatLayoutDesigner({ screens, onRefresh, onNotice }) {
  const [name, setName] = useState('');
  const [screenType, setScreenType] = useState('2D');
  const [rows, setRows] = useState(8);
  const [cols, setCols] = useState(12);
  const [prices, setPrices] = useState({ regular: 180, premium: 260, recliner: 450, vip: 600 });
  const [paintTool, setPaintTool] = useState('regular'); // regular | premium | recliner | vip | aisle
  const [grid, setGrid] = useState(() => buildInitialGrid(8, 12, { regular: 180, premium: 260, recliner: 450, vip: 600 }));
  const [editingScreenId, setEditingScreenId] = useState(null);
  const [saving, setSaving] = useState(false);

  function buildInitialGrid(rCount, cCount, priceMap) {
    const seats = [];
    for (let r = 0; r < rCount; r++) {
      const rowLabel = ROW_LETTERS[r] || `R${r + 1}`;
      const cat = r === 0 ? 'vip' : r < 3 ? 'recliner' : r < 6 ? 'premium' : 'regular';
      let seatNum = 1;
      for (let c = 1; c <= cCount; c++) {
        const isAisle = c === Math.ceil(cCount / 2) && cCount >= 8;
        seats.push({
          row_label: rowLabel,
          col_number: c,
          seat_code: isAisle ? `${rowLabel}-GAP-${c}` : `${rowLabel}${seatNum++}`,
          category: cat,
          default_price: Number(priceMap[cat] || 180),
          is_aisle: isAisle,
          is_active: true,
        });
      }
    }
    return seats;
  }

  const regenerateGrid = (newR, newC) => {
    setRows(newR);
    setCols(newC);
    setGrid(buildInitialGrid(newR, newC, prices));
  };

  const renumberRow = (items, rowLabel) => {
    let n = 1;
    return items.map((s) => {
      if (s.row_label !== rowLabel) return s;
      return {
        ...s,
        seat_code: s.is_aisle ? `${rowLabel}-GAP-${s.col_number}` : `${rowLabel}${n++}`,
      };
    });
  };

  const applyCellTool = (rowLabel, colNumber) => {
    let updated = grid.map((s) => {
      if (s.row_label !== rowLabel || s.col_number !== colNumber) return s;
      if (paintTool === 'aisle') {
        return { ...s, is_aisle: !s.is_aisle };
      }
      return {
        ...s,
        is_aisle: false,
        category: paintTool,
        default_price: Number(prices[paintTool] || 180),
      };
    });
    updated = renumberRow(updated, rowLabel);
    setGrid(updated);
  };

  const applyRowCategory = (rowLabel) => {
    if (paintTool === 'aisle') return;
    setGrid((prev) =>
      prev.map((s) =>
        s.row_label === rowLabel
          ? { ...s, category: paintTool, default_price: Number(prices[paintTool] || 180) }
          : s
      )
    );
  };

  const handleLoadScreen = (screen) => {
    setEditingScreenId(screen.id);
    setName(screen.name);
    setScreenType(screen.screen_type);
    setRows(screen.total_rows || 8);
    setCols(screen.total_cols || 12);
    if (screen.seats?.length) {
      setGrid(
        screen.seats.map((s) => ({
          row_label: s.row_label,
          col_number: s.col_number,
          seat_code: s.seat_code,
          category: s.category,
          default_price: Number(s.default_price),
          is_aisle: s.is_aisle,
          is_active: s.is_active,
        }))
      );
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        name,
        screen_type: screenType,
        seats: grid,
      };
      if (editingScreenId) {
        await api.put(`/admin/screens/${editingScreenId}`, payload);
        onNotice('Screen & seating layout updated.');
      } else {
        await api.post('/admin/screens', payload);
        onNotice('Screen & seating layout created.');
      }
      setEditingScreenId(null);
      setName('');
      await onRefresh();
    } catch (err) {
      onNotice(getErrorMessage(err), true);
    } finally {
      setSaving(false);
    }
  };

  const rowGroups = [...new Set(grid.map((s) => s.row_label))].sort();

  return (
    <div className="space-y-6">
      {/* Existing Screens */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {screens.map((scr) => (
          <div key={scr.id} className="glass-panel p-4 flex items-center justify-between">
            <div>
              <h3 className="font-bold text-white flex items-center gap-2">
                <Monitor className="h-4 w-4 text-amberwave-400" /> {scr.name}
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                {scr.screen_type} • {scr.total_seats} seats ({scr.total_rows}×{scr.total_cols})
              </p>
            </div>
            <button
              onClick={() => handleLoadScreen(scr)}
              className="px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/15 text-xs text-white"
            >
              Edit Layout
            </button>
          </div>
        ))}
      </div>

      {/* Screen & Seat Builder */}
      <form onSubmit={handleSave} className="glass-panel p-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-lg font-bold text-white flex items-center gap-2">
            <Plus className="h-5 w-5 text-crimson-400" />
            {editingScreenId ? 'Edit Screen Layout' : 'Create New Screen & Seat Layout'}
          </h3>
          {editingScreenId && (
            <button
              type="button"
              onClick={() => {
                setEditingScreenId(null);
                setName('');
              }}
              className="text-xs text-slate-400 hover:text-white"
            >
              Cancel Edit
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <input
            required
            placeholder="Screen Name (e.g. Audi 1 - IMAX)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="input-dark"
          />
          <select value={screenType} onChange={(e) => setScreenType(e.target.value)} className="input-dark">
            {['2D', '3D', 'IMAX', '4DX', 'Dolby Atmos'].map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <input
            type="number"
            min={1}
            max={26}
            value={rows}
            onChange={(e) => regenerateGrid(Number(e.target.value), cols)}
            className="input-dark"
            title="Rows"
          />
          <input
            type="number"
            min={4}
            max={30}
            value={cols}
            onChange={(e) => regenerateGrid(rows, Number(e.target.value))}
            className="input-dark"
            title="Columns"
          />
        </div>

        {/* Category Prices & Paint Brush */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {CATEGORIES.map((c) => (
            <div
              key={c.key}
              onClick={() => setPaintTool(c.key)}
              className={`cursor-pointer p-3 rounded-xl border transition ${
                paintTool === c.key ? 'bg-white/10 border-white' : 'bg-obsidian-800 border-white/10'
              }`}
            >
              <span className="text-xs font-bold uppercase text-white block">{c.label}</span>
              <input
                type="number"
                min={0}
                value={prices[c.key]}
                onClick={(e) => e.stopPropagation()}
                onChange={(e) => setPrices({ ...prices, [c.key]: Number(e.target.value) })}
                className="mt-1 w-full bg-obsidian-950 border border-white/10 rounded px-2 py-1 text-xs text-amberwave-400"
              />
            </div>
          ))}
          <button
            type="button"
            onClick={() => setPaintTool('aisle')}
            className={`p-3 rounded-xl border text-xs font-bold transition ${
              paintTool === 'aisle' ? 'bg-rose-500/20 border-rose-400 text-white' : 'bg-obsidian-800 border-white/10 text-slate-300'
            }`}
          >
            Toggle Aisle / Gap
          </button>
        </div>

        {/* Interactive Seat Grid */}
        <div className="overflow-x-auto bg-obsidian-950/70 rounded-2xl p-4 border border-white/10 space-y-2">
          <p className="text-[11px] text-slate-400 text-center mb-3">
            Click a seat to paint with <strong>{paintTool.toUpperCase()}</strong>, or click the row letter to assign an entire row.
          </p>
          {rowGroups.map((rLabel) => {
            const rowSeats = grid.filter((s) => s.row_label === rLabel).sort((a, b) => a.col_number - b.col_number);
            return (
              <div key={rLabel} className="flex items-center justify-center gap-1.5">
                <button
                  type="button"
                  onClick={() => applyRowCategory(rLabel)}
                  className="w-7 text-xs font-mono text-amberwave-400 hover:underline text-right pr-1"
                  title="Assign entire row"
                >
                  {rLabel}
                </button>
                {rowSeats.map((s) => {
                  const catObj = CATEGORIES.find((c) => c.key === s.category) || CATEGORIES[0];
                  return (
                    <button
                      key={`${s.row_label}-${s.col_number}`}
                      type="button"
                      onClick={() => applyCellTool(s.row_label, s.col_number)}
                      className={`w-7 h-7 rounded text-[9px] font-semibold border transition ${
                        s.is_aisle
                          ? 'border-dashed border-white/15 bg-transparent text-slate-600'
                          : `bg-obsidian-900 ${catObj.color}`
                      }`}
                    >
                      {s.is_aisle ? '·' : s.seat_code}
                    </button>
                  );
                })}
              </div>
            );
          })}
        </div>

        <button type="submit" disabled={saving} className="btn-brand flex items-center gap-2 text-sm">
          <Save className="h-4 w-4" />
          {saving ? 'Saving Screen...' : 'Save Screen & Seating Layout'}
        </button>
      </form>
    </div>
  );
}
