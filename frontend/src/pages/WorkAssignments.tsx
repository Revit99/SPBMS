import {
  Alert, Badge, Button, Flex, Input, Modal, ModalBody, ModalCloseButton, ModalContent,
  ModalHeader, ModalOverlay, Stack, Table, TableContainer, Tbody, Td, Text, Th, Thead, Tr,
} from "@chakra-ui/react";
import { useEffect, useState } from "react";
import { Action, Field, Panel } from "../components/Forms";
import { request } from "../services/api";
import type { Activity, ProjectLink, Session, Snapshot } from "../types";
import { localDate } from "./Reports";

interface Assignment {
  projectId: number;
  activity: Activity;
  mode: "log" | "history";
}

export function WorkAssignments({ projects, session }: { projects: ProjectLink[]; session: Session }) {
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [selected, setSelected] = useState<Assignment>();
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    Promise.all(projects.map(project => request<Snapshot>(`/projects/${project.id}`, session.token)))
      .then(data => { if (active) setSnapshots(data); })
      .catch(problem => { if (active) setError(problem.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [projects, session.token]);

  const today = localDate();
  const rows = snapshots.flatMap(snapshot => snapshot.activities.map(activity => ({ snapshot, activity })))
    .filter(({ snapshot, activity }) => [snapshot.project.name, activity.name, activity.trade, activity.work_type]
      .some(value => value.toLowerCase().includes(search.trim().toLowerCase())));
  const entries = snapshots.find(snapshot => snapshot.project.id === selected?.projectId)?.entries
    .filter(entry => entry.activity_id === selected?.activity.id) ?? [];

  async function saveLog(selection: Assignment, form: FormData) {
    const path = `/projects/${selection.projectId}`;
    await request(`${path}/activities/${selection.activity.id}/logs`, session.token, Object.fromEntries(form));
    const updated = await request<Snapshot>(path, session.token);
    setSnapshots(previous => previous.map(snapshot => snapshot.project.id === updated.project.id ? updated : snapshot));
    setSelected(undefined);
  }

  return <Panel title="Work assignments">
    <Stack spacing={4}>
      <Input aria-label="Search work assignments" placeholder="Search by project, activity, or trade"
        value={search} onChange={event => setSearch(event.target.value)} maxW="28rem" />
      {loading && <Text role="status">Loading assignments…</Text>}
      {error && <Alert status="error">{error}</Alert>}
      {!loading && !error && !rows.length && <Text>No matching activities.</Text>}
      {!!rows.length && <TableContainer>
        <Table size="sm">
          <Thead><Tr>{["Project", "Activity", "Building / floor", "Planned dates", "Completion", "Logged hours", "Actions"]
            .map(column => <Th key={column}>{column}</Th>)}</Tr></Thead>
          <Tbody>{rows.map(({ snapshot, activity }) => {
            const floor = snapshot.floors.find(row => row.id === activity.floor_id);
            const building = snapshot.buildings.find(row => row.id === floor?.building_id);
            const hours = snapshot.entries.filter(entry => entry.activity_id === activity.id)
              .reduce((sum, entry) => sum + Number(entry.hours), 0);
            return <Tr key={activity.id}>
              <Td>{snapshot.project.name}<Text fontSize="xs">{snapshot.project.starts} to {snapshot.project.ends}</Text></Td>
              <Td>{activity.name}<Text fontSize="xs">{activity.trade} / {activity.sub_trade} · {activity.work_type}</Text></Td>
              <Td>{building?.name} / {floor?.name}</Td>
              <Td>{activity.starts} to {activity.ends}</Td>
              <Td><Badge colorScheme="teal">{activity.completion}%</Badge></Td>
              <Td>{hours.toFixed(2)}</Td>
              <Td><Flex gap={2}>
                {(["log", "history"] as const).map(mode => <Button key={mode} size="xs"
                  variant={mode === "log" ? "solid" : "outline"} colorScheme="brand"
                  isDisabled={mode === "log" && snapshot.project.status === "Completed"}
                  onClick={() => setSelected({ projectId: snapshot.project.id, activity, mode })}>
                  {mode === "log" ? "Add log" : "View logs"}
                </Button>)}
              </Flex></Td>
            </Tr>;
          })}</Tbody>
        </Table>
      </TableContainer>}
    </Stack>
    <Modal isOpen={!!selected} onClose={() => setSelected(undefined)} size="lg">
      <ModalOverlay />
      <ModalContent>
        <ModalHeader>{selected?.mode === "log" ? "Add time log" : "Time history"}</ModalHeader>
        <ModalCloseButton />
        <ModalBody pb={6}>
          {selected && <Stack spacing={4}>
            <Text fontWeight="semibold">{selected.activity.name}</Text>
            {selected.mode === "log" ? <Action label="Save time entry" send={form => saveLog(selected, form)}>
              <Field name="work_date" label="Work date" type="date" min={today.slice(0, 7) + "-01"} max={today} value={today} />
              <Field name="hours" label="Hours worked" type="number" min={0.01} />
              <Field name="completion" label="Completion (%)" type="number" min={0} max={100} value={String(selected.activity.completion)} />
              <Field name="sheets" label="Number of sheets" type="number" min={0} step={1} value="0" />
            </Action> : <>
              {!entries.length && <Text>No time entries yet.</Text>}
              {entries.map(entry => <Text key={entry.id}>
                {entry.work_date} · {entry.hours} h · {entry.completion}% complete · {entry.sheets} sheets
              </Text>)}
            </>}
          </Stack>}
        </ModalBody>
      </ModalContent>
    </Modal>
  </Panel>;
}
