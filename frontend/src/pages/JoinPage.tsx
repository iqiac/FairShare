import { Link, useNavigate, useParams } from "react-router";
import { ErrorText } from "../components/ErrorText";
import { Form } from "../components/Form";
import { SubmitButton } from "../components/SubmitButton";
import { useJoinGroup } from "../groups/queries";

/**
 * Where invite links lead. Joining waits for a button press: it changes data,
 * so it shouldn't happen just because a page was opened.
 */
export function JoinPage() {
  const { inviteToken = "" } = useParams();
  const navigate = useNavigate();
  const join = useJoinGroup();

  return (
    <section className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">You're invited to a group</h1>

      <Form
        onSubmit={() =>
          join.mutate(inviteToken, {
            onSuccess: (group) =>
              navigate(`/groups/${group.id}`, { replace: true }),
          })
        }
      >
        <ErrorText error={join.error} />
        <SubmitButton pending={join.isPending} pendingText="Joining...">
          Join group
        </SubmitButton>
      </Form>

      {join.isError && (
        <Link to="/" className="text-sm underline">
          Go to your groups
        </Link>
      )}
    </section>
  );
}
