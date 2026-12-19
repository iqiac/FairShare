import { useCurrentUser } from "../auth/useCurrentUser";
import { ErrorText } from "../components/ErrorText";
import { Loading } from "../components/Loading";
import { CreateGroupForm } from "../groups/CreateGroupForm";
import { GroupList } from "../groups/GroupList";
import { useGroups } from "../groups/queries";

export function GroupsPage() {
  const { data: user } = useCurrentUser();
  const groups = useGroups();

  return (
    <section className="flex flex-col gap-6">
      <h1 className="text-2xl font-bold">Your groups</h1>

      {groups.isPending && <Loading />}
      <ErrorText error={groups.error} />
      {groups.data && (
        <GroupList groups={groups.data} currentUserId={user?.id} />
      )}

      <CreateGroupForm />
    </section>
  );
}
