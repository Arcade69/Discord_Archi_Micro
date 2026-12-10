import {createUserWithEmailAndPassword, signInWithEmailAndPassword, signOut, sendPasswordResetEmail, onAuthStateChanged,} from "firebase/auth";
import { auth } from "./firebase-config";

export const register = (email, password) =>
  createUserWithEmailAndPassword(auth, email, password);

export const login = (email, password) =>
  signInWithEmailAndPassword(auth, email, password);

export const logout = () => signOut(auth);

export const resetPassword = (email) =>
  sendPasswordResetEmail(auth, email);

export const onAuthChange = (callback) =>
  onAuthStateChanged(auth, callback);

export const getToken = async () => {
  const user = auth.currentUser;
  if (!user) return null;
  return user.getIdToken();
};

export async function isUsernameAvailable(username) {
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const res = await fetch(`${API_URL}/usernames/${encodeURIComponent(username)}/available`);  if (!res.ok) throw new Error("Couldn't check username");
  return (await res.json()).available;
}

export async function rollbackFirebaseAccount() {
  try {
    await auth.currentUser?.delete(); 
  } catch {}
}