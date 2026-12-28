import { useParams } from "react-router";
import { ErrorText } from "../components/ErrorText";
import { Loading } from "../components/Loading";
import { useGroup } from "../groups/queries";
import { InviteLink } from "../groups/InviteLink";
import { useCurrentUser } from "../auth/useCurrentUser";
import { MemberList } from "../groups/MemberList";

// TODO: Members. expenses and balances come next.
export function GroupPage() {
  const { groupId = "" } = useParams();
  const { data: user } = useCurrentUser();
  const group = useGroup(groupId);

  if (group.isPending) return <Loading />;
  if (group.isError) return <ErrorText error={group.error} />;

  return (
    <section className="flex flex-col gap-6">
      <h1 className="text-2xl font-bold">{group.data.name}</h1>
      <MemberList
        members={group.data.members}
        adminId={group.data.admin_id}
        currentUserId={user?.id}
      />
      <InviteLink inviteToken={group.data.invite_token} />
    </section>
  );
}
