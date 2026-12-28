import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { request } from "../api/request";

export const groupsKey = ["groups"] as const;
export const groupKey = (groupId: string) => ["groups", groupId] as const;

/** The groups the current user belongs to. */
export function useGroups() {
  return useQuery({
    queryKey: groupsKey,
    queryFn: () => request(api.GET("/api/groups")),
  });
}

/** One group, with its members. */
export function useGroup(groupId: string) {
  return useQuery({
    queryKey: groupKey(groupId),
    queryFn: () =>
      request(
        api.GET("/api/groups/{group_id}", {
          params: { path: { group_id: groupId } },
        }),
      ),
  });
}

export function useCreateGroup() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (name: string) =>
      request(api.POST("/api/groups", { body: { name } })),
    // The list is outdated now: refetch it
    onSuccess: () => queryClient.invalidateQueries({ queryKey: groupsKey }),
  });
}

export function useJoinGroup() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (inviteToken: string) =>
      request(
        api.POST("/api/groups/join/{invite_token}", {
          params: { path: { invite_token: inviteToken } },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: groupsKey }),
  });
}
