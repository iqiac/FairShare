import { useState } from "react";

/** The group's invite link, with a button to copy it. */
export function InviteLink({ inviteToken }: { inviteToken: string }) {
  const url = `${window.location.origin}/join/${inviteToken}`;
  const [status, setStatus] = useState<"idle" | "copied" | "failed">("idle");

  async function copy() {
    try {
      // Only available on HTTPS or localhost, so it can genuinely be missing
      await navigator.clipboard.writeText(url);
      setStatus("copied");
    } catch {
      setStatus("failed");
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <h2 className="font-semibold">Invite link</h2>
      <p className="text-sm text-gray-600">
        Anyone with this link can join the group.
      </p>
      <div className="flex gap-2">
        <input
          readOnly
          value={url}
          aria-label="Invite link"
          onFocus={(event) => event.target.select()}
          className="min-w-0 flex-1 rounded border bg-gray-50 px-3 py-2 text-sm"
        />
        <button onClick={copy} className="rounded border px-3 py-2 text-sm">
          {status === "copied" ? "Copied" : "Copy"}
        </button>
      </div>
      {status === "failed" && (
        <p className="text-sm text-gray-600">
          Couldn't copy automatically. Select the link and copy it.
        </p>
      )}
    </div>
  );
}
