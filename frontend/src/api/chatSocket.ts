// Chat WebSocket messages. WebSockets are not in OpenAPI, so these mirror
// backend/app/modules/conversations/schemas.py by hand; change both together.

export type ChatQuestion = { type: "question"; text: string };

export type ChatServerMessage =
  | { type: "delta"; text: string }
  | { type: "done"; sources: string[] }
  | { type: "error"; code: string; message: string };

/** ws:// URL of the chat socket, built from the REST API URL. */
export function chatSocketUrl(apiUrl: string): string {
  return `${apiUrl.replace(/^http/, "ws")}/api/v1/ws/chat`;
}
