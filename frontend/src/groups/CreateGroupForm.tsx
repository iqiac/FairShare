import { useState } from "react";
import { ErrorText } from "../components/ErrorText";
import { Form } from "../components/Form";
import { SubmitButton } from "../components/SubmitButton";
import { TextField } from "../components/TextField";
import { useCreateGroup } from "./queries";

export function CreateGroupForm() {
  const createGroup = useCreateGroup();
  const [name, setName] = useState("");

  return (
    <Form
      onSubmit={() =>
        createGroup.mutate(name, { onSuccess: () => setName("") })
      }
    >
      <h2 className="font-semibold">New group</h2>
      <TextField
        value={name}
        onChange={(event) => setName(event.target.value)}
        placeholder="Group name, e.g. Ski trip"
        maxLength={50}
        required
      />
      <ErrorText error={createGroup.error} />
      <SubmitButton pending={createGroup.isPending} pendingText="Creating...">
        Create group
      </SubmitButton>
    </Form>
  );
}
