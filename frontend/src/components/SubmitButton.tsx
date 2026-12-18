import type { ReactNode } from "react";

type Props = {
  pending: boolean; // disables the button so double click can't submit twice
  pendingText: string;
  children: ReactNode;
};

export function SubmitButton({ pending, pendingText, children }: Props) {
  return (
    <button
      type="submit"
      disabled={pending}
      className="rounded bg-black px-3 py-2 text-white disabled:opacity-50"
    >
      {pending ? pendingText : children}
    </button>
  );
}
