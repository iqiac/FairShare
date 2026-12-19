import { Link } from "react-router";
import type { Group } from "../api/client";

type Props = {
  groups: Group[];
  currentUserId: string | undefined; // To mark the groups this user administers
};

export function GroupList({ groups, currentUserId }: Props) {
  if (groups.length === 0) {
    return (
      <p className="text-gray-600">
        No groups yet. Create one below or open an invite link from a friend.
      </p>
    );
  }

  return (
    <ul className="divide-y rounded border">
      {groups.map((group) => (
        <li key={group.id}>
          <Link
            to={`/groups/${group.id}`}
            className="flex items-center justify-between px-4 py-3 hover:bg-gray-50"
          >
            <span>{group.name}</span>
            {group.admin_id === currentUserId && (
              <span className="text-xs text-gray-500">admin</span>
            )}
          </Link>
        </li>
      ))}
    </ul>
  );
}
