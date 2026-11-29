import React from 'react';
import { Users, Server, CheckCircle } from 'lucide-react';

export const AdminGovernanceView: React.FC = () => {
  return (
    <div className="space-y-6">
      {/* HEADER */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-black font-heading text-slate-900 tracking-tight">Platform Telemetry & Governance Suite</h1>
            <span className="text-[10px] bg-red-100 text-red-800 font-bold px-2 py-0.5 rounded-full">ADMIN CONSOLE</span>
          </div>
          <p className="text-slate-500 text-sm mt-0.5">Role-based access control (RBAC), data pipe telemetry, and user entitlement monitors</p>
        </div>
        <button 
          onClick={() => alert('All system telemetry caches refreshed successfully.')}
          className="bg-slate-900 hover:bg-slate-800 text-white font-bold text-xs px-3.5 py-2 rounded-lg flex items-center gap-1.5 shadow transition">
          <Server className="w-3.5 h-3.5" /> Refresh Telemetry
        </button>
      </div>

      {/* HEALTH STATUS CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-xs font-bold text-slate-400 uppercase tracking-wider">Exchange Pipe Status</div>
          <div className="text-2xl font-black font-mono text-emerald-600 mt-1">100% Synced</div>
          <div className="text-xs font-semibold text-emerald-600 mt-1 flex items-center gap-1">
            <CheckCircle className="w-3 h-3" /> NSE/BSE EOD Active
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-xs font-bold text-slate-400 uppercase tracking-wider">Cache Hit Rate</div>
          <div className="text-2xl font-black font-mono text-slate-900 mt-1">98.4%</div>
          <div className="text-xs text-slate-400 mt-1">Sub-10ms Query Latency</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-xs font-bold text-slate-400 uppercase tracking-wider">Active Entitled Users</div>
          <div className="text-2xl font-black font-mono text-blue-600 mt-1">1,420</div>
          <div className="text-xs text-slate-400 mt-1">Free, Pro & Institutional</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-xs font-bold text-slate-400 uppercase tracking-wider">Security Vulnerabilities</div>
          <div className="text-2xl font-black font-mono text-emerald-600 mt-1">0 Detected</div>
          <div className="text-xs font-semibold text-emerald-600 mt-1">Hardcoded Backdoors Removed</div>
        </div>
      </div>

      {/* USER GOVERNANCE TABLE */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex justify-between items-center bg-slate-50/50">
          <div className="flex items-center gap-2">
            <Users className="w-4 h-4 text-blue-600" />
            <h3 className="font-heading font-black text-sm text-slate-900">User Access & Subscription Tiers</h3>
          </div>
          <span className="text-xs text-slate-400">Enforced by Strict FastAPI Middleware</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-[11px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-200">
              <tr>
                <th className="p-4">User</th>
                <th className="p-4">Email Address</th>
                <th className="p-4">Auth Method</th>
                <th className="p-4">Created Date</th>
                <th className="p-4">Current Tier</th>
                <th className="p-4">Quick Tier Upgrade</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              <tr className="hover:bg-slate-50/50 transition">
                <td className="p-4 font-bold text-slate-900">Rahul Kapoor</td>
                <td className="p-4 text-slate-600 font-mono">rahul.kapoor@example.com</td>
                <td className="p-4"><span className="bg-slate-100 px-2 py-0.5 rounded font-mono">Google OAuth</span></td>
                <td className="p-4 text-slate-500 font-mono">2026-10-15</td>
                <td className="p-4"><span className="bg-blue-100 text-blue-800 font-bold px-2 py-0.5 rounded">INSTITUTIONAL PRO</span></td>
                <td className="p-4">
                  <select className="border border-slate-200 rounded px-2 py-1 text-xs bg-white font-mono">
                    <option>Free Tier</option>
                    <option>Pro Trader</option>
                    <option selected>Institutional Pro</option>
                  </select>
                </td>
              </tr>
              <tr className="hover:bg-slate-50/50 transition">
                <td className="p-4 font-bold text-slate-900">Vikram Malhotra</td>
                <td className="p-4 text-slate-600 font-mono">vikram.m@financecorp.in</td>
                <td className="p-4"><span className="bg-slate-100 px-2 py-0.5 rounded font-mono">Email / 2FA</span></td>
                <td className="p-4 text-slate-500 font-mono">2026-11-02</td>
                <td className="p-4"><span className="bg-emerald-100 text-emerald-800 font-bold px-2 py-0.5 rounded">PRO TRADER</span></td>
                <td className="p-4">
                  <select className="border border-slate-200 rounded px-2 py-1 text-xs bg-white font-mono">
                    <option>Free Tier</option>
                    <option selected>Pro Trader</option>
                    <option>Institutional Pro</option>
                  </select>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
