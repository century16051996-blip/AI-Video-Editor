import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";

export function useProjects() {
  return useQuery({ queryKey: ["projects"], queryFn: api.projects.list });
}

export function useCreateProject() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => api.projects.create(name),
    onSuccess: () => client.invalidateQueries({ queryKey: ["projects"] }),
  });
}
