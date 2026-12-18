import type { ComponentProps } from "react";

export function TextField(props: ComponentProps<"input">) {
  return <input {...props} className="rounded border px-3 py-2" />;
}
