"use client";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";

type Txn = {
  id: string; type: string; amount_cents: number;
  fraud_score: number | null; fraud_reason: string | null; created_at: string;
};

export default function Admin() {
  const [queue, setQueue] = useState<Txn[]>([]);
  const [error, setError] = useState("");

  async function load() {
    try {
      setQueue(await api.flaggedQueue());
    } catch (e: any) {
      setError(e.message);
    }
  }

  useEffect(() => { load(); }, []);

  async function handleReview(id: string, approve: boolean) {
    try {
      await api.review(id, approve);
      await load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <main className="max-w-3xl mx-auto px-4 py-10">
      <h1 className="text-2xl font-semibold mb-2">Fraud review queue</h1>
      <p className="text-sm text-slate-500 mb-6">Admin only — transactions held by the fraud engine.</p>

      {error && <p className="text-red-600 text-sm mb-4">{error}</p>}

      <div className="bg-white border rounded-xl divide-y">
        {queue.length === 0 && <p className="p-4 text-sm text-slate-500">Queue is empty.</p>}
        {queue.map((t) => (
          <div key={t.id} className="p-4 flex justify-between items-center text-sm">
            <div>
              <p className="font-medium capitalize">{t.type} — ₹{(t.amount_cents / 100).toFixed(2)}</p>
              <p className="text-slate-500">{new Date(t.created_at).toLocaleString()}</p>
              <p className="text-amber-600 text-xs mt-1">
                {t.fraud_reason} {t.fraud_score !== null && `(score: ${t.fraud_score.toFixed(2)})`}
              </p>
            </div>
            <div className="flex gap-2">
              <button onClick={() => handleReview(t.id, true)} className="px-3 py-1.5 bg-green-600 text-white rounded-lg text-xs">
                Approve
              </button>
              <button onClick={() => handleReview(t.id, false)} className="px-3 py-1.5 bg-red-600 text-white rounded-lg text-xs">
                Reject
              </button>
            </div>
          </div>
        ))}
      </div>
    </main>
  );
}
