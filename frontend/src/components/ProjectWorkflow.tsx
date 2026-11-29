import { Alert, Badge, Box, Button, Checkbox, Flex, Grid, Heading, Input, Select, Stack, Text } from "@chakra-ui/react";
import { useState } from "react";
import { useApiData } from "../hooks/useApiData";
import { downloadDocument } from "../services/api";
import type { Person, SaveProjectChange, Session } from "../types";
import { Action, Field, Panel } from "./Forms";

const requestLabels = {
  additional_hours: "Additional hours",
  change_order: "Change order",
  reestimate: "Re-estimate end date",
  closure: "Finish project",
};
type RequestKind = keyof typeof requestLabels;
type DocumentKind = "closure_document" | "project_details" | "supporting";
interface DocumentInfo { id: number; filename: string; kind: DocumentKind }
interface ProjectRequest {
  id: number;
  kind: RequestKind;
  status: string;
  reason: string;
  hours: number | null;
  end_date: string | null;
  submitted_on: string;
  reviewed_on: string | null;
  reviewer_note: string | null;
  po_number: string | null;
  po_date: string | null;
  currency: string | null;
  value: number | null;
  documents: DocumentInfo[];
}
export interface Workflow {
  status: string;
  logging_limit: number;
  head: Person;
  coordinator: Person | null;
  requests: ProjectRequest[];
}

const documentLabels = {
  closure_document: "Project closure document",
  project_details: "Project details document",
  supporting: "Supporting document",
};

