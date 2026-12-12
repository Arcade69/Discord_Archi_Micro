// Client API commun : tous les appels au back passent par la Gateway via apiFetch.
import { getToken } from "./auth/firebase-login";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function apiFetch(path, { method = "GET", body, auth = true, headers: extraHeaders = {} } = {}) {
  const headers = {...extraHeaders};

  if (auth) {
    const token = await getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const res = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (!res.ok) {
    // Format d'erreur du back : { error: { code, message, request_id } }
    const data = await res.json().catch(() => ({}));
    // Sans message du back (ex. route inexistante), on affiche au moins le code HTTP
    const err = new Error(data?.error?.message ?? `Erreur serveur (${res.status})`);
    err.code = data?.error?.code;
    err.request_id = data?.error?.request_id;
    err.status = res.status;
    throw err;
  }

  if (res.status === 204) return null; // pas de corps (ex. DELETE)
  return res.json();
}

// Serveurs
export const getMyServers = () => apiFetch("/servers");

export const createServer = (name) =>
  apiFetch("/servers", { method: "POST", body: { name } });

export const renameServer = (serverId, name) =>
  apiFetch(`/servers/${serverId}`, { method: "PATCH", body: { name } });

export const deleteServer = (serverId) =>
  apiFetch(`/servers/${serverId}`, { method: "DELETE" });

// Membres
export const getMembers = (serverId) => apiFetch(`/servers/${serverId}/members`);

export const kickMember = (serverId, userId) =>
  apiFetch(`/servers/${serverId}/members/${userId}`, { method: "DELETE" });

// Salons
export const getChannels = (serverId) => apiFetch(`/servers/${serverId}/channels`);

export const createChannel = (serverId, name) =>
  apiFetch(`/servers/${serverId}/channels`, { method: "POST", body: { name } });

export const renameChannel = (serverId, channelId, name) =>
  apiFetch(`/servers/${serverId}/channels/${channelId}`, { method: "PATCH", body: { name } });

export const deleteChannel = (serverId, channelId) =>
  apiFetch(`/servers/${serverId}/channels/${channelId}`, { method: "DELETE" });

// Invitations
// expiresInSeconds et maxUses : null = sans limite
export const createInvitation = (serverId, { expiresInSeconds = null, maxUses = null } = {}) =>
  apiFetch(`/servers/${serverId}/invitations`, {
    method: "POST",
    body: { expires_in_seconds: expiresInSeconds, max_uses: maxUses },
  });

export const joinServer = (code) =>
  apiFetch("/invitations/join", { method: "POST", body: { code } });

// Presence
export const getPresence = (userIds) => apiFetch(`/presence?user_ids=${userIds.join(",")}`);