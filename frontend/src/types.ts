export type Role = "head" | "pc" | "tm" | "management";
export type Person = { id: number; name: string; role: Role };
export type Session = { user: Person; token: string };
export type ProjectLink = { id: number; name: string };
export type Allocation = { id: number; name: string; hours: number };
export type Floor = Allocation & { building_id: number };
export type Service = Allocation & { floor_id: number };
export type Activity = Allocation & {
  user_id: number; floor_id: number; trade: string; sub_trade: string;
  work_type: string; starts: string; ends: string; completion: number;
  service_id?: number; area?: string; sub_work_type?: string; remarks?: string;
  deliverable_quantity?: number; effort_level?: string; submission_type?: string;
};
export type Entry = { id: number; activity_id: number; hours: number; work_date: string; completion: number; sheets: number };
export type Snapshot = {
  project: ProjectLink & {
    starts: string; ends: string; status: string; contract_hours?: number; proposed_hours?: number | null;
    approved_hours?: number | null; pc_id?: number; planning_budget?: number | null;
  };
  buildings: Allocation[];
  floors: Floor[];
  services: Service[];
  activities: Activity[];
  entries: Entry[];
  members: Person[];
  directory: Person[];
  assigned_hours: number;
  logged_hours: number;
};

export type SaveProjectChange = (path: string, body: object, method?: string) => Promise<void>;