export function ProjectWorkflow({ projectId, session, members, loggedHours, save }: {
  projectId: number; session: Session; members: Person[]; loggedHours: number; save: SaveProjectChange;
}) {
  const { data, error, reload } = useApiData<Workflow>(`/projects/${projectId}/workflow`, session.token);
  const [kind, setKind] = useState<RequestKind>("change_order");
  const [status, setStatus] = useState("all");
  const [search, setSearch] = useState("");
  const [downloadError, setDownloadError] = useState("");
  if (error) return <Alert status="error">{error}</Alert>;
  if (!data) return <Text role="status">Loading project controls…</Text>;
  const isHead = session.user.role === "head";

  async function apply(path: string, payload: object) {
    await save(path, payload);
    await reload();
  }

  return <Stack spacing={5}>
    <Grid templateColumns={{ base: "1fr", md: "1fr 1fr" }} gap={4}>
      <Panel title="Team structure">
        <Stack spacing={3} align="center">
          <Text fontSize="sm">Department Head · {data.head.name}</Text>
          <Box bg="blue.50" borderRadius="md" px={4} py={2} textAlign="center">
            <Text fontWeight="bold">{data.coordinator?.name ?? "Unassigned"}</Text>
            <Text fontSize="sm">Project coordinator</Text>
          </Box>
          <Flex gap={2} wrap="wrap" justify="center" borderTopWidth="2px" borderColor="blue.200" pt={3}>
            {members.map(member => <Badge key={member.id} colorScheme="blue">{member.name}</Badge>)}
            {!members.length && <Text fontSize="sm">No team members declared</Text>}
          </Flex>
        </Stack>
      </Panel>
      <Panel title="Project status">
        <Badge colorScheme={data.status === "Completed" ? "green" : "teal"}>{data.status}</Badge>
        <Text mt={2}>{loggedHours} of {data.logging_limit} loggable hours used</Text>
      </Panel>
    </Grid>
    {!isHead && data.status !== "Completed" && <Panel title="Submit a project request">
      <label htmlFor="request-kind">Request type</label>
      <Select id="request-kind" my={2} value={kind} onChange={event => setKind(event.target.value as RequestKind)}>
        {Object.entries(requestLabels).map(([value, label]) => (
          <option key={value} value={value} disabled={value === "additional_hours" && loggedHours < data.logging_limit}>{label}</option>
        ))}
      </Select>
      <Action key={kind} label="Submit request" send={form => apply("/requests", {
        kind, reason: form.get("request-reason"),
        hours: form.get("request-hours"), end_date: form.get("request-date"),
        currency: form.get("request-currency")?.toString().trim().toUpperCase() || null,
        hourly_rate: form.get("request-rate") || null,
        po_number: form.get("request-po") || null, po_date: form.get("request-po-date") || null,
      })}>
        {(kind === "additional_hours" || kind === "change_order") &&
          <Field name="request-hours" label="Additional hours" type="number" min={0.01} />}
        {kind === "reestimate" && <Field name="request-date" label="Revised end date" type="date" />}
        {kind === "change_order" && <Grid gap={3} templateColumns={{ base: "1fr", md: "1fr 1fr" }}>
          <Field name="request-currency" label="Currency code (e.g. AED)" required={false} />
          <Field name="request-rate" label="Rate per hour" type="number" min={0.01} required={false} />
          <Field name="request-po" label="PO number" required={false} />
          <Field name="request-po-date" label="PO date" type="date" required={false} />
        </Grid>}
        <Field name="request-reason" label="Justification" />
      </Action>
    </Panel>}
    <Panel title="Project requests">
      {downloadError && <Alert status="error">{downloadError}</Alert>}
      {data.requests.length === 0 && <Text>No requests yet.</Text>}
      {!!data.requests.length && <Flex gap={2} mb={4} wrap="wrap">
        <Select aria-label="Request status" maxW="12rem" value={status} onChange={event => setStatus(event.target.value)}>
          <option value="all">All statuses</option>
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </Select>
        <Input aria-label="Search requests" maxW="18rem" placeholder="Search requests" value={search}
          onChange={event => setSearch(event.target.value)} />
      </Flex>}
      <Stack spacing={4}>
        {data.requests.filter(item => (status === "all" || item.status === status) &&
          `${requestLabels[item.kind]} ${item.reason}`.toLowerCase().includes(search.toLowerCase())).map(item => (
          <Stack key={item.id} spacing={3} borderWidth="1px" borderRadius="lg" p={4}>
            <Flex align="center" gap={2} wrap="wrap">
              <Heading as="h3" size="sm">{requestLabels[item.kind]}</Heading>
              <Badge colorScheme={item.status === "approved" ? "green" : item.status === "rejected" ? "red" : "orange"}>{item.status}</Badge>
            </Flex>
            <Text>{item.reason}</Text>
            <Text fontSize="sm" color="gray.600">
              {item.submitted_on}{item.hours !== null && ` · ${item.hours} h`}{item.end_date && ` · Proposed end ${item.end_date}`}
              {item.value !== null && ` · ${item.currency ?? ""} ${item.value.toFixed(2)}`}
              {item.po_number && ` · PO ${item.po_number}`}{item.po_date && ` · ${item.po_date}`}
            </Text>
            {item.reviewed_on && <Text fontSize="sm">Reviewed {item.reviewed_on}{item.reviewer_note && ` · ${item.reviewer_note}`}</Text>}
            {item.documents.map(document => (
              <Button key={document.id} alignSelf="start" size="sm" variant="outline"
                onClick={() => {
                  setDownloadError("");
                  downloadDocument(`/projects/${projectId}/requests/${item.id}/documents/${document.id}`,
                    session.token, document.filename).catch(problem => setDownloadError(problem.message));
                }}>
                {documentLabels[document.kind]} · {document.filename}
              </Button>
            ))}
            {item.status === "pending" && item.kind === "change_order" && !isHead &&
              <DocumentUpload item={item} kind="supporting" save={apply} />}
            {item.status === "pending" && item.kind === "closure" && isHead && <>
              <DocumentUpload item={item} kind="closure_document" save={apply} />
              <DocumentUpload item={item} kind="project_details" save={apply} />
            </>}
            {item.status === "pending" && isHead && <Flex gap={2} wrap="wrap">
              <Action label={item.kind === "closure" ? "Complete project" : "Approve"}
                send={form => apply(`/requests/${item.id}/decision`, {
                  approve: true, feedback_confirmed: form.get("feedback") === "yes",
                })}>
                {item.kind === "closure" && <Checkbox name="feedback" value="yes" isRequired>
                  Client feedback was requested or the project is ineligible
                </Checkbox>}
              </Action>
              <Action label="Reject" send={form => apply(`/requests/${item.id}/decision`, {
                approve: false, note: form.get(`review-note-${item.id}`),
              })}>
                <Field name={`review-note-${item.id}`} label="Rejection note" required={false} />
              </Action>
            </Flex>}
          </Stack>
        ))}
      </Stack>
    </Panel>
  </Stack>;
}

function DocumentUpload({ item, kind, save }: { item: ProjectRequest; kind: DocumentKind; save: SaveProjectChange }) {
  const fieldId = `document-${item.id}-${kind}`;
  return <Action label="Upload document" send={form => save(`/requests/${item.id}/documents/${kind}`, form)}>
    <label htmlFor={fieldId}>{documentLabels[kind]}</label>
    <Input id={fieldId} name="file" type="file" required pt={1} />
  </Action>;
}
