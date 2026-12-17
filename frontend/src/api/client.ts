import createClient from "openapi-fetch";
import type { paths } from "./schema";

const baseUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/** Typed REST client generated from FastAPI's OpenAPI schema (CI-02). */
export const apiClient = createClient<paths>({
  baseUrl,
});
