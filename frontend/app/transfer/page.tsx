"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../lib/api";

type Account = { id: string; account_number: string; balance_cents: number };

export default function Transfer() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [fromId, setFromId] = useState("");
  const [toNumber, setToNumber] = useState("");
  const [amount, setAmount] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const router = useRouter();

  useEffect(() => {
    api.myAccounts().then((accs) => {
      setAccounts(accs);
      if (accs.length) setFromId(accs[0].id);
    }).catch((e) => setError(e.message));
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const txn = await api.transfer({
        from_account_id: fromId,
        to_account_number: toNumber,
        amount_cents: Math.round(parseFloat(amount) * 100),
      });
      if (txn.status === "flagged") {
        setSuccess("Transfer submitted but flagged for review — funds are on hold until an admin approves it.");
      } else {
        setSuccess("Transfer completed.");
      }
      setToNumber("");
      setAmount("");
    } catch (err: any) {
      setError(err.message);
    }
  }

  return (
    <main className="max-w-md mx-auto px-4 py-10">
      <button onClick={() => router.push("/dashboard")} className="text-sm underline mb-6">← Back to dashboard</button>
      <h1 className="text-2xl font-semibold mb-6">Transfer money</h1>

      <form onSubmit={handleSubmit} className="bg-white border rounded-xl p-6">
        {error && <p className="text-red-600 text-sm mb-4">{error}</p>}
        {success && <p className="text-green-700 text-sm mb-4">{success}</p>}

        <label className="text-sm text-slate-500 block mb-1">From account</label>
        <select
          value={fromId} onChange={(e) => setFromId(e.target.value)}
          className="w-full mb-4 px-3 py-2 border rounded-lg"
        >
          {accounts.map((a) => (
            <option key={a.id} value={a.id}>
              {a.account_number} (₹{(a.balance_cents / 100).toFixed(2)})
            </option>
          ))}
        </select>

        <label className="text-sm text-slate-500 block mb-1">Recipient account number</label>
        <input
          value={toNumber} onChange={(e) => setToNumber(e.target.value)}
          placeholder="SB0123456789"
          className="w-full mb-4 px-3 py-2 border rounded-lg"
        />

        <label className="text-sm text-slate-500 block mb-1">Amount (₹)</label>
        <input
          value={amount} onChange={(e) => setAmount(e.target.value)}
          type="number" min="0" step="0.01"
          className="w-full mb-6 px-3 py-2 border rounded-lg"
        />

        <button type="submit" className="w-full bg-slate-900 text-white py-2 rounded-lg">
          Send transfer
        </button>
      </form>
    </main>
  );
}
