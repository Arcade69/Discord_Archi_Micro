export const errorMessages = {
  // Connexion
  "auth/invalid-credential": "Invalid email or password.",
  "auth/invalid-email": "Invalid email.",
  "auth/user-disabled": "This account has been deactivated.",
  "auth/user-not-found": "No account found with this email.",
  "auth/wrong-password": "Invalid email or password.",
  "auth/too-many-requests": "Too many attempts, try again later.",

  // Inscription
  "auth/email-already-in-use": "Email already used.",
  "auth/weak-password": "Password must be at least 6 characters.",
  "auth/operation-not-allowed": "Email/password sign-in is not enabled.",

  // Divers
  "auth/network-request-failed": "Network error, check your connection.",
  "auth/requires-recent-login": "Please log in again to continue.",
};

export const getErrorMessage = (err, fallback = "Something went wrong.") =>
  errorMessages[err.code] || fallback;