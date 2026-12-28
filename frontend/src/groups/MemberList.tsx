import type { Member } from "../api/client";

type Props = {
  members: Member[];
  adminId: string;
  currentUserId: string | undefined;
};

export function MemberList({ members, adminId, currentUserId }: Props) {
  return (
    <div className="flex flex-col gap-2">
      <h2 className="font-semibold">Members ({members.length})</h2>
      <ul className="divide-y rounded border">
        {members.map((member) => (
          <li
            key={member.user_id}
            className="flex items-center gap-2 px-4 py-2"
          >
            <span>{member.username}</span>
            {member.user_id === currentUserId && (
              <span className="text-xs text-gray-500">you</span>
            )}
            {member.user_id === adminId && (
              <span className="ml-auto text-xs text-gray-500">admin</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
