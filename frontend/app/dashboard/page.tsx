"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "../../lib/api";

type Account = { id: string; account_number: string; balance_cents: number; is_frozen: boolean };
type Txn = {
  id: string; type: string; status: string; amount_cents: number;
  fraud_score: number | null; fraud_reason: string | null; created_at: string;
};

export default function Dashboard() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [txns, setTxns] = useState<Txn[]>([]);
  const [amount, setAmount] = useState("");
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<string | null>(null);

  async function load() {
    const accs = await api.myAccounts();
    setAccounts(accs);
    if (accs.length) {
      setSelected(accs[0].id);
      setTxns(await api.history(accs[0].id));
    }
  }

  useEffect(() => { load().catch((e) => setError(e.message)); }, []);

  async function handleDeposit() {
    if (!selected) return;
    setError("");
    try {
      await api.deposit({ account_id: selected, amount_cents: Math.round(parseFloat(amount) * 100) });
      setAmount("");
      await load();
    } catch (e: any) { setError(e.message); }
  }

  async function handleWithdraw() {
    if (!selected) return;
    setError("");
    try {
      await api.withdraw({ account_id: selected, amount_cents: Math.round(parseFloat(amount) * 100) });
      setAmount("");
      await load();
    } catch (e: any) { setError(e.message); }
  }

  const currentAccount = accounts.find((a) => a.id === selected);

  return (
    <main className="max-w-3xl mx-auto px-4 py-10">
      <div className="flex justify-between items-center mb-8">
        <h1 className="text-2xl font-semibold">Dashboard</h1>
        <Link href="/transfer" className="text-sm underline">Transfer money →</Link>
      </div>

      {error && <p className="text-red-600 text-sm mb-4">{error}</p>}

      {currentAccount && (
        <div className="bg-white border rounded-xl p-6 mb-6">
          <p className="text-sm text-slate-500">{currentAccount.account_number}</p>
          <p className="text-3xl font-bold mt-1">
            ₹{(currentAccount.balance_cents / 100).toFixed(2)}
          </p>
          {currentAccount.is_frozen && (
            <p className="text-red-600 text-sm mt-2">This account is frozen.</p>
          )}
        </div>
      )}

      <div className="bg-white border rounded-xl p-6 mb-8 flex gap-3 items-end">
        <div className="flex-1">
          <label className="text-sm text-slate-500 block mb-1">Amount (₹)</label>
          <input
            value={amount} onChange={(e) => setAmount(e.target.value)}
            type="number" min="0" step="0.01"
            className="w-full px-3 py-2 border rounded-lg"
          />
        </div>
        <button onClick={handleDeposit} className="px-4 py-2 bg-green-600 text-white rounded-lg">Deposit</button>
        <button onClick={handleWithdraw} className="px-4 py-2 bg-slate-900 text-white rounded-lg">Withdraw</button>
      </div>

      <h2 className="text-lg font-medium mb-3">Recent transactions</h2>
      <div className="bg-white border rounded-xl divide-y">
        {txns.length === 0 && <p className="p-4 text-sm text-slate-500">No transactions yet.</p>}
        {txns.map((t) => (
          <div key={t.id} className="p-4 flex justify-between items-center text-sm">
            <div>
              <p className="font-medium capitalize">{t.type}</p>
              <p className="text-slate-500">{new Date(t.created_at).toLocaleString()}</p>
              {t.fraud_reason && <p className="text-amber-600 text-xs mt-1">{t.fraud_reason}</p>}
            </div>
            <div className="text-right">
              <p className="font-medium">₹{(t.amount_cents / 100).toFixed(2)}</p>
              <span className={
                "text-xs px-2 py-0.5 rounded-full " +
                (t.status === "completed" ? "bg-green-100 text-green-700"
                  : t.status === "flagged" ? "bg-amber-100 text-amber-700"
                  : t.status === "rejected" ? "bg-red-100 text-red-700"
                  : "bg-slate-100 text-slate-700")
              }>
                {t.status}
              </span>
            </div>
          </div>
        ))}
      </div>
    </main>
  );
}
