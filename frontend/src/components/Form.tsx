import type { ReactNode } from "react";

/**
 * A form that runs `onSubmit` in JavaScript instead of letting the browser
 * submit it, which would reload the page and discard the app's state.
 */
export function Form({
  onSubmit,
  children,
}: {
  onSubmit: () => void;
  children: ReactNode;
}) {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      className="flex flex-col gap-3"
    >
      {children}
    </form>
  );
}
