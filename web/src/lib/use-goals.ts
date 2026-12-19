import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Goal, type GoalOwnerChoice } from "@/lib/api";

export interface GoalList {
  goals: Goal[];
  owners: GoalOwnerChoice[];
}

/** The goals the caller may see; `ended` adds done and dropped ones. */
export function useGoals(ended = false) {
  return useQuery({
    queryKey: ["goals", ended],
    queryFn: () => api<GoalList>("GET", `/api/goals${ended ? "?ended=1" : ""}`),
    refetchInterval: 30_000,
  });
}

/** Changes a goal (only the fields given), shown on the board at once and put
 * right from the answer. */
export function useChangeGoal() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, change }: { id: string; change: Partial<Goal> & { note?: string } }) =>
      api<Goal>("PATCH", `/api/goals/${encodeURIComponent(id)}`, change),
    onMutate: async ({ id, change }) => {
      await queryClient.cancelQueries({ queryKey: ["goals"] });
      const before = queryClient.getQueriesData<GoalList>({ queryKey: ["goals"] });
      queryClient.setQueriesData<GoalList>({ queryKey: ["goals"] }, (list) =>
        list ? { ...list, goals: list.goals.map((g) => (g.id === id ? { ...g, ...change } : g)) } : list,
      );
      return { before };
    },
    onError: (_error, _vars, context) => {
      for (const [key, data] of context?.before ?? []) queryClient.setQueryData(key, data);
    },
    onSettled: (_data, _error, { id }) => {
      void queryClient.invalidateQueries({ queryKey: ["goals"] });
      void queryClient.invalidateQueries({ queryKey: ["goal", id] });
    },
  });
}
