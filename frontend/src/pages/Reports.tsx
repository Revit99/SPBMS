import {
  Alert, Badge, Box, Flex, Grid, Heading, Input, Menu, MenuButton, MenuItem, MenuList, Button, Select, Stack, Table, TableContainer,
  Tbody, Td, Text, Th, Thead, Tr,
} from "@chakra-ui/react";
import { useState, type ReactNode } from "react";
import { Action, Field, Panel } from "../components/Forms";
import { useApiData } from "../hooks/useApiData";
import { request } from "../services/api";
import type { ProjectLink, Session } from "../types";

export function localDate() {
  const today = new Date();
  return new Date(today.getTime() - today.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function ReportTable({ columns, rows }: { columns: string[]; rows: ReactNode[][] }) {
  if (!rows.length) return <Text color="gray.600">No records for this view.</Text>;
  return <TableContainer>
    <Table size="sm">
      <Thead><Tr>{columns.map(column => <Th key={column}>{column}</Th>)}</Tr></Thead>
      <Tbody>{rows.map((row, index) => <Tr key={index}>
        {row.map((value, column) => <Td key={column}>{value ?? "—"}</Td>)}
      </Tr>)}</Tbody>
    </Table>
  </TableContainer>;
}

function ReportMonth({ label, value, setValue }: {
  label: string; value: string; setValue: (month: string) => void;
}) {
  return <Stack maxW="16rem">
    <Text as="label" htmlFor={label}>Reporting month</Text>
    <Input id={label} type="month" bg="white" value={value}
      onChange={event => { if (event.target.value) setValue(event.target.value); }} />
  </Stack>;
}

interface ProjectReport {
  projects: {
    id: number; name: string; starts: string; ends: string; status: string; contract_hours: number;
    approved_hours: number | null; assigned: number; consumed: number; month_consumed: number;
    completion: number | null; pending: number | null; available: number | null;
  }[];
  timesheet: { employee: string; project: string; activity: string; work_date: string; hours: number; completion: number }[];
  projection: { date: string; people: number }[];
  deployment: { employee: string; projects: string[]; hours: number; last_log: string | null }[];
}

const percent = (value: number | null) => value === null ? "—" : `${value}%`;

export function ProjectReports({ session, onPlan, onPublished, planningOnly = false }: {
  session: Session; onPlan: (id: number) => void; onPublished: (project: ProjectLink) => void; planningOnly?: boolean;
}) {
  const [month, setMonth] = useState(localDate().slice(0, 7));
  const [status, setStatus] = useState("All statuses");
  const [search, setSearch] = useState("");
  const [creating, setCreating] = useState(false);
  const { data, error } = useApiData<ProjectReport>(`/reports?month=${month}-01`, session.token);
  const activeProjects = data?.projects.filter(project => project.status !== "Completed") ?? [];
  const peakStaffing = Math.max(1, ...(data?.projection.map(row => row.people) ?? []));
  const visibleProjects = data?.projects.filter(project =>
    (status === "All statuses" || status === project.status) &&
    project.name.toLowerCase().includes(search.trim().toLowerCase())) ?? [];
  const timesheetDates = [...new Set(data?.timesheet.map(row => row.work_date))].sort();
  const timesheetHours = new Map<string, Map<string, number>>();
  for (const entry of data?.timesheet ?? []) {
    const hours = timesheetHours.get(entry.employee) ?? new Map<string, number>();
    hours.set(entry.work_date, (hours.get(entry.work_date) ?? 0) + Number(entry.hours));
    timesheetHours.set(entry.employee, hours);
  }

  return <Stack spacing={5}>
    <Box bg="#252525" color="white" borderTop="4px solid #F2C811" borderRadius="md" p={{ base: 4, md: 6 }}>
      <Heading as="h1" size="lg">{planningOnly ? "Project Planning" : "Project Dashboard"}</Heading>
      {planningOnly && <Text mt={2} color="gray.300">Manage Project / Project Planning</Text>}
    </Box>
    {planningOnly && session.user.role === "head" &&
      <Button alignSelf="start" colorScheme="brand" variant={creating ? "outline" : "solid"}
        aria-expanded={creating} onClick={() => setCreating(!creating)}>
        {creating ? "Cancel" : "Add project"}
      </Button>}
    {planningOnly && session.user.role === "head" && creating && <Panel title="New project">
      <Action label="Publish project" send={async form => {
        const project = await request<ProjectLink>("/projects", session.token, Object.fromEntries(form));
        onPublished(project);
      }}>
        <Grid gap={3} templateColumns={{ base: "1fr", md: "1fr 1fr" }}>
          <Field name="name" label="Project name" />
          <Field name="contract_hours" label="Contract hours" type="number" min={0.01} />
          <Field name="starts" label="Start date" type="date" />
          <Field name="ends" label="End date" type="date" />
        </Grid>
      </Action>
    </Panel>}
    {!planningOnly && <ReportMonth label="report-month" value={month} setValue={setMonth} />}
    {error && <Alert status="error">{error}</Alert>}
    {!data && !error && <Text role="status">Loading reports…</Text>}
    {data && <>
      {!planningOnly && <Grid gap={3} templateColumns={{ base: "repeat(2, minmax(0, 1fr))", lg: "repeat(4, minmax(0, 1fr))" }}>
        {[
          ["Ongoing projects", activeProjects.length],
          ["Completed projects", data.projects.length - activeProjects.length],
          ["Contract hours", data.projects.reduce((total, project) => total + Number(project.contract_hours), 0)],
          ["Hours logged this month", data.projects.reduce((total, project) => total + Number(project.month_consumed), 0)],
        ].map(([label, value]) => <Box key={label} as="dl" bg="white" borderWidth="1px" borderLeft="4px solid #F2C811" borderRadius="md" p={4}>
          <Text as="dt" fontSize="sm" color="gray.600">{label}</Text>
          <Text as="dd" mt={1} fontSize="2xl" fontWeight="bold" color="gray.800">{Number(value).toLocaleString()}</Text>
        </Box>)}
      </Grid>}
      {!planningOnly && <ProjectStatusChart projects={data.projects} />}
      <Panel title={planningOnly ? "Published projects" : "Project portfolio"}>
        <Flex gap={2} mb={3} wrap="wrap">
          <Input aria-label="Search projects" placeholder="Search projects" value={search} maxW="22rem"
            onChange={event => setSearch(event.target.value)} />
          <Select aria-label="Project status" maxW="12rem" value={status} onChange={event => setStatus(event.target.value)}>
            {["All statuses", "Ongoing", "Awaiting closure", "Completed"].map(value => <option key={value}>{value}</option>)}
          </Select>
        </Flex>
        <ReportTable columns={["Project", "Status", "Start", "End", "Contract h", "Approved h", "Actions"]}
          rows={visibleProjects.map(project => [project.name, project.status, project.starts, project.ends,
            project.contract_hours, project.approved_hours,
            <Menu key={project.id}>
              <MenuButton as={Button} size="xs" variant="outline" borderColor="gray.400" aria-label={`Actions for ${project.name}`}>Actions ▾</MenuButton>
              <MenuList><MenuItem onClick={() => onPlan(project.id)}>Planning</MenuItem></MenuList>
            </Menu>,
          ])} />
      </Panel>
      {!planningOnly && <>
      <Grid gap={4} templateColumns={{ base: "1fr", lg: "2fr 1fr" }}>
        <Panel title="Monthly resource deployment">
          <ReportTable columns={["Team member", "Scheduled projects", "Logged h", "Recent time log"]}
            rows={data.deployment.map(row => [row.employee, row.projects.join(", ") || "None", row.hours, row.last_log ?? "No logs yet"])} />
        </Panel>
        <Panel title="Five-day manpower projection">
          <Stack spacing={3}>
            {data.projection.map(row => <Grid key={row.date} templateColumns="7rem 1fr 2rem" gap={2} alignItems="center">
              <Text fontSize="sm">{row.date}</Text>
              <Box bg="gray.100" borderRadius="sm" overflow="hidden" aria-hidden="true">
                <Box bg="#F2C811" h="12px" w={`${100 * row.people / peakStaffing}%`} />
              </Box>
              <Text fontSize="sm" textAlign="end">{row.people}</Text>
            </Grid>)}
          </Stack>
        </Panel>
      </Grid>
      <Panel title="Monthly review">
        <ReportTable columns={["Active project", "Allocated h", "Consumed h", "This month h", "Complete", "Pending", "Available hours"]}
          rows={activeProjects.map(row => [row.name, row.assigned, row.consumed, row.month_consumed,
            percent(row.completion), percent(row.pending), percent(row.available)])} />
      </Panel>
      <Panel title="Team timesheet">
        <ReportTable columns={["Employee", ...timesheetDates]}
          rows={[...timesheetHours].map(([employee, hours]) => [employee, ...timesheetDates.map(day => hours.get(day))])} />
      </Panel>
      <Panel title="Time entry details">
        <ReportTable columns={["Date", "Employee", "Project", "Activity", "Logged h", "Completion"]}
          rows={data.timesheet.map(row => [row.work_date, row.employee, row.project, row.activity, row.hours, percent(row.completion)])} />
      </Panel>
      </>}
    </>}
  </Stack>;
}

function ProjectStatusChart({ projects }: { projects: ProjectReport["projects"] }) {
  const groups = [
    { status: "Ongoing", color: "#F2C811" },
    { status: "Awaiting closure", color: "#167C80" },
    { status: "Completed", color: "#414141" },
  ].map(group => ({ ...group, count: projects.filter(project => project.status === group.status).length }));
  let start = 0;
  const slices = groups.filter(group => group.count > 0).map(group => {
    const end = start + group.count / projects.length * 100;
    const slice = `${group.color} ${start}% ${end}%`;
    start = end;
    return slice;
  });

  return <Panel title="Projects by status">
    {!projects.length ? <Text color="gray.600">No projects to display.</Text> :
      <Flex gap={{ base: 4, md: 10 }} align="center" wrap="wrap">
        <Box aria-hidden="true" boxSize={{ base: "140px", md: "180px" }} borderRadius="full"
          bg={slices.length === 1 ? groups.find(group => group.count > 0)?.color : undefined}
          bgImage={slices.length > 1 ? `conic-gradient(${slices.join(", ")})` : undefined} />
        <Stack as="ul" spacing={3} listStyleType="none" m={0}>
          {groups.map(group => <Flex as="li" key={group.status} gap={2} align="center">
            <Box aria-hidden="true" boxSize={3} borderRadius="sm" bg={group.color} />
            <Text fontSize="sm">{group.status} · {group.count} ({Math.round(group.count / projects.length * 100)}%)</Text>
          </Flex>)}
        </Stack>
      </Flex>}
  </Panel>;
}

type EfficiencyView = "week" | "daily" | "monthly" | "yearly";
interface EfficiencyPoint { label: string; value: number | null; assigned: number; logged: number; completed: number }
type EfficiencyReport = Record<Exclude<EfficiencyView, "week">, EfficiencyPoint[]>;

export function EfficiencyTracker({ session }: { session: Session }) {
  const [view, setView] = useState<EfficiencyView>("week");
  const { data, error } = useApiData<EfficiencyReport>("/reports/efficiency", session.token);
  const points = view === "week" ? data?.daily.slice(-7) : data?.[view];
  return <Panel title="Daily Efficiency Tracker">
    <Stack spacing={4}>
      <Text color="gray.600">Completed assigned hours divided by logged hours.</Text>
      {data && <ReportTable columns={["Year", "Assigned h", "Logged h", "Completed assigned h", "Efficiency"]}
        rows={data.yearly.map(point => [point.label, point.assigned, point.logged, point.completed, percent(point.value)])} />}
      <Select aria-label="Efficiency reporting period" maxW="18rem" value={view}
        onChange={event => setView(event.target.value as EfficiencyView)}>
        <option value="week">Last 7 days</option>
        <option value="daily">Last 30 days</option>
        <option value="monthly">Monthly · Current year</option>
        <option value="yearly">Current and previous year</option>
      </Select>
      {error && <Alert status="error">{error}</Alert>}
      {!points && !error && <Text role="status">Loading efficiency…</Text>}
      {points?.map(point => (
        <Grid key={point.label} templateColumns="7rem 1fr 5.5rem" gap={2} alignItems="center">
          <Text fontSize="sm">{point.label}</Text>
          <Box bg="gray.100" borderRadius="full" overflow="hidden" aria-hidden="true">
            <Box h={3} bg="brand.500" w={`${Math.max(0, Math.min(100, point.value ?? 0))}%`} />
          </Box>
          <Text fontSize="sm" textAlign="end">{point.value === null ? "No hours" : percent(point.value)}</Text>
        </Grid>
      ))}
    </Stack>
  </Panel>;
}

const categories = { unassigned: "No assigned work", infrastructure: "Infrastructure issue", unavoidable: "Unavoidable disruption" };
interface NonBillableRecord {
  id: number; employee: string; work_date: string; hours: number; category: keyof typeof categories;
  reason: string; status: string; own: boolean;
}

export function NonBillableTime({ session }: { session: Session }) {
  const { data, error, reload } = useApiData<NonBillableRecord[]>("/non-billable", session.token);
  return <Stack spacing={5}>
    <Panel title="Log non-billable time">
      <Action label="Submit for review" send={async form => {
        await request("/non-billable", session.token, Object.fromEntries(form));
        await reload();
      }}>
        <Field name="work_date" label="Work date" type="date" value={localDate()} max={localDate()} />
        <Field name="hours" label="Hours" type="number" min={0.01} />
        <label htmlFor="non-billable-category">Category</label>
        <Select id="non-billable-category" name="category">
          {Object.entries(categories).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
        <Field name="reason" label="Reason" />
      </Action>
    </Panel>
    <Panel title="Non-billable entries">
      {error && <Alert status="error">{error}</Alert>}
      {!data && !error && <Text role="status">Loading entries…</Text>}
      {data && <ReportTable columns={["Date", "Employee", "Hours", "Category", "Reason", "Status"]}
        rows={data.map(row => [row.work_date, row.employee, row.hours, categories[row.category], row.reason,
          <Stack key={row.id}>
            <Badge alignSelf="start">{row.status}</Badge>
            {session.user.role === "head" && !row.own && row.status === "pending" &&
              [true, false].map(approve => <Action key={String(approve)} label={approve ? "Approve" : "Reject"}
                send={async () => {
                  await request(`/non-billable/${row.id}/decision`, session.token, { approve });
                  await reload();
                }} />)}
          </Stack>,
        ])} />}
    </Panel>
  </Stack>;
}

interface InvoiceReport {
  employees: { id: number; name: string }[];
  invoices: {
    project: string; total: number; complete: boolean;
    lines: { employee: string; hours: number; amount: number | null }[];
  }[];
}

export function MonthlyInvoices({ session }: { session: Session }) {
  const [month, setMonth] = useState(localDate().slice(0, 7));
  const { data, error, reload } = useApiData<InvoiceReport>(`/reports/invoice?month=${month}-01`, session.token);
  return <Stack spacing={5}>
    <ReportMonth label="invoice-month" value={month} setValue={setMonth} />
    {error && <Alert status="error">{error}</Alert>}
    {!data && !error && <Text role="status">Loading invoices…</Text>}
    {session.user.role === "head" && !!data?.employees.length && <Panel title="Enter monthly salary">
      <Action label="Save salary" send={async form => {
        await request(`/salaries/${form.get("employee")}`, session.token,
          { amount: form.get("salary"), month: `${month}-01` }, "PUT");
        await reload();
      }}>
        <label htmlFor="salary-employee">Employee</label>
        <Select id="salary-employee" name="employee" required placeholder="Select employee">
          {data.employees.map(employee => <option key={employee.id} value={employee.id}>{employee.name}</option>)}
        </Select>
        <Field name="salary" label="Monthly salary" type="number" min={0.01} />
      </Action>
    </Panel>}
    {data?.invoices.map((invoice, index) => <Panel key={index} title={invoice.project}>
      <ReportTable columns={["Employee", "Project hours", "Salary allocation"]}
        rows={invoice.lines.map(line => [line.employee, line.hours, line.amount?.toFixed(2) ?? "Salary missing"])} />
      {!!invoice.lines.length && <Text mt={3} fontWeight="semibold">
        {invoice.complete ? "Total" : "Partial total"} · {invoice.total.toFixed(2)}
      </Text>}
    </Panel>)}
  </Stack>;
}
