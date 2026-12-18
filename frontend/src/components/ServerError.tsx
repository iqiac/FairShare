import { SERVER_ERROR } from "../api/errors";

/** Full-page error with a retry button, for when the app can't even start. */
export function ServerError({ onRetry }: { onRetry: () => void }) {
  return (
    <main className="mx-auto mt-24 max-w-sm p-4 text-center">
      <p className="mb-4 text-gray-700">{SERVER_ERROR}</p>
      <button onClick={onRetry} className="rounded border px-3 py-1">
        Retry
      </button>
    </main>
  );
}
