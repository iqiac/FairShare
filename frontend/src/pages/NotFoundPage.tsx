import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <main className="mx-auto mt-24 max-w-sm p-4 text-center">
      <h1 className="mb-2 text-2xl font-bold">Page not found</h1>
      <p className="mb-6 text-gray-500">This page doesn't exist.</p>
      <Link to="/" className="rounded bg-black px-3 py-2 text-white">
        Back to my groups
      </Link>
    </main>
  );
}
