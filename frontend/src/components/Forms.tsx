import {
  Alert, Box, Button, FormControl, FormLabel, Heading, Input, Select, Stack, Text,
} from "@chakra-ui/react";
import { useState, type FormEvent, type ReactNode } from "react";
import type { ProjectLink } from "../types";

export function Field({ name, label, type = "text", min, max, value, required = true, step }: {
  name: string; label: string; type?: string; min?: number | string;
  max?: number | string; value?: string; required?: boolean; step?: number;
}) {
  return <FormControl isRequired={required}>
    <FormLabel htmlFor={name}>{label}</FormLabel>
    <Input id={name} name={name} type={type} min={min} max={max}
      maxLength={type === "text" ? 120 : undefined}
      step={step ?? (type === "number" ? (name.endsWith("completion") ? 1 : "0.01") : undefined)}
      defaultValue={value} />
  </FormControl>;
}

export function Choice({ name, label, values, initial }: {
  name: string; label: string; values: ProjectLink[]; initial?: number;
}) {
  return <FormControl isRequired>
    <FormLabel htmlFor={name}>{label}</FormLabel>
    <Select id={name} name={name} placeholder="Select" defaultValue={initial}>
      {values.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
    </Select>
  </FormControl>;
}

export function Panel({ title, children }: { title: string; children: ReactNode }) {
  return <Box bg="white" border="1px solid" borderColor="gray.200" borderRadius="xl" shadow="sm" p={{ base: 4, md: 6 }}>
    <Heading as="h2" size="sm" mb={4}>{title}</Heading>
    {children}
  </Box>;
}

export function Action({ children, label, send, fullWidth = false }: {
  children?: ReactNode; label: string; send: (data: FormData) => Promise<void>; fullWidth?: boolean;
}) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setSubmitting(true);
    setError("");
    setSaved(false);
    try {
      await send(new FormData(form));
      setSaved(true);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Unable to save");
    } finally {
      setSubmitting(false);
    }
  }
  return <form onSubmit={submit}>
    <Stack spacing={3} align="stretch">
      {children}
      <Button alignSelf={fullWidth ? "stretch" : "start"} colorScheme="brand" type="submit" isLoading={submitting}>{label}</Button>
      {error && <Alert status="error" borderRadius="md">{error}</Alert>}
      {saved && <Text role="status" color="green.700">Saved.</Text>}
    </Stack>
  </form>;
}
