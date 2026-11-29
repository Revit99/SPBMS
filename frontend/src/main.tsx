import { Box, ChakraProvider, Container, Flex, Grid, Heading, Stack, Text, extendTheme } from "@chakra-ui/react";
import { useState } from "react";
import { createRoot } from "react-dom/client";
import { Action, Field } from "./components/Forms";
import { ProjectWorkspace } from "./pages/ProjectWorkspace";
import { request } from "./services/api";
import type { Session } from "./types";

const theme = extendTheme({
  fonts: { heading: "system-ui, sans-serif", body: "system-ui, sans-serif" },
  styles: { global: { body: { bg: "#f1f5f8", color: "#14243a" } } },
  colors: { brand: { 500: "#087969", 600: "#066658", 700: "#055247" } },
  components: {
    Button: { baseStyle: { borderRadius: "lg" } },
    Input: { defaultProps: { focusBorderColor: "brand.500" } },
    Select: { defaultProps: { focusBorderColor: "brand.500" } },
    FormLabel: { baseStyle: { fontSize: "sm", fontWeight: "semibold" } },
  },
});

function App() {
  const [session, setSession] = useState<Session>();
  if (session) return <ProjectWorkspace session={session} logout={() => setSession(undefined)} />;
  return <Container as="main" maxW="1080px" py={{ base: 6, md: 20 }}>
    <Grid templateColumns={{ base: "1fr", md: "1.12fr 1fr" }} bg="white"
      borderRadius="2xl" overflow="hidden" shadow="xl" borderWidth="1px" borderColor="gray.200">
      <Flex direction="column" justify="space-between" gap={10} bg="#102438" color="white"
        minH={{ md: "460px" }} p={{ base: 7, md: 12 }}>
        <Text fontSize="sm" fontWeight="bold" letterSpacing="0.16em" color="teal.200">SPBMS</Text>
        <Stack spacing={3}>
          <Heading as="h1" fontSize={{ base: "3xl", md: "5xl" }} lineHeight="1.05">BIM project<br />workspace</Heading>
          <Text color="gray.200">Plan hours, assign activities, and track progress.</Text>
        </Stack>
        <Box aria-hidden="true" display={{ base: "none", md: "block" }} h="72px" borderBottomWidth="1px"
          borderColor="whiteAlpha.400"
          bgImage="linear-gradient(to right, #ffffff24 1px, transparent 1px), linear-gradient(to bottom, #ffffff24 1px, transparent 1px)"
          bgSize="24px 24px" />
      </Flex>
      <Stack spacing={7} justify="center" p={{ base: 7, md: 12 }}>
        <Heading as="h2" size="lg">Sign in</Heading>
        <Action label="Sign in" fullWidth send={async form => {
          setSession(await request<Session>("/login", undefined, Object.fromEntries(form)));
        }}>
          <Field name="email" label="Email address" type="email" />
          <Field name="password" label="Password" type="password" />
        </Action>
      </Stack>
    </Grid>
  </Container>;
}

createRoot(document.getElementById("root")!).render(<ChakraProvider theme={theme}><App /></ChakraProvider>);
