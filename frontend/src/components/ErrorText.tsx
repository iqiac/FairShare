export function ErrorText({ error }: { error: Error | null }) {
  if (!error) return null;
  return <p className="text-sm text-red-600">{error.message}</p>;
}
