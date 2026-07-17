import Link from "next/link";

export default function Home() {
  return (
    <main className="flex flex-col items-center justify-center min-h-screen gap-6 px-4">
      <h1 className="text-4xl font-bold">SecureBank</h1>
      <p className="text-slate-600 max-w-md text-center">
        A banking platform with an atomic transaction engine and hybrid rule + ML fraud
        detection layer.
      </p>
      <div className="flex gap-4">
        <Link href="/login" className="px-5 py-2 bg-slate-900 text-white rounded-lg">
          Log in
        </Link>
        <Link href="/register" className="px-5 py-2 border border-slate-900 rounded-lg">
          Create account
        </Link>
      </div>
    </main>
  );
}
