import { useParams } from "react-router";
import { ErrorText } from "../components/ErrorText";
import { Loading } from "../components/Loading";
import { useGroup } from "../groups/queries";

// TODO: Placeholder so the group list's links lead somewhere.
//       Members. expenses and balances come next.
export function GroupPage() {
  const { groupId = "" } = useParams();
  const group = useGroup(groupId);

  if (group.isPending) return <Loading />;
  if (group.isError) return <ErrorText error={group.error} />;

  return <h1 className="text-2xl font-bold">{group.data.name}</h1>;
}
