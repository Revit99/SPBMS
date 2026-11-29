import {
  Alert, Badge, Box, Button, Container, Flex, Grid, Heading, Progress, Select, Stack, Text,
} from "@chakra-ui/react";
import { useCallback, useEffect, useState } from "react";
import { Action, Field, Panel } from "../components/Forms";
import { DeclareProjectTeam, ProjectPlanning } from "../components/ProjectPlanning";
import { ProjectWorkflow } from "../components/ProjectWorkflow";
import { request } from "../services/api";
import type { Allocation, ProjectLink, SaveProjectChange, Session, Snapshot } from "../types";
import { EfficiencyTracker, MonthlyInvoices, NonBillableTime, ProjectReports } from "./Reports";

import { WorkAssignments } from "./WorkAssignments";

const roles = { head: "Department Head", pc: "Project Coordinator", tm: "Team Member", management: "Management" };
type WorkspacePage = "reports" | "portfolio" | "project" | "workflow" | "efficiency" | "nonbillable" | "invoice";

export function ProjectWorkspace({ session, logout }: { session: Session; logout: () => void }) {
  const [projects, setProjects] = useState<ProjectLink[]>([]);
  const [projectId, setProjectId] = useState<number>();
  const [data, setData] = useState<Snapshot>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const role = session.user.role;
  const token = session.token;
  const manager = role === "head" || role === "pc";
  const [page, setPage] = useState<WorkspacePage>(manager ? "reports" : role === "management" ? "invoice" : "project");
  const navigation: { id: WorkspacePage; label: string }[] = [];
  if (manager) navigation.push({ id: "reports", label: "Dashboard" }, { id: "portfolio", label: "Manage Project" });
  if (role === "tm") navigation.push({ id: "project", label: "Work assignment" });
  if (manager) navigation.push({ id: "workflow", label: role === "head" ? "Approvals & team" : "Project requests & team" });
  if (role !== "management") navigation.push({ id: "efficiency", label: "Efficiency tracker" });
  navigation.push({ id: "nonbillable", label: "Non-billable time" });
  if (role === "head" || role === "management") navigation.push({ id: "invoice", label: "Monthly invoices" });
  const showProject = manager && (page === "project" || page === "workflow");

  useEffect(() => {
    let active = true;
    request<ProjectLink[]>("/projects", token).then(items => {
      if (!active) return;
      setProjects(items);
      setProjectId(items[0]?.id);
      if (items.length === 0) setLoading(false);
    }).catch(problem => {
      if (active) { setError(problem.message); setLoading(false); }
    });
    return () => { active = false; };
  }, [token]);

  const load = useCallback(async () => request<Snapshot>("/projects/" + projectId, token), [projectId, token]);

  useEffect(() => {
    if (!projectId || !manager) return;
    let active = true;
    setError("");
    setLoading(true);
    load().then(snapshot => { if (active) setData(snapshot); })
      .catch(problem => { if (active) setError(problem.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [load, projectId, manager]);

  const saveProjectChange: SaveProjectChange = async (path, body, method) => {
    await request("/projects/" + projectId + path, token, body, method);
    setData(await load());
  };

  const refresh = async () => {
    try { setData(await load()); setError(""); }
    catch (problem) { setError(problem instanceof Error ? problem.message : "Unable to refresh"); }
  };

  return <>
    <Box as="header" bg="#102438" color="white" borderBottomWidth="3px" borderColor="brand.500">
      <Container maxW="1200px" py={4}>
        <Flex justify="space-between" align="center" gap={3}>
          <Heading size="md">SPBMS</Heading>
          <Flex align="center" gap={3} wrap="wrap">
            <Text fontSize="sm">{session.user.name}</Text>
            <Badge colorScheme="teal" borderRadius="full" px={2}>{roles[role]}</Badge>
            <Button size="sm" onClick={logout}>Sign out</Button>
          </Flex>
        </Flex>
      </Container>
    </Box>
    <Grid templateColumns={{ base: "1fr", md: "220px minmax(0, 1fr)" }} minH="calc(100vh - 68px)">
      <Stack as="nav" aria-label="Workspace modules" bg="#102438" color="white"
        direction={{ base: "row", md: "column" }} p={3} spacing={2} overflowX="auto">
        {navigation.map(item => (
          <Button key={item.id} justifyContent="start" flexShrink={0} size="sm"
            colorScheme="whiteAlpha" variant="ghost"
            bg={item.id === page || (item.id === "portfolio" && page === "project") ? "#F2C811" : undefined}
            color={item.id === page || (item.id === "portfolio" && page === "project") ? "black" : "white"}
            _hover={{ bg: "#F8D84B", color: "black" }} aria-current={item.id === page ? "page" : undefined}
            onClick={() => { setPage(item.id); if (item.id === "workflow" && projectId) void refresh(); }}>
            {item.label}
          </Button>
        ))}
      </Stack>
      <Container as="main" maxW="1200px" py={8} minW={0}>
      {(page === "reports" || page === "portfolio") && <ProjectReports key={page} session={session}
        onPublished={project => {
          setProjects(previous => [...previous, project]);
          setData(undefined);
          setProjectId(project.id);
          setPage("project");
        }}
        planningOnly={page === "portfolio"} onPlan={id => {
        if (id !== projectId) {
          setData(undefined);
          setProjectId(id);
        }
        setPage("project");
      }} />}
      {page === "project" && role === "tm" && <WorkAssignments projects={projects} session={session} />}
      {page === "efficiency" && <EfficiencyTracker session={session} />}
      {page === "nonbillable" && <NonBillableTime session={session} />}
      {page === "invoice" && <MonthlyInvoices session={session} />}
      {showProject && projects.length > 1 && <Select aria-label="Project" value={projectId}
        onChange={event => { setProjectId(Number(event.target.value)); setData(undefined); }}>
        {projects.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
      </Select>}
      {showProject && error && <Alert status="error" mb={4}>{error}</Alert>}
      {showProject && loading && <Text role="status">Loading project…</Text>}
      {showProject && !loading && !data && !error && <Panel title="No projects yet">Your project will appear here when the Head declares your team.</Panel>}
      {page === "workflow" && data && data.project.id === projectId &&
        <Stack spacing={5} key={projectId}>
          {role === "head" && data.project.status !== "Completed" &&
            <DeclareProjectTeam snapshot={data} saveProjectChange={saveProjectChange} />}
          <ProjectWorkflow projectId={data.project.id} session={session}
            members={data.members} loggedHours={data.logged_hours} save={saveProjectChange} />
        </Stack>}
      {page === "project" && manager && !loading && data?.project.id === projectId && data && <Stack spacing={5} key={projectId}>
        <Flex justify="space-between" align="center" wrap="wrap" gap={4}
          bgGradient="linear(to-r, #102438, #154b58)" color="white"
          borderRadius="2xl" px={{ base: 5, md: 8 }} py={{ base: 6, md: 8 }}>
          <Box>
            <Heading as="h1" size={{ base: "lg", md: "xl" }}>{data.project.name}</Heading>
            <Text color="gray.200" mt={2}>{data.project.starts} to {data.project.ends} · {data.project.status}</Text>
          </Box>
          <Button onClick={refresh}>Refresh</Button>
        </Flex>
        <Grid templateColumns={{ base: "repeat(2, 1fr)", md: "repeat(4, 1fr)" }} gap={3}>
          {[
            ["Contract hours", data.project.contract_hours], ["Approved hours", data.project.approved_hours],
            ["Assigned hours", data.assigned_hours], ["Logged hours", data.logged_hours],
          ].map(([label, value]) => (
            <Box as="dl" key={label} bg="white" borderWidth="1px" borderColor="gray.200"
              borderTopWidth="3px" borderTopColor="brand.500" borderRadius="xl" shadow="sm" p={4}>
              <Text as="dt" color="gray.600" fontSize="sm" fontWeight="semibold">{label}</Text>
              <Text as="dd" fontSize={{ base: "xl", md: "3xl" }} fontWeight="bold" mt={1}>{value ?? "Pending"}</Text>
            </Box>
          ))}
        </Grid>
        {data.project.status !== "Completed" && <ProjectPlanning snapshot={data} saveProjectChange={saveProjectChange} role={role} />}
        <Panel title="Building, floor, and service allocations">
          {data.buildings.length ? <Stack spacing={4}>{data.buildings.map(building => <Box key={building.id}>
            <Text fontWeight="semibold">{building.name} · {building.hours} h</Text>
            {role === "pc" && data.project.status !== "Completed" &&
              <AllocationEdit allocation={building} level="Building" path={`/buildings/${building.id}`} save={saveProjectChange} />}
            {data.floors.filter(floor => floor.building_id === building.id).map(floor =>
              <Box key={floor.id} pl={4}>
                <Text>{floor.name} · {floor.hours} h</Text>
                {role === "pc" && data.project.status !== "Completed" &&
                  <AllocationEdit allocation={floor} level="Floor" path={`/floors/${floor.id}`} save={saveProjectChange} />}
                {data.services.filter(service => service.floor_id === floor.id).map(service =>
                  <Text key={service.id} pl={4} fontSize="sm">{service.name} · {service.hours} h</Text>)}
              </Box>)}
          </Box>)}</Stack> : <Text>No allocations yet.</Text>}
        </Panel>
        <Panel title="Activity progress">
          {data.activities.length === 0 && <Text>No activities assigned yet.</Text>}
          <Stack spacing={4}>{data.activities.map(activity => {
            const entries = data.entries.filter(entry => entry.activity_id === activity.id);
            return <Stack key={activity.id} p={4} border="1px solid" borderColor="gray.200" borderRadius="lg" spacing={3}>
              <Flex justify="space-between" align="center" gap={3}>
                <Heading size="sm">{activity.name}</Heading><Badge colorScheme="teal">{activity.completion}% complete</Badge>
              </Flex>
              <Progress aria-label={activity.name + " completion"} value={activity.completion}
                colorScheme="teal" size="sm" borderRadius="full" />
              <Text fontSize="sm">{activity.trade} / {activity.sub_trade} · {activity.work_type} · {data.floors.find(floor => floor.id === activity.floor_id)?.name}</Text>
              <Text fontSize="sm">{data.members.find(member => member.id === activity.user_id)?.name} · {activity.starts} to {activity.ends} · {activity.hours} h planned · {entries.reduce((total, entry) => total + Number(entry.hours), 0).toFixed(2)} h logged</Text>
              {entries.length > 0 && <Box>
                <Text fontWeight="semibold">Time history</Text>
                {entries.map(entry => <Text key={entry.id} fontSize="sm">{entry.work_date} · {entry.hours} h · {entry.completion}% complete</Text>)}
              </Box>}
            </Stack>;
          })}</Stack>
        </Panel>
      </Stack>}
      </Container>
    </Grid>
  </>;
}

function AllocationEdit({ allocation, level, path, save }: {
  allocation: Allocation; level: string; path: string; save: SaveProjectChange;
}) {
  const [open, setOpen] = useState(false);
  const name = `${level}-name-${allocation.id}`;
  const hours = `${level}-hours-${allocation.id}`;
  return <Box my={1}>
    <Button size="xs" variant="outline" aria-expanded={open} onClick={() => setOpen(!open)}>
      {open ? "Cancel edit" : `Edit ${level.toLowerCase()}`}
    </Button>
    {open && <Box mt={2} maxW="24rem">
      <Action label="Save allocation" send={async form => {
        await save(path, { name: form.get(name), hours: form.get(hours) }, "PUT");
        setOpen(false);
      }}>
        <Field name={name} label={`${level} name`} value={allocation.name} />
        <Field name={hours} label={`${level} hours`} type="number" min={0.01} value={String(allocation.hours)} />
      </Action>
    </Box>}
  </Box>;
}
