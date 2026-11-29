import { Checkbox, FormControl, FormLabel, Grid, Select, Stack, Text } from "@chakra-ui/react";
import { useState } from "react";
import type { Role, SaveProjectChange, Snapshot } from "../types";
import { Action, Choice, Field, Panel } from "./Forms";

export function ProjectPlanning({ snapshot, saveProjectChange, role }: { snapshot: Snapshot; saveProjectChange: SaveProjectChange; role: Role }) {
  const { project, directory, members, buildings, floors, services } = snapshot;
  const [assignmentFloor, setAssignmentFloor] = useState("");
  if (role === "head") return <Grid templateColumns={{ base: "1fr", md: "1fr 1fr" }} gap={4}>
    <Panel title="Coordinator planning budget">
      {project.approved_hours != null ? <Text>{project.planning_budget ?? project.approved_hours} hours assigned for planning.</Text> :
        <Action label="Assign planning budget" send={form => saveProjectChange("/planning-budget", {
          pc_id: Number(form.get("budget-pc")), hours: form.get("budget-hours"),
        }, "PUT")}>
          <Choice name="budget-pc" label="Project Coordinator" values={directory.filter(item => item.role === "pc")} initial={project.pc_id} />
          <Field name="budget-hours" label="Planning budget (hours)" type="number" min={0.01}
            max={project.contract_hours} value={project.planning_budget?.toString()} />
        </Action>}
    </Panel>
    <Panel title="Planning approval">
      {project.approved_hours != null ? <Text>{project.approved_hours} hours approved.</Text> :
        project.proposed_hours == null ? <Text>Waiting for the coordinator’s proposal.</Text> :
          <Action label="Approve hours" send={() => saveProjectChange("/approval", { hours: project.proposed_hours })}>
            <Text>The coordinator proposed {project.proposed_hours} hours.</Text>
          </Action>}
    </Panel>
  </Grid>;
  if (role !== "pc") return null;
  if (project.approved_hours == null && project.planning_budget == null) return <Panel title="Planning budget">
    <Text>Waiting for the Head to assign a planning budget.</Text>
  </Panel>;
  if (project.approved_hours == null) return <Panel title="Propose planning hours">
    <Text mb={3}>The Head assigned {project.planning_budget} hours for planning.</Text>
    <Action label="Submit for approval" send={form => saveProjectChange("/proposal", { hours: form.get("proposal") })}>
      <Field name="proposal" label="Proposed hours" type="number" min={0.01} max={project.planning_budget ?? undefined} value={project.proposed_hours?.toString()} />
    </Action>
  </Panel>;
  return <Stack spacing={4}>
    <Grid templateColumns={{ base: "1fr", md: "1fr 1fr" }} gap={4}>
      <Panel title="Add building">
        <Action label="Allocate building hours" send={form => saveProjectChange("/buildings", { name: form.get("building-name"), hours: form.get("building-hours") })}>
          <Field name="building-name" label="Building name" />
          <Field name="building-hours" label="Building hours" type="number" min={0.01} />
        </Action>
      </Panel>
      <Panel title="Add floor">
        {buildings.length === 0 ? <Text>Add a building to allocate floor hours.</Text> :
          <Action label="Allocate floor hours" send={form => saveProjectChange("/buildings/" + form.get("building") + "/floors", { name: form.get("floor-name"), hours: form.get("floor-hours") })}>
            <Choice name="building" label="Building" values={buildings} />
            <Field name="floor-name" label="Floor name" />
            <Field name="floor-hours" label="Floor hours" type="number" min={0.01} />
          </Action>}
      </Panel>
    </Grid>
    {!!floors.length && <Panel title="Allocate service hours">
      <Action label="Save service allocation" send={form => saveProjectChange(`/floors/${form.get("service-floor")}/services`, {
        name: form.get("service-name"), hours: form.get("service-hours"),
      })}>
        <Choice name="service-floor" label="Floor" values={floors.map(floor => ({
          id: floor.id, name: `${buildings.find(building => building.id === floor.building_id)?.name} / ${floor.name}`,
        }))} />
        <Field name="service-name" label="Service name" />
        <Field name="service-hours" label="Service hours" type="number" min={0.01} />
      </Action>
    </Panel>}
    <Panel title="Assign activity">
      {!floors.length || !members.length ? <Text>A floor allocation and a declared team are required.</Text> :
        <Action label="Assign activity" send={form => saveProjectChange("/activities", {
          ...Object.fromEntries([...form].filter(([, value]) => value !== "")),
          floor_id: Number(form.get("floor_id")), user_id: Number(form.get("user_id")),
        })}>
          <Grid templateColumns={{ base: "1fr", md: "repeat(3, 1fr)" }} gap={3}>
            <Field name="name" label="Activity name" />
            <FormControl isRequired>
              <FormLabel htmlFor="floor_id">Building / floor</FormLabel>
              <Select id="floor_id" name="floor_id" placeholder="Select" value={assignmentFloor}
                onChange={event => setAssignmentFloor(event.target.value)}>
                {floors.map(floor => <option key={floor.id} value={floor.id}>
                  {buildings.find(building => building.id === floor.building_id)?.name} / {floor.name}
                </option>)}
              </Select>
            </FormControl>
            <FormControl>
              <FormLabel htmlFor="service_id">Service</FormLabel>
              <Select key={assignmentFloor} id="service_id" name="service_id" placeholder="No service">
                {services.filter(service => service.floor_id === Number(assignmentFloor)).map(service =>
                  <option key={service.id} value={service.id}>{service.name} · {service.hours} h</option>)}
              </Select>
            </FormControl>
            <Choice name="user_id" label="Team member" values={members} />
            <Field name="area" label="Area" required={false} />
            <Field name="trade" label="Trade" />
            <Field name="sub_trade" label="Sub-trade" />
            <Field name="work_type" label="Work type" />
            <Field name="sub_work_type" label="Sub-work type" required={false} />
            <Field name="deliverable_quantity" label="Deliverable quantity" type="number" min={1} step={1} required={false} />
            <Field name="effort_level" label="Effort level" required={false} />
            <Field name="submission_type" label="Submission type" required={false} />
            <Field name="remarks" label="Remarks" required={false} />
            <Field name="starts" label="Planned start" type="date" min={project.starts} max={project.ends} />
            <Field name="ends" label="Planned end" type="date" min={project.starts} max={project.ends} />
            <Field name="hours" label="Planned hours" type="number" min={0.01} />
          </Grid>
        </Action>}
    </Panel>
  </Stack>;
}

export function DeclareProjectTeam({ snapshot, saveProjectChange }: {
  snapshot: Snapshot; saveProjectChange: SaveProjectChange;
}) {
  const { project, directory, members } = snapshot;
  return <Panel title="Declare project team">
      <Action label="Save team" send={form => saveProjectChange("/team", {
        pc_id: Number(form.get("pc")), member_ids: form.getAll("member").map(Number),
      }, "PUT")}>
        <Choice name="pc" label="Project coordinator" values={directory.filter(item => item.role === "pc")} initial={project.pc_id} />
        <Stack>
          <Text fontWeight="medium">Team members</Text>
          {directory.filter(item => item.role === "tm").map(item =>
            <Checkbox key={item.id} name="member" value={String(item.id)} defaultChecked={members.some(member => member.id === item.id)}>
              {item.name}
            </Checkbox>)}
        </Stack>
      </Action>
  </Panel>;
}
