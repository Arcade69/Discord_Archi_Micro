import { auth } from "./firebase-config";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function isUsernameAvailable(username) {
  const res = await fetch(`${API_URL}/usernames/${encodeURIComponent(username)}/available`);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const err = new Error(body?.error?.message ?? "Impossible de vérifier le pseudo");
    err.code = body?.error?.code;
    err.request_id = body?.error?.request_id;
    err.status = res.status;
    throw err;
  }
  return (await res.json()).available;
}

export async function registerUsername(username) {
  const token = await auth.currentUser.getIdToken();
  const res = await fetch(`${API_URL}/register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ username }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const err = new Error(body?.error?.message ?? "Erreur serveur");
    err.code = body?.error?.code;
    err.request_id = body?.error?.request_id;
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export async function rollbackFirebaseAccount() {
  try {
    await auth.currentUser?.delete();
  } catch {
    /* on ignore */
  }
}

export async function getMe() {
  const token = await auth.currentUser.getIdToken();
  const res = await fetch(`${API_URL}/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const err = new Error(body?.error?.message ?? "Erreur serveur");
    err.code = body?.error?.code;
    err.request_id = body?.error?.request_id;
    err.status = res.status;
    throw err;
  }
  return res.json(); // { id, username }
}

export async function updateUsername(username) {
  const token = await auth.currentUser.getIdToken();
  const res = await fetch(`${API_URL}/me/username`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ username }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const err = new Error(body?.error?.message ?? "Erreur serveur");
    err.code = body?.error?.code;
    err.request_id = body?.error?.request_id;
    err.status = res.status;
    throw err;
  }
  return res.json(); // { id, username }
}